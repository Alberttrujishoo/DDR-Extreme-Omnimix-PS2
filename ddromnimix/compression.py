"""Compresion LZ de Konami (ventana 0x400) usada en charts, videos, etc."""
from __future__ import annotations


def lz_decode(src, pos=0, end=None):
    """Descomprime un flujo LZ de Konami."""
    out = bytearray()
    buf = bytearray(0x400)
    bo = 0
    control = 0
    n = len(src) if end is None else min(end, len(src))
    while pos < n:
        control >>= 1
        if control < 0x100:
            if pos >= n:
                break
            control = src[pos] | 0xFF00
            pos += 1
        if pos >= n:
            break
        data = src[pos]
        pos += 1
        if (control & 1) == 0:
            out.append(data)
            buf[bo] = data
            bo = (bo + 1) & 0x3FF
            continue
        if (data & 0x80) == 0:
            if pos >= n:
                break
            distance = src[pos] | ((data & 3) << 8)
            pos += 1
            if distance == 0:
                raise ValueError("LZ: distancia 0 invalida en copia larga")
            length = (data >> 2) + 2
            loop = True
        elif (data & 0x40) == 0:
            distance = (data & 0x0F) + 1
            length = (data >> 4) - 7
            loop = True
        else:
            loop = False
        if loop:
            while length >= 0:
                data = buf[(bo - distance) & 0x3FF]
                out.append(data)
                buf[bo] = data
                bo = (bo + 1) & 0x3FF
                length -= 1
            continue
        if data == 0xFF:
            break
        length = data - 0xB9
        while length >= 0 and pos < n:
            data = src[pos]
            pos += 1
            out.append(data)
            buf[bo] = data
            bo = (bo + 1) & 0x3FF
            length -= 1
    return bytes(out)


def lz_compress(data: bytes) -> bytes:
    """Compresor voraz compatible con lz_decode.

    Formato:
      - bit 0: byte literal
      - bit 1 + control:
          0xxxxxxx: copia larga (longitud 3-33, distancia 1-1024)
          10xxxxxx: copia corta (longitud 2-5, distancia 1-16)
          11xxxxxx: bloque literal de (b - 0xB9) + 1 bytes (8-70)
          0xFF: fin de flujo
    Se usa para re-comprimir charts, imagenes TCB, videos, etc.
    """
    data = bytes(data)
    n = len(data)
    chains: dict[bytes, list[int]] = {}
    tokens: list[int | bytes] = []
    i = 0
    while i < n:
        best_len = best_dist = 0
        if i + 2 < n:
            for j in reversed(chains.get(data[i:i + 3], [])[-64:]):
                dist = i - j
                if dist > 1023:
                    break
                length = 3
                while length < 34 and i + length < n and data[j + length] == data[i + length]:
                    length += 1
                if length > best_len:
                    best_len, best_dist = length, dist
                    if length == 34:
                        break
        short_len = short_dist = 0
        for dist in range(1, min(16, i) + 1):
            length = 0
            while length < 5 and i + length < n and data[i + length - dist] == data[i + length]:
                length += 1
            if length >= 2 and length > short_len:
                short_len, short_dist = length, dist
        if short_len >= 2 and short_len >= best_len - 1 and (best_len < 3 or short_len >= best_len):
            tokens.append(bytes((0x80 | ((short_len - 2) << 4) | (short_dist - 1),)))
            step = short_len
        elif best_len >= 3:
            tokens.append(bytes((((best_len - 3) << 2) | ((best_dist >> 8) & 0x03),
                                 best_dist & 0xFF)))
            step = best_len
        else:
            tokens.append(data[i])
            step = 1
        for k in range(i, min(i + step, n - 2)):
            chains.setdefault(data[k:k + 3], []).append(k)
        i += step
    tokens.append(b"\xff")

    # Agrupar literales cortos en bloques de hasta 70 bytes
    grouped: list[int | bytes] = []
    run = bytearray()

    def flush_run():
        nonlocal run
        while len(run) >= 8:
            part = bytes(run[:70])
            del run[:70]
            grouped.append(bytes((0xB8 + len(part),)) + part)
        for b in run:
            grouped.append(b)
        run = bytearray()

    for t in tokens:
        if isinstance(t, int):
            run.append(t)
        else:
            flush_run()
            grouped.append(t)
    flush_run()

    out = bytearray()
    for g in range(0, len(grouped), 8):
        group = grouped[g:g + 8]
        flags = 0
        payload = bytearray()
        for bit, t in enumerate(group):
            if isinstance(t, bytes):
                flags |= 1 << bit
                payload += t
            else:
                payload.append(t)
        out.append(flags)
        out += payload
    return bytes(out)
