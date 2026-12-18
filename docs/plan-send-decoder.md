# Morse decoder / trainer ("send") screen — implementation plan

Scope: add a fourth mode to the menu — a **decoder trainer**: the player
taps Morse code on `A` (the ROM plays the keyer tone while A is held), and
the ROM classifies each element as dot/dash, decodes the letter, and shows
it live on screen. This is the production counterpart to the Koch quiz
(recognition): here the player *sends* and the ROM *listens*.

Constraints (from `agents.md` / README): DMG-only, single 32 KB bank, all
code stays in `src/main.c`, verify with `make test` before done, pixel
checks via PyBoy (`docs/pixel-verification.md`).

Prerequisite now in tree (PR #3, `docs/morse-gen-spec.md`):
`tools/morse_gen.py` generates frame-accurate A-button schedules at a
known WPM using standard CW proportions (dot 1u, dash 3u, intra-letter
gap 1u, inter-letter gap 3u, inter-word gap 7u; `dot_frames = round(72/wpm)`,
so 12 WPM → 1u = 6 frames, matching the ROM's `TONE_UNIT`). This both
anchors the sender's thresholds (§2) and enables headless decode tests
(§6) — the generator spec names ROM decoding as the feature it enables.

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
(~12 WPM reference, the speed `tools/morse_gen.py` defaults to).
Thresholds are expressed in units so they track the keyer if the speed
changes, and are chosen to sit **between the generator's CW values** so
headless test input decodes cleanly (§6):

| Constant | Value | Meaning |
|---|---|---|
| `SEND_DASH_MIN` | `2 * TONE_UNIT` (12 f) | hold ≥ this → dash, else dot (generator: dot 1u, dash 3u, so 2u splits cleanly) |
| `SEND_GLUE` | 4 frames (tune in Phase 1) | max false-release window from auto-repeat; must stay **below** 1u so generated intra-letter gaps (6 f at 12 WPM) are seen |
| `SEND_INTRA_MAX` | `2 * TONE_UNIT` (12 f) | release→press shorter than this continues the current letter (generator intra-gap 1u = 6 f, letter gap 3u = 18 f — 2u sits between) |
| `SEND_LETTER_GAP` | `2.5 * TONE_UNIT` (15 f) | release with no press by now ends the letter and forces a decode attempt; deliberately **below** the generator's 3u letter gap (18 f) so generated letters commit with margin, and below the 7u word gap so consecutive words can't bleed together |

Rationale: a short gap means "next element of the same letter"; once the
player stops for `SEND_LETTER_GAP` we assume the letter is done even if
they resume tapping (free-tempo players overshoot; the buffer-cap rule in
§3 catches the rest). Off-by-one at boundaries: count silence frames and
commit the letter at `SEND_LETTER_GAP`; the generator's 18f letter gaps
arrive only after that.

**Auto-repeat filter — the tricky part (Phase 1 spike).** The DMG joypad
auto-repeats a held button with a ~9-frame cycle whose internal release
phase reads as a false release (the repo handles this for *presses* with
the 12-frame `KEY_DEBOUNCE` window). The sender needs the mirror rule for
*releases* — but the window is a squeeze: it must be long enough to absorb
false releases, yet **shorter than one dot at 12 WPM (6 frames)**, or the
generator's standard 1u intra-letter gaps get swallowed and letters run
together. So:

- When A reads released, do **not** commit the element immediately. Enter
  a glue state of `SEND_GLUE` frames: if A reads pressed again within the
  window, treat it as one continuous hold (false release; keep counting
  hold time as if uninterrupted).
- If the window expires with A still released, commit the element with the
  hold duration recorded *before* the glue window opened, then start the
  gap counter.

**Phase 1 must measure first:** a tiny PyBoy probe (extending
`tools/screenshot.py`'s boot-wait pattern) that holds A for ~30 frames and
logs the raw joypad A-bit every frame, to learn the actual false-release
phase length in PyBoy (`pb.button('a', delay=…)` drives real hardware
semantics, so auto-repeat applies to generated test input too). Pick
`SEND_GLUE` between that length and 6 frames. If PyBoy's false-release
phase turns out ≥ 6 frames, revisit the approach in the spike (e.g. latching
via the joypad repeat register) rather than guessing now.

The generator gives a direct regression test for the whole chain: "S"
(`...`) at 12 WPM is three 6f presses separated by 6f gaps; if the decoder
reports S, the filter tuning is right.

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

1. **Plumbing + spike**: `SCREEN_SEND`, menu label + `MENU_ITEMS`, open/B
   navigation, entry/exit shielding, `draw_send()` stub with header text;
   plus the auto-repeat measurement probe from §2 and the `SEND_GLUE`
   decision. Verify: `make test`, menu still 4 items in PyBoy screenshot.
2. **Input state machine**: glue-filtered edges, hold/gap counters,
   buffer, thresholds. Tone follows hold exactly (existing NR50/NR52
   notes in `src/main.c` apply — no new APU code). Verify headlessly with
   the generator driver (§6), not by hand.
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
- **Generator-driven decode tests (the big win from PR #3).** Add a
  driver in the `tools/morse_play.py` pattern that feeds known Morse into
  the send screen and asserts what the ROM decoded, via a
  `tools/screenshot.py`-style RAM/text probe (like `quiz_ram()`):
  - "SOS" at 12 WPM → receive line `SOS` (exercises dot/dash at 1u/3u and
    6f/18f gaps end-to-end, including the glue window).
  - Every A–Z letter at 12 WPM, one letter per run → each decodes to
    itself (full table coverage; ~26 short runs).
  - Two letters with the generator's 3u inter-letter gap → two entries, no
    merge; word gap (7u, e.g. "KM R") → still two letters (v1 ignores
    spaces, but must not mis-merge).
  - A dash held well past the repeat cycle (`T` = `-`) → one dash, proving
    the glue filter doesn't truncate long holds.
  Wire as a test target next to `make check-morse` (e.g. `make check-send`),
  added to `make check`.
- `tools/screenshot.py`: add scenarios — send screen entered from menu,
  buffer mid-letter (`- . .` with prefix `R`), decoded letter with element
  string, receive line after several letters. Follow the
  palette/tile notes in `docs/pixel-verification.md`.
- `?` feedback: the generator only emits valid letter patterns, so drive
  the `?` path by RAM-injecting an unmatched buffer (e.g. `..--`) the way
  `quiz_ram()` pokes state, or exercise it once manually in `make web`
  (tap `dot dot dash dash`) and note the result here.
- `tools/test_sound.py` pattern: hold A on the send screen → tone present
  at ~500 Hz; release → silence.
- Edge cases to exercise manually: releasing exactly at `SEND_INTRA_MAX`,
  B mid-hold, Start before any decode, free-tempo (faster and slower than
  12 WPM) human taps in `make web` — the thresholds are unit-anchored to
  12 WPM, so note the usable tempo range in this doc's status block.

## 7. Explicitly out of scope (v1)

- Digits/punctuation (the ROM's MORSE table is A–Z only. Note
  `tools/morse_gen.py` already maps digits 0–9, so ROM-side digit support
  is a small follow-up once the table grows — that change also touches
  ref/quiz and is out of scope here).
- Spaces/words in the receive line.
- Adaptive speed / WPM setting (fixed `TONE_UNIT`, like the quiz).
- Persistence (no battery — receive line resets on power-off, consistent
  with the quiz's plain-RAM stance).