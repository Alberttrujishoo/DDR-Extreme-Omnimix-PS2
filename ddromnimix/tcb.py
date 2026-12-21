"""Imagenes TCB (tarjetas/fondos de DDR PS2). Por ahora: lectura y PNG.

Formato TCB: cabecera tipo TIM2 modificada (0x50 bytes), datos de imagen y
paleta. Los xTCB de los packs van comprimidos con LZ de Konami.
"""
from __future__ import annotations

import struct
import zlib

from .compression import lz_decode


def decode_tcb_pack(raw: bytes) -> bytes:
    """Descomprime una entrada xTCB (0x10/0x90 + 'TCB' ...) y devuelve el TCB."""
    return lz_decode(raw)


def _palette_filter(pal, n):
    out = [0] * n
    i = 0
    for part in range(n // 32):
        for block in range(2):
            for stripe in range(2):
                for color in range(8):
                    out[i] = pal[part * 32 + block * 8 + stripe * 16 + color]
                    i += 1
    return out


def tcb_to_rgba(tcb: bytes):
    """Devuelve (width, height, bytes RGBA). Lanza ValueError si no es TCB."""
    if tcb[:4] != b"TCB\0":
        raise ValueError("no es un TCB")
    total, pal_len, img_len, hdr_len, num_pal = struct.unpack_from("<IIIHH", tcb, 0x10)
    img_type, num_mip, pal_type, bpp = struct.unpack_from("<BBBB", tcb, 0x20)
    w, h = struct.unpack_from("<HH", tcb, 0x24)
    image = tcb[0x50:0x50 + img_len]
    pal_bytes = tcb[0x50 + img_len:0x50 + img_len + pal_len]
    pal = list(struct.unpack_from(f"<{len(pal_bytes) // 4}I", pal_bytes, 0))
    if pal_len > 0x50:
        pal = _palette_filter(pal, (pal_len - 0x10) // 4)
    if pal_type not in (0x04, 0x05):
        raise ValueError(f"tipo de paleta TCB no soportado: {pal_type:#x}")
    rgba = bytearray(w * h * 4)
    for i in range(w * h):
        if pal_type == 0x05:
            idx = image[i]
        else:
            b = image[i // 2]
            idx = (b >> 4) if i % 2 else (b & 0xF)
        c = pal[idx]
        a = (c >> 24) & 0xFF
        if a > 0:
            a = ((a << 1) - 1) & 0xFF
        rgba[i * 4:i * 4 + 4] = bytes((c & 0xFF, (c >> 8) & 0xFF, (c >> 16) & 0xFF, a))
    return w, h, bytes(rgba)


def write_png(path, w: int, h: int, rgba: bytes):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgba[y * w * 4:(y + 1) * w * 4]

    def chunk(tag, payload):
        c = struct.pack(">I", len(payload)) + tag + payload
        return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    open(path, "wb").write(png)
