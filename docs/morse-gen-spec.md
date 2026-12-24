# Morse code generator for PyBoy testing

## Goal

Before we can test Morse *decoding* in the ROM, we need a way to **generate**
Morse at a known, variable speed and feed it into the emulator as button
presses. The generator is a pure Python tool: given a text string and a WPM
(speed), it produces a timed sequence of Game Boy button events that, when
replayed through PyBoy, makes the ROM hear (or play back) that Morse.

## How the ROM hears Morse

The send screen's state machine (`src/main.c`) reads the **A button as
level**: a hold is an element (dot or dash, classified from the hold length),
a release ends it. So "Morse" to the ROM is simply the pattern of A being
down vs up. (The send screen sounds the keyer tone while an element is
in flight; every other screen is silent apart from `play_morse()`'s
playback.)

Therefore generating Morse for the emulator == driving the **A button** with
variable hold times. No sound sampling is needed — we only need correct
on/off timing at frame granularity.

## Timing model (standard CW proportions)

International Morse uses one base unit, the **dot**:

- dot  = 1 unit on
- dash = 3 units on
- intra-character gap (between elements of a letter) = 1 unit off
- inter-character gap (between letters) = 3 units off
- inter-word gap (between words) = 7 units off (5 units between the last
  element and the next letter, plus the normal 2-unit letter spacing is folded
  into the standard "7 units per word space")

Speed: **WPM** is defined as the number of *words* per minute where a "word"
is the 50-dot-equivalent length of "PARIS" (7 on-units + 18 off-units = 25… the
conventional constant). The standard conversion is:

    dot_seconds = 1.2 / wpm

(12 WPM → 0.1 s per dot, matching the ROM's current `TONE_UNIT` of 6 frames ≈
100 ms at 60 fps.)

Frame conversion (emulator runs at 60 Hz):

    dot_frames = round(dot_seconds * 60) = round(72 / wpm)

Clamped to a minimum of 1 frame so any WPM ≥ ~72 stays representable; above
that the generator warns that sub-frame timing is lost.

## Element → frames table (per unit = dot_frames)

| element | on frames | off frames after it |
| --- | --- | --- |
| `.` | 1·u | 1·u (intra-letter) |
| `-` | 3·u | 1·u (intra-letter) |
| letter end | — | 2·u extra (to reach the 3-unit letter gap; 1 already counted after last element) |
| word space | — | 4·u extra (to reach the 7-unit word gap) |

The generator emits, per element: `press A`, hold `on_frames`, `release A`,
wait `off_frames`. The "after" off-time is folded into the next press's lead-in
so total silence between an on-pulse and the next on-pulse equals the standard
gap. Concretely the emitted timeline for a string is:

```
for each letter in text.split():
    for each symbol in MORSE[letter]:
        A down  for (3 if '-' else 1) * u frames
        A up    for 1 * u frames            # intra-letter gap
    A up   for 2 * u frames                # finish the 3-unit letter gap
for each word boundary:
    A up   for 4 * u frames               # extend to the 7-unit word gap
```

(The final trailing silence after the last element is emitted too, so a
decoder listening continuously sees clean end-of-message.)

## Public API

`tools/morse_gen.py`:

```python
MORSE = { 'A': '.-', ..., 'Z': '--..', '0':'-----', ... }  # letters + digits

def morse_units(text: str) -> list[tuple[str, int]]:
    """Expand text into a flat list of (element, units) where element is one of
    'dot','dash','gap_letter','gap_word'. Units are in dot-units."""

def morse_frames(text: str, wpm: float) -> list[dict]:
    """Return the timed button-event schedule for PyBoy. Each event is a dict:
        {'button': 'a', 'action': 'press'|'release', 'frame': <absolute frame>}
    Frames are relative to t=0 (first press). The caller maps them onto
    pyboy.button()/tick() calls."""

def wpm_to_dot_frames(wpm: float) -> int:
    """dot_seconds = 1.2/wpm; frames = max(1, round(dot_seconds*60))."""
```

`morse_frames` is the primary entry point for the emulator driver. It also
exposes `to_pyboy_events(frames_schedule)` that groups the press/release pairs
into `(hold_frames, gap_frames)` tuples suitable for a loop of
`pyboy.button('a', delay=hold); pyboy.tick(hold+gap)`.

## Emulator driver (test harness)

`tools/morse_play.py` reuses the existing PyBoy venv pattern from
`tools/screenshot.py` (same `welcome_drawn()` tile-map check to wait out the
boot ROM), then replays the generated schedule with sound on:

```python
pb = pyboy.PyBoy(rom, window="null", cgb=False, sound_emulated=True)
# ... wait for the SOS welcome screen ...
for hold, gap in to_pyboy_events(text, wpm):
    pb.button('a', delay=hold)   # press A, release after `hold` ticks
    pb.tick(hold + 1 + gap)      # advance; the release lands on the tick after hold
```

This drives the ROM's A button so the send screen's decoder can be exercised
against a known input.

Makefile targets:
- `make check-morse` — run `tools/test_morse_gen.py` (stdlib-only, no venv).
- `make morse-play TEXT="SOS" WPM=12` — drive the ROM with generated Morse.

## Validation / acceptance

1. **Unit tests** (`tools/test_morse_gen.py`, plain assert, run under the venv):
   - `wpm_to_dot_frames(12) == 6` (0.1 s * 60).
   - A single dot at any WPM yields exactly one press of `u` frames and a
     trailing gap of `u` frames.
   - Total on-time for "T" (`-`) at 12 WPM is `3*u`; total span for "SOS"
     matches the hand-computed unit count (S=5 units incl. gaps, O=6, S=5).
   - Word gap between two letters of a space-separated word is exactly 4·u more
     than the intra-letter gap.
   - Digits and unknown chars: digits map; unknown → error (no silent drop).
2. **Smoke**: run the driver against `build/morseboy1.gb` for "SOS" at 12 WPM
   with sound on, no crash, ~expected frame count elapsed.

## Files

- `tools/morse_gen.py` — generator (MORSE table, `wpm_to_dot_frames`,
  `morse_units`, `morse_frames`, `to_pyboy_events`). Stdlib-only.
- `tools/test_morse_gen.py` — unit tests (plain asserts).
- `tools/morse_play.py` — PyBoy driver that feeds the schedule into the ROM.

## Out of scope (this step)

- Decoding in the ROM (the actual feature this enables).
- Non-letter/digit characters beyond digits (punctuation can be added later).
- Real-time pacing — we drive by frames, not wall clock, so it is deterministic.
