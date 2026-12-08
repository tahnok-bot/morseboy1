# Morse decoder / trainer ("send") screen — implementation plan

Scope: add a fourth mode to the menu — a **decoder trainer**: the player
taps Morse code on `A` (the ROM plays the keyer tone while A is held), and
the ROM classifies each element as dot/dash, decodes the letter, and shows
it live on screen. This is the production counterpart to the Koch quiz
(recognition): here the player *sends* and the ROM *listens*.

Constraints (from `agents.md` / README): DMG-only, single 32 KB bank, all
code stays in `src/main.c`, verify with `make test` before done, pixel
checks via PyBoy (`docs/pixel-verification.md`).

---

## 1. Screen and navigation

- New screen id `SCREEN_SEND = 5` (keep ids stable; no renumbering).
- New menu item, label **`send`** (player-perspective name; the screen is
  the decoder, the player is the sender). `MENU_ITEMS` 3 → 4, appended
  after `level` so existing menu muscle memory (`ref`, `quiz`, `level`)
  is untouched. `draw_menu()` just gains one row (row 8) — plenty of room
  in the 20x18 grid.
- Navigation follows the existing conventions exactly:
  - Up/Down move, A opens the selected mode, B returns to the menu.
  - The A press that opens the screen must not leak into the sender
    (reuse the one-frame shielding trick the level screen uses,
    `src/main.c` "level screen" comment block).
  - B while an element/letter is in flight: silence the tone, discard the
    in-progress letter, back to menu (state resets on entry anyway).
  - The generic "A = keyer on every screen except quiz" branch gains
    `screen != SCREEN_SEND`: the send screen's state machine owns the APU
    exclusively there, exactly like the quiz screen.

## 2. Element input: turning A-holds into dots and dashes

Timing reuses the keyer's unit: `TONE_UNIT` = 6 frames ≈ 100 ms
(~12 WPM reference). Thresholds are expressed in units so they track the
keyer if the speed changes.

| Constant | Value | Meaning |
|---|---|---|
| `SEND_DASH_MIN` | `2 * TONE_UNIT` (12 f) | hold ≥ this → dash, else dot (dot ≈ 1u, dash ≈ 3u, so 2u splits cleanly) |
| `SEND_INTRA_GAP` | `3 * TONE_UNIT` (18 f) | release→press shorter than this continues the current letter |
| `SEND_LETTER_GAP` | `6 * TONE_UNIT` (36 f) | release with no press by now ends the letter and forces a decode attempt |

Rationale for two gap thresholds: a short gap means "next element of the
same letter"; once the player stops for `SEND_LETTER_GAP` we assume the
letter is done even if they resume tapping (real inter-letter gaps are
3u, but free-tempo players overshoot; the buffer-cap rule in §3 catches
the rest).

**Auto-repeat filter (the tricky part).** The DMG joypad auto-repeats a
held button with a ~9-frame cycle whose internal release phase reads as a
false release. The repo already handles this for *presses* with the
12-frame release window (`KEY_DEBOUNCE`, `start_quiet`/`b_quiet`/
`a_quiet`). The sender needs the mirror rule for *releases*:

- When A reads released, do **not** commit the element immediately. Enter
  a `GLUE` state (≈ `KEY_DEBOUNCE` frames): if A reads pressed again
  within the window, treat the whole thing as one continuous hold (false
  release; keep counting hold time as if uninterrupted).
- If the window expires with A still released, commit the element with the
  hold duration recorded *before* the false-release window opened, then
  start the gap counter.

State machine (per vsync, non-blocking — no use of blocking
`play_morse()` here):

```
IDLE ──A pressed──▶ TONING (tone_on, count hold frames)
TONING ──A released (after GLUE filter)──▶ commit dot/dash, GAP (tone_off)
GAP ──A pressed < SEND_INTRA_GAP──▶ TONING (same letter)
GAP ──timer ≥ SEND_LETTER_GAP──▶ decode buffer, back to IDLE
GAP ──buffer full (4 elements)──▶ decode immediately, IDLE
```

Element buffer: `uint8_t buf[4]` (0 = dot, 1 = dash), `uint8_t buflen`.
A–Z patterns are at most 4 elements, so 4 is the cap; hitting it force-
decodes without waiting for a gap. Four of the sixteen 4-element patterns
(`..--`, `.-.-`, `---.`, `----`) match no letter, so they land in the `?`
branch — which is exactly the mistimed-input feedback we want.

## 3. Decoding and feedback

- Decode = linear scan of the existing `MORSE[26]` table comparing the
  buffer against each code (≤ 26 memcmp-style compares — trivial cost).
- Match → the letter is **received**: append it to a running receive line
  (char array, ~20 visible chars, wraps by overwriting oldest — display
  only, RAM-reset like all other state).
- No match (impossible pattern such as `.....`) → append `?` and flash the
  element line inverted for ~30 frames (reuses the quiz's inverted-box idiom
  at small scale, no new rendering machinery).

**Trainer feedback (live, no extra keys):**

- While typing, the centre of the screen shows the **live prefix match**:
  the unique A–Z letter whose code starts with the current buffer, or `*`
  when the buffer matches nothing. This turns mistimed dots into visible
  "I broke the letter" feedback instantly.
- After a letter decodes, it appears large on the decode row and stays
  until the next letter, with the full element string shown beneath it
  (like the reference screen layout — same visual language, no new font).
- `Start` on this screen plays back the last decoded letter with the
  blocking `play_morse()` (same as the reference screen's Start), so the
  player can hear the canonical code vs. what they actually sent. Skipped
  if nothing decoded yet.

## 4. Layout sketch (20x18 grid)

```
row 1   send
row 5   - . .        ← current element buffer, centered
row 7       R        ← live prefix match (or last decoded letter), centered
row 8   -.-.         ← element string of that letter (reference-screen style)
row 10..16  received line, wrapped, oldest scrolls off
row 17  b:menu  start:play  (static hint row)
```

Drawn by one `draw_send()` function next to `draw_alphabet()`/`draw_quiz()`,
redrawn only on state changes (element committed, letter decoded), not
every frame — same dirty-flag discipline as the quiz.

## 5. Implementation order (small, testable steps)

1. **Plumbing**: `SCREEN_SEND`, menu label + `MENU_ITEMS`, open/B
   navigation, entry/exit shielding, `draw_send()` stub with header text.
   Verify: `make test`, menu still 4 items in PyBoy screenshot.
2. **Input state machine**: GLUE-filtered edges, hold/gap counters,
   buffer, thresholds. Tone follows hold exactly (existing NR50/NR52
   notes in `src/main.c` apply — no new APU code). Verify manually in
   `make web`; PyBoy: hold patterns → received line via a
   `tools/screenshot.py`-style RAM/text probe.
3. **Decode + display**: MORSE scan, prefix-match preview, receive line,
   `?` feedback, Start playback.
4. **Polish + docs**: this file gets a status block, README "Screens and
   controls" table + menu description + notes bullet (A is input on send,
   keyer branch exception), `src/main.c` file-header comment, and
   `docs/sound.md` note if timing interacts with the keyer docs.

## 6. Testing plan

- `make check` (header assertion + mGBA smoke + shell/js checks) after
  every step; ROM must stay under 32 KB (linker fails loudly if not —
  expected headroom is fine, new code is ~1–2 KB of text).
- `tools/screenshot.py`: add scenarios — send screen entered from menu,
  buffer mid-letter (`- . .` with prefix `R`), decoded letter with element
  string, receive line after several letters, `?` case (`.....` is
  unsendable as 5 elements; use `--..-` … actually any 4-buffer mismatch
  like `....-`? no — force via a no-match 4-pattern is impossible for
  A–Z, so test `?` by injecting via PyBoy RAM write the way
  `quiz_ram()` does, or skip the `?` screenshot and note it). A `?` is
  reachable by tapping an unmatched 4-element pattern such as `----`.
  Follow the palette/tile notes in `docs/pixel-verification.md`.
- `tools/test_sound.py` pattern: hold A on the send screen → tone present
  at ~500 Hz; release → silence. Element *classification* is a timing
  property hard to assert headlessly reliably; cover it with a one-off
  manual pass in `make web` (dot vs dash at the 12-frame boundary feels
  correct) and note the result in this doc.
- Edge cases to exercise manually: holding A past the repeat cycle (GLUE
  filter must not truncate a long dash), releasing exactly at
  `SEND_INTRA_GAP`, B mid-hold, Start before any decode, decode of every
  letter via scripted PyBoy taps.

## 7. Explicitly out of scope (v1)

- Digits/punctuation (MORSE table is A–Z only; extending it is a separate
  change that also affects ref/quiz).
- Spaces/words in the receive line.
- Adaptive speed / WPM setting (fixed `TONE_UNIT`, like the quiz).
- Persistence (no battery — receive line resets on power-off, consistent
  with the quiz's plain-RAM stance).