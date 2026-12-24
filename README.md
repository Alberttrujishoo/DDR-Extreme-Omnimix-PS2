# DDR EXTREME OMNIMIX 1.0 FOR PS2

[English](https://github.com/Alberttrujishoo/DDR-Extreme-Omnimix-PS2/edit/main/README.md)
[Spanish](https://github.com/Alberttrujishoo/DDR-Extreme-Omnimix-PS2/edit/main/README_es.md)

If you want to donate, you can buy me a coffee here [https://ko-fi.com/alberttrujishoo](https://ko-fi.com/alberttrujishoo)

Self-contained and distributable application that creates **DDR EXTREME OMNIMIX 189**
(DDR EXTREME JP + 78 songs from DDRMAX JP and DDRMAX2 JP) using **only your
own PlayStation 2 ISO copies**. This app only includes songs that appear
in Dance Dance Revolution Extreme Arcade.

- `SLPM_653.58` - DDR EXTREME JP 
- `SLPM_621.54` - DDRMAX JP 
- `SLPM_652.77` - DDRMAX2 JP

## Important (content and legality)

- This package **does not include any ISO, audio, image, video, or chart from the
  games**. It only contains the builder code and small compatibility metadata
  (song plans, preview indices, and difficulties).
- To use it you need your own legally obtained copies from your original
  discs.
- The resulting ISO is for personal use with your copies; do not redistribute the
  original ISOs or the generated ISO.
- Optional assets you add in `assets/arcade/` (see below) are
  yours and are not part of the distributable package.

## Requirements

- Windows 10/11 (tested), Linux/macOS with Python 3.10+ (the code is
  cross-platform).
- **Python 3.10 or higher**.
- Python dependencies (`requirements.txt`): `capstone`, `numpy`, and `pillow`
  (the latter is only used if you provide the optional arcade sheet PNGs).
- **Free space: ~2 GB** at the ISO destination.
- Approximate time: 2-4 minutes depending on the disk.

## Installation

```bat
python -m pip install -r requirements.txt
```

## Usage

### Option A: double click

1. Place the 3 ISOs (with their original name or renamed, it doesn't matter) in this
   same folder or in an `iso\` subfolder.
2. Run `crear_iso.bat`.
3. If it doesn't find them automatically, type the path of each ISO when
   prompted.
4. When finished you will have `DDR_EXTREME_189.iso` in this folder.

### Option B: command line

```bat
python build_omnimix.py ^
  --extreme "SLPM_653.58.DDR EXTREME JP.iso" ^
  --max "SLPM_621.54.DDRMAX JP.iso" ^
  --max2 "SLPM_652.77.DDRMAX2 JP.iso" ^
  -o "out\DDR_EXTREME_189.iso"
```

On Linux/macOS:

```bash
python3 build_omnimix.py \
  --extreme "SLPM_653.58.DDR EXTREME JP.iso" \
  --max "SLPM_621.54.DDRMAX JP.iso" \
  --max2 "SLPM_652.77.DDRMAX2 JP.iso" \
  -o "out/DDR_EXTREME_189.iso"
```

If you omit `--extreme`, `--max`, or `--max2`, the application automatically searches for
the ISOs in:

1. The program folder and its `iso\` subfolder
2. The current directory and its `iso\` subfolder

ISOs are identified by content (ELF and number of songs), not just by
filename. If they are not found, they are requested via console. Output is
written first as `.part` and only replaced once everything completes
successfully.

### Options

| Option | Description |
|---|---|
| `--extreme ISO` | DDR EXTREME JP ISO (`SLPM_653.58`, 111 songs) |
| `--max ISO` | DDRMAX JP ISO (`SLPM_621.54`, 44 songs) |
| `--max2 ISO` | DDRMAX2 JP ISO (`SLPM_652.77`, 74 songs) |
| `-o`, `--output PATH` | Output ISO (default `./DDR_EXTREME_189.iso`) |
| `--elf-only` | Only generates the patched ELF (debugging) |
| `--arcade-dir DIR` | Optional folder with the 4 arcade sheet PNGs |
| `--debug` | Shows the full traceback if an error occurs |

## Optional assets (READY/HERE WE GO/CLEARED/FAILED arcade sheet)

The build **works without providing any assets**: if there are no optional PNGs
the original DDR EXTREME arcade sheet is kept.

If you want to replace it with your own arcade sheet, create the folder
`assets/arcade/` (or `assets/arcade/PNG/`) next to `build_omnimix.py` and place
these 4 PNG files with exact names:

- `ready.png` -> READY banner (approx. 339x58 px)
- `here we go.png` -> HERE WE GO banner (approx. 442x58 px)
- `cleared.png` -> CLEARED banner (approx. 478x112 px)
- `failed.png` -> FAILED banner (approx. 370x105 px)

They are automatically scaled and centered in each banner. You can also specify another
folder with `--arcade-dir "PATH\TO\YOUR_FOLDER"`. If files are missing in a
folder explicitly specified with `--arcade-dir`, the program exits with an error;
if `assets/arcade/` simply does not exist, it is skipped without error.

## What it creates

- **189 songs** = 111 base from DDR EXTREME JP + 78 added from
  DDRMAX/DDRMAX2 JP, plus RANDOM.
- Converted and compressed (LZ) charts for the EXTREME engine.
- Full SVAG audio, real previews, and real TCB backgrounds from the donors.
- Labels/banners (pack 571), charts (pack 572), and translated scripts (pack 573).
- 308 new videos from DDRMAX2 (19 PS + 289 main) with aligned descriptors.
- Engine patches, name tables, memory relocations, and arcade
  presentation.

## What's new and fixes in this version (1.0)

This revision includes all of these fixes and changes:

1. **Default unlock of all hidden base songs**: the
   `hide`/unlock id field (`+0x18`, 8 bytes) of the 111 base META records is
   forced to 0 when building the table at `0x6D0000`. The 25 base songs that
   were locked (ids 2..44) are always available, just like the 78
   new ones and RANDOM.
2. **Default unlock of courses and id-linked flags**: the 44-id bitset
   is marked active (`0x2CB450=0xFFFFFFFF`, `0x2CB454=0x0000FFFF`) both in
   `SaveData` and in its shadow copy (`0x2C25F0`), restoring it after the
   default save `memset` and after the copies that overwrote it at boot.
   In addition, the course unlock check (`FUN_00236AC0`) always returns
   available, so all courses are unlocked without savedata.
3. **Nonstop/Challenge FIX**: the per-internal-id flags array at `W+0x3C24`
   (128 entries) was expanded to 192, but it overwrote the mode block at
   `W+0x3CC4`; Challenge/Nonstop returned to the song UI. It is relocated to
   `W+0x3E00` and the loop writer and direct accesses
   (`0x80`/`0x8E`) are updated.
4. **Expanded and relocated TCB slot management**: with the 189 songs the
   pack571 TCBs overflowed the 260 slots (`0x5265A0`) and overwrote the font
   table; slots are moved to `0x3F3000` with capacity 512, fonts to
   `0x3FC000`, and auxiliary blocks to `0x3F0000`/`0x3F1010`.
5. **UI 88x72 TCB collision**: its fixed id `0xf4` (244) collided with the
   WITCH DOCTOR label; it is moved to free id `0x1f4` (500).
6. **Savedata disabled**: does not read/write memory card; no save
   screen and no persistent records (arcade behavior).
7. **Arcade presentation**: no record/rank icon per row, no 1P/2P
   score/record bar, no available difficulty indicators, no
   "It's a New Record!" text, announcer using rank voices from the arcade itself.
8. **Optional READY/HERE WE GO/CLEARED/FAILED arcade sheet** using the 4
    PNGs described above; if not provided, the original is kept.
9. **Background video cache FIX (Cow Girl / Telephone Operator / Dive)**:
    - Video cache expanded from 6 to **10 slots** (descriptors 6..9 at
      `manager+0x4C..+0x7B`; manager fields shifted `+0x30` and reservation
      `0x6000D0`; extra buffers at `0x1660000`, `0x1760000`, `0x1CF0000`,
      `0x1DE0000`; 4 stubs in PH1 `0x6DF000..0x6DF33F`);
    - Linear prefetch timeline: the `0x55` loop expansion is disabled at
      `0x12F218` (ported MAX scripts triggered it and desynced slot counters;
      Cow Girl 55->23 entries, Dive 91->43), so Dive (14 unique videos) reuses
      slots and finishes without freezing;
    - `STUB_INIT` preserves `v0=0x6000D0` and `STUB_BUF2` uses `sll v1,a0,0x14`
      (fixes the VIF1/TLB crash when `buffer+0xC` was read as FrameInfo);
    - `0x1ACBBC` (FSM jump-table bound) is kept at 6.
10. **Telephone Operator hang FIX (IDEC wait at `0x114950`)**:
    - PCSX2 1e4f91a (before commit `3ca4302b`) leaves the IPU decoder stuck
      when a slice ends with a stray MBA before the start code and the output
      DMA has already finished; the song froze waiting for `IPU_CTRL.BUSY` at
      `0x103AC8`;
    - the video driver (`0x114740`) now waits with a timeout in a new PH1 stub
      at `0x6DF400` (`0x114950: jal 0x6DF400`): if a legitimate IDEC does not
      finish within `0x40000` iterations (~4 ms), it writes
      `IPU_CMD=0x40000020` (FDEC skip 32, the same command of the normal path)
      and waits for it to finish;
    - on hardware IDEC finishes in <1 ms and never hits the timeout. Telephone
      Operator now completes to Results on PCSX2 1e4f91a with animated
      backgrounds, and Cow Girl / Dive / GRADUATION still complete normally.

## Reference result

With the original reference JP ISOs (`SLPM_653.58`, `SLPM_621.54`,
`SLPM_652.77`) and **without optional PNGs**:

- Size: **1,694,154,752 bytes** (827,224 sectors, 1.578 GiB)
- SHA-256: `B64FD0F8FF4C6B78CB0BF3E41107F2D563C043FB84CA9FC3C5498A14F494D9DC`

If you provide the optional arcade sheet PNGs, the size is the same but
the SHA-256 changes (only on the READY sheet). The hash may also vary if your
copies of the input ISOs are not the exact same revision/dump,
but the application validates the ELF and song count of each one before
starting.

## Package structure

```
DDR_EXTREME_OMNIMIX_BUILDER\
  build_omnimix.py        main program (CLI)
  crear_iso.bat           Windows launcher
  requirements.txt        dependencies (capstone, numpy, pillow)
  README.md
  assets\arcade\          (optional) README + your 4 arcade sheet PNGs
  ddromnimix\             library for reading/writing ISOs, charts, audio, and TCB
  data\audio\             preview/SVAG maps and DDRMAX SD entries
  data\plan\              plan of the 78 songs, difficulties, and ratings
```

## Troubleshooting

- **"No se ha encontrado Python" (Python not found)**: install Python 3.10 or higher and check
  "Add Python to PATH".
- **`ModuleNotFoundError`**: run `python -m pip install -r requirements.txt`.
- **"ISO incorrecta" (Incorrect ISO)**: make sure you are using the indicated JP PS2 versions; the
  application reports which game was detected instead.
- **"falta espacio libre" (insufficient free space)**: free up at least ~2 GB on the output disk.
- **`--debug`**: add this option to see the full traceback of any error.

## License

The code of this builder is distributed under the **MIT** license (see `LICENSE`).
The original ISOs, the generated ISO, and optional assets added by the
user are not part of this license or the repository.

## Note on scope

This builder reproduces the validated **189-song** project. Compared to
DDR EXTREME arcade (240 songs) 62 songs are missing; their inventory and
location in other releases (DDRMAX USA, DDRMAX2 USA, Dancing Stage MegaMix,
Dancing Stage Fever, and DDR Party Collection) is documented separately in
`CANCIONES_FALTANTES_DDR_EXTREME.txt` of the research project and is not
part of this build.

Full transparency: This project was built with the help of AI. 
I’m not a coder, just a guy who used to dream about something 
like this while playing DDR with his friends 20 years ago.

# DDR-Extreme-Omnimix-PS2
