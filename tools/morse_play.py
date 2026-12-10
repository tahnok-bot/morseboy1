#!/usr/bin/env python3
"""
morse_play.py — feed generated Morse into the ROM as A-button presses via PyBoy.

This is the test harness for the ROM's decode screen (docs/decode-spec.md):
it drives the ROM's level-based A keyer with a known, frame-accurate Morse
pattern so the decoder hears deterministic input. It reuses the boot-ROM
wait from tools/screenshot.py (detect the SOS welcome screen via the tile
map) and then replays the generated schedule with sound on.

Usage:
  .venv/bin/python tools/morse_play.py [rom.gb] [text] [wpm] [screen]

Defaults: build/morseboy1.gb, "SOS", 12 WPM, no navigation.

With screen=decode the script navigates to the decode screen first
(Start -> menu, down x3, A) and, after keying, reads the decoded text out
of the screen's tile-map region and compares it with the input: a
mismatch (or a missing expected letter) exits non-zero. This makes the
decoder itself the thing under test — the ROM must key-decode exactly
what the schedule played, at any WPM the generator can produce.

A held A also triggers the keyer tone on non-quiz screens, which is
exactly the signal the decoder consumes.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyboy  # noqa: E402
from morse_gen import to_pyboy_events  # noqa: E402

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")
TEXT = sys.argv[2] if len(sys.argv) > 2 else "SOS"
WPM = float(sys.argv[3]) if len(sys.argv) > 3 else 12.0
SCREEN = sys.argv[4] if len(sys.argv) > 4 else ""

# Must stay in sync with src/main.c.
KEY_DEBOUNCE = 12  # action presses need this many release frames first

# Decode screen output region (rows 3-12, 20 columns) in the tile map;
# the console font sits at base tile 0, so tile id = char - 0x20.
TILEMAP = 0x9800
DECODE_ROW0 = 3
DECODE_ROWS = 10
DECODE_COLS = 20

# SOS welcome screen text: "... --- ..." at tile-map row 6 (see screenshot.py).
SOS_TILEMAP_START = 0x9800 + 5 * 32
SOS_TILEMAP_END = 0x9800 + 7 * 32
BOOT_WAIT_LIMIT = 300

pb = pyboy.PyBoy(
    str(ROM_PATH),
    window="null",
    cgb=False,
    sound_emulated=True,  # we want the keyer tone sampled so a decoder can hear it
)
mem = pb.memory


def tick(frames):
    if not pb.tick(frames):
        print("emulation stopped early", file=sys.stderr)
        sys.exit(1)


def tap(name, hold=2):
    """Tap a button: hold it `hold` frames, release, then wait out the ROM's
    debounce window (plus the release frame) so the next action press
    registers. pyboy.button() keeps the button down for `hold` ticks and
    releases it on the following tick."""
    pb.button(name, delay=hold)
    tick(hold + 1 + KEY_DEBOUNCE)


def welcome_drawn():
    return any(mem[SOS_TILEMAP_START:SOS_TILEMAP_END])


def decode_text():
    """The decode screen's output region, read back from the tile map."""
    rows = []
    for r in range(DECODE_ROWS):
        row = []
        for c in range(DECODE_COLS):
            t = mem[TILEMAP + (DECODE_ROW0 + r) * 32 + c]
            row.append(chr(t + 0x20) if t else " ")
        rows.append("".join(row).rstrip())
    return "\n".join(rows).strip()


# Wait out PyBoy's built-in boot ROM (the "PyBoy" logo), then one more frame so
# the ROM's own SOS screen is what is live before we start keying.
for _ in range(BOOT_WAIT_LIMIT):
    tick(1)
    if welcome_drawn():
        break
else:
    print(f"SOS screen not drawn within {BOOT_WAIT_LIMIT} frames", file=sys.stderr)
    sys.exit(1)
tick(1)

if SCREEN == "decode":
    # Welcome -> menu (Start), menu selection down x3 (ref -> decode),
    # A opens the decode screen. The tap's release lands long before the
    # first Morse element, so the ROM's entry shield (wait for a clean A
    # release) clears first.
    tap("start")
    tap("down")
    tap("down")
    tap("down")
    tap("a")
    tick(20)
elif SCREEN not in ("", "none", "menu"):
    print(f"unknown screen {SCREEN!r} (use 'decode' or none)", file=sys.stderr)
    sys.exit(1)

events = to_pyboy_events(TEXT.upper(), WPM)
total_frames = sum(hold + 1 + gap for hold, gap in events)
print(f"playing {TEXT.upper()!r} at {WPM} WPM into {SCREEN or 'no'} screen: "
      f"{len(events)} pulses, ~{total_frames} frames")

for hold, gap in events:
    # Press A and auto-release after `hold` ticks; the release lands on the
    # tick following the hold. Then advance through the hold + release + gap.
    pb.button("a", delay=hold)
    tick(hold + 1 + gap)

# Let the trailing silence settle: the ROM commits the final letter once
# the silence after it reaches the letter gap (3 dot-units).
tick(60)

if SCREEN == "decode":
    got = decode_text()
    want = TEXT.upper()
    print(f"decoded: {got!r}")
    if got != want:
        print(f"MISMATCH: expected {want!r}, got {got!r}", file=sys.stderr)
        sys.exit(1)
    print("decode OK")

pb.stop()
print("done")
