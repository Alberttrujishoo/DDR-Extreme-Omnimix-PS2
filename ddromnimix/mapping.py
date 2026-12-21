"""Mapa registro de cancion -> preview -> SVAG (audio completo).

Hallazgo clave: en EXTREME y MAX2 cada registro apunta a un preview de 15 s
mediante una tabla de u32 en el ELF; el preview se empareja con su SVAG por
huella espectral (datos en data/audio/).

En MAX JP no se encontro tabla: se usa preview = indice de registro
(provisional, pendiente de verificar).
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from .game import Game

ROOT = Path(__file__).resolve().parent.parent
MAP_FILES = {
    "SLPM_653.58": ROOT / "data" / "audio" / "preview_svag_extreme.json",
    "SLPM_652.77": ROOT / "data" / "audio" / "preview_svag_max2.json",
    "SLPM_621.54": ROOT / "data" / "audio" / "preview_svag_max.json",
}


def preview_indices(game: Game):
    """Lista de indices de preview (0-based dentro del bloque de previews de SD.BIN)."""
    p = game.profile
    if p.preview_table is not None:
        vals = struct.unpack_from(f"<{p.song_count}I", game.elf, p.preview_table)
        return [v - p.preview_base for v in vals]
    if p.preview_identity:
        return list(range(p.song_count))
    return [None] * p.song_count


def load_preview_svag(elf_name: str):
    path = MAP_FILES.get(elf_name)
    if path is None or not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {int(k): v for k, v in raw.items()}


def record_svag(game: Game):
    """Devuelve [{index, base_name, preview, svag, score}] por cancion."""
    recs = game.song_records()
    previews = preview_indices(game)
    mapping = load_preview_svag(game.profile.elf_name)
    out = []
    for rec, pv in zip(recs, previews):
        item = dict(index=rec["index"], base_name=rec["base_name"],
                    preview=pv, svag=None, score=None)
        if mapping is not None and pv is not None and pv in mapping:
            item["svag"] = mapping[pv]["svag"]
            item["score"] = mapping[pv]["score"]
        out.append(item)
    return out
