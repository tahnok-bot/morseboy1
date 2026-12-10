# Decode screen design

The decode screen (`SCREEN_DECODE`, fourth menu item) turns the Game Boy
into a Morse receiver: the player keys Morse into the A button — the same
level-based key the keyer tone sounds — and the ROM decodes the timing
into letters and shows them on screen.

## Input model

The ROM samples A once per frame (in `dec_frame()`) and keeps
`dec_ticks`, the number of frames since A last changed state:

- while A is held, `dec_ticks` counts the element's duration;
- while A is released, it counts the gap's duration.

A state change frame resets the counter rather than counting, so a
measured duration comes in **one frame short** of the number of frames
the key was physically down/up (a 6-frame press measures as 5). All
thresholds below are chosen with that bias in mind.

## Adaptive dot unit

`dec_unit` estimates the frames-per-dot. It starts at
`DECODE_UNIT_DEF` (6 frames, ~12 WPM, matching the keyer's `TONE_UNIT`)
and is re-estimated after every element, newest sample weighted twice
and rounded up:

```
ref = element duration            (dot)
ref = element duration / 3        (dash)
dec_unit = (2*ref + dec_unit + 1) / 3, clamped to 3..16 frames
```

The rounding (the `+1`) matters: with plain integer division the estimate
can sink one step below the true unit and stay pinned there (each new
sample then maps back to the same low value), collapsing the thresholds
until intra-letter gaps look like letter gaps. The 3-frame floor keeps
the intra/letter threshold (2×) strictly above the fastest supported
intra-letter gap (16 WPM measures 4 frames or less).

## Classification (relative to the current unit `u`)

| measured | rule | action |
| --- | --- | --- |
| element on < 2 frames | noise | ignored |
| element on < 2u | dot | append `.` to the pending letter |
| element on ≥ 2u | dash | append `-` to the pending letter |
| gap off < 2u | intra-letter | pending letter keeps accumulating |
| gap off < 5u | letter gap | pending letter is decoded |
| gap off ≥ 5u | word gap | letter decoded + a space in the output |

The dot/dash and intra/letter splits sit at 2×, the letter/word split at
5× — mid-way between the standard 1×/3× element times and 3×/7× gaps.
The intra/letter threshold is 2× rather than the "classic" 1.5×
precisely because the measured durations and the unit estimate both come
in a frame short: at 1.5× the two sides would touch at 16 WPM and a
single frame of jitter would split letters.

The pending letter holds at most 4 elements (longer patterns are cut off
— no A–Z letter is longer). A letter is committed (looked up in
`MORSE[]`, unknown → `?`) in two idempotent ways:

1. **at the next press**, if the preceding gap was ≥ 2× the unit;
2. **while A is still released**, once the silence after it reaches 3×
   the unit — which lands the last letter of a message on the natural
   post-message pause, with no extra key.

## Entry shield and clearing

The A press that opened the screen (or the Start clear press) must not
be measured as an element. `decode_start()` sets `dec_ready = 0` and the
frame handler ignores A until it reads as released once; the ROM also
uses the normal KEY_DEBOUNCE for Start/B. `Start` clears the output and
re-shields; `B` returns to the menu.

## Layout (16-row LCD, rows 0–15)

| row | content |
| --- | --- |
| 1 | `morse decoder` title |
| 3–12 | decoded output, 20 columns, wrapping ticker (drops the oldest character once full) |
| 13 | `now: <pending code>  wpm <n>` — the pending letter's elements and the estimated speed (`wpm = 72 / dec_unit`, the inverse of the `dot = 1.2/wpm s` convention) |
| 14 | `A:key start:clear` |
| 15 | `B:menu` |

## Testing

`tools/morse_gen.py` generates frame-accurate A-button hold/release
events from text and WPM (docs/morse-gen-spec.md);
`tools/morse_play.py [rom] [text] [wpm] decode` feeds them into the ROM
through PyBoy and compares the on-screen tile map against the expected
text (exits non-zero on mismatch). The harness waits 60 frames of
trailing silence at the end, which is what auto-commits the last letter.
