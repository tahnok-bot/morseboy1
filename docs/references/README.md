# Reference material

Vendored third-party reference documentation, kept for offline/agent lookup.
Upstream sources remain authoritative — refresh from them when needed.

## Pan Docs (Game Boy hardware reference)

`pandocs/` is a snapshot of [Pan Docs](https://gbdev.io/pandocs/) — the
community reference for Game Boy / Game Boy Color hardware (memory map, CPU
instruction set, I/O registers, PPU, audio, interrupts, MBCs, cartridge
header, boot ROM behavior). It is the standard homebrew reference and the
complement to our own notes in `docs/` (sound.md, build-pipeline.md, ...).

- **Source:** https://github.com/gbdev/pandocs (Markdown sources of
  gbdev.io/pandocs)
- **Snapshot:** commit `728441ad545534989550d3f6c39782af43800b3b`
  (2026-12-13), taken 2026-12-14
- **License:** CC0-1.0 (public domain) — see `pandocs/LICENSE`. Vendoring and
  modification are unrestricted.
- **What's included:** the 76 Markdown pages (`pandocs/*.md`) plus the
  diagrams they reference (`pandocs/imgs/`). Build tooling, web theme, fonts,
  and the `historical/` archive (1995–2008 revisions of GAMEBOY.TXT) are
  intentionally omitted.
- **What's not included / alternatives:** the official single-file PDF
  (human-friendly, same content) at
  https://gbdev.io/pandocs/pandocs.pdf — not vendored (8.4 MB binary).

### Usage notes

- Grep it like any source: `rg -i "NR50|LCDC|OAM DMA" docs/references/pandocs`
- DMG-only project: the CGB-only sections (`CGB_Registers.md`, palette code,
  double speed, etc.) are out of scope per `agents.md` rule 1, but the pages
  still explain DMG behavior alongside them.
- For C/GBDK-specific questions (APIs, banking, `png2asset`), the GBDK-2020
  docs at https://gbdk.org/docs/api/ are the right reference; they are not
  vendored (toolchain docs are GPL-ish, link only).

### Refreshing

```sh
git clone --depth 1 https://github.com/gbdev/pandocs.git /tmp/pandocs
rm -rf docs/references/pandocs/*.md docs/references/pandocs/imgs
cp /tmp/pandocs/src/*.md docs/references/pandocs/
cp -r /tmp/pandocs/src/imgs docs/references/pandocs/imgs
```

Then update the commit line above and `pandocs/LICENSE` from the fresh clone.
