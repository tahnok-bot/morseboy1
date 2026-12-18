#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""
screenshot.py — render the ROM headlessly with PyBoy and save one PNG per
screen, driving the real UI with joypad input.

Usage:
  uv run python tools/screenshot.py [rom.gb] [out_dir]

Defaults: build/morseboy1.gb -> screenshots/
Outputs (names prefixed with the ROM stem, e.g. morseboy1):
  _welcome.png       splash launch screen (pixel-art radio + title), as
                     drawn by the ROM at start
  _menu.png          main menu (Start from welcome), items ref/quiz/level/send
  _quiz_l1.png       Koch quiz, level 1: "lv 1", "new KM", two options
  _quiz_l2.png       Koch quiz, level 2: three options in one row
  _quiz_l4.png       Koch quiz, level 4: the 2x2 grid (four options)
  _quiz_levelup.png  feedback box reading "LEVEL UP: ADD X" (a promotion)
  _quiz_all26.png    feedback box reading "ALL 26 LEARNED" (one-shot)
  _quiz_correct.png  feedback box reading "CORRECT" (a right answer)
  _quiz_wrong.png    feedback box reading "WRONG, IT WAS X" (a miss)
  _level_12.png      level screen at a mid level (12)
  _ref_a.png         reference screen, letter A (menu -> ref, A; letter A
                     only for now — left/right cycling exists but is not
                     exercised)
  _send_sos.png      send screen (decoder trainer) after keying "SOS" with
                     generated Morse on A: element row cleared, last letter
                     S with its code under it, received line "SOS"
  _send_error.png    send screen mid-'?' flash: four dashes with no exact
                     match overflow the element buffer and force-decode to
                     '?'; the failed string "- - - -" flashes on the element
                     row in the inverted font. The script also asserts the
                     row below stays empty during and after the flash
                     (regression: GBDK's puts() parks the cursor at the next
                     line, so the flash's trailing padding space used to
                     leave a stray solid-black tile at the left edge)

The quiz is the Koch-method quiz (docs/koch-quiz-spec.md): questions are
drawn from the level's letter set, and 9 of the last 10 right promotes a
level (the box then reads "LEVEL UP: ADD X", or "ALL 26 LEARNED" once,
when the last letter X completes the alphabet). The captures are driven
by reading the ROM's quiz state out of WRAM (addresses from the lcc
-debug map file, must stay in sync with src/main.c), so the script
always picks the correct option — or a deliberate miss — instead of
guessing.

The quiz questions themselves are random: the ROM seeds its RNG from the
timer, so the posed letters shift with any change to boot timing,
script constants or PyBoy version. To keep the captures deterministic,
the script overwrites each question's WRAM state with fixed letters
before capturing it (pin_question()) and lets the ROM's own d-pad
redraw paint them — the shipped ROM stays untouched and still plays a
different sequence on every boot.

Timing notes:
  - PyBoy 2.x runs its built-in boot ROM first (~80 frames, a "PyBoy"
    logo); the cartridge starts when it ends and draws the splash
    screen. The welcome screen is therefore detected via the tile map
    (the radio art's first tile id and the title's first glyph; see
    welcome_drawn()) rather than a fixed frame count.
  - A/Start/B action presses are debounced in the ROM (KEY_DEBOUNCE in
    src/main.c: the button must read as released for 12 frames before a
    press edge is accepted), so every tap below waits that window out
    after releasing.
  - An answered question shows the feedback box for FEEDBACK_FRAMES,
    then plays the next letter (up to ~84 frames for a four-element
    letter at 12 WPM). next_question() waits out both before any further
    input, so no tap is ever delivered while the ROM's main loop is
    blocked in play_morse() (a missed frame there would be sampled as a
    spurious press edge afterwards).
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyboy
from morse_gen import to_pyboy_events

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")
OUT_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("screenshots")
STEM = ROM_PATH.stem

# Must stay in sync with src/main.c.
KEY_DEBOUNCE = 12
FEEDBACK_FRAMES = 150  # quiz feedback box, QUIZ_FEEDBACK_FRAMES
PLAYBACK_FRAMES = 100  # safe upper bound for play_morse() (worst case 84)

# Splash screen, as drawn by the ROM at start (draw_splash() in
# src/main.c; must stay in sync). The radio art (10x7 tiles) is blitted
# to tile base 0x66 and its tile map written at tile-map (5,2); the
# title "morseboy1" sits on row 10, its first glyph 'm' being tile
# 0x4D in the console font (base 0x00: 'm' - 0x20).
SPLASH_TILEMAP = 0x9800
SPLASH_TILE_BASE = 0x66
SPLASH_TITLE_TILE = 0x4D  # 'm' in the console font

# Upper bound for boot-rom wait, so a ROM change cannot hang the script.
BOOT_WAIT_LIMIT = 300

# DMG shade order, matching the ROM's BGP mapping: palette index 0 is the
# brightest shade (DMG_WHITE = 0) and index 3 the darkest (DMG_BLACK = 3),
# so frames show a bright background with dark glyphs, as on real hardware.
PALETTE = (0xFFFFFF, 0x999999, 0x333333, 0x000000)

# Base tile of the recoloured white-on-black feedback font: the 2nd
# font_load(font_ibm), loaded lazily at the first quiz start (the 1st —
# the console font — sits at base 0x00, and the 102-tile IBM font
# advances the base by 0x66). Must stay in sync with src/main.c.
INV_FONT_BASE = 0x66

# WRAM addresses of the ROM's quiz state (lcc -debug map file; must stay in
# sync with src/main.c). quiz_state: 0 = waiting for a pick, 1 = feedback.
ADDR_QUIZ_LEVEL = 0xC13D
ADDR_QUIZ_ANSWER = 0xC141
ADDR_QUIZ_OPTS = 0xC0B1
ADDR_QUIZ_SEL = 0xC142
ADDR_QUIZ_STATE = 0xC144
ADDR_START_LEVEL = 0xC149

# WRAM address of the send screen's state: the SendState struct in
# src/main.c (lcc -debug map file; must stay in sync with src/main.c).
# Layout: state, hold, glue, gap, buf[4], buflen, fresh, flash, last,
# rx[61]. rx is the received line (NUL-terminated); state: 0 = idle,
# 1 = toning, 2 = glue, 3 = gap.
ADDR_SEND = 0xC0D3
ADDR_SEND_RX = 0xC0DF  # send.rx offset: 12 bytes into the struct

# Fixed letters pinned for the quiz captures, as A..Z indices in the KOCH
# order of src/main.c: level N shows the first N+1 letters (K M R S U ...).
# Every pin is valid for the level the script is on at its call site —
# the answer must come from the level's set and be among the options, or
# the ROM's judging and this script's answer logic diverge.
PIN_LEVEL1 = (10, [10, 12])         # K among K M   (level 1)
PIN_WRONG = (12, [12, 10])          # M among M K   (level 1, a miss)
PIN_LEVELUP = (10, [10, 12])        # K among K M   (level 1, promotion)
PIN_LEVEL2 = (17, [10, 12, 17])     # R among K M R (level 2)
PIN_LEVEL4 = (17, [10, 12, 17, 18]) # R among K M R S (level 4, 2x2 grid)
PIN_ALL26 = (0, [0, 1, 2, 3])       # A among A B C D (level 24: all but X)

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
    """The splash is up once the ROM has blitted the radio: the tile-map
    entry at (5,2) is the radio's first tile (0x66) and the title's 'm'
    (0x4D) sits at (5,10). Neither byte value can be left behind by the
    boot ROM's logo animation."""
    tm = SPLASH_TILEMAP
    return (mem[tm + 2 * 32 + 5] == SPLASH_TILE_BASE
            and mem[tm + 10 * 32 + 5] == SPLASH_TITLE_TILE)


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


def send_row_text(row):
    """Decode a tile-map row drawn with the inverted font (the send screen's
    '?' flash); '' when the row holds no tiles."""
    r = [mem[0x9800 + row * 32 + c] for c in range(20)]
    nz = [c for c in range(20) if r[c] != 0]
    if not nz:
        return ""
    # inv font: tile = INV_FONT_BASE + (char - 0x20)
    return "".join(chr(r[c] - INV_FONT_BASE + 0x20) for c in range(min(nz), max(nz) + 1))


def quiz_ram():
    """The quiz state out of WRAM: level, answer letter, on-screen options."""
    return {
        "level": mem[ADDR_QUIZ_LEVEL],
        "answer": mem[ADDR_QUIZ_ANSWER],
        "opts": [mem[ADDR_QUIZ_OPTS + i] for i in range(4)],
        "start_level": mem[ADDR_START_LEVEL],
    }


def answer_slot(q):
    """Index of the answering letter among the options on screen (at most
    four: the 2x2 grid caps the visible options)."""
    for i in range(min(q["level"] + 1, 4)):
        if q["opts"][i] == q["answer"]:
            return i
    raise RuntimeError(f"answer {q['answer']} not among options {q['opts']}")


def move_selection(target, size):
    """Move the quiz selection from slot 0 to `target` (the ROM resets the
    selection to 0 on every question)."""
    if size >= 4:  # 2x2 grid: 0 1 / 2 3
        if target == 1:
            tap("right")
        elif target == 2:
            tap("down")
        elif target == 3:
            tap("right")
            tap("down")
    else:  # one-row grid: 0 1 [2], left wraps around
        if target == 1:
            tap("right")
        elif target == 2:
            tap("left")


def answer_question(correct):
    """Answer the current question right (or deliberately wrong). Returns
    the decoded feedback box text; the box is still on screen."""
    q = quiz_ram()
    size = q["level"] + 1
    slot = answer_slot(q)
    target = slot if correct else (slot + 1) % size
    if os.environ.get("SHOT_VERBOSE"):
        print(f"  [ans] lv={q['level']} ans={chr(65+q['answer'])} "
              f"opts={''.join(chr(65+o) for o in q['opts'][:size])} "
              f"slot={slot} target={target} state={mem[ADDR_QUIZ_STATE]}")
    move_selection(target, size)
    tap("a")
    tick(60)  # the box is drawn on the answering frame, up 150
    text = decode_feedback()
    if os.environ.get("SHOT_VERBOSE"):
        print(f"  [box] state={mem[ADDR_QUIZ_STATE]} text={text!r}")
    return text


def next_question():
    """Wait out the rest of the feedback box and the next letter's
    playback, so further input lands on a live main loop."""
    tick(FEEDBACK_FRAMES + PLAYBACK_FRAMES)


def pin_question(answer, opts):
    """Overwrite the current question in WRAM with fixed letters and force
    a redraw, so the capture shows the same letters in every environment.
    Call it while the main loop is live (state QUIZ_ANSWER, playback done)
    and before answering, so the ROM's judging reads the pinned state."""
    mem[ADDR_QUIZ_ANSWER] = answer
    for i, o in enumerate(opts):
        mem[ADDR_QUIZ_OPTS + i] = o
    mem[ADDR_QUIZ_SEL] = 0
    # Any d-pad move redraws the whole grid from quiz_opts/quiz_sel; right
    # then left returns the selection to slot 0 (an XOR toggle on the 2x2
    # grid, wrap-around on one row) and leaves the redrawn grid on screen.
    tap("right")
    tap("left")


def expect(text, want, label):
    if not text.startswith(want):
        print(f"{label}: unexpected feedback {text!r} (want prefix {want!r})",
              file=sys.stderr)
        sys.exit(1)


def key_morse(text, wpm=12.0):
    """Key `text` into the send screen as generated Morse on A: each element
    is an A hold, each boundary the standard gap (same driver loop as
    tools/morse_play.py). The ROM's letter-gap timer (SEND_LETTER_GAP, below
    the generator's 18-frame letter gap at 12 WPM) commits each letter with
    frames to spare, so no extra settling is needed between letters."""
    for hold, gap in to_pyboy_events(text, wpm):
        pb.button("a", delay=hold)
        tick(hold + 1 + gap)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Welcome (SOS) — wait out PyBoy's built-in boot ROM (logo frames),
    # then tick one more frame so the ROM's own drawing is what gets rendered.
    for _ in range(BOOT_WAIT_LIMIT):
        tick(1)
        if welcome_drawn():
            break
    else:
        print(f"splash screen not drawn within {BOOT_WAIT_LIMIT} frames", file=sys.stderr)
        sys.exit(1)
    tick(1)
    save("welcome")

    # 2. Menu — Start opens it from the welcome screen (items: ref/quiz/level).
    tap("start")
    save("menu")

    # 3. Koch quiz at the default start level (1): two options in one row.
    # The menu selection moves down to "quiz", A opens the quiz.
    tap("down")
    tap("a")
    tick(200)  # let question 1's letter finish playing
    pin_question(*PIN_LEVEL1)
    save("quiz_l1")

    # 4. Plain CORRECT box: answer question 1 right (pinned to K among
    # K M, so the grid behind the box is fixed too).
    text = answer_question(True)
    expect(text, "CORRECT", "quiz_correct")
    save("quiz_correct")
    next_question()

    # 5. Seven more right answers (Q2-Q8; the window holds 8 right so far).
    for _ in range(7):
        text = answer_question(True)
        expect(text, "CORRECT", "run-up")
        next_question()

    # 6. WRONG box: a deliberate miss on question 9 (pinned to M, so the
    # box reads "WRONG, IT WAS M" and the grid shows M K).
    pin_question(*PIN_WRONG)
    text = answer_question(False)
    expect(text, "WRONG, IT WAS", "quiz_wrong")
    save("quiz_wrong")
    next_question()

    # 7. LEVEL UP box: question 10 is right, the window holds 9 of 10, so the
    # promotion fires and the box reads "LEVEL UP: ADD R" (level 2 adds R).
    pin_question(*PIN_LEVELUP)
    text = answer_question(True)
    expect(text, "LEVEL UP: ADD R", "quiz_levelup")
    save("quiz_levelup")
    next_question()

    # 8. Level 2 quiz: three options in one row (the new question's set is
    # K M R); pinned to R so the row reads K M R.
    pin_question(*PIN_LEVEL2)
    save("quiz_l2")

    # 9. Level screen: B to the menu (selection stays on "quiz"), down to
    # "level", A opens it. The remembered level is 1; right x3 -> level 4,
    # A starts the quiz there (set K M R S U, 2x2 grid).
    tap("b")
    tap("down")
    tap("a")
    tick(20)
    for _ in range(3):
        tap("right")
    tick(20)
    tap("a")
    tick(200)
    pin_question(*PIN_LEVEL4)
    save("quiz_l4")
    next_question()

    # 10. Level screen at a mid level: B to the menu (selection stays on
    # "level"), A re-opens it at the remembered level 4, right x8 -> level 12.
    tap("b")
    tap("a")
    tick(20)
    for _ in range(8):
        tap("right")
    tick(20)
    save("level_12")

    # 11. ALL 26 LEARNED box: right x12 -> level 24, A starts the quiz there;
    # ten right answers promote into level 25, which adds the last letter X.
    for _ in range(12):
        tap("right")
    tick(20)
    tap("a")
    tick(200)
    for _ in range(9):
        text = answer_question(True)
        expect(text, "CORRECT", "all26 run-up")
        next_question()
    pin_question(*PIN_ALL26)
    text = answer_question(True)
    expect(text, "ALL 26 LEARNED", "quiz_all26")
    save("quiz_all26")
    next_question()

    # 12. Reference, letter A — B back to the menu (selection stays on
    # "level"), up x2 to "ref", A. The letter index is 0 (A) at this point and
    # left/right are never pressed, so the screen stays on A.
    tap("b")
    tap("up")
    tap("up")
    tap("a")
    save("ref_a")

    # 13. Send screen — B back to the menu (selection stays on "ref"),
    # down x3 to "send", A opens the decoder trainer. Key "SOS" with
    # generated Morse; the last letter S stays on the decode row with its
    # code, and the received line reads "SOS".
    tap("b")
    for _ in range(3):
        tap("down")
    tap("a")
    tick(20)  # past the entry-frame shield
    key_morse("SOS")
    tick(30)  # let the trailing letter-gap decode settle
    save("send_sos")

    # 14. Send '?' error flash. Four dashes with intra-element gaps: no
    # exact match exists for "----", so the full buffer force-decodes to '?'
    # (SEND_BUF_MAX) and send_draw_flash() paints the failed string on row 5
    # in the inverted font. Capture mid-flash, then check the stray-tile
    # regression: row 6 (directly below) must stay empty during the flash
    # and after it expires.
    DASH = 12   # SEND_DASH_MIN = 2 * TONE_UNIT
    INTRA = 6   # one TONE_UNIT of silence between elements of a letter
    for _ in range(4):
        pb.button("a", delay=DASH)
        tick(DASH + 1 + INTRA)
    tick(8)  # the force-decode fired ~5 frames after the last release
    line = send_row_text(5)
    expect(line, " - - - - ", "send_error flash line")
    row6 = [mem[0x9800 + 6 * 32 + c] for c in range(20)]
    if any(row6):
        print(f"send_error: stray tile(s) on row 6 during flash: {row6}",
              file=sys.stderr)
        sys.exit(1)
    save("send_error")
    tick(40)  # SEND_FLASH = 30: the flash has expired and row 5 cleared
    line = send_row_text(5)
    row6 = [mem[0x9800 + 6 * 32 + c] for c in range(20)]
    if line or any(row6):
        print(f"send_error: tile(s) left after flash expiry: "
              f"row5={line!r} row6={row6}", file=sys.stderr)
        sys.exit(1)



if __name__ == "__main__":
    main()