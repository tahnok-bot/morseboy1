# Sound

`src/main.c` drives sound channel 1 (square wave) directly via the APU
registers — a ~500 Hz Morse keyer tone, sounded only while A is held
(except on the quiz screen, where A answers questions):

- **Period** `d = 0x6FA` (NR13 = `$FA`, NR14 high bits `0b110`):
  `131072 / (2048 - d)` Hz, per the Pan docs. (The higher the period value,
  the higher the frequency.)
- **Powering the APU**: the sound registers are read-only until NR52 bit 7
  is set. `tone_on()` writes `NR52 = $80` first, then configures the
  channel; `tone_off()` writes `NR52 = $00`, which stops the channel
  immediately and clears its state for the next press.
- **Trigger**: the channel is enabled by writing NR14 with bit 7 set
  (`NR14 = $86`); NR52's per-channel "on" bits are read-only. With the
  length counter disabled (NR14 bit 6 = 0) the tone simply continues until
  the APU is powered off, so one trigger per key press is enough.
- **Volume/pan**: NR12 = `$F0` (constant full volume, no envelope),
  NR51 = `$11` (channel 1 to both speakers), NR50 = `$77` (master volume).

## Headless verification

PyBoy-based audio check (`tools/test_sound.py`):

```sh
.venv/bin/python tools/test_sound.py   # exits 0 only if all checks pass
```

Checks: silent with no key held; tone present and ~500 Hz (±5%) while A is
held; silent again after A is released; tone returns on re-press; no keyer
buzz while A is held on the quiz screen; the reference screen's Start
playback and the quiz's entry/replay play a Morse pattern with silent gaps
between elements and silence after it ends.
