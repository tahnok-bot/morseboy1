# morseboy1 — technical docs

The [README](../README.md) covers the quick start, screens and controls.
This folder holds the deeper details.

| Doc | Contents |
| --- | --- |
| [koch-quiz-spec.md](koch-quiz-spec.md) | Koch learning quiz: letter order, question generation, promotion window, level screen, screens and controls |
| [build-pipeline.md](build-pipeline.md) | lcc build step, post-link header completion, DMG/runtime notes, ROM map and cartridge header layout |
| [pixel-verification.md](pixel-verification.md) | PyBoy screenshot workflow, screenshot list, DMG palette order, verified 16-byte tile format |
| [sound.md](sound.md) | APU Morse keyer implementation (NR12–NR14, NR50–NR52) and headless audio checks |
| [web-emulator.md](web-emulator.md) | mGBA WASM page, COOP/COEP requirement, dev server, phone controls |
| [extending.md](extending.md) | adding source files, MBC banks, sprites, tiles, audio |

`research/` holds earlier toolchain research notes (from the pre-GBDK
RGBDS era); `plan-toolchain-upgrade.md` is the associated plan.
