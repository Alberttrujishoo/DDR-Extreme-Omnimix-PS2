"""Interfaz de linea de comandos de DDR Omnimix."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import __version__, ssq
from .audio import decode_vag_frames, parse_svag_header, svag_duration
from .compression import lz_compress, lz_decode
from .game import Game, GameError
from .manifest import summarize
from .mapping import record_svag
from .names import records_with_names
from .tcb import decode_tcb_pack, tcb_to_rgba, write_png

ROOT = Path(__file__).resolve().parent.parent


def _fmt_bytes(n):
    return f"{n / 1024 ** 2:.1f} MiB"


def cmd_inspect(args):
    with Game(args.iso) as g:
        p = g.profile
        entries = g.file_entries()
        types = Counter(g.classify(e.offset) for e in entries)
        recs = g.all_meta_records()
        print(f"ISO: {Path(args.iso).name}")
        print(f"  ELF: {g.elf_name} ({len(g.elf)} bytes) -> {p.title} ({p.region})")
        print(f"  Sectores ISO: {g.iso.total_sectors} ({g.iso.total_sectors * 2048 / 1024**2:.0f} MiB)")
        print(f"  FILEDATA.BIN: {len(entries)} entradas, {g.filedata_len} bytes ({_fmt_bytes(g.filedata_len)})")
        print(f"    tipos: {dict(types)}")
        print(f"    IDs: min={min(e.id for e in entries)} max={max(e.id for e in entries)}")
        print(f"  music_info: {len(recs)} registros (canciones: {p.song_count}, tam {p.meta_size})")
        svags = g.svag_entries()
        print(f"  SVAG: {len(svags)} pistas")
        if p.song_svag_range:
            lo, hi = p.song_svag_range
            songs = [x for x in svags if lo <= x[0].id <= hi and x[0].id % 8]
            print(f"    SVAG de cancion ({lo}..{hi}, sin multiplos de 8): {len(songs)}")
        charts = g.charts()
        ok = sum(1 for c in charts if c[:4] != b"\0\0\0\0")
        print(f"  charts: {len(charts)} chunks SSQ, {ok} descodificados; pack @FILEDATA+{p.chart_pack:#x}")


def cmd_songs(args):
    with Game(args.iso) as g:
        recs = g.song_records()
        data = dict(game=g.profile.title, elf=g.elf_name, songs=recs)
        if args.json:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Escrito {args.json} ({len(recs)} canciones)")
        else:
            print(f"{'#':>3} {'base':6} {'int':>3} {'ord':>3} {'bpm':>9} {'track':>6} {'seq':>5} {'hide':>4}")
            for r in recs:
                print(f"{r['index']:3} {r['base_name']:6} {r['internal']:3} {r['order']:3} "
                      f"{r['bpm_min']:>4}-{r['bpm_max']:<4} {r['track']:6} {r['seq']:5} {r['hide']:4}")


def cmd_files(args):
    with Game(args.iso) as g:
        for e in g.file_entries():
            print(f"{e.index:3} id={e.id:4} off={e.offset:10} size={e.size:9} {g.classify(e.offset)}")


def cmd_charts(args):
    with Game(args.iso) as g:
        recs = g.song_records()
        charts = g.charts()
        for i, data in enumerate(charts):
            s = ssq.ssq_summary(data)
            r = recs[i] if i < len(recs) else dict(base_name="?")
            print(f"{i:3} {r['base_name']:6} bpm={r['bpm_min']:>4}-{r['bpm_max']:<4} "
                  f"ssq_bpm={s['bpms']} charts={len(s['charts'])} end={s['end_seconds']:.1f}s")


def cmd_banner(args):
    with Game(args.iso) as g:
        raw = g.read_entry(args.id)
        tcb = decode_tcb_pack(raw)
        w, h, rgba = tcb_to_rgba(tcb)
        write_png(args.out, w, h, rgba)
        print(f"ID {args.id}: TCB {w}x{h} -> {args.out}")


def cmd_svag(args):
    with Game(args.iso) as g:
        raw = g.read_entry(args.id)
        hdr = parse_svag_header(raw)
        pcm = decode_vag_frames(raw[0x800:], 0, hdr["channels"], hdr["interleave"])
        pcm.tofile(args.out)
        print(f"ID {args.id}: {hdr} dur={svag_duration(hdr):.1f}s -> {args.out} (L, int16)")


def _extreme_card_id(index: int) -> int:
    """ID del xTCB (tarjeta 320x240) para el registro `index` de EXTREME."""
    return 578 + index + (index + 1) // 7


def cmd_extract(args):
    with Game(args.iso) as g:
        if args.index >= g.profile.song_count:
            raise ValueError(f"indice fuera de rango (0..{g.profile.song_count - 1})")
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        rec = records_with_names(g)[args.index]
        (out / "song.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")

        charts = g.charts()
        (out / f"{args.index:03d}_{rec['base_name']}.ssq").write_bytes(charts[args.index])

        # audio: registro -> preview -> SVAG (mapa de audio)
        audio_note = "pendiente de mapeo"
        mapped = record_svag(g)[args.index]
        svag_id = mapped["svag"] or rec["track"]
        try:
            raw = g.read_entry(svag_id)
            hdr = parse_svag_header(raw)
            (out / f"{args.index:03d}_{rec['base_name']}.svag").write_bytes(raw)
            pcm = decode_vag_frames(raw[0x800:], 0, hdr["channels"], hdr["interleave"])
            pcm.tofile(out / f"{args.index:03d}_{rec['base_name']}_L.pcm")
            audio_note = (f"preview {mapped['preview']} -> SVAG {svag_id} "
                          f"({svag_duration(hdr):.1f}s, score {mapped['score']})")
        except (KeyError, ValueError):
            pass

        # tarjeta estatica: solo EXTREME, mapeo por orden de registro
        card_note = "no disponible"
        if g.profile.elf_name == "SLPM_653.58":
            cid = _extreme_card_id(args.index)
            try:
                raw = g.read_entry(cid)
                tcb = decode_tcb_pack(raw)
                w, h, rgba = tcb_to_rgba(tcb)
                write_png(out / f"{args.index:03d}_{rec['base_name']}_card.png", w, h, rgba)
                card_note = f"xTCB {cid} ({w}x{h})"
            except (KeyError, ValueError) as e:
                card_note = f"error: {e}"
        print(f"Extraido registro {args.index} '{rec['base_name']}' -> {out}")
        print(f"  chart: SSQ ({len(charts[args.index])} bytes)")
        print(f"  audio: {audio_note}")
        print(f"  tarjeta: {card_note}")


def cmd_names(args):
    with Game(args.iso) as g:
        rows = records_with_names(g)
        if args.json:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Escrito {args.json} ({len(rows)} canciones)")
            return
        print(f"{'#':>3} {'base':6} {'music':>5} {'titulo':48} artista")
        for r in rows:
            print(f"{r['index']:3} {r['base_name']:6} {r['track']:5} {r['title'][:48]:48} {r['artist']}")


def cmd_map(args):
    with Game(args.iso) as g:
        rows = record_svag(g)
        if args.json:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Escrito {args.json} ({len(rows)} canciones)")
            return
        print(f"{'#':>3} {'base':6} {'preview':>7} {'svag':>5} {'score':>6}")
        for r in rows:
            score = "" if r["score"] is None else f"{r['score']:.3f}"
            print(f"{r['index']:3} {r['base_name']:6} {str(r['preview']):>7} "
                  f"{str(r['svag']):>5} {score:>6}")


def _check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    return bool(ok)


def cmd_selftest(args):
    paths = args.iso or sorted(str(p) for p in (ROOT / "iso").glob("*.iso"))
    if not paths:
        print("No hay ISOs en iso/")
        return 1
    all_ok = True
    for iso in paths:
        print(f"\n== {Path(iso).name}")
        try:
            with Game(iso) as g:
                p = g.profile
                print(f"  perfil: {p.title} ({p.region})")
                entries = g.file_entries()
                ids = [e.id for e in entries]
                all_ok &= _check("tabla de archivos", len(entries) == p.file_table_len,
                                 f"{len(entries)} entradas")
                all_ok &= _check("IDs sin duplicados", len(ids) == len(set(ids)))
                inside = all(e.offset + e.size <= g.filedata_len for e in entries)
                all_ok &= _check("entradas dentro de FILEDATA.BIN", inside)

                recs = g.all_meta_records()
                all_ok &= _check("music_info", len(recs) >= p.song_count,
                                 f"{len(recs)} registros, {p.song_count} canciones")
                songs_ok = all(1 <= r["index"] + 1 <= len(recs) + 1 for r in recs)
                all_ok &= _check("registros decodificados", songs_ok)

                charts = g.charts()
                all_ok &= _check("charts descodificados", len(charts) == p.chart_count,
                                 f"{len(charts)} chunks")
                sample = [charts[i] for i in range(0, len(charts), max(1, len(charts) // 5))][:5]
                rt_ok = all(lz_decode(lz_compress(c)) == c for c in sample)
                all_ok &= _check("LZ comprimir/descomprimir", rt_ok, f"{len(sample)} charts de muestra")

                svags = g.svag_entries()
                all_ok &= _check("audio SVAG", len(svags) > 0, f"{len(svags)} pistas")
                if svags:
                    e, hdr = svags[0]
                    raw = g.read_entry(e.id)
                    pcm = decode_vag_frames(raw[0x800:], 0, hdr["channels"], hdr["interleave"])
                    all_ok &= _check("decodificar SVAG", len(pcm) > 0,
                                     f"ID {e.id}, {len(pcm) / hdr['freq']:.1f}s")

                tcb_ids = [e.id for e in entries if g.classify(e.offset) in ("tcb_pack", "tcb")]
                if tcb_ids:
                    raw = g.read_entry(tcb_ids[0])
                    tcb = decode_tcb_pack(raw) if raw[:4] != b"TCB\0" else raw
                    w, h, rgba = tcb_to_rgba(tcb)
                    all_ok &= _check("imagen TCB", w > 0 and h > 0, f"ID {tcb_ids[0]}, {w}x{h}")
                else:
                    _check("imagen TCB", True, "sin TCB en este disco")
        except Exception as e:
            all_ok = False
            print(f"  [FAIL] {e}")
    print(f"\nRESULTADO: {'TODO OK' if all_ok else 'HAY FALLOS'}")
    return 0 if all_ok else 2


def cmd_plan(args):
    summary = summarize(args.manifest)
    print("PLAN DE CONSTRUCCION")
    print(f"  Manifiesto: {args.manifest}")
    print(f"  Base: {summary['base']}")
    print(f"  Canciones objetivo: {summary['total']}  {summary['by_origin']}")
    print(f"  Opcionales: {len(summary['optional'])}")
    print(f"  Videos: modo '{args.videos}'")
    print(f"  Salida: {args.out}")
    print()
    for donor in args.donor or []:
        with Game(donor) as g:
            print(f"  Donante OK: {Path(donor).name} -> {g.profile.title} "
                  f"({g.profile.song_count} canciones, {g.filedata_len / 1024**2:.0f} MiB)")
    with Game(args.base) as g:
        print(f"  Base OK:    {Path(args.base).name} -> {g.profile.title} "
              f"({g.profile.song_count} canciones, {g.iso.total_sectors * 2048 / 1024**2:.0f} MiB)")
    print()
    print("  Estado de fases:")
    print("    [x] Inspeccion de ISO/ELF/FILEDATA/music_info/charts")
    print("    [x] Emparejamiento de previews y SVAG (tools/audio_map.py)")
    print("    [x] Mapa completo de assets (registro -> audio/version/titulo/carpeta)")
    print("    [ ] Parches del ELF para ampliar canciones/carpetas")
    print("    [ ] Escritura de ISO (build)")
    print("  -> 'build --dry-run' valida el manifiesto y calcula espacio; el build real aun no.")


def cmd_build(args):
    if not args.dry_run:
        print("La escritura del ISO (build real) aun no esta implementada.\n"
              "Usa --dry-run para validar el manifiesto, emparejar canciones y calcular espacio.\n"
              "Faltan por cerrar: parches del ELF para ampliar canciones y escritura de ISO.",
              file=sys.stderr)
        return 3
    from .build import dry_run_build
    if not args.donor:
        print("ERROR: build --dry-run necesita al menos un --donor", file=sys.stderr)
        return 1
    report = dry_run_build(args.manifest, args.base, args.donor, args.videos)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    sz = report["sizes"]
    print("DRY-RUN DE BUILD (no se escribe ningun ISO)")
    print(f"  Manifiesto: {args.manifest}")
    print(f"  Base: {report['base']['title']} ({report['base']['songs']} canciones, "
          f"capacidad music_info {report['base']['meta_capacity']}, libres {report['base']['meta_free']})")
    for d in report["donors"]:
        print(f"  Donante {d['elf']}: emparejadas {d['matched']}/{d['total']} canciones del disco")
    print(f"  Canciones planificadas: {report['planned']} -> total {report['base']['songs_after']}")
    if report["problems"]:
        print(f"  PROBLEMAS ({len(report['problems'])}):")
        for x in report["problems"][:20]:
            print("    -", x)
    warn = report["warnings"]
    if warn:
        print(f"  Avisos en {len(warn)} canciones:")
        for w in warn[:12]:
            print(f"    - {w['base_name']} ({w['music_id']}): {'; '.join(w['warnings'][:3])}")
    print("  Tamanos estimados:")
    print(f"    ISO base:            {_fmt_bytes(sz['base_iso'])}")
    print(f"    SVAG nuevos:         {_fmt_bytes(sz['audio_svag'])}")
    print(f"    Previews SD.BIN:     {_fmt_bytes(sz['previews_estimated'])} (aprox)")
    print(f"    Pack de charts:      {_fmt_bytes(sz['chart_pack_new'])} (crecimiento ~{_fmt_bytes(sz['chart_pack_estimated_growth'])})")
    print(f"    Registros music_info:{_fmt_bytes(sz['meta_bytes'])} "
          f"({report['planned']} x {report['base']['meta_record_size']} B)")
    print(f"    Reubicar tabla:      {_fmt_bytes(sz['meta_relocation_bytes'])} (si no caben en huecos)")
    print(f"    TOTAL estimado:      {_fmt_bytes(sz['estimated_final_bytes'])} "
          f"({'< 4 GiB OK' if sz['under_4gib'] else 'EXCEDE 4 GiB'})")
    if args.report:
        print(f"  Informe: {args.report}")
    print(f"  RESULTADO: {'OK' if report['ok'] else 'CON PROBLEMAS'}")
    return 0 if report["ok"] else 2


def build_parser():
    ap = argparse.ArgumentParser(prog="ddr_omnimix", description="DDR Omnimix: anade canciones a DDR PS2 (MAX-EXTREME).")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("inspect", help="resumen de un ISO")
    s.add_argument("iso")
    s.set_defaults(func=cmd_inspect)

    s = sub.add_parser("songs", help="lista registros music_info")
    s.add_argument("iso")
    s.add_argument("--json")
    s.set_defaults(func=cmd_songs)

    s = sub.add_parser("files", help="lista entradas de FILEDATA.BIN")
    s.add_argument("iso")
    s.set_defaults(func=cmd_files)

    s = sub.add_parser("charts", help="resumen de charts SSQ")
    s.add_argument("iso")
    s.set_defaults(func=cmd_charts)

    s = sub.add_parser("banner", help="extrae una imagen TCB/xTCB a PNG")
    s.add_argument("iso")
    s.add_argument("id", type=int)
    s.add_argument("out")
    s.set_defaults(func=cmd_banner)

    s = sub.add_parser("svag", help="decodifica un SVAG a PCM int16 (canal L)")
    s.add_argument("iso")
    s.add_argument("id", type=int)
    s.add_argument("out")
    s.set_defaults(func=cmd_svag)

    s = sub.add_parser("extract", help="extrae una cancion (chart/audio/tarjeta) sin modificar el ISO")
    s.add_argument("iso")
    s.add_argument("--index", type=int, required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_extract)

    s = sub.add_parser("names", help="muestra registro -> music ID -> titulo/artista")
    s.add_argument("iso")
    s.add_argument("--json")
    s.set_defaults(func=cmd_names)

    s = sub.add_parser("map", help="muestra registro -> preview -> SVAG (audio)")
    s.add_argument("iso")
    s.add_argument("--json")
    s.set_defaults(func=cmd_map)

    s = sub.add_parser("selftest", help="comprueba la integridad y los formatos de los ISOs")
    s.add_argument("iso", nargs="*")
    s.set_defaults(func=cmd_selftest)

    s = sub.add_parser("plan", help="valida base/donantes y muestra el plan")
    s.add_argument("manifest")
    s.add_argument("--base")
    s.add_argument("--donor", action="append")
    s.add_argument("--videos", choices=("reuse", "original", "mixed"), default="reuse")
    s.add_argument("--out")
    s.set_defaults(func=cmd_plan)

    s = sub.add_parser("build", help="construye el ISO omnimix (--dry-run por ahora)")
    s.add_argument("manifest")
    s.add_argument("--base", required=True)
    s.add_argument("--donor", action="append")
    s.add_argument("--videos", choices=("reuse", "original", "mixed"), default="reuse")
    s.add_argument("--work")
    s.add_argument("--out", required=True)
    s.add_argument("--dry-run", action="store_true", help="valida y calcula espacio sin escribir")
    s.add_argument("--report", help="escribe el informe JSON del dry-run")
    s.set_defaults(func=cmd_build)
    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        rc = args.func(args)
    except (GameError, FileNotFoundError, KeyError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())
