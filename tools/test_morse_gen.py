#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Unit tests for morse_gen.py — plain asserts, run under the PyBoy venv."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from morse_gen import (  # noqa: E402
    MORSE, wpm_to_dot_frames, morse_units, morse_frames, to_pyboy_events,
)


def test_wpm_to_dot_frames():
    assert wpm_to_dot_frames(12) == 6        # 0.1 s * 60
    assert wpm_to_dot_frames(6) == 12        # 0.2 s * 60
    assert wpm_to_dot_frames(24) == 3        # 0.05 s * 60
    assert wpm_to_dot_frames(72) == 1        # clamp at min 1
    assert wpm_to_dot_frames(100) == 1       # still clamped
    try:
        wpm_to_dot_frames(0)
        raise AssertionError("expected ValueError for wpm=0")
    except ValueError:
        pass


def test_single_dot():
    # 'E' is a single dot. At 12 WPM u=6: one on-pulse of 6, then the standard
    # 1-unit trailing gap (every element is followed by 1 unit) -> off=6.
    ev = to_pyboy_events("E", 12)
    assert ev == [(6, 6)], ev


def test_dash_on_time():
    # 'T' is a dash: on = 3*u = 18 at 12 WPM, then 1-unit trailing gap -> off=6.
    ev = to_pyboy_events("T", 12)
    assert ev == [(18, 6)], ev


def test_sos_span():
    # S O S at 12 WPM (u=6).
    # S: . . . -> on 6, gap 6, on 6, gap 6, on 6, then letter-end gap 2u=12
    #   but the last element's intra gap is NOT emitted; inter-letter adds 2u.
    # O: - - - -> on 18, gap 6, on 18, gap 6, on 18, +12 letter gap
    # S: same as first S.
    ev = to_pyboy_events("SOS", 12)
    # Count pulses: S(3)+O(3)+S(3)=9 on-pulses.
    assert len(ev) == 9, ev
    total_on = sum(h for h, _ in ev)
    # S on-units: 3 dots = 3; O: 3 dashes = 9; S: 3. Total on-units = 15 -> *6 = 90.
    assert total_on == 15 * 6, (total_on, ev)


def test_word_gap_larger_than_letter_gap():
    # "AB" vs intra-letter gap within a letter.
    # Intra-letter gap between two elements of 'A' ('.-') = 1u.
    # Inter-letter gap between A and B = 3u total (1 after last elem + 2 extra).
    ev_ab = to_pyboy_events("AB", 12)
    # A: dot(6) gap, dash(18) then letter-end; B: dash...
    # The off after A's last element (the dash) should be the inter-letter gap.
    # A pulses: [dot on=6], [dash on=18]. off after dash = inter-letter = 3u=18.
    assert ev_ab[1][1] == 3 * 6, ev_ab  # off after A's dash
    # Intra-letter off after A's dot = 1u = 6.
    assert ev_ab[0][1] == 1 * 6, ev_ab


def test_word_space_is_7_units():
    # "A B": gap between A and B is a word gap = 7 units.
    ev = to_pyboy_events("A B", 12)
    # A: dot(6), dash(18). off after A's dash should be 7u=42 (word gap).
    assert ev[1][1] == 7 * 6, ev


def test_morse_units_letters():
    u = morse_units("A")
    # '.-' -> dot, intra gap(1), dash, trailing intra gap(1)
    assert u == [('dot', 1), ('gap_letter', 1), ('dash', 3), ('gap_letter', 1)], u


def test_unknown_char_raises():
    try:
        morse_units("!")
        raise AssertionError("expected ValueError for '!'")
    except ValueError:
        pass


def test_digits_present():
    assert MORSE['0'] == '-----'
    assert MORSE['5'] == '.....'
    ev = to_pyboy_events("0", 12)
    # 5 dashes: on-units 15, gaps between = 4 intra-letter gaps of 1u.
    total_on = sum(h for h, _ in ev)
    assert total_on == 15 * 6, ev


def test_morse_frames_structure():
    fr = morse_frames("E", 12)
    # press at 0, release at 6 (on=6).
    assert fr[0] == {'button': 'a', 'action': 'press', 'frame': 0}, fr
    assert fr[1] == {'button': 'a', 'action': 'release', 'frame': 6}, fr


if __name__ == '__main__':
    fns = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    for fn in fns:
        fn()
        print(f"ok {fn.__name__}")
    print(f"\n{len(fns)} tests passed")
