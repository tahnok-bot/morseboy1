#!/usr/bin/env python3
"""
screenshot.py — render the ROM headlessly with PyBoy and save one PNG per
screen, driving the real UI with joypad input.

Usage:
  .venv/bin/python tools/screenshot.py [rom.gb] [out_dir]

Defaults: build/morseboy1.gb -> screenshots/
Outputs (names prefixed with the ROM stem, e.g. morseboy1):
  _welcome.png       SOS launch screen, as drawn by the ROM at start
  _menu.png          main menu (Start from welcome)
  _quiz.png          quiz screen, first question (menu -> quiz, A)
  _quiz_correct.png  feedback box reading "CORRECT" (a right answer)
  _quiz_wrong.png    feedback box reading "WRONG, IT WAS X" (a miss)
  _ref_a.png         reference screen, letter A (menu -> ref, A; letter A
                     only for now — left/right cycling exists but is not
                     exercised)

The two feedback screenshots are captured by answering quiz questions until
both the "CORRECT" and a "WRONG, IT WAS X" box have been drawn: the answer
letter is one of the four random grid options, so confirming the same option
repeatedly yields both outcomes, and the decoded feedback line selects the
file. (The quiz RNG seeds from the timer, so the specific letters vary per
run, as with the options shown in _quiz.png.)

Timing notes:
  - PyBoy 2.x runs its built-in boot ROM first (~80 frames, a "PyBoy"
    logo); the cartridge starts when it ends and draws the SOS screen.
    The welcome screen is therefore detected via the tile map (the SOS
    text at rows 5-6) rather than a fixed frame count.
  - A/Start/B action presses are debounced in the ROM (KEY_DEBOUNCE in
    src/main.c: the button must read as released for 12 frames before a
    press edge is accepted), so every tap below waits that window out
    after releasing.
"""

import sys
from pathlib import Path

import pyboy

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")
OUT_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("screenshots")
STEM = ROM_PATH.stem

# Must stay in sync with KEY_DEBOUNCE in src/main.c.
KEY_DEBOUNCE = 12

# SOS welcome screen text: "s   o   s" (row 5) and "... --- ..." (row 6)
# in the 20x18 tile map — see draw_sos() in src/main.c.
SOS_TILEMAP_START = 0x9800 + 5 * 32
SOS_TILEMAP_END = 0x9800 + 7 * 32

# Upper bound for boot-rom wait, so a ROM change cannot hang the script.
BOOT_WAIT_LIMIT = 300

# DMG shade order, matching the ROM's BGP mapping: palette index 0 is the
# brightest shade (DMG_WHITE = 0) and index 3 the darkest (DMG_BLACK = 3),
# so frames show a bright background with dark glyphs, as on real hardware.
PALETTE = (0xFFFFFF, 0x999999, 0x333333, 0x000000)

# Base tile of the recoloured white-on-black feedback font: the 2nd
# font_load(font_ibm) in main() (the 1st sits at base 0x00, and the 102-tile
# IBM font advances the base by 0x66). Must stay in sync with src/main.c.
INV_FONT_BASE = 0x66

pb = pyboy.PyBoy(
    str(ROM_PATH),
    window="null",
    cgb=False,
    color_palette=PALETTE,
    sound_emulated=False,
)
mem = pb.memory


def tick(frames):
    if not pb.tick(frames):
        print(f"emulation stopped after {frames} frames", file=sys.stderr)
        sys.exit(1)


def tap(name, hold=2):
    """Tap a button: hold it `hold` frames, release, then wait out the ROM's
    debounce window (plus the release frame) so the next action press
    registers. pyboy.button() keeps the button down for `hold` ticks and
    releases it on the following tick."""
    pb.button(name, delay=hold)
    tick(hold + 1 + KEY_DEBOUNCE)


def save(name):
    # PyBoy 2.x headless: the internal Screen object still renders the
    # framebuffer; grab the PIL image from it.
    img = pb.screen.image
    path = OUT_DIR / f"{STEM}_{name}.png"
    img.save(path)
    print(f"saved {img.size[0]}x{img.size[1]} {name} -> {path}")


def welcome_drawn():
    """The SOS text occupies tile-map rows 5-6 once the ROM has started."""
    return any(mem[SOS_TILEMAP_START:SOS_TILEMAP_END])


def decode_feedback():
    """Decode the feedback box text from tile-map row 8 (empty string when no
    box is up). The line sits between its two solid-black space tiles
    (INV_FONT_BASE); the border rows (7 and 9) are all spaces."""
    r8 = [mem[0x9800 + 8 * 32 + c] for c in range(20)]
    nz = [c for c in range(20) if r8[c] != 0]
    if not nz:
        return ""
    x0, x1 = min(nz), max(nz)
    # inv font: tile = INV_FONT_BASE + (char - 0x20)
    return "".join(chr(r8[c] - INV_FONT_BASE + 0x20) for c in range(x0 + 1, x1))


OUT_DIR.mkdir(parents=True, exist_ok=True)

# 1. Welcome (SOS) — wait out PyBoy's built-in boot ROM (logo frames),
# then tick one more frame so the ROM's own drawing is what gets rendered.
# Tick single frames so the rendered screen stays current.
for _ in range(BOOT_WAIT_LIMIT):
    tick(1)
    if welcome_drawn():
        break
else:
    print(f"SOS screen not drawn within {BOOT_WAIT_LIMIT} frames", file=sys.stderr)
    sys.exit(1)
tick(1)
save("welcome")

# 2. Menu — Start opens it from the welcome screen.
tap("start")
save("menu")

# 3. Quiz — menu selection is "ref" at first; move down to "quiz", press A.
tap("down")
tap("a")
save("quiz")

# 3b. Feedback box (success + error) — answer quiz questions until both the
# "CORRECT" and a "WRONG, IT WAS X" box have been captured. The first
# question's letter is still playing, so let it finish before answering.
tick(120)
got_correct = got_wrong = False
for _ in range(20):
    tap("a")       # confirm the current pick (slot 0; the answer rotates)
    tick(30)       # let the feedback box be drawn
    text = decode_feedback()
    if text == "CORRECT" and not got_correct:
        save("quiz_correct")
        got_correct = True
    elif text.startswith("WRONG") and not got_wrong:
        save("quiz_wrong")
        got_wrong = True
    if got_correct and got_wrong:
        break
    tick(260)      # let the feedback expire and the next letter play
if not (got_correct and got_wrong):
    print("failed to capture both feedback outcomes", file=sys.stderr)
    sys.exit(1)

# 4. Reference, letter A — B back to the menu (selection stays on "quiz"),
# move up to "ref", press A. The letter index is 0 (A) at this point and
# left/right are never pressed, so the screen stays on A.
tap("b")
tap("up")
tap("a")
save("ref_a")
