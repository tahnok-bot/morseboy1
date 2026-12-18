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
- For C/GBDK-specific questions (APIs, banking, `png2asset`), see the
  vendored GBDK-2020 docs below (`gbdk/`); the generated API reference is
  not vendored — use https://gbdk.org/docs/api/ or grep the installed
  headers (`$GBDK_ROOT/include`, default `~/gbdk-2020`).

### Refreshing

```sh
git clone --depth 1 https://github.com/gbdev/pandocs.git /tmp/pandocs
rm -rf docs/references/pandocs/*.md docs/references/pandocs/imgs
cp /tmp/pandocs/src/*.md docs/references/pandocs/
cp -r /tmp/pandocs/src/imgs docs/references/pandocs/imgs
```

Then update the commit line above and `pandocs/LICENSE` from the fresh clone.

## GBDK-2020 (toolchain and library docs)

`gbdk/` is a snapshot of the hand-written GBDK-2020 documentation — the prose
behind https://gbdk.org/docs/ (getting started, using GBDK, coding guidelines,
ROM/SRAM banking and MBCs, the toolchain, FAQ, release notes, version
migration) plus the sdasgb/sgblink assembler and linker manual.

- **Source:** https://github.com/gbdk-2020/gbdk-2020 (`docs/pages/`,
  `docs/asmlnk_manual.txt`)
- **Snapshot:** tag `4.5.0`, commit
  `5d955df81231a00b8ea23aa3e493f7b6d4aa8091` (2025-12-27), taken 2026-12-18.
  Pinned to the toolchain this project builds with (`GBDK_ROOT`, default
  `~/gbdk-2020`, `__GBDK_VERSION` 450). gbdk.org serves 4.6.0; the delta for
  these files is small (9 files, +268/−74).
- **License:** mixed upstream, no separate license file for the docs — see
  `gbdk/LICENSE`, the upstream overview of per-component licenses (library
  and Makefiles are GPLv2+LE, several tools are permissive or public domain).
  Vendored unchanged for attribution; compiled ROMs need no credit per the
  upstream FAQ.
- **What's included:** the 13 Markdown pages (`gbdk/pages/*.md`) and
  `gbdk/asmlnk_manual.txt`.
- **What's not included:** the generated Doxygen HTML API reference
  (`docs/api/`, 9.4 MB, covers all GBDK platforms), the PDFs
  (`gbdk_manual.pdf`, `sdccman.pdf`), the example programs, and `ChangeLog`
  (superseded by `pages/10_release_notes.md`). For API lookups grep the
  installed headers — they carry the same Doxygen comments as the online API:
  `rg set_bkg_tiles "$GBDK_ROOT/include"` — or use
  https://gbdk.org/docs/api/.

### Usage notes

- Grep it like any source: `rg -i "bankpack|makebin|cartridge type" docs/references/gbdk`
- The pages are Doxygen-flavored Markdown: `@page`/`@anchor` tags and `@ref`
  links do not resolve outside Doxygen. Treat them as text; use the online API
  reference or the installed headers for function signatures.
- DMG-only project: the other-platform sections (`06b_supported_consoles.md`
  covers NES/SMS/MSX/GG) are out of scope per `agents.md` rule 1. The
  everyday pages here are `05_banking_mbcs.md`, `06_toolchain.md`,
  `08_faq.md` and `20_toolchain_settings.md` (lcc/makebin/sdcc flag reference).
- Single-bank 32 KB ROM: `05_banking_mbcs.md` still documents the MBC1/MBC5
  and bank-switching options if banks are ever added (see `docs/extending.md`).

### Refreshing

```sh
git clone --depth 1 --branch 4.5.0 https://github.com/gbdk-2020/gbdk-2020.git /tmp/gbdk
rm -rf docs/references/gbdk/pages docs/references/gbdk/asmlnk_manual.txt
mkdir -p docs/references/gbdk/pages
cp /tmp/gbdk/docs/pages/*.md docs/references/gbdk/pages/
cp /tmp/gbdk/docs/asmlnk_manual.txt /tmp/gbdk/LICENSE docs/references/gbdk/
```

Then update the commit line above. Re-pin `--branch` to the release matching
`GBDK_ROOT` when the toolchain is upgraded.
