#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""
morse_play.py — feed generated Morse into the ROM as A-button presses via PyBoy.

This is the test harness for Morse input: it drives the ROM with a known,
frame-accurate Morse pattern on A. It reuses the boot-ROM wait from
tools/screenshot.py (detect the SOS welcome screen via the tile map) and then
replays the generated schedule.

Usage:
  .venv/bin/python tools/morse_play.py [rom.gb] [text] [wpm]

Defaults: build/morseboy1.gb, "SOS", 12 WPM.

The ROM plays its own Morse only on the ref/quiz screens via Start; here we
drive A directly on the splash screen. Note the keyer tone lives only on
the send screen, so the keyed presses make no sound here; the send screen's
decoder consumes the same A pattern in tools/test_send.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyboy  # noqa: E402
from morse_gen import to_pyboy_events  # noqa: E402

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")
TEXT = sys.argv[2] if len(sys.argv) > 2 else "SOS"
WPM = float(sys.argv[3]) if len(sys.argv) > 3 else 12.0

# SOS welcome screen text: "... --- ..." at tile-map row 6 (see screenshot.py).
SOS_TILEMAP_START = 0x9800 + 5 * 32
SOS_TILEMAP_END = 0x9800 + 7 * 32
BOOT_WAIT_LIMIT = 300

pb = pyboy.PyBoy(
    str(ROM_PATH),
    window="null",
    cgb=False,
    sound_emulated=True,
)
mem = pb.memory


def tick(frames):
    if not pb.tick(frames):
        print("emulation stopped early", file=sys.stderr)
        sys.exit(1)


def welcome_drawn():
    return any(mem[SOS_TILEMAP_START:SOS_TILEMAP_END])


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

events = to_pyboy_events(TEXT, WPM)
total_frames = sum(hold + 1 + gap for hold, gap in events)
print(f"playing {TEXT!r} at {WPM} WPM: {len(events)} pulses, ~{total_frames} frames")

for hold, gap in events:
    # Press A and auto-release after `hold` ticks; the release lands on the
    # tick following the hold. Then advance through the hold + release + gap.
    pb.button("a", delay=hold)
    tick(hold + 1 + gap)

# Let any trailing audio settle, then stop cleanly.
tick(30)
pb.stop()
print("done")
