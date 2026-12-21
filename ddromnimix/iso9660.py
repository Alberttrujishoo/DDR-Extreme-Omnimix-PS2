"""Lector minimo de imagenes ISO 9660 de PS2 (suficiente para los DDR CS)."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

SECTOR = 2048


class IsoError(RuntimeError):
    pass


@dataclass
class IsoFile:
    lba: int
    size: int


class Iso:
    """Acceso de solo lectura a un ISO 9660."""

    def __init__(self, path):
        self.path = Path(path)
        self.f = open(self.path, "rb")
        self.f.seek(16 * SECTOR)
        pvd = self.f.read(SECTOR)
        if pvd[1:6] != b"CD001":
            self.close()
            raise IsoError(f"{self.path.name} no es una imagen ISO 9660")
        self.total_sectors = struct.unpack_from("<I", pvd, 80)[0]
        self.files: dict[str, IsoFile] = {}
        root = pvd[156:190]
        self._walk(struct.unpack_from("<I", root, 2)[0],
                   struct.unpack_from("<I", root, 10)[0], "")

    def _walk(self, lba, size, prefix):
        self.f.seek(lba * SECTOR)
        data = self.f.read(size)
        i = 0
        while i < len(data):
            n = data[i]
            if n == 0:
                i = (i // SECTOR + 1) * SECTOR
                continue
            rec = data[i:i + n]
            name = rec[33:33 + rec[32]].decode("latin1")
            at = struct.unpack_from("<I", rec, 2)[0]
            ln = struct.unpack_from("<I", rec, 10)[0]
            if name not in ("\0", "\1"):
                name = name.split(";")[0]
                rel = prefix + name
                if rec[25] & 2:
                    self._walk(at, ln, rel + "/")
                else:
                    self.files[rel] = IsoFile(at, ln)
            i += n

    def read(self, path, offset=0, size=None):
        ent = self.files[path]
        if size is None:
            size = ent.size - offset
        self.f.seek(ent.lba * SECTOR + offset)
        return self.f.read(size)

    def size(self, path):
        return self.files[path].size

    def close(self):
        if not self.f.closed:
            self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
