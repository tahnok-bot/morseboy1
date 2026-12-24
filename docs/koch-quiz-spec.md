# Koch-method quiz — specification

Status: **implemented** (see src/main.c).
Replaces the old quiz behavior (random A–Z letter, 4 distractors from the
full alphabet) with a progressive, Koch-method learning quiz.

## 1. The Koch method (the rules we implement)

The Koch method (Ludwig Koch, 1935 dissertation, widely used since) learns
Morse in three rules:

1. **Full speed from the start.** Letters are played at the target speed
   from the very first lesson; the speed is never increased (and never
   decreased) until the whole set is learned. Our playback already runs at
   **12 WPM** (`TONE_UNIT` = 6 frames/dot ≈ 100 ms), which is Koch's own
   ~60 chars/min. No change.
2. **Start with two very different characters**, then **add exactly one
   character at a time**. Practice always uses the *whole set learned so
   far* (constant review of everything, never separate groups).
3. **Promote at ~90% accuracy.** The next character is added only when the
   current set is copied at 90% or better. A wrong answer does not demote
   you — you keep working the same set.

This quiz is a *recognition* version of the method (play a letter, pick it
from a grid) rather than blind copying; that is the best fit for the DMG's
one-key input. Everything else follows the method.

## 2. Letter order

The letter sequence is the standard modern Koch order (G4FON / Coach Morse,
letters only). It starts with two very different sounds (K = `·−·`, M =
`−−`), mixes long and short patterns, and spreads confusable pairs
(S/H, U/V, B/V, D/U, E/I) far apart.

```
K M R S U A P T L O W I N J E F Y V G Q Z H B C D X
```

## 3. Levels

Level **N** is the set of the first N+1 letters in the order above: level 1
starts with the initial pair K and M, each level adds one letter, level 25
contains all 26.

| Level | Added | Set size | Set |
| --- | --- | --- | --- |
| 1   | — (K M) | 2  | K M |
| 2   | R | 3  | K M R |
| 3   | S | 4  | K M R S |
| 4   | U | 5  | K M R S U |
| 5   | A | 6  | K M R S U A |
| 6   | P | 7  | K M R S U A P |
| 7   | T | 8  | K M R S U A P T |
| 8   | L | 9  | K M R S U A P T L |
| 9   | O | 10 | K M R S U A P T L O |
| 10  | W | 11 | K M R S U A P T L O W |
| 11  | I | 12 | K M R S U A P T L O W I |
| 12  | N | 13 | K M R S U A P T L O W I N |
| 13  | J | 14 | K M R S U A P T L O W I N J |
| 14  | E | 15 | K M R S U A P T L O W I N J E |
| 15  | F | 16 | K M R S U A P T L O W I N J E F |
| 16  | Y | 17 | K M R S U A P T L O W I N J E F Y |
| 17  | V | 18 | K M R S U A P T L O W I N J E F Y V |
| 18  | G | 19 | K M R S U A P T L O W I N J E F Y V G |
| 19  | Q | 20 | K M R S U A P T L O W I N J E F Y V G Q |
| 20  | Z | 21 | K M R S U A P T L O W I N J E F Y V G Q Z |
| 21  | H | 22 | K M R S U A P T L O W I N J E F Y V G Q Z H |
| 22  | B | 23 | K M R S U A P T L O W I N J E F Y V G Q Z H B |
| 23  | C | 24 | K M R S U A P T L O W I N J E F Y V G Q Z H B C |
| 24  | D | 25 | K M R S U A P T L O W I N J E F Y V G Q Z H B C D |
| 25  | X | 26 | … full A–Z |

There is no level 26: once all 26 letters are in, the quiz continues as
endless practice on the full alphabet (see 5.4).

## 4. Question generation

- The question letter is picked **uniformly at random from the current
  level's set** (GBDK's built-in 16-bit LCG, `rand()` from `<rand.h>`;
  the high byte of the state, drawn modulo the set size).
- The grid offers **only letters from the current set**:
  - set size ≥ 4: the answer plus 3 distractors from the set (existing
    2×2 layout, answer position rotated as today);
  - set size 3 (level 2): three options in one row;
  - set size 2 (level 1): two options in one row.
- The option order is shuffled for **every** size (the answer-first pool
  is rotated by a random offset before it is laid out), so the answer is
  never in a fixed slot. In particular the small sets' rows no longer sit
  in answer-first order, which used to let the row layout itself reveal
  the answer (a level-1 row read "K M" or "M K": the first letter was
  always the played one).
- Unknown letters never appear on screen. (Consequence: a player who
  recognizes any letter in a small set can eliminate it as a distractor —
  intended, that is the recognition training.)

Open question (Q2): alternative is to always fill 4 slots and pad with
unknown letters; the recommendation above keeps the Koch "only learned
letters" principle.

## 5. Progression

### 5.1 Promotion rule

Per level, keep a **rolling window of the last 10 answers** (correct/total,
reset when the level changes). After each **correct** answer, if the window
is full and ≥ 9 of the last 10 are correct (90%), the level is raised by 1
immediately (after the feedback box). The check runs only on correct
answers, so a wrong 10th answer simply holds the window open for the next
correct one.

- No demotion. A wrong answer only delays promotion (it enters the window).
- At most one level is gained per answer.

### 5.2 Level-up feedback

When promotion is triggered by a correct answer, the feedback box (existing
~2.5 s inverted box) shows `LEVEL UP: ADD R` (the added letter) instead of
`CORRECT`. The next question is then drawn from the new, larger set — its
Morse playback (the tone) is the cue that the new question is up, as today.

### 5.3 First question of a level

Nothing special: uniform random from the (new) set.

Optional enhancement, default OFF (Q3): while a level's window has fewer
than 10 answers, draw the *newest* letter with 2× weight so it is seen more
often early in the level (a practice some Koch trainers use).

### 5.4 End of the alphabet

When promotion into level 25 would add the last letter (X), show
`ALL 26 LEARNED` once in the feedback box (one-shot flag), then continue
endless practice on the full set with normal CORRECT/WRONG boxes. No further
level display change.

## 6. Speed and timing

- Playback speed stays at 12 WPM (`TONE_UNIT` = 6). Per Koch rule 1 the
  speed is fixed for the whole learning phase; raising the speed after all
  26 letters is a possible follow-up, **out of scope** here.
- The ~2.5 s feedback pause between questions acts as a natural
  Farnsworth-style word gap (character rate 12 WPM, overall rate much
  slower). No timing changes — but an A press skips the feedback box
  early, so the pause is a default rather than a forced wait; the next
  letter plays at once.

## 7. Screens and controls

### 7.1 Quiz screen (modified)

```
row 1:   lv 3  score 7/9        (level + session score, ≤ 20 cols)
row 2:   new S                  (most recently added letter; level 1: "new KM")
row 6:   option grid            2×2 for set ≥ 4; one row for set 2–3
rows 7–9: feedback box         CORRECT / WRONG, IT WAS X / LEVEL UP: ADD X
row 14:  A:pick B:menu
row 15:  start:replay
```

- Row 1 replaces the current `score C/T` line; the session score (correct /
  questions seen, all levels) is unchanged in meaning.
- Row 2 shows the level's newest letter only (the full set is browsable on
  the level screen). Open question Q4 if a fuller readout is wanted.
- Grid: for set sizes 2 and 3 the options sit in a single centered row
  (2 options: columns 8/11 — three apart, so the " mark left of a letter
  never overlaps the other; 3 options: columns 7/10/13); Left/Right moves
  within the row (wrap), Up/Down is ignored. For set size ≥ 4 the existing
  2×2 grid and its movement logic are unchanged.
- During the feedback box, A skips it (next question at once); the
  confirm press that raised the box is absorbed by the A debounce, so
  only a fresh press skips.
- Start replay, B to menu, A-press shield on entry: all unchanged. (The
  A-hold keyer tone lives only on the send screen now, so the quiz stays
  silent while A is held.)

### 7.2 Level screen (new, third menu item)

The menu gains a third item `level` (list: `ref`, `quiz`, `level`), a
screen modeled on the reference screen:

```
row 4:   start level
row 6:   lv 3
rows 7+: set K M R S …   (the set for that level, wrapped to fit)
row 15:  A:start B:menu
```

- Left/Right change the level 1..25 (hold to repeat, like the reference
  screen); the choice is remembered when returning via B.
- A starts the quiz at that level.
- The `quiz` menu item also starts at the selected level (default 1 at
  boot). The selection is plain RAM: it resets to 1 on power-off.

This is the resume mechanism (see 8): since the ROM has no MBC and no
battery/flash, no progress can be saved — the player re-selects where they
left off, and the level screen doubles as a letter-set reference.

## 8. Persistence

**None, by hardware constraint.** The 32 KB ROM has no MBC, so no battery
RAM or flash. All quiz state (level, window, score) is volatile and resets
on power-off. The starting level is chosen via the level screen each
session (default 1). This is deliberate scope; a save-capable variant would
require a different ROM design (e.g. 32 KB flash MBC) and is out of scope.

## 9. State and implementation notes

New/changed C state in `src/main.c` (single file, as today):

```c
static const uint8_t KOCH[26];   /* the letter order of section 2 */
static uint8_t quiz_level;       /* 1..25, start level at boot */
static uint8_t quiz_window[10];  /* rolling 10 answers, 1 = correct */
static uint8_t quiz_wcount;      /* answers in the window, ≤ 10 */
static uint8_t quiz_wcorrect;    /* correct count in the window */
static uint8_t quiz_all26;       /* "ALL 26 LEARNED" already shown */
static uint8_t start_level;      /* level-screen selection, 1..25 */
```

- `quiz_new_question()` picks the answer from `KOCH[0..set_size)`.
- Distractor pool becomes the current set (instead of A–Z); for set size ≥
  4 the existing rotate-the-answer logic applies to the 4 chosen options.
- Promotion check runs in the quiz state machine when a correct answer
  lands and `quiz_level < 25`.
- Feedback box message chosen per answer: wrong → `WRONG, IT WAS X`;
  correct + promote → `LEVEL UP: ADD Y`; correct + final-letter promote →
  `ALL 26 LEARNED` (one time); else → `CORRECT`.
- Level screen reuses the reference screen's hold-repeat counters pattern.
- Existing `make test` / `make check` gates apply; no build changes.

## 10. Verification

- `make test` (mGBA headless 2 s) and `make check` pass.
- `make screenshot` gains captures: quiz at level 1 (2 options), level 2
  (3 options), level 4+ (4 options), the `LEVEL UP: ADD X` box, the
  `ALL 26 LEARNED` box, and the level screen at a mid level. Update the
  screenshot list in `docs/pixel-verification.md`.
- `README.md` "Screens and controls" updated (new menu item, level rows,
  progression note); this doc linked from the README doc table.

## 11. Out of scope

- Numerals and punctuation (letters only).
- Changing playback speed; Farnsworth spacing as a separate control.
- Any persisted progress (no hardware for it).
- Koch's original "unseen character, mark it, then reveal it" drills; the
  4-way recognition grid is this ROM's approximation.
- Blind-copy input (the DMG quiz has no letter entry).

## 12. Open questions (all resolved when the spec was implemented)

1. **Letter order**: G4FON letters-only order (section 2) — chosen, over
   the older "standard" order E T A N I M S O U R … and Koch's 1935
   dissertation order.
2. **Small-set grids**: show only known letters (1–3 options) — chosen,
   over always 4 options padded with unknown letters.
3. **Weight the newest letter** 2× within a fresh level — left OFF; the
   quiz draws uniformly from the set.
4. **Row-2 readout**: `new S` (newest letter only) — chosen, over trying
   to fit the whole set (does not fit past ~9 letters).
5. **Promotion threshold**: 9 of last 10 (classical 90%) — chosen, over a
   10-of-10 streak (purist 100%) or 8 of last 10.
6. **Starting level UX**: level screen as third menu item — chosen, over
   always starting at level 1 or several preset menu entries.
