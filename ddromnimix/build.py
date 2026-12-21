"""Planificacion y (futuro) construccion del ISO omnimix.

De momento implementa el `dry-run`: valida el manifiesto contra los discos
donantes y la base, empareja cada cancion con su registro/chart/SVAG, comprueba
titulos, IDs, colisiones y calcula el espacio necesario sin escribir nada.
"""
from __future__ import annotations

import difflib
import json
import re
import struct
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import ssq
from .audio import parse_svag_header, svag_duration
from .compression import lz_compress
from .game import Game, GameError
from .manifest import load_manifest
from .mapping import record_svag
from .names import load_name_table

ZERO_BLOCK = 0x800

# Campo `album` (offset 0x07 de music_info) = carpeta en el orden SERIES.
# Confirmado en PCSX2 + datos: 15 = DDRMAX (MAX 300), 16 = DDRMAX2
# (MAXX UNLIMITED / KAKUMEI), 17 = DDR EXTREME, 10..14 = 1st..5th.
# OJO: en el build arcade los valores 26..29 son grupos de licencias, no
# carpetas (p.ej. las canciones licenciadas de MAX/MAX2 tienen album=26).
# En PS2 EXTREME se usa la carpeta de origen 1..20; ver
# work/reports/arcade_album_analysis.md.
FOLDER_ALBUM = {
    # Carpetas de DDR EXTREME (SORT SERIES), deducidas cruzando los albumes
    # de la base con las secciones de ddrfreak mix=80.
    "beatmania": 1,
    "beatmania III": 2,
    "beatmania IIDX": 3,
    "Dance Maniax": 4,
    "GUITAR FREAKS / drum mania": 5,
    "KEYBOARD MANIA": 6,
    "MAMBO A GO GO": 7,
    "Para Para Paradise": 8,
    "pop'n music": 9,
    "DDR 1stMIX": 10, "DDR 1st": 10,
    "DDR 2ndMIX": 11, "DDR 2nd": 11,
    "DDR 3rdMIX": 12, "DDR 3rd": 12,
    "DDR 4thMIX": 13, "DDR 4th": 13,
    "DDR 5thMIX": 14, "DDR 5th": 14,
    "DDRMAX": 15,
    "DDRMAX2": 16,
    "DDR EXTREME": 17,
    "DDR club version": 18,
    "DDR solo": 19,
    "CS": 20,
    "DDR home versions": 20,
}


def _strip_marks(s: str) -> str:
    for ch in "\u2665\u2661\u2606\u2605\u266a\u00a0":
        s = s.replace(ch, "")
    return s


def normalize_title(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("∀", "A")
    s = _strip_marks(s)
    s = s.lower()
    s = re.sub(r"[^0-9a-z\u3040-\u30ff\u4e00-\u9fff]+", "", s)
    return s


def _title_variants(s: str):
    """Variantes de normalizacion para titulos con simbolos (♥ = love, etc.)."""
    base = unicodedata.normalize("NFKC", s)
    variants = []
    if "\u2665" in base:
        variants.append(base.replace("\u2665", "love"))
    variants.append(base.replace("祭", "MATSURI"))
    variants.append(base)
    out = []
    for v in variants:
        n = normalize_title(v)
        if n and n not in out:
            out.append(n)
    return out


# Alias cuando el titulo del manifiesto (arcade/RemixWiki) no coincide con el
# titulo interno del disco donante.
ALIASES = {
    "letthebeathitemclassicrbstyle": "letthebeathitemrbmix",
    "夜空ノムコウ": "yozoranomuko",
}


@dataclass
class PlannedSong:
    manifest: dict
    donor_elf: str
    donor_index: int
    base_name: str
    music_id: int
    chart_ssq_len: int
    chart_lz_len: int
    svag_id: int
    svag_size: int
    svag_duration: float
    chart_end: float
    title_in_base: bool
    title_base: str
    artist_base: str
    album: int
    bpm_max: int
    bpm_min: int
    warnings: list[str] = field(default_factory=list)


def _find_donor(rows: list, title: str):
    variants = _title_variants(title)
    # 1) exacto o por alias
    for n in variants:
        aliased = ALIASES.get(n, n)
        for r in rows:
            for rn in _title_variants(r["title"]):
                if rn == aliased:
                    return r
    # 2) contencion (ej. FANTASY -> FANTASY(DDR MAX2))
    for n in variants:
        for r in rows:
            for rn in _title_variants(r["title"]):
                if len(rn) >= 4 and (n in rn or rn in n):
                    return r
    # 3) prefijo comun largo (R&B MIX vs CLASSIC R&B STYLE, etc.)
    for n in variants:
        for r in rows:
            for rn in _title_variants(r["title"]):
                pre = len(os_common_prefix(n, rn))
                if pre >= 10:
                    return r
    # 4) fuzzy final
    best = None
    for n in variants:
        for r in rows:
            for rn in _title_variants(r["title"]):
                ratio = difflib.SequenceMatcher(None, n, rn).ratio()
                if best is None or ratio > best[0]:
                    best = (ratio, r)
    if best and best[0] >= 0.78:
        return best[1]
    return None


def os_common_prefix(a: str, b: str) -> str:
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return a[:i]


def dry_run_build(manifest_path, base_path, donor_paths, videos="reuse"):
    data, base_info, songs = load_manifest(manifest_path)
    donors = {}
    for p in donor_paths or []:
        g = Game(p)
        try:
            elf = g.profile.elf_name
            names = load_name_table(g)
            rows = []
            for rec in g.song_records():
                info = names.get(rec["track"], {})
                rows.append(dict(rec, title=info.get("title", "")))
            svag_rows = {r["index"]: r for r in record_svag(g)}
            charts = g.charts()
            donors[elf] = dict(path=str(p), game=g, rows=rows,
                               svag=svag_rows, charts=charts)
        except Exception:
            g.close()
            raise

    try:
        base = Game(base_path)
        p = base.profile
        base_recs = base.song_records()
        occupied_meta = len(base.all_meta_records())  # incluye RANDOM y registros especiales
        base_names = {r["base_name"] for r in base_recs}
        base_ids = {r["track"] for r in base_recs}
        base_name_table = load_name_table(base)
        base_charts = base.charts()
        base_entries = base.file_entries()
        base_sd = base.iso.files.get("DATA/SOUND/SD.BIN")
        base_sd_size = base_sd.size if base_sd else 0
        base_svag = base.svag_entries()
        svag_count = sum(1 for e, _h in base_svag)
        avg_preview = 740 * 1024  # ~15 s estereo PS2 ADPCM + cabeceras/alineado

        plans: list[PlannedSong] = []
        problems: list[str] = []
        used_base = Counter()
        used_ids = Counter()
        matched_donor = set()

        for s in songs:
            if not s.get("available", True):
                problems.append(f"no disponible: {s['title']}")
                continue
            donor_key = s.get("donor")
            if donor_key not in donors:
                problems.append(f"falta donante {donor_key} para {s['title']}")
                continue
            d = donors[donor_key]
            gdon = d["game"]
            row = _find_donor(d["rows"], s["title"])
            if row is None:
                problems.append(f"sin coincidencia en {donor_key}: {s['title']}")
                continue
            matched_donor.add((donor_key, row["index"]))
            idx = row["index"]
            chart = d["charts"][idx]
            if chart[:4] == b"\0\0\0\0":
                problems.append(f"chart vacio en donante para {s['title']}")
                continue
            summary = ssq.ssq_summary(chart)
            chart_end = summary.get("end_seconds") or 0.0
            lz_len = len(lz_compress(chart))
            # audio completo en donante
            sv = d["svag"].get(idx)
            svag_id = sv["svag"] if sv else None
            if not svag_id:
                problems.append(f"sin SVAG en donante para {s['title']}")
                continue
            raw = gdon.read_entry(svag_id)
            hdr = parse_svag_header(raw)
            dur = svag_duration(hdr)
            svag_size = len(raw)
            folder = s.get("folder") or s.get("origin")
            album = FOLDER_ALBUM.get(folder, 0)
            nfo = base_name_table.get(row["track"], {})
            warnings = []
            if not nfo:
                warnings.append(f"music_id {row['track']} no esta en tabla de nombres de la base")
            # Comprobaciones de colision / duplicados
            used_base[row["base_name"]] += 1
            if row["base_name"] in base_names:
                warnings.append(f"base_name {row['base_name']} ya existe en la base")
            if used_base[row["base_name"]] > 1:
                warnings.append(f"base_name {row['base_name']} duplicado entre objetivos")
            used_ids[row["track"]] += 1
            if row["track"] in base_ids:
                warnings.append(f"music_id {row['track']} ya existe en la base")
            if used_ids[row["track"]] > 1:
                warnings.append(f"music_id {row['track']} duplicado entre objetivos")
            if album == 0:
                warnings.append(f"origen sin carpeta conocida: {folder}")
            delta = dur - chart_end
            if not (-6.0 <= delta <= 12.0):
                warnings.append(f"duracion SVAG - chart fuera de rango: {delta:.1f}s")
            plans.append(PlannedSong(
                manifest=s, donor_elf=donor_key, donor_index=idx,
                base_name=row["base_name"], music_id=row["track"],
                chart_ssq_len=len(chart), chart_lz_len=lz_len,
                svag_id=svag_id, svag_size=svag_size, svag_duration=dur,
                chart_end=chart_end,
                title_in_base=bool(nfo), title_base=nfo.get("title", ""),
                artist_base=nfo.get("artist", ""), album=album,
                bpm_max=row["bpm_max"], bpm_min=row["bpm_min"],
                warnings=warnings,
            ))

        # resumen de espacio
        n = len(plans)
        meta_free = max(0, p.meta_capacity - occupied_meta)
        need_records = max(0, n - meta_free)
        need_meta_bytes = need_records * p.meta_size
        new_chart_pack = 4 * (p.chart_count + n) + sum(x.chart_lz_len for x in plans)
        # el pack actual en disco tiene su tamano real; para el calculo usamos
        # el tamano del fichero que lo contiene como referencia
        holder = next((e for e in base_entries if e.offset <= p.chart_pack < e.end), None)
        chart_pack_disk = holder.size if holder else 0
        delta_chart_pack = max(0, new_chart_pack - chart_pack_disk)
        delta_audio = sum(((x.svag_size + ZERO_BLOCK - 1) // ZERO_BLOCK) * ZERO_BLOCK for x in plans)
        delta_previews = n * avg_preview
        delta_meta = n * p.meta_size  # registro nuevo por cancion
        # nuevos nombres? la base ya trae music_id de todos los objetivos
        extra_names = sum(1 for x in plans if not x.title_in_base)
        extra_name_bytes = extra_names * 20
        # nuevos xTCB de tarjeta si se portan; por defecto reuse no anade
        total_new = delta_audio + delta_previews + delta_chart_pack + need_meta_bytes + extra_name_bytes
        base_iso_bytes = base.iso.total_sectors * 2048

        # titulos que difieren del manifest (solo aviso)
        title_diffs = []
        for x in plans:
            nt = _title_variants(x.manifest["title"])
            nb = _title_variants(x.title_base)
            if nb and not any(a == b or a in b or b in a for a in nt for b in nb):
                title_diffs.append(dict(title=x.manifest["title"], base=x.title_base))

        report = dict(
            ok=not problems,
            manifest=str(manifest_path),
            base=dict(elf=base.elf_name, title=p.title, songs=p.song_count,
                      songs_after=p.song_count + n,
                      meta_capacity=p.meta_capacity, meta_free=meta_free,
                      meta_record_size=p.meta_size),
            donors=[dict(elf=k, matched=sum(1 for x in plans if x.donor_elf == k),
                         total=len(donors[k]["rows"])) for k in donors],
            planned=n,
            problems=problems,
            warnings=[dict(title=x.manifest["title"], base_name=x.base_name,
                           music_id=x.music_id, warnings=x.warnings)
                      for x in plans if x.warnings],
            title_differences=title_diffs,
            songs=[dict(
                title=x.manifest["title"], artist=x.manifest.get("artist", ""),
                origin=x.manifest.get("origin"), donor=x.donor_elf,
                donor_index=x.donor_index, base_name=x.base_name,
                music_id=x.music_id, album=x.album,
                folder=x.manifest.get("folder") or x.manifest.get("origin"),
                bpm_max=x.bpm_max, bpm_min=x.bpm_min,
                chart_ssq=x.chart_ssq_len, chart_lz=x.chart_lz_len,
                svag_id=x.svag_id, svag_size=x.svag_size,
                svag_duration=round(x.svag_duration, 2),
                chart_end=round(x.chart_end, 2),
                title_base=x.title_base, title_in_base=x.title_in_base,
                warnings=x.warnings,
            ) for x in plans],
            sizes=dict(
                base_iso=base_iso_bytes,
                estimated_added_bytes=total_new,
                estimated_final_bytes=base_iso_bytes + total_new,
                under_4gib=(base_iso_bytes + total_new) < 4294967296,
                chart_pack_old=chart_pack_disk, chart_pack_new=new_chart_pack,
                chart_pack_estimated_growth=delta_chart_pack,
                audio_svag=delta_audio,
                previews_estimated=delta_previews,
                meta_bytes=delta_meta,
                meta_relocation_bytes=need_meta_bytes,
                extra_name_bytes=extra_name_bytes,
                svag_tracks=svag_count,
                sd_bin_bytes=base_sd_size,
            ),
        )
        return report
    finally:
        for d in donors.values():
            d["game"].close()
        try:
            base.close()
        except Exception:
            pass
