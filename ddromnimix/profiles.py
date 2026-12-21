"""Perfiles de juegos DDR PS2 (motor MAX-EXTREME).

Cada perfil describe donde estan las tablas en el ELF y en FILEDATA.BIN.
Los valores han sido verificados con los ISOs japoneses originales.
Anadir un juego nuevo (p.ej. Dancing Stage MegaMix/Fever PAL) = anadir un perfil.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GameProfile:
    elf_name: str
    title: str
    region: str
    elf_size: int
    # Tabla de archivos de FILEDATA.BIN en el ELF
    file_table: int
    file_table_len: int
    # Tabla music_info en el ELF
    meta: int
    meta_size: int
    meta_capacity: int      # registros reservados en la tabla
    song_count: int         # canciones reales (sin rand/especiales)
    # Pack de charts SSQ dentro de FILEDATA.BIN
    chart_pack: int
    chart_count: int
    # Rangos conocidos de SVAG de cancion (para perfiles ya analizados)
    song_svag_range: tuple[int, int] | None = None
    # Tabla registro -> indice de preview en SD.BIN (si existe)
    preview_table: int | None = None
    preview_base: int = 0
    # Si no hay tabla, usar preview = indice de registro (MAX JP, provisional)
    preview_identity: bool = False
    # Tabla music ID -> base_name/titulo/artista.
    # EXTREME/MAX2: 20 bytes (id, base_ptr, title_ptr, name_mc_ptr, artist_ptr).
    # MAX JP: 16 bytes (id, 0, title_ptr, 0), sin base_name ni artista.
    name_table: int | None = None
    name_table_slots: int = 600
    name_table_size: int = 20
    name_table_long: bool = True


GAMES: dict[str, GameProfile] = {
    "SLPM_621.54": GameProfile(
        elf_name="SLPM_621.54", title="DDRMAX", region="JP",
        elf_size=1535020, file_table=0x175B18, file_table_len=374,
        meta=0x119A60, meta_size=100, meta_capacity=55, song_count=44,
        chart_pack=0x006ED800, chart_count=44,
        preview_identity=True,
        name_table=0x14DB80, name_table_size=16, name_table_long=False,
    ),
    "SLPM_652.77": GameProfile(
        elf_name="SLPM_652.77", title="DDRMAX2", region="JP",
        elf_size=1944712, file_table=0x17DDE8, file_table_len=675,
        meta=0x160AC0, meta_size=136, meta_capacity=81, song_count=74,
        chart_pack=0x3051E800, chart_count=74,
        preview_table=0x163650, preview_base=287,
        name_table=0x1643F4,
    ),
    "SLPM_653.58": GameProfile(
        elf_name="SLPM_653.58", title="DDR EXTREME", region="JP",
        elf_size=2672124, file_table=0x1B3130, file_table_len=656,
        meta=0x18CBE0, meta_size=152, meta_capacity=120, song_count=111,
        chart_pack=0x30E17000, chart_count=111,
        song_svag_range=(431, 557),
        preview_table=0x191320, preview_base=299,
        name_table=0x1929D4,
    ),
}

# Perfiles pendientes de verificar con los ISOs PAL correspondientes.
# Se dejan anotados para que la herramienta pueda crecer sin rediseno.
PENDING_PROFILES = {
    "Dancing Stage MegaMix (PS2 PAL)": "motor DDRMAX2; localizar ELF SLES, tabla de archivos, music_info y pack de charts",
    "Dancing Stage Fever (PS2 PAL)": "motor DDRMAX2 recoloreado; misma tarea pendiente",
}


def profile_for_elf(elf_name: str, elf_size: int | None = None) -> GameProfile | None:
    p = GAMES.get(elf_name)
    if p is not None and (elf_size is None or p.elf_size == elf_size):
        return p
    return None
