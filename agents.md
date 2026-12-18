GBDK-2020 Game Boy (DMG-only, single-bank 32 KB ROM) project.
1. DMG only: keep CGB header flag `$00`, no CGB/palette code.
2. Build with `make`; verify with `make test` (mGBA headless) before calling a change done.
3. Pixel changes: `make sync` (uv), then run the PyBoy pixel checks in `docs/`.
4. Hardware questions (registers, PPU, APU, timing, MBCs): grep the vendored
   Pan Docs snapshot in `docs/references/pandocs/` (CC0). GBDK toolchain and
   library questions (banking, lcc/makebin flags, FAQ): grep the vendored
   GBDK-2020 docs in `docs/references/gbdk/`; for API signatures grep the
   installed headers (`$GBDK_ROOT/include`, default `~/gbdk-2020`) or see
   https://gbdk.org/docs/api/.
