#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""
test_send.py — end-to-end test of the send screen (decoder trainer).

Boots the ROM, navigates to the send screen (Start -> menu, down x3, A),
and exercises the decoder with generated Morse keyed on A:

  1. entry is clean: the received line is empty, there is no last letter,
     the state machine is idle, and the opening A press is shielded (no
     element started, no lingering keyer tone);
  2. keying letters decodes them into the received line — "E", "T", "A",
     "S", "O" append E T A S O and update the last-letter row. (S is the
     regression case: "..." is an exact code for S even though it is also
     the prefix of V, so a prefix-matching decoder would wrongly emit
     '?'.)
  3. an unmatchable element string ("----", four dashes) force-decodes at
     the buffer limit and appends '?' with the inverted flash;
  4. the keyer tone follows the element: tone while A is held (and through
     the glue window), silence once the letter commits into a gap;
  5. Start replays the last decoded letter (tone burst, then silence);
  6. B mid-element silences the keyer and returns to the menu; re-entering
     resets the screen (received line empty again);
  7. the received line caps at 60 chars and scrolls: keying 62 letters
     leaves the last 60.

Exits 0 on success, 1 on failure.
"""

import sys
from pathlib import Path

import numpy as np
import pyboy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from morse_gen import to_pyboy_events

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")

# DMG shade order, matching the ROM's BGP mapping (kept consistent with
# test_sound.py / screenshot.py).
PALETTE = (0xFFFFFF, 0x999999, 0x333333, 0x000000)

# WRAM addresses of the send screen's state: the SendState struct in
# src/main.c (lcc -debug map file; must stay in sync with src/main.c).
# Layout: state, hold, glue, gap, buf[4], buflen, fresh, flash, last,
# rx[61]. state: 0 = idle, 1 = toning, 2 = glue, 3 = gap. last: 0xFF when
# no letter has decoded yet.
ADDR_SEND = 0xC0D3
OFF_STATE, OFF_BUFCOUNT, OFF_FLASH, OFF_LAST = 0, 8, 10, 11
ADDR_SEND_RX = 0xC0DF  # send.rx: offset 12 into the struct

# Morse table indices (index 0 = 'A'), for the last-letter checks.
IDX = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}

pb = pyboy.PyBoy(
    str(ROM_PATH),
    window="null",
    cgb=False,
    color_palette=PALETTE,
    sound_emulated=True,
)


def tick(frames):
    pb.tick(frames)


def tap(name, hold=2):
    """Press `name` for `hold` frames, release, and wait out the A
    debounce window so the next tap counts (same idiom as screenshot.py)."""
    pb.button(name, delay=hold)
    tick(hold + 1 + 12)


def rx_str():
    """Read the NUL-terminated received line from WRAM."""
    out = []
    addr = ADDR_SEND_RX
    while len(out) <= 70:  # safety bound; rx is at most 60 chars
        c = pb.memory[addr]
        if c == 0:
            break
        out.append(chr(c))
        addr += 1
    return "".join(out)


def send_state():
    m = pb.memory
    return {
        "state": m[ADDR_SEND + OFF_STATE],
        "buflen": m[ADDR_SEND + OFF_BUFCOUNT],
        "flash": m[ADDR_SEND + OFF_FLASH],
        "last": m[ADDR_SEND + OFF_LAST],
    }


def key_morse(text, wpm=12.0, settle=30):
    """Key `text` into the send screen as generated Morse on A: each
    element is an A hold, each boundary the standard gap (same driver loop
    as tools/morse_play.py). `settle` extra frames are ticked afterwards so
    the *last* letter's letter-gap timer fires (the generator's trailing
    gap is intra-letter-sized, too short to decode on its own)."""
    for hold, gap in to_pyboy_events(text, wpm):
        pb.button("a", delay=hold)
        tick(hold + 1 + gap)
    tick(settle)


def collect_frames(frames):
    """Tick `frames` frames; return one mono (left) int8 array per frame."""
    buf = pb.sound.raw_buffer
    out = []
    for _ in range(frames):
        pb.tick(1)
        head = pb.sound.raw_buffer_head
        s = np.frombuffer(bytes(buf[:head]), dtype=np.int8)
        out.append(s[0::2])  # drop the right channel
    return out


def key_elements(elems, wpm=12.0, settle=0):
    """Key a raw element string (e.g. "----" or "...-") on A using the
    generator's hold lengths and intra-letter gaps. For garbage patterns
    that have no letter mapping (morse_gen only maps A-Z letters). The
    buffer force-decodes once it reaches the 4-element limit, so a 4-element
    pattern decodes as soon as its last element commits."""
    from morse_gen import wpm_to_dot_frames
    u = wpm_to_dot_frames(wpm)
    for e in elems:
        hold = 3 * u if e == "-" else u
        pb.button("a", delay=hold)
        tick(hold + 1 + u)  # u = intra-letter gap toward the next element
    tick(settle)


def key_morse_collect(text, wpm=12.0, settle=30):
    """Key `text` while collecting one int8 array per frame; returns the
    list of per-frame mono samples. `settle` extra frames are collected
    afterwards (ticked, not keyed) so the last letter's letter-gap timer
    fires and there are post-commit frames to inspect."""
    frames = []
    for hold, gap in to_pyboy_events(text, wpm):
        pb.button("a", delay=hold)
        for _ in range(hold + 1 + gap):
            pb.tick(1)
            head = pb.sound.raw_buffer_head
            s = np.frombuffer(bytes(pb.sound.raw_buffer[:head]), dtype=np.int8)
            frames.append(s[0::2])
    for _ in range(settle):
        pb.tick(1)
        head = pb.sound.raw_buffer_head
        s = np.frombuffer(bytes(pb.sound.raw_buffer[:head]), dtype=np.int8)
        frames.append(s[0::2])
    return frames


def peak(samples):
    return int(np.max(np.abs(samples))) if len(samples) else 0


def check(name, ok, detail=""):
    print(f"  {'ok ' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        pb.stop()
        sys.exit(1)


rate = pb.sound.sample_rate
print(f"PyBoy sound: {rate} Hz")

# Let boot + the logo crawl settle, then wait for the splash prompt.
pb.tick(60)
for _ in range(300):
    tile = bytes(pb.memory[0x9800 + 5 * 32 : 0x9800 + 7 * 32])
    if tile != b"\x00" * 64:
        break
    pb.tick(1)
tick(10)

# Navigate to the send screen: Start -> menu (sel 0 "ref"), down x3 ->
# "send", A opens the decoder trainer.
tap("start")
for _ in range(3):
    tap("down")
tap("a")
tick(10)  # past the entry-frame shield

# 1. Clean entry: idle, empty buffer, no last letter, empty rx line.
st = send_state()
check("entry state idle", st["state"] == 0, f"state={st['state']}")
check("entry buffer empty", st["buflen"] == 0, f"buflen={st['buflen']}")
check("entry has no last letter", st["last"] == 0xFF, f"last={st['last']:#04x}")
check("entry rx empty", rx_str() == "", f"rx={rx_str()!r}")

# The opening A press is shielded and the stale menu keyer is muted: with
# A released on entry the APU must be silent.
s_entry = np.concatenate(collect_frames(20))
check("silent on entry (keyer muted)", peak(s_entry) == 0, f"peak={peak(s_entry)}")

# 2. Key letters and check they decode into the received line. Each call
# settles the trailing letter.
key_morse("E")
check("key E -> rx 'E'", rx_str() == "E", f"rx={rx_str()!r}")
check("key E -> last E", send_state()["last"] == IDX["E"], f"last={send_state()['last']}")

key_morse("T")
check("key T -> rx 'ET'", rx_str() == "ET", f"rx={rx_str()!r}")
check("key T -> last T", send_state()["last"] == IDX["T"], f"last={send_state()['last']}")

key_morse("A")
check("key A -> rx 'ETA'", rx_str() == "ETA", f"rx={rx_str()!r}")

# S is the regression case for exact-vs-prefix decoding: "..." is exactly
# S, though it is also the prefix of V ("...-"). A prefix-matching decoder
# emits '?'; the exact-match decoder emits 'S'.
key_morse("S")
check("key S -> rx 'ETAS' (exact match, not '?')", rx_str() == "ETAS", f"rx={rx_str()!r}")
check("key S -> last S", send_state()["last"] == IDX["S"], f"last={send_state()['last']}")

key_morse("O")
check("key O -> rx 'ETASO'", rx_str() == "ETASO", f"rx={rx_str()!r}")

# V ("...-") is the longer side of the same "..."/V ambiguity as S above: a
# four-element buffer that exactly matches V and is no prefix of a longer
# code. Confirms exact-match decoding holds for four-element codes too.
key_morse("V")
check("key V -> rx 'ETASOV' (four-element exact match)", rx_str() == "ETASOV", f"rx={rx_str()!r}")
check("key V -> last V", send_state()["last"] == IDX["V"], f"last={send_state()['last']}")

# 3. An unmatchable element string: four dashes match no code (no A-Z code
# is four dashes), so the buffer force-decodes at the 4-element limit and
# appends '?' with the inverted flash. Keyed directly (no letter mapping).
key_elements("----")
check("garbage '----' -> rx 'ETASOV?'", rx_str() == "ETASOV?", f"rx={rx_str()!r}")
st = send_state()
check("garbage flashes the element row", st["flash"] > 0, f"flash={st['flash']}")
check("garbage sets last to 0xFF", st["last"] == 0xFF, f"last={st['last']:#04x}")
check("garbage buffer cleared after decode", st["buflen"] == 0, f"buflen={st['buflen']}")
tick(40)  # let the flash expire

# 4. Keyer tone follows the element. Key a single dot "E" (6-frame hold):
# tone during the hold and the glue window, silence once it commits into
# the letter gap. Collect per frame across the keying plus a settle.
frames = key_morse_collect("E")
head = np.concatenate(frames[:12])
tail = np.concatenate(frames[16:])
check("tone while the element is held", peak(head) > 0, f"peak={peak(head)}")
check("silent after the letter commits", peak(tail) == 0, f"peak={peak(tail)}")

# 5. Start replays the last decoded letter. Decode a known letter first so
# send.last is set, then press Start and expect a tone burst.
key_morse("T")  # rx grows to 'ETASO?T', last = T
pb.button_press("START")
tick(3)
pb.button_release("START")
tick(2)
replay_frames = collect_frames(40)
replay = np.concatenate(replay_frames)
check("Start replays the last letter", peak(replay) > 0, f"peak={peak(replay)}")
replay_tail = np.concatenate(replay_frames[-3:])
check("silent after the replay finished", peak(replay_tail) == 0, f"peak={peak(replay_tail)}")

# 6. B mid-element silences the keyer and returns to the menu; re-entering
# resets the screen. Hold A (element in flight), then press B.
pb.button_press("A")
tick(6)  # element in flight, keyer tone on
held = np.concatenate(collect_frames(4))
check("keyer tone while element held", peak(held) > 0, f"peak={peak(held)}")
pb.button_press("B")
tick(2)
pb.button_release("B")
pb.button_release("A")
tick(6)
s_b = np.concatenate(collect_frames(15))
check("B silences the keyer", peak(s_b) == 0, f"peak={peak(s_b)}")
# Re-enter the send screen (menu selection is still on "send"): the screen
# resets, so the received line is empty again.
tap("a")
tick(10)
check("re-entry resets rx", rx_str() == "", f"rx={rx_str()!r}")
check("re-entry resets last", send_state()["last"] == 0xFF, f"last={send_state()['last']:#04x}")

# 7. The received line caps at 60 chars and scrolls. Key 62 letters
# ("EI" x 31); the first two scroll off, leaving the last 60.
seq = "EI" * 31
key_morse(seq, settle=40)
rx = rx_str()
want = seq[2:62]  # the last 60 chars after two scroll-offs
check("rx caps at 60 chars", len(rx) == 60, f"len={len(rx)}")
check("rx scrolled to the last 60", rx == want, f"rx={rx[:8]!r}...{rx[-8:]!r} want={want[:8]!r}...")

pb.stop()
print("send test passed")
