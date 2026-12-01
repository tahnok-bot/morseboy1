# morseboy1

A tiny **Game Boy (DMG)** starter project: single-bank 32 KB ROM, written in
**C** with [GBDK-2020](https://github.com/gbdk-2020/gbdk-2020) (v4.5.0),
smoke-tested with [mGBA headless](https://mgba.io/) natively and in the
browser via [mGBA WASM](https://github.com/thenick775/mgba/tree/feature/wasm).

The ROM targets DMG only (CGB flag `$00` in the header, no CGB/palette code).
The start screen shows `s o s` with the Morse code `... --- ...` beneath it,
drawn with GBDK's built-in 8x8 console font. Holding the A button sounds a
~500 Hz square-wave Morse keyer tone on every screen except the quiz (there
A answers questions); the tone lasts exactly as long as A is held
(see [Sound](docs/sound.md)).

Start opens a menu listing the two modes — `ref` (A..Z Morse reference)
and `quiz` (the "listen quiz" mode: the ROM plays a random letter's Morse
code and you pick it from four on-screen letters; the score of correct
answers over questions seen is shown at the top).
Up/Down moves the `>` marker, A opens the selected mode, and B goes back
from a mode to the menu. The start screen is the welcome screen, like in
old games: it shows once at boot and there is no back from the menu to it
(see [Screens and controls](#screens-and-controls)).

## Quick start

Prereqs (all installed on this machine):

- **GBDK-2020 4.5.0** at `~/gbdk-2020` (override with `GBDK_ROOT=/path`)
- `make`
- `node` (v18+), for the web emulator
- `tools/mgba-headless` (prebuilt mGBA headless binary, already in `tools/`)
- Python 3 venv for pixel checks: `make venv` (installs PyBoy + Pillow)

```sh
make            # build -> build/morseboy1.gb
make test       # run the ROM 2 s in mGBA headless (exit 124 = ran fine)
make check      # header assertion + smoke test + shell/js checks
make screenshot # PyBoy headless pixel capture -> screenshots/morseboy1_*.png
make web        # build + serve the mGBA WASM web emulator on :8080
make clean      # remove build/
```

Open **http://localhost:8080** after `make web`.
Keys: `Z`/`X` = B/A, `Enter` = Start, `Shift` = Select, arrows = d-pad, `P` = pause.

## Screens and controls

| Screen | Shows | Keys |
| --- | --- | --- |
| Start | `s o s` with `... --- ...` | `Start` → menu |
| Menu | list of `ref` / `quiz`; `>` marks the selection (starts on `ref`) | `Up`/`Down` move, `A` opens the selected mode, `B` does nothing (the welcome screen is one-way) |
| Reference | one letter A..Z with its Morse code, `n/26` counter | `Left`/`Right` cycle (hold to repeat), `B` → menu |
| Quiz | `score C/T` (correct/seen), a 2x2 grid of four letters, `>` marks the selection | on entry and after each answer a random letter's Morse code is played; `Left`/`Right`/`Up`/`Down` move the selection, `A` answers, `Start` replays the current letter, `B` → menu |

Notes:

- The start screen is the welcome/launch screen (old-game style): shown
  once at boot, entered via `Start` into the menu, with no back navigation
  from the menu.
- Holding `A` sounds the Morse keyer tone on every screen except the
  quiz (there A is the answer key); on the menu a fresh press of `A`
  also opens the selected mode.
- The menu selection is remembered when you return via `B` (and the
  reference screen keeps its letter).
- Navigation presses of Start/B/A are debounced against the DMG joypad's
  auto-repeat (12-frame release window), the same as the original Start
  handling.
- The quiz holds the result up for ~2.5 s after each pick: an inverted
  box reading `CORRECT` when it is right, or `WRONG, IT WAS X` when it
  is wrong, then the next letter is played. The quiz is opened with an A
  press, which is deliberately not counted as the answer to the first
  question.

## Layout

```
src/main.c            the whole ROM (palette, font init, text, vsync loop)
tools/mgba-headless   prebuilt mGBA headless smoke-test binary
tools/fix_header.py   post-link DMG header completion (logo/title/checksums)
tools/check_header.py strict DMG header validation (make check)
tools/screenshot.py   headless PyBoy pixel capture -> screenshots/morseboy1_*.png
tools/test_sound.py   headless PyBoy audio check (silence/tone/frequency)
web/server.mjs        zero-dep dev server (COOP/COEP for mGBA-wasm threads)
web/index.html        browser UI wrapping the mGBA WASM core
build/                build/morseboy1.gb   (final 32 KB ROM)
```

## Documentation

Deeper details live in [docs/](docs/):

| Doc | Contents |
| --- | --- |
| [docs/build-pipeline.md](docs/build-pipeline.md) | lcc build, post-link header completion, DMG/runtime notes, ROM map and cartridge header |
| [docs/pixel-verification.md](docs/pixel-verification.md) | PyBoy screenshot workflow, screenshot list, palette order, 16-byte tile format |
| [docs/sound.md](docs/sound.md) | APU Morse keyer implementation and headless audio checks |
| [docs/web-emulator.md](docs/web-emulator.md) | mGBA WASM page, COOP/COEP requirement, dev server, phone controls |
| [docs/extending.md](docs/extending.md) | adding source files, MBC banks, sprites, tiles, audio |
