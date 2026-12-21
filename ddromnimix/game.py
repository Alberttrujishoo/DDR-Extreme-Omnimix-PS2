"""Acceso de alto nivel a un disco DDR PS2 (perfil + ISO + tablas)."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from . import ssq
from .audio import parse_svag_header, svag_duration
from .compression import lz_decode
from .iso9660 import SECTOR, Iso
from .profiles import GameProfile, profile_for_elf

ZERO_BLOCK = 0x800


class GameError(RuntimeError):
    pass


@dataclass
class FileEntry:
    index: int
    id: int
    offset: int
    size: int

    @property
    def end(self) -> int:
        return self.offset + self.size


class Game:
    def __init__(self, iso_path):
        self.iso_path = Path(iso_path)
        self.iso = Iso(self.iso_path)
        self.elf_name = self._find_elf()
        self.elf = self.iso.read(self.elf_name)
        self.profile = profile_for_elf(self.elf_name, len(self.elf))
        if self.profile is None:
            self.iso.close()
            raise GameError(
                f"Perfil desconocido para {self.elf_name} (ELF {len(self.elf)} bytes). "
                "Anade un perfil en ddromnimix/profiles.py."
            )
        self.filedata_path = "DATA/FILEDATA.BIN"
        self._fd_lba = self.iso.files[self.filedata_path].lba
        self.filedata_len = self.iso.files[self.filedata_path].size
        self._entries: list[FileEntry] | None = None

    def _find_elf(self):
        for name in self.iso.files:
            if "/" not in name and name.startswith("SLPM_"):
                return name
        raise GameError("No se encontro el ejecutable SLPM_* en el ISO")

    def close(self):
        self.iso.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------ FILEDATA

    def file_entries(self) -> list[FileEntry]:
        if self._entries is None:
            p = self.profile
            out = []
            for i in range(p.file_table_len):
                o = p.file_table + i * 8
                fid = struct.unpack_from("<H", self.elf, o)[0]
                off = int.from_bytes(self.elf[o + 2:o + 5], "little") * ZERO_BLOCK
                size = int.from_bytes(self.elf[o + 5:o + 8], "little") * ZERO_BLOCK
                out.append(FileEntry(i, fid, off, size))
            self._entries = out
        return self._entries

    def entry_by_id(self, fid: int) -> FileEntry:
        for e in self.file_entries():
            if e.id == fid:
                return e
        raise KeyError(f"ID {fid} no esta en la tabla de FILEDATA")

    def read_filedata(self, offset, size):
        return self.iso.read(self.filedata_path, offset, size)

    def read_entry(self, fid: int) -> bytes:
        e = self.entry_by_id(fid)
        return self.read_filedata(e.offset, e.size)

    def classify(self, offset: int) -> str:
        h = self.read_filedata(offset, 16)
        if h[:4] == b"Svag":
            return "svag"
        if h[:3] == b"TCB":
            return "tcb"
        if h[:4] == b"ipum":
            return "ipum"
        if h[4:13] == b"FrameInfo":
            return "video_frameinfo"
        if h[1:4] == b"TCB":
            return "tcb_pack"
        return "other"

    # ----------------------------------------------------------- music_info

    def all_meta_records(self):
        p = self.profile
        recs = []
        i = 0
        while i < p.meta_capacity:
            r = self.elf[p.meta + i * p.meta_size:p.meta + (i + 1) * p.meta_size]
            if len(r) < p.meta_size or r[:6] == b"\0" * 6:
                break
            recs.append(decode_song_record(r, i))
            i += 1
        return recs

    def song_records(self):
        return self.all_meta_records()[:self.profile.song_count]

    # --------------------------------------------------------------- charts

    def chart_pack_bytes(self) -> bytes:
        p = self.profile
        base = p.chart_pack
        holder = next((e for e in self.file_entries() if e.offset <= base < e.end), None)
        limit = holder.end if holder else self.filedata_len
        return self.read_filedata(base, limit - base)

    def charts(self):
        p = self.profile
        pack = self.chart_pack_bytes()
        _, ssq_list = ssq.read_chart_pack(pack, p.chart_count)
        return ssq_list

    # ---------------------------------------------------------------- audio

    def svag_entries(self):
        out = []
        for e in self.file_entries():
            h = self.read_filedata(e.offset, 0x20)
            if h[:4] == b"Svag":
                hdr = parse_svag_header(h)
                hdr["duration"] = svag_duration(hdr)
                out.append((e, hdr))
        return out


def decode_song_record(r: bytes, index: int) -> dict:
    def u16(o):
        return struct.unpack_from("<H", r, o)[0]

    def u32(o):
        return struct.unpack_from("<I", r, o)[0]

    d = dict(
        index=index,
        base_name=r[:6].split(b"\0")[0].decode("latin1", "replace"),
        kind=r[6],
        album=r[7],
        internal=u16(8),
        order=u16(0x0A),
        bpm_max=u16(0x10),
        bpm_min=u16(0x12),
        track=u16(0x14),      # verm_num
        seq=u16(0x16),        # pcseq_num
        hide=u32(0x18),
        adjust_mc=u32(0x1C),
        difficulties_hex=r[0x24:0x2C].hex(),
    )
    return d
