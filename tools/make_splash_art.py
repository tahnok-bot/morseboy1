#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""
make_splash_art.py — source of truth for the splash screen's pixel art.

Draws the 80x56 four-shade radio (a vintage tabletop CW receiver: knobs,
antenna, frequency dial with tick marks, the SOS pattern as dots-and-dashes,
a speaker grille, brand strip, feet and a ground shadow) and writes
assets/splash_radio.png. `make tiles` then runs GBDK's png2asset on that
PNG to regenerate src/splash_radio.c (tiles + tile map, committed);
the ROM blits it with
set_bkg_data() + set_bkg_based_tiles() (see src/main.c).

Shade ids follow the DMG hardware order, matching the ROM's BGP
(DMG_PALETTE(WHITE, LITE_GRAY, DARK_GRAY, BLACK)):
  0 = white, 1 = light gray, 2 = dark gray, 3 = black.
The PNG palette is written in that order (four entries) and png2asset runs
with -keep_palette_order, so tile pixel ids land on the BGP indices above
unchanged.

Usage:
  uv run python tools/make_splash_art.py          # writes assets/splash_radio.png
  uv run python tools/make_splash_art.py preview  # also writes build/splash_preview.png
"""

import sys
from pathlib import Path

from PIL import Image

# Canvas: 80x56 px = 10x7 8x8 tiles. On screen it sits at tile-map
# (col 5, row 2) -> pixels (40, 16); the title text sits at row 10 and
# the blinking "press start" at row 12 (see src/main.c).
W, H = 80, 56

# Palette ids.
WHITE, LITE, DARK, BLACK = 0, 1, 2, 3
PALETTE_RGB = [(255, 255, 255), (153, 153, 153), (51, 51, 51), (0, 0, 0)]

g = [[WHITE] * W for _ in range(H)]


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        g[y][x] = c


def rect(x0, y0, x1, y1, c):
    """Inclusive rectangle fill."""
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put(x, y, c)


def outline(x0, y0, x1, y1, c):
    """Inclusive rectangle outline."""
    rect(x0, y0, x1, y0, c)
    rect(x0, y1, x1, y1, c)
    rect(x0, y0, x0, y1, c)
    rect(x1, y0, x1, y1, c)


def circle(cx, cy, r, c):
    """Filled circle of radius r (inclusive disk)."""
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 1):
            dx, dy = x - cx, y - cy
            if dx * dx + dy * dy <= r * r:
                put(x, y, c)


def radio():
    # --- Body: rounded rectangle (4,11)-(75,50), 2px corner rounding. ---
    rect(4, 11, 75, 50, LITE)
    for cx in (4, 5, 74, 75):  # cut the corners for the rounding
        put(cx, 11, WHITE)
        put(cx, 50, WHITE)
    rect(6, 11, 73, 11, BLACK)   # top edge
    rect(6, 50, 73, 50, BLACK)   # bottom edge
    rect(5, 12, 5, 49, BLACK)    # left edge
    rect(74, 12, 74, 49, BLACK)  # right edge
    put(5, 12, BLACK)            # corner curves
    put(74, 12, BLACK)
    put(5, 49, BLACK)
    put(74, 49, BLACK)

    # --- Dial window (8,15)-(71,29): white glass, black frame. ---
    rect(8, 15, 71, 29, WHITE)
    outline(8, 15, 71, 29, BLACK)
    # Frequency ticks along the top: 1x3, dark gray, every 4px, stopping
    # short of the needle so the scale reads as one band.
    for x in range(10, 63, 4):
        rect(x, 17, x, 19, DARK)
    # The SOS pattern — S O S: three dots, three dashes, three dots.
    # Dots are 2px, dashes 4px; 2px element gap, 3px letter gap, 3px tall,
    # centered in the glass (20..58 within the 9..70 interior).
    morse_y0, morse_y1 = 23, 25
    x = 20
    for i, elem in enumerate(("d", "d", "d", "D", "D", "D", "d", "d", "d")):
        if i in (3, 6):  # first element of O and the last S: letter gap
            x += 1
        w = 4 if elem == "D" else 2
        rect(x, morse_y0, x + w - 1, morse_y1, BLACK)
        x += w + 2  # element gap
    # Needle: 1px black, full glass height, right of the pattern.
    rect(66, 16, 66, 28, BLACK)

    # --- Speaker grille (8,33)-(71,46): white, black frame, 4 slots. ---
    rect(8, 33, 71, 46, WHITE)
    outline(8, 33, 71, 46, BLACK)
    for y in (35, 38, 41, 44):
        rect(10, y, 69, y, DARK)

    # --- Brand strip on the lower body, feet and ground shadow. ---
    rect(36, 48, 43, 48, DARK)
    rect(10, 51, 15, 53, BLACK)
    rect(64, 51, 69, 53, BLACK)
    rect(6, 54, 73, 54, DARK)

    # --- Knobs: two dial wheels on top of the body, drawn last so they
    # read as sitting in front of the body edge. ---
    for cx in (16, 30):
        circle(cx, 8, 3, BLACK)     # outline disk
        circle(cx, 8, 2, LITE)      # fill
        rect(cx, 5, cx, 7, BLACK)   # pointer notch, pointing up

    # --- Antenna: 45-degree line off the top-right of the body. ---
    for i in range(10):
        put(64 + i, 10 - i, BLACK)


def save_png(path):
    img = Image.new("P", (W, H))
    # A four-entry palette (not 256 cycled entries) so png2asset sees one
    # palette, in DMG order; the tile ids are unaffected either way.
    img.putpalette([v for rgb in PALETTE_RGB for v in rgb])
    img.putdata([g[y][x] for y in range(H) for x in range(W)])
    img.save(path)
    print(f"wrote {path} ({W}x{H}, palette: white/lite/dark/black)")


def save_preview(path):
    """Full 160x144 mock of the splash screen (text is an approximate
    stand-in for the ROM's console font; the PyBoy screenshot is the
    ground truth)."""
    SW, SH = 160, 144
    screen = [[WHITE] * SW for _ in range(SH)]
    for y in range(H):
        for x in range(W):
            screen[16 + y][40 + x] = g[y][x]
    # Rough text blocks (9-char title at row 10, 11-char prompt at row 12).
    for y in range(80, 88):
        for x in range(40, 40 + 63):
            screen[y][x] = BLACK
    for y in range(96, 104):
        for x in range(32, 32 + 80):
            screen[y][x] = BLACK
    img = Image.new("RGB", (SW, SH))
    img.putdata([PALETTE_RGB[screen[y][x]] for y in range(SH) for x in range(SW)])
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    print(f"wrote {path} (160x144 mock; text blocks are approximate)")


def main():
    preview = len(sys.argv) > 1 and sys.argv[1] == "preview"
    root = Path(__file__).resolve().parent.parent
    radio()
    save_png(root / "assets" / "splash_radio.png")
    if preview:
        save_preview(root / "build" / "splash_preview.png")


if __name__ == "__main__":
    main()
