"""Lectura de charts SSQ y del pack de charts de DDR PS2."""
from __future__ import annotations

import struct

from .compression import lz_decode

MEASURE = 4096


def parse_ssq(data: bytes):
    """Parsea un SSQ en una lista de chunks (dicts)."""
    pos = 0
    chunks = []
    while pos + 12 <= len(data):
        size, kind, p2, count, p4 = struct.unpack_from("<IHHHH", data, pos)
        if size == 0:
            break
        c = dict(kind=kind, p2=p2, count=count, p4=p4, size=size)
        body = data[pos + 12:pos + size]
        if kind == 1:
            offs = struct.unpack_from(f"<{count}i", body, 0)
            ticks = struct.unpack_from(f"<{count}i", body, count * 4)
            c["offsets"] = offs
            c["ticks"] = ticks
            c["tps"] = p2
            c["bpms"] = derive_bpms(offs, ticks, p2)
        elif kind == 2:
            c["offsets"] = struct.unpack_from(f"<{count}i", body, 0)
            c["codes"] = struct.unpack_from(f"<{count}H", body, count * 4)
        elif kind == 3:
            c["offsets"] = struct.unpack_from(f"<{count}i", body, 0)
            c["steps"] = list(body[count * 4:count * 5])
            extra = count * 5 + (count & 1)
            c["extra"] = list(body[extra:extra + 2 * c["steps"].count(0)])
        chunks.append(c)
        pos += size
    return chunks


def derive_bpms(offs, ticks, tps):
    bpms = set()
    for i in range(1, len(offs)):
        do = offs[i] - offs[i - 1]
        dt = ticks[i] - ticks[i - 1]
        if do == 0 or dt == 0:
            continue
        bpms.add(round((do / MEASURE) / ((dt / tps) / 240), 2))
    return sorted(bpms)


def ssq_summary(data: bytes):
    chunks = parse_ssq(data)
    steps = [c for c in chunks if c["kind"] == 3]
    tempo = next((c for c in chunks if c["kind"] == 1), None)
    return dict(
        kinds=[c["kind"] for c in chunks],
        charts=[hex(c["p2"]) for c in steps],
        bpms=tempo["bpms"] if tempo else [],
        end_seconds=(tempo["ticks"][-1] / tempo["tps"]) if tempo and tempo["ticks"] else None,
    )


def read_chart_pack(pack: bytes, count: int):
    """Devuelve (offsets, [ssq_bytes]) de un pack de charts ya leido de FILEDATA."""
    offsets = list(struct.unpack_from(f"<{count}I", pack, 0))
    result = []
    for i, off in enumerate(offsets):
        end = offsets[i + 1] if i + 1 < len(offsets) else len(pack)
        if end <= off or end - off > 0x100000:
            raise ValueError(f"chunk de chart invalido en indice {i}: {off:#x}..{end:#x}")
        result.append(lz_decode(pack, off, end))
    return offsets, result
