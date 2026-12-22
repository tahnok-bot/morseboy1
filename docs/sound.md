# Sound

`src/main.c` drives sound channel 1 (square wave) directly via the APU
registers — the only sound is the Morse playback of `play_morse()`
(the quiz letter on entry and on replay, and the reference screen's
Start playback). Holding A sounds no keyer tone on any screen.

The playback tone's channel setup:

- **Period** `d = 0x6FA` (NR13 = `$FA`, NR14 high bits `0b110`):
  `131072 / (2048 - d)` Hz, per the Pan docs. (The higher the period value,
  the higher the frequency.) `d = 1786` gives ~500 Hz — a classic
  Morse keyer pitch.
- **Powering the APU**: the sound registers are read-only until NR52 bit 7
  is set. `tone_on()` writes `NR52 = $80` first, then configures the
  channel; `tone_off()` writes `NR52 = $00`, which stops the channel
  immediately and clears its state for the next trigger.
- **Trigger**: the channel is enabled by writing NR14 with bit 7 set
  (`NR14 = $86`); NR52's per-channel "on" bits are read-only. With the
  length counter disabled (NR14 bit 6 = 0) the tone simply continues until
  the APU is powered off, so one trigger per element is enough:
  `play_morse()` powers the APU back off at the end of every element.
- **Volume/pan**: NR12 = `$F0` (constant full volume, no envelope),
  NR51 = `$11` (channel 1 to both speakers), NR50 = `$77` (master volume).

## Headless verification

PyBoy-based audio check (`tools/test_sound.py`):

```sh
uv run python tools/test_sound.py   # exits 0 only if all checks pass
```

Checks: silent with no key held; silent while A is held (the A-hold
keyer is removed); the reference screen's Start playback plays a Morse
pattern at ~500 Hz (±5%) with silent gaps between elements and silence
after it ends; the quiz's entry/replay play the same way; no sound while
A is held on the quiz screen. `tools/test_send.py` likewise checks the
send screen stays silent while keying.
