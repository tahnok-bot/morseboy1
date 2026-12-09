# Web emulator

The whole preview is static content — one HTML page, the
`@thenick775/mgba-wasm` core (v2.6.0), and the ROM. There is no server logic.
There is one hard requirement though: the page must be served with

```
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

because mGBA-wasm calls `new WebAssembly.Memory({ shared: true })` (Web
Threads), which only exists on *cross-origin isolated* pages. Without those
two headers the emulator throws on startup — `file://`, `python -m
http.server`, and any header-less static host all fail this way. The page
itself fetches `/morseboy1.gb`, writes it to the emulator's virtual FS at
`/data/games/`, and calls `loadGame()`.

## Local development

`make web` runs `web/server.mjs`, a dependency-free Node server that serves
the built ROM plus the `@thenick775/mgba-wasm` core with the required
COOP/COEP headers. The core itself is an npm dependency: `make web` installs
it into `node_modules` on first run (or run `npm install` yourself). Without
it the server still answers, but `/mgba.js` and `/mgba.wasm` 404 and the
emulator never boots. This is the fastest way to iterate.

The page works without a keyboard: an on-screen d-pad, A/B, Start/Select
and Pause are mapped to the same mGBA button events as the keys, so it is
usable from a phone (multi-touch holds work — e.g. key A with one finger
while nudging the d-pad with another).
