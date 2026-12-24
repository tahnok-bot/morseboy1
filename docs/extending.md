# Extending the ROM

- **More source files**: just add `.c` files to `CSOURCES` in the Makefile —
  lcc compiles and links them in one invocation.
- **Banks (MBC)**: pass makebin flags through lcc, e.g.
  `lcc -msm83:gb -Wl-yt0x1A -Wl-yo4 ...` (MBC5, 4 ROM banks), or use
  GBDK's `-autobank` with `#pragma bank` / `BANKREF` for automatic placement.
  (Single-bank 32 KB needs nothing.)
- **Sprites**: OAM starts at $FE00; GBDK provides `set_sprite_data`,
  `set_sprite_pos`, OBJ palette via `OBP0`/`OBP1`.
- **Tiles/images**: `set_bg_tile_data` + `fill_bg_char` (see the `images`
  GBDK example); exported 1bpp 8-byte-per-tile art is fine as *source*,
  GBDK's helpers place it into 16-byte VRAM tiles (see
  [pixel-verification.md](pixel-verification.md#tile-format-verified-dmg-is-16-bytes-per-tile)).
- **Audio**: the tone code in `src/main.c` (`tone_on()`/`tone_off()`,
  used by `play_morse()` and the send-screen keyer) is the reference for
  the DMG APU power-on/trigger sequence (see [sound.md](sound.md));
  NR10-NR14 (channel 1)
  at $FF10-$FF14, master volume/pan at $FF20-$FF21, power at $FF22. The
  GBDK sound API (`gbdk/sound.h`) is an alternative for simple effects.
