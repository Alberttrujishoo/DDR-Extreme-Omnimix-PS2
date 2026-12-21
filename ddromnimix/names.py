"""Titulos y artistas por music ID.

EXTREME (`0x1929D4`) y MAX2 (`0x1643F4`) usan entradas de 20 bytes:
    u32 music_id, u32 base_name_ptr, u32 title_ptr, u32 name_mc_ptr, u32 artist_ptr
MAX JP (`0x14DB80`) usa entradas de 16 bytes:
    u32 music_id, u32 zero, u32 title_ptr, u32 zero
Los punteros son direcciones virtuales del segmento cargado.
"""
from __future__ import annotations

import struct

from .game import Game


def _string(elf: bytes, ptr: int):
    off = ptr - 0x100000 + 0x80
    if not (0 <= off < len(elf) - 1):
        return None
    if not (32 <= elf[off] < 127):
        return None
    end = elf.find(b"\0", off)
    if end < 0 or end - off > 120:
        return None
    return elf[off:end].decode("latin1", "replace")


def load_name_table(game: Game):
    """Devuelve {music_id: {base,title,artist}} o {} si el perfil no tiene tabla."""
    p = game.profile
    if p.name_table is None:
        return {}
    elf = game.elf
    out = {}
    for i in range(p.name_table_slots):
        o = p.name_table + i * p.name_table_size
        if o + p.name_table_size > len(elf):
            break
        if p.name_table_long:
            mid, p1, p2, _p3, p4 = struct.unpack_from("<5I", elf, o)
            base = _string(elf, p1)
            title = _string(elf, p2)
            artist = _string(elf, p4) if p4 else ""
        else:
            mid, _z, p2, _z2 = struct.unpack_from("<4I", elf, o)
            base = ""
            title = _string(elf, p2)
            artist = ""
        if title and 1 <= mid <= 0xFFFF:
            out[mid] = dict(base=base or "", title=title, artist=artist or "")
    return out


def records_with_names(game: Game):
    names = load_name_table(game)
    rows = []
    for rec in game.song_records():
        info = names.get(rec["track"], {})
        rows.append(dict(**rec, title=info.get("title", ""),
                         artist=info.get("artist", ""), base_from_table=info.get("base", "")))
    return rows
