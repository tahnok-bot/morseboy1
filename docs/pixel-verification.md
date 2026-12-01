# Pixel verification

`tools/screenshot.py` runs the ROM headlessly in [PyBoy](https://pyboy.dev/)
(windowless, `cgb=False`), drives the UI, and saves one PNG per screen to
`screenshots/`:

```sh
make venv                        # one-time: PyBoy + Pillow in .venv/
.venv/bin/python tools/screenshot.py        # build/morseboy1.gb -> screenshots/morseboy1_*.png
```

| File | Shows |
| --- | --- |
| `morseboy1_welcome.png` | SOS launch screen: `s   o   s` at row 5 (columns 5, 9, 13) with `... --- ...` at row 6 |
| `morseboy1_menu.png` | main menu (`ref` / `quiz`), selection on `ref` |
| `morseboy1_quiz.png` | quiz screen: `score 0/0` and the four random grid options |
| `morseboy1_quiz_correct.png` | right answer: inverted `CORRECT` box |
| `morseboy1_quiz_wrong.png` | wrong answer: inverted `WRONG, IT WAS X` box |
| `morseboy1_ref_a.png` | reference screen, letter A with its Morse code |

The feedback screenshots are captured by answering quiz questions until both
outcomes appear. The specific letters are random on real hardware (the quiz
RNG seeds from the timer, as with the options in `morseboy1_quiz.png`), but
deterministic under PyBoy (its boot timer starts at zero), so the captured
PNGs are reproducible run to run.

## Palette order

The palette maps DMG shades in hardware order — index 0 (the lightest,
`DMG_WHITE`) to `0xFFFFFF` and index 3 (the darkest, `DMG_BLACK`) to
`0x000000` — so the PNG matches what real hardware shows: dark glyphs on a
bright background. (Source of the mapping:
`BGP_REG = DMG_PALETTE(WHITE, WHITE, DARK_GRAY, BLACK)` in `src/main.c`.)

## Tile format (verified: DMG is 16 bytes per tile)

Game Boy background tiles are **16 bytes per 8x8 tile — two bytes per row,
low bitplane then high bitplane** — on both DMG and CGB hardware. Pixel
color id for column x of a row = `((hi >> (7-x)) & 1) << 1 | ((lo >> (7-x)) & 1)`,
looked up in `BGP`. This was confirmed across all three authorities this
project is validated against:

- **PyBoy v2.9.0** (`core/lcd.py`): `_dot_tiledat_addr` uses a `0x10`
  (16-byte) tile stride and `row * 2` row offset, both bitplane bytes.
- **mGBA** (software renderer, all models including DMG):
  `tileDataLower = data[(tile*8 + y)*2]`, `tileDataUpper = data[... + 1]`.
- Pan Docs / GB hardware documentation.

There is **no** DMG "8 bytes per tile" fetch mode; the old note about a
PyBoy DMG tile-fetch discrepancy came from confusing the 1bpp *export*
convention (8 bytes of glyph source) with the on-VRAM tile layout.
GBDK's built-in font ships glyphs as 8-byte 1bpp source, and its font
runtime expands them into the 16-byte VRAM format at load time — so
`printf("hi hi")` needs no manual tile conversion.
