# Build pipeline and ROM layout

How `make` turns `src/main.c` into a bootable 32 KB DMG ROM, what the
post-link header step patches, and what the final ROM map looks like.

## Build

1. `$(GBDK_ROOT)/bin/lcc -msm83:gb -o build/morseboy1.gb src/main.c`
   — compile and link the full ROM in one step: GBDK's CRT startup code,
   the stdio/console runtime, and the built-in IBM font are linked in
   automatically. (The platform flag selects sm83/GB; verified that the
   older `-Wa-l -Wl-m -Wl-j` extra only emitted a `.noi` symbol file and
   did not change the ROM bytes.)
2. `.venv/bin/python tools/fix_header.py build/morseboy1.gb morseboy1`
   — post-link header completion (this machine has no rgbfix; GBDK leaves
   part of the header to the user). Patches in place, size-preserving:
     - verifies/patches the 48-byte Nintendo logo at `0x104..0x133`
       (GBDK already links the correct one — byte-identical to rgbfix's)
     - writes the 11-char title `morseboy1` (null-padded) at `0x134`
     - sets the CGB flag at `0x143` to `0x00` (DMG-only)
     - recomputes the header checksum at `0x14D` using rgbfix's formula
       (`sum = 0; for i in 0x134..0x14C: sum -= byte + 1`)
     - recomputes the 16-bit global checksum at `0x14E..0x14F`,
       stored **little-endian** (GBDK stores it big-endian, which
       standard tooling does not expect)

The Game Boy BIOS only verifies the 48-byte logo at boot; the two checksums
are for host-side tooling, which is why step 2 mirrors rgbfix's exact
semantics.

## DMG / runtime notes

- The ROM is DMG-only: CGB flag `$00` at 0x0143 and no CGB registers in the
  code (no `KEY1` detection, no `BCP`/`OCP` palette writes, no VRAM bank 1).
- Background palette: `BGP_REG = DMG_PALETTE(WHITE, WHITE, DARK_GRAY, BLACK)`
  via `gb/gb.h` helpers. The IBM font's ink pixels use color id 3, so text
  is the darkest shade on a white field.
- Text output: GBDK-2020 stdio (`printf`/`putchar`) with `<gbdk/console.h>`
  (`cls`, `gotoxy`). The font is loaded lazily on the first console call —
  the source `putchar(' ')` does that before `cls()`. The IBM font uses an
  identity char-to-tile mapping (char `c` -> tile `c`), and tile 0 is blank,
  which is what `cls()` fills the map with.
- VBlank: `vsync()` (GBDK) handles the STAT bit-3 poll; no manual loop.

## ROM map

```
0x0000-0x00FF  unused
0x0100-0x0102  jp 0x0150          (entry; GBDK crt0 starts here)
0x0104-0x0133  Nintendo logo (48 B)
0x0134-0x014F  cartridge header
0x0150-        GBDK crt0 / reset / init, then the linked main code
```

### Cartridge header (0x0134-0x014F)

The layout mGBA and rgbfix use — note the CGB flag is at 0x0143:

```
0x0134-0x0142  title (15 B region; 11-char DMG title, null-padded)
0x0143         CGB flag: $00 = DMG only (this ROM)
0x0144-0x0145  new licensee code
0x0146         SGB flag
0x0147         cartridge type ($00 = ROM only)
0x0148         ROM size ($00 = 32 KB)
0x0149         RAM size ($00 = none)
0x014A         destination code
0x014B         mask ROM version
0x014C         (unused)
0x014D         header checksum   (rgbfix formula, see pipeline)
0x014E-0x014F  ROM checksum      (16-bit, little-endian)
```

`make check-header` (via `tools/check_header.py`) asserts all of the above.
