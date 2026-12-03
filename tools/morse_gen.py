#!/usr/bin/env python3
"""
morse_gen.py — generate Morse code at a variable WPM as timed Game Boy button
events for PyBoy.

The ROM's A keyer tone is level-based on the A button (on while held, off when
released), so "Morse" to the emulator is just the pattern of A down/up with
variable hold times. This module turns a text string + WPM into a frame-accurate
schedule of A press/release events using standard CW proportions:

    dot  = 1 unit on
    dash = 3 units on
    intra-letter gap  = 1 unit off
    inter-letter gap  = 3 units off
    inter-word gap    = 7 units off

Speed follows the conventional definition: dot_seconds = 1.2 / wpm (so 12 WPM
-> 0.1 s per dot, matching the ROM's TONE_UNIT of 6 frames at 60 Hz).

See docs/morse-gen-spec.md for the full spec.
"""

from __future__ import annotations

# International Morse: A..Z and 0..9. Index by uppercased char.
MORSE = {
    'A': '.-', 'B': '-...', 'C': '-.-.', 'D': '-..', 'E': '.',
    'F': '..-.', 'G': '--.', 'H': '....', 'I': '..', 'J': '.---',
    'K': '-.-', 'L': '.-..', 'M': '--', 'N': '-.', 'O': '---',
    'P': '.--.', 'Q': '--.-', 'R': '.-.', 'S': '...', 'T': '-',
    'U': '..-', 'V': '...-', 'W': '.--', 'X': '-..-', 'Y': '-.--',
    'Z': '--..',
    '0': '-----', '1': '.----', '2': '..---', '3': '...--',
    '4': '....-', '5': '.....', '6': '-....', '7': '--...',
    '8': '---..', '9': '----.',
}

FPS = 60


def wpm_to_dot_frames(wpm: float) -> int:
    """Frames per dot at the given WPM. dot_seconds = 1.2/wpm, * FPS, min 1."""
    if wpm <= 0:
        raise ValueError("wpm must be > 0")
    dot_seconds = 1.2 / wpm
    return max(1, round(dot_seconds * FPS))


def morse_units(text: str) -> list[tuple[str, int]]:
    """Expand text into a flat list of (element, units).

    element is one of 'dot', 'dash', 'gap_letter', 'gap_word'. Units are in
    dot-units. Letters/digits map through MORSE; spaces become word gaps; any
    other character raises ValueError (no silent drop).

    Gap convention (standard CW, measured between the end of one element and
    the start of the next):
      intra-letter gap  = 1 unit  (between elements of a letter)
      inter-letter gap  = 3 units (between letters)
      inter-word gap    = 7 units (between words)
    A trailing 1-unit gap is emitted after the final element so a continuous
    listener sees clean end-of-message silence.
    """
    out: list[tuple[str, int]] = []
    # Flatten into an ordered list of symbols plus boundary markers.
    seq: list[tuple[str, int]] = []  # (kind, units); kind in dot/dash/gap_letter/gap_word
    words = text.upper().split(' ')
    for wi, word in enumerate(words):
        # (Word gap is emitted by the previous word's last element; no leading
        # gap needed here.)
        for ci, ch in enumerate(word):
            if ch not in MORSE:
                raise ValueError(f"no Morse mapping for {ch!r}")
            code = MORSE[ch]
            for si, sym in enumerate(code):
                seq.append(('dot' if sym == '.' else 'dash', 1 if sym == '.' else 3))
                # Gap that follows this element:
                #  - more elements in the same letter -> intra (1)
                #  - last element of a letter, more letters in word -> inter-letter (3)
                #  - last element of a word, more words -> inter-word (7) [handled below]
                #  - last element of everything -> trailing intra (1)
                if si < len(code) - 1:
                    seq.append(('gap_letter', 1))
                elif ci < len(word) - 1:
                    seq.append(('gap_letter', 3))
                elif wi < len(words) - 1:
                    seq.append(('gap_word', 7))
                else:
                    seq.append(('gap_letter', 1))  # trailing end-of-message gap
    return seq


def _on_off_frames(text: str, wpm: float) -> list[tuple[int, int]]:
    """Return a list of (on_frames, off_frames_after) pulses for the text.

    Each pulse is one Morse element (dot/dash): on_frames the A is held, then
    off_frames the A is released before the next pulse. Consecutive gaps are
    folded so that the silence between an on-pulse and the next on-pulse equals
    the standard gap for that boundary.
    """
    u = wpm_to_dot_frames(wpm)
    units = morse_units(text)

    pulses: list[tuple[int, int]] = []
    # Walk the unit timeline: 'dot'/'dash' are on-pulses; gap elements add to
    # the silence after the preceding pulse (or trailing silence if last).
    i = 0
    n = len(units)
    # Leading silence: none (start on first element).
    while i < n:
        kind, units_n = units[i]
        if kind in ('dot', 'dash'):
            on = units_n * u
            # collect following gap units until the next on-pulse
            off_units = 0
            j = i + 1
            while j < n and units[j][0].startswith('gap'):
                off_units += units[j][1]
                j += 1
            pulses.append((on, off_units * u))
            i = j
        else:
            # a gap with no following on-pulse (trailing): emit as pure silence
            # attach to previous pulse if any, else record leading silence (ignored)
            if pulses:
                on0, off0 = pulses[-1]
                pulses[-1] = (on0, off0 + units_n * u)
            i += 1
    return pulses


def morse_frames(text: str, wpm: float) -> list[dict]:
    """Return the timed A press/release schedule for PyBoy.

    Each event is {'button': 'a', 'action': 'press'|'release', 'frame': abs}.
    Frames are relative to t=0 at the first press. Between a release and the
    next press there is the standard gap.
    """
    events: list[dict] = []
    t = 0
    for on, off in _on_off_frames(text, wpm):
        events.append({'button': 'a', 'action': 'press', 'frame': t})
        t += on
        events.append({'button': 'a', 'action': 'release', 'frame': t})
        t += off
    return events


def to_pyboy_events(text: str, wpm: float) -> list[tuple[int, int]]:
    """Group the schedule into (hold_frames, gap_frames) tuples for a driver loop.

    For each tuple the caller does:
        pb.button('a', delay=hold)   # press A, auto-release after `hold` ticks
        pb.tick(hold + 1 + gap)      # advance; release lands on the tick after hold
    The +1 accounts for pyboy.button()'s release-on-following-tick semantics.
    """
    return [(on, off) for (on, off) in _on_off_frames(text, wpm)]


if __name__ == '__main__':
    import sys
    arg = sys.argv[1] if len(sys.argv) > 1 else 'SOS'
    speed = float(sys.argv[2]) if len(sys.argv) > 2 else 12.0
    u = wpm_to_dot_frames(speed)
    print(f"text={arg!r} wpm={speed} dot_frames={u}")
    for hold, gap in to_pyboy_events(arg, speed):
        print(f"  A down {hold}f, up {gap}f")
