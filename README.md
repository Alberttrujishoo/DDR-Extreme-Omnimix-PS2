# DDR EXTREME OMNIMIX 189 - Creador de ISO (revision final)

Aplicacion autocontenida y distribuible que crea **DDR EXTREME OMNIMIX 189**
(DDR EXTREME JP + 78 canciones de DDRMAX JP y DDRMAX2 JP) usando **solo tus
propias copias ISO de PlayStation 2**:

- `SLPM_653.58` - DDR EXTREME JP (111 canciones)
- `SLPM_621.54` - DDRMAX JP (44 canciones)
- `SLPM_652.77` - DDRMAX2 JP (74 canciones)

## Importante (contenido y legalidad)

- Este paquete **no incluye ninguna ISO, audio, imagen, video ni chart de los
  juegos**. Solo contiene el codigo del creador y pequenos metadatos de
  compatibilidad (planes de canciones, indices de previews y dificultades).
- Para usarlo necesitas copias propias obtenidas legalmente de tus discos
  originales.
- La ISO resultante es para uso personal con tus copias; no redistribuyas las
  ISOs originales ni la ISO generada.
- Los assets opcionales que anadas en `assets/arcade/` (ver mas abajo) son
  tuyos y no forman parte del paquete distribuible.

## Requisitos

- Windows 10/11 (probado), Linux/macOS con Python 3.10+ (el codigo es
  multiplataforma).
- **Python 3.10 o superior**.
- Dependencias Python (`requirements.txt`): `capstone`, `numpy` y `pillow`
  (esta ultima solo se usa si aportas los PNG opcionales de la hoja arcade).
- **Espacio libre: ~2 GB** en el destino de la ISO.
- Tiempo aproximado: 2-4 minutos segun el disco.

## Instalacion

```bat
python -m pip install -r requirements.txt
```

## Uso

### Opcion A: doble clic

1. Coloca las 3 ISOs (con su nombre original o renombradas, da igual) en esta
   misma carpeta o en una subcarpeta `iso\`.
2. Ejecuta `crear_iso.bat`.
3. Si no las encuentra automaticamente, escribe la ruta de cada ISO cuando la
   pida.
4. Al terminar tendras `DDR_EXTREME_189.iso` en esta carpeta.

### Opcion B: linea de comandos

```bat
python build_omnimix.py ^
  --extreme "SLPM_653.58.DDR EXTREME JP.iso" ^
  --max "SLPM_621.54.DDRMAX JP.iso" ^
  --max2 "SLPM_652.77.DDRMAX2 JP.iso" ^
  -o "out\DDR_EXTREME_189.iso"
```

En Linux/macOS:

```bash
python3 build_omnimix.py \
  --extreme "SLPM_653.58.DDR EXTREME JP.iso" \
  --max "SLPM_621.54.DDRMAX JP.iso" \
  --max2 "SLPM_652.77.DDRMAX2 JP.iso" \
  -o "out/DDR_EXTREME_189.iso"
```

Si omites `--extreme`, `--max` o `--max2`, la aplicacion busca automaticamente
las ISOs en:

1. La carpeta del programa y su subcarpeta `iso\`
2. El directorio actual y su subcarpeta `iso\`

Las ISOs se identifican por contenido (ELF y numero de canciones), no solo por
el nombre del fichero. Si no aparecen, se piden por consola. La salida se
escribe primero como `.part` y solo se reemplaza al completar todo
correctamente.

### Opciones

| Opcion | Descripcion |
|---|---|
| `--extreme ISO` | ISO de DDR EXTREME JP (`SLPM_653.58`, 111 canciones) |
| `--max ISO` | ISO de DDRMAX JP (`SLPM_621.54`, 44 canciones) |
| `--max2 ISO` | ISO de DDRMAX2 JP (`SLPM_652.77`, 74 canciones) |
| `-o`, `--output RUTA` | ISO de salida (por defecto `./DDR_EXTREME_189.iso`) |
| `--elf-only` | Solo genera el ELF parcheado (depuracion) |
| `--arcade-dir DIR` | Carpeta opcional con los 4 PNG de la hoja arcade |
| `--debug` | Muestra la traza completa si ocurre un error |

## Assets opcionales (hoja arcade READY/HERE WE GO/CLEARED/FAILED)

El build **funciona sin aportar ningun asset**: si no hay PNGs opcionales se
conserva la hoja arcade original de DDR EXTREME.

Si quieres sustituirla por tu propia hoja arcade, crea la carpeta
`assets/arcade/` (o `assets/arcade/PNG/`) junto a `build_omnimix.py` y coloca
estos 4 archivos PNG con nombres exactos:

- `ready.png` -> banda READY (aprox. 339x58 px)
- `here we go.png` -> banda HERE WE GO (aprox. 442x58 px)
- `cleared.png` -> banda CLEARED (aprox. 478x112 px)
- `failed.png` -> banda FAILED (aprox. 370x105 px)

Se escalan y centran automaticamente en cada banda. Tambien puedes indicar otra
carpeta con `--arcade-dir "RUTA\A_TU_CARPETA"`. Si faltan archivos en una
carpeta indicada explicitamente con `--arcade-dir`, el programa avisa con error;
si simplemente no existe `assets/arcade/`, se omite sin error.

## Que crea

- **189 canciones** = 111 base de DDR EXTREME JP + 78 anadidas de
  DDRMAX/DDRMAX2 JP, mas RANDOM.
- Charts convertidos y comprimidos (LZ) para el motor de EXTREME.
- Audio SVAG completo, previews reales y fondos TCB reales de los donantes.
- Etiquetas/banners (pack 571), charts (pack 572) y scripts traducidos (pack 573).
- 308 videos nuevos de DDRMAX2 (19 PS + 289 main) con descriptores alineados.
- Parches de motor, tablas de nombres, reubicaciones de memoria y presentacion
  arcade.

## Novedades y fixes de esta revision final

Respecto al `DDR_EXTREME_OMNIMIX_BUILDER` original (build 15), esta revision
incluye todos estos fixes y cambios:

1. **Desbloqueo por defecto de todas las canciones base ocultas**: el campo
   `hide`/id de desbloqueo (`+0x18`, 8 bytes) de los 111 registros META base se
   fuerza a 0 al construir la tabla en `0x6D0000`. Las 25 canciones base que
   estaban bloqueadas (ids 2..44) quedan siempre disponibles, igual que las 78
   nuevas y RANDOM.
2. **Desbloqueo por defecto de courses y flags ligados a ids**: el bitset de 44
   ids se marca activo (`0x2CB450=0xFFFFFFFF`, `0x2CB454=0x0000FFFF`) tanto en
   `SaveData` como en su copia shadow (`0x2C25F0`), reponiendolo tras el
   `memset` del save por defecto y tras las copias que lo pisaban al arrancar.
   Ademas el chequeo de desbloqueo de course (`FUN_00236AC0`) devuelve siempre
   disponible, por lo que todos los courses quedan liberados sin savedata.
3. **FIX Nonstop/Challenge**: el array de flags por internal id en `W+0x3C24`
   (128 entradas) se amplio a 192, pero pisaba el bloque de modo en
   `W+0x3CC4`; Challenge/Nonstop volvian a la UI de canciones. Se reubica a
   `W+0x3E00` y se actualizan el escritor del loop y los accesos directos
   (`0x80`/`0x8E`).
4. **FIX banner de curso vacio en Challenge/Nonstop**: la lista diferida de
   dibujo (`0x119040`, `0x119550`, `0x119A00`, `0x119DA0`) empaquetaba el
   slot+1 y las flags `s4` solapando el byte alto del slot, y el lector
   `0x117D70` truncaba slots >= 0x100 (`0x112 -> 0x12`), usando la textura
   equivocada. Se mueve `s4` a los bits libres 32..35, se lee el slot+1 de
   16 bits y `s4` de byte4, y se salta la rama muerta.
5. **BGM Nonstop/Challenge**: la entrada 38 de `SD.BIN` (sound id `0x126`)
   pasa a ser el loop `E04T1J8F` nativo de MAX2 (entrada 27 de `SD.BIN`).
6. **Gestion de slots TCB ampliada y reubicada**: con las 189 canciones los
   TCBs de pack571 desbordaban los 260 slots (`0x5265A0`) y pisaban la tabla de
   fuentes; los slots pasan a `0x3F3000` con capacidad 512, las fuentes a
   `0x3FC000` y los bloques auxiliares a `0x3F0000`/`0x3F1010`.
7. **Colision del TCB de UI 88x72**: su id fijo `0xf4` (244) chocaba con la
   etiqueta WITCH DOCTOR; se mueve al id libre `0x1f4` (500).
8. **Savedata desactivada**: no lee/escribe memory card; sin pantalla de
   guardado y sin records persistentes (comportamiento arcade).
9. **Presentacion arcade**: sin icono de record/rango por fila, sin barra de
   score/record 1P/2P, sin indicadores de dificultad disponibles, sin texto
   "It's a New Record!", anunciador usando voces por rango de la propia arcade.
10. **Hoja arcade READY/HERE WE GO/CLEARED/FAILED opcional** mediante los 4
    PNG descritos arriba; si no se aportan, se conserva la original.

## Resultado de referencia

Con las ISOs JP originales de referencia (`SLPM_653.58`, `SLPM_621.54`,
`SLPM_652.77`) y **sin PNGs opcionales**:

- Tamano: **1.694.154.752 bytes** (827.224 sectores, 1.578 GiB)
- SHA-256: `17E79243BD01E1E75C2D66010AAC5F3D35C2FD79991752360EE85E2679C85CC0`

Si aportas los PNG opcionales de la hoja arcade, el tamano es el mismo pero
cambia el SHA-256 (solo en la hoja READY). El hash tambien puede variar si tus
copias de las ISOs de entrada no son exactamente la misma revision/volcado,
pero la aplicacion valida el ELF y el numero de canciones de cada una antes de
empezar.

## Estructura del paquete

```
DDR_EXTREME_OMNIMIX_BUILDER\
  build_omnimix.py        programa principal (CLI)
  crear_iso.bat           lanzador Windows
  requirements.txt        dependencias (capstone, numpy, pillow)
  README.md
  assets\arcade\          (opcional) README + tus 4 PNGs de hoja arcade
  ddromnimix\             libreria de lectura/escritura de ISOs, charts, audio y TCB
  data\audio\             mapas de previews/SVAG y entradas SD de DDRMAX
  data\plan\              plan de las 78 canciones, dificultades y ratings
```

## Solucion de problemas

- **"No se ha encontrado Python"**: instala Python 3.10 o superior y marca
  "Add Python to PATH".
- **`ModuleNotFoundError`**: ejecuta `python -m pip install -r requirements.txt`.
- **"ISO incorrecta"**: asegurate de usar las versiones de PS2 JP indicadas; la
  aplicacion indica que juego se detecto en su lugar.
- **"falta espacio libre"**: libera al menos ~2 GB en el disco de salida.
- **`--debug`**: anade esta opcion para ver la traza completa de cualquier error.

## Licencia

El codigo de este builder se distribuye bajo licencia **MIT** (ver `LICENSE`).
Las ISOs originales, la ISO generada y los assets opcionales que anada el
usuario no forman parte de esta licencia ni del repositorio.

## Nota sobre el alcance

Este creador reproduce el proyecto validado de **189 canciones**. Respecto a
DDR EXTREME arcade (240 canciones) faltan 62 canciones; su inventario y
ubicacion en otras entregas (DDRMAX USA, DDRMAX2 USA, Dancing Stage MegaMix,
Dancing Stage Fever y DDR Party Collection) esta documentado aparte en
`CANCIONES_FALTANTES_DDR_EXTREME.txt` del proyecto de investigacion y no forma
parte de este build.
# DDR-Extreme-Omnimix-PS2
