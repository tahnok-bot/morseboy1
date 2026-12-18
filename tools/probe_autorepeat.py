#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""
probe_autorepeat.py — measure PyBoy's joypad auto-repeat false-release
behavior (the Phase 1 spike from docs/plan-send-decoder.md section 2).

Holds A for ~40 frames on the splash screen and logs the raw joypad A bit
(the ROM's P1/JOYP readback at 0xFF00, bit 0 = A when the button bank is
selected) every frame, then reports any false-release run lengths. This
anchors SEND_GLUE in src/main.c: the glue window must absorb PyBoy's
false releases yet stay below one dot at 12 WPM (TONE_UNIT = 6 frames).

Usage: uv run python tools/probe_autorepeat.py [rom.gb]
"""

import sys
from pathlib import Path

import pyboy

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")

# Must stay in sync with the ROM's draw_splash() tile checks (screenshot.py).
SPLASH_TILEMAP = 0x9800
SPLASH_TILE_BASE = 0x66
SPLASH_TITLE_TILE = 0x4D  # 'm' in the console font
BOOT_WAIT_LIMIT = 300

pb = pyboy.PyBoy(str(ROM_PATH), window="null", cgb=False, sound_emulated=False)
mem = pb.memory


def tick(n=1):
    if not pb.tick(n):
        print("emulation stopped early", file=sys.stderr)
        sys.exit(1)


def welcome_drawn():
    tm = SPLASH_TILEMAP
    return (mem[tm + 2 * 32 + 5] == SPLASH_TILE_BASE
            and mem[tm + 10 * 32 + 5] == SPLASH_TITLE_TILE)


for _ in range(BOOT_WAIT_LIMIT):
    tick()
    if welcome_drawn():
        break
else:
    print("splash not drawn in time", file=sys.stderr)
    sys.exit(1)
tick()

# Hold A for 40 frames (well past any 33f initial auto-repeat delay) and
# log the A bit the ROM would read each frame.
pb.button_press("a")
bits = []
for _ in range(40):
    tick()
    bits.append((mem[0xFF00] >> 0) & 1)
pb.button_release("a")
tick()
bits.append((mem[0xFF00] >> 0) & 1)

print("A bit per frame:", "".join(str(b) for b in bits))

# Report release runs inside the hold (false releases) and their lengths.
runs = []
run = 0
for b in bits[:-1]:  # the trailing release is the deliberate one
    if b == 0:
        run += 1
    elif run:
        runs.append(run)
        run = 0
print(f"false-release runs during the hold: {runs if runs else 'none'}")
print(f"longest false-release run: {max(runs) if runs else 0} frames")
pb.stop()
