# Existing Morse code decoders & trainers — landscape research

Research notes on the state of the art in Morse code (CW) trainers and decoders,
what licenses their source code under, and which parts are legally reusable for
this project (`morseboy1`, ISC per `package.json`). Star counts, licenses and
archive status below were **verified via the GitHub REST API** on 2026-12-05
unless marked otherwise. "Source OK to reuse" means the project ships a real
license file permitting use; "study only" means copyleft or unclear terms.

## 0. TL;DR

| Category | Best open-source examples | License |
| --- | --- | --- |
| Game Boy trainer (direct analog) | [morse-wiz](https://github.com/benjaminmikiten/morse-wiz) | MIT — **code reusable** |
| Game Boy trainer (releases only) | [MorseBoy](https://github.com/dansciurus/MorseBoy-releases) | source private — study only |
| Ear trainer, desktop/mobile | [KochMorse](https://github.com/hmatuschek/kochmorse), [Dahdidahdit](https://github.com/matthiasjordan/dahdidahdit) | GPL-2.0 / GPL-3.0 — study only |
| Ear trainer, web | [mashu/MorseTrainer](https://github.com/mashu/MorseTrainer) | MIT — code reusable |
| Audio decoder, classic DSP | [fldigi](https://github.com/w1hkj/fldigi), [xdemorse](https://www.qsl.net/5b4az/pkg/morse/xdemorse/xdemorse.html), [RSCW](https://www.pa3fwm.nl/software/rscw/) | GPL — study only |
| Audio decoder, permissive | [DeepCW](https://github.com/e04/web-deep-cw-decoder) (neural), [cw-dit](https://github.com/swilcox/cw-dit) (Rust) | MIT / MIT+Apache-2.0 |
| Multi-channel skimmer | [OpenSkimmer](https://github.com/khkremer/OpenSkimmer) | MIT |
| Keyer + training firmware | [K3NG keyer](https://github.com/k3ng/k3ng_cw_keyer) | GPL-3.0 — study only |
| Closed reference points | CW Skimmer, CWGet, LCWO.net | proprietary / no source |

## 1. Game Boy & retro-handheld Morse projects (direct prior art)

These are the closest comparison points for `morseboy1`.

### 1.1 Morse Wiz — MIT, the only open-source Game Boy Morse trainer found

- Repo: <https://github.com/benjaminmikiten/morse-wiz> — MIT (LICENSE file
  verified, "Copyright (c) 2026 Ben Mikiten (W3WIZ)"), C, 0 stars at check
  time, actively pushed. Builds GBC ROMs via CI.
- Target: Game Boy **Color only** (opposite of this project's DMG-only
  decision). Saves to cartridge RAM (MBC5), so it has persistent progress —
  `morseboy1` has no battery/flash and resets to level 1 on power-off.
- Features: Koch trainer (4-choice grid), copy drill (1–5-char groups from the
  learned set), **send-back** (key the heard group back on the paddle), send
  practice with an **iambic A/B or straight keyer** plus an adaptive decoder
  that shows what you actually sent, settings (5–40 WPM overall and character
  speed → Farnsworth spacing when they differ, 400–1000 Hz sidetone, paddle
  reverse), and 3 named "operator" save slots so one cartridge can be shared.
- Koch handling: uses the LCWO character order over 41 characters
  (`KMURESNAPTLWI.JZ=FOY,VG5/Q92H38B?47C1D60X`), promotes at **18/20 in a
  rolling window** (90%), and biases question choice so **1 in 3 picks is the
  newest character** of the level (`koch_pick` in `src/core/koch.c`).
- Relevance: MIT-licensed, small, DMG-adjacent C code — the tables, Koch
  promotion logic and iambic state machine are directly adaptable to
  `morseboy1` (see §6 for excerpts). Its letter order differs from this
  project's G4FON order (§7.1), and it has no keyboard-driven alternative
  input, so neither is a strict superset of the other.

### 1.2 MorseBoy (dansciurus) — releases only, source not public

- Repo: <https://github.com/dansciurus/MorseBoy-releases> — ROM downloads only;
  README states "Development source and Git history remain private." No OSS
  license → **no reuse rights**, screenshots/feature list only.
- Features (v0.6.0): live decoder chart (two orientations), RX "Learn" with 13
  cumulative stages and RX "Practice" (all 26 letters + 10 digits, 3-lives
  streaks, hints), TX "Speed Drill"/"Word Bank"/"Scratch" (05–99 WPM),
  startup soundtrack. Made with AI assistance; original-hardware compatibility
  unverified per its own README.
- Relevance: proof of demand for a Game Boy Morse trainer and a feature
  checklist (TX drills, hints, lives), but nothing may be copied from it.

### 1.3 morse-gba (mikziel) — no license

- Repo: <https://github.com/mikziel/morse-gba> — simple text↔Morse translator
  for GBA (devkitPro), C. **No license file** → default copyright, all rights
  reserved. Study of screenshots only; no code reuse.

## 2. Ear trainers / Koch-method trainers (PC, mobile, web)

### 2.1 KochMorse (hmatuschek) — GPL-2.0, archived

- <https://github.com/hmatuschek/kochmorse> — 90 stars, C++/Qt5, **archived**
  on GitHub ("Moved this repository over to
  [Codeberg](https://codeberg.org/dm3mat/kochmorse)"; homepage
  dm3mat.darc.de/kochmorse). The classic Linux Koch tutor. Beyond the Koch
  tutor it has: random/QSO/custom-text tutors, a **transmit tutor** (decode
  your own keying from mic input to check your sending), a chat tutor (call
  CQ, it answers), independent character/pause speeds (Farnsworth-style),
  distinct dot/dash tones, straight-key/bug fist-jitter simulation, and
  noise/fading/QRM effects. GPL-2.0: fine to read for UX ideas, code not
  compatible with this ISC project.

### 2.2 Dahdidahdit (matthiasjordan) — GPL-3.0, Android

- <https://github.com/matthiasjordan/dahdidahdit> — 62 stars, Java + C
  (NDK audio), active. Strong philosophy statement worth quoting: keyboard
  typing trains "where is ? on the keyboard", not head copy — so it plays
  Morse and the learner writes on paper, app only tracks progress (Koch +
  Farnsworth, word-Koch, slows down after each new letter, new letters get
  higher frequency). Also simulates white noise, spherics, QSB, QLF and chirp;
  supports USB paddles/straight keys, network "Morse Tennis" games and
  Morserino servers. GPL-3.0: study only.

### 2.3 Web trainers (MIT ones are reusable)

- **mashu/MorseTrainer** — MIT, JavaScript, 14 stars. Koch, Huffman (tree
  ordering), Q-codes, cut numbers, common CW words; 5–50 WPM, Farnsworth,
  QSB/QRN simulation, head-copy practice, Docker image. Clean, small codebase —
  a good permissive reference for lesson/progression logic.
- **spasutto/cw-trainer** — GPL-3.0, JavaScript, 9 stars. Offline-capable LCWO
  clone: 40 Koch lessons + symbols/prosigns/callsigns/QSO lessons, >90% to
  advance, learn mode with speech synthesis. Study only.
- **9M2PJU Morse Code Lab** — README claims MIT but **no LICENSE file detected
  by the API**; treat as unlicensed until clarified. PWA with encoder/decoder,
  Koch 1–40, contest trainer, and a Goertzel mic decoder with auto
  calibration.
- **cw-rhythm-forge / "MorseWave Nexus"** — 53 stars, HTML/JS, **no license
  file** → all rights reserved despite being public. Adaptation engine
  (accuracy + response time drives character introduction) is a nice idea to
  study.
- **Morse-Pi (Nerd-or-Geek)** — README claims MIT, no LICENSE file detected;
  Raspberry Pi trainer/keyer with GPIO key support, Flask + Rust backends.
  Relevant pattern: physical key over GPIO + browser UI.
- **partofthething/morse-code-trainer** — MIT, Python, 10 stars. Minimal Koch
  trainer (K/M start, 90% to advance); small enough to read in one sitting.

### 2.4 Mobile / multi-platform

- **ecwt** (eoineoineoin) — MIT, Kotlin, 31 stars, Android: Koch lessons +
  free sounder. Simple and permissively licensed.
- **Dahdidahdit** — see §2.2.
- **Another Morse Trainer** (N9HO) — GPL-3.0, Kotlin/SwiftUI/Compose
  Multiplatform, iOS/Android/desktop, TestFlight beta. Study only.
- **VSA Morse Code Trainer** (dsvakola) — GPL-3.0, Windows desktop app
  (Microsoft Store): full course, Koch trainer with Farnsworth, sending
  practice with dash/dot-ratio scoring, teacher roster, WAV decoder. Study
  only.
- **Morse Flipper** — GPL-3.0, C/Python, 26 stars: CW trainer/keyer for
  Flipper Zero (LCWO/Koch progressions, "Morse Ninja-style" passive listening
  with NATO-phonetic speech, Sub-GHz Morse, POTA logging). Study only.

### 2.5 LCWO.net — the de-facto standard, closed

- <https://lcwo.net> — free web Koch/Farnsworth trainer, **not open source**.
  Its character order and lesson structure are referenced by morse-wiz and
  other projects; it is the benchmark users compare against, but provides no
  source to study or reuse.

## 3. CW/Morse decoders (audio → text)

`morseboy1` currently has no receive path; these define what "decoding"
means elsewhere and how it is done.

### 3.1 fldigi — GPL-3.0, the reference implementation

- <https://github.com/w1hkj/fldigi> (SourceForge mirror, 177 stars; canonical
  repo on SourceForge) — C++, cross-platform soundcard modem; CW mode runs
  5–200 WPM. The CW decoder (`src/cw_rtty/cw.cxx`, adapted from gmfsk by
  OH2BNS) uses an FFT sin(x)/x matched filter, amplitude demodulation with
  automatic threshold, attack/decay squelch, and "SOM decoding" (fuzzy-logic
  best-fit character matching). AG1LE's 2013 rework added a Bayesian-classifier
  state machine after correspondence with VE3NEA (CW Skimmer author): express
  every decision as a probability and update with observed data rather than
  hard mark/space decisions — the single most-cited decoding idea in the
  space.

### 3.2 xdemorse — GPL-3.0+, the small readable decoder

- <https://www.qsl.net/5b4az/pkg/morse/xdemorse/xdemorse.html> — GTK+3/X11,
  ~3.3k lines of ANSI C (Debian package `xdemorse`, `ansic: 3,322` sloc).
  Integer **Goertzel** tone detector (default 500 Hz), mark/space slicer,
  integer-FFT waterfall, CAT for a few radios. Documented fist tolerance:
  dit ½–2 units, dah 2–4, inter-char 2–4, inter-word >4. Best starting point
  for understanding a minimal complete decoder; GPL → study only.

### 3.3 RSCW — GPL, optimal for machine-sent code

- <https://www.pa3fwm.nl/software/rscw/> — Linux/Unix, GPL source. Assumes
  perfect timing (satellite telemetry use case): mix to I/Q, moving-average
  LPF + decimate, 1-bit moving average, Pythagorean magnitude, threshold, then
  **cross-correlation against all candidate messages** — theoretically optimal
  OOK detection in AWGN if carrier/clock/threshold are known. The
  algorithm-page write-up is excellent background. [PyRSCW](https://github.com/m0zjo-code/PyRSCW)
  (MIT, 7 stars) is a Python port of the same algorithm — reusable if a
  Python-side decoder ever appears in tooling.

### 3.4 Permissive modern decoders

- **DeepCW** (e04/web-deep-cw-decoder) — MIT, 118 stars, TypeScript/Vite +
  ONNX. Neural-network CW decoder running fully in-browser (models in the
  companion `deepcw-engine` repo; input mono 16-bit PCM @ 3200 Hz; a narrow
  model for parallel multi-channel instances). Shows the current SOTA
  direction: learned decoders beat fixed Goertzel pipelines on fading/noisy HF
  (with honest limits below ~−10 dB SNR).
- **cw-dit** (swilcox) — Rust workspace, README declares MIT-or-Apache-2.0
  dual license (API shows no SPDX file — verify before reuse). Clean crate
  split worth copying as an architecture: `cwdit-dsp` (Goertzel bank, envelope
  smoothing, noise-floor-tracking slicer with SNR squelch, run-length encoder,
  glitch debouncer), `cwdit-morse` (adaptive timing), `cwdit-source` (WAV/cpal/
  SoapySDR), CLI + Axum/WebSocket server + SvelteKit UI, plus a CW synthesizer
  for test fixtures.
- **OpenSkimmer** (khkremer) — MIT, Python, numpy/aiohttp. CW-Skimmer-style
  multi-channel decoder with callsign extraction (CQ/DE grammar), RBN-style
  telnet spot server and waterfall web UI.

### 3.5 Closed reference points

- **CW Skimmer** (Afreet Software / VE3NEA) — Windows shareware; Bayesian
  multi-channel decoder, up to ~700 simultaneous signals, callsign-labeled
  waterfall. The commercial benchmark; no source.
- **CWGet** (DXSoft) — Windows/Android shareware (~$35); soundcard CW decoder
  + narrowband DSP filter. No source.

## 4. Keyers and training hardware (adjacent, but relevant feature sets)

- **K3NG Arduino CW Keyer** (k3ng/k3ng_cw_keyer) — GPL-3.0, 516 stars, the
  most-starred CW project on GitHub. Iambic A/B/Ultimatic/bug/straight keying,
  paddle + straight-key jacks, and a **training module** (Wordsworth method via
  K1IG word lists) with a CLI. Study only (GPL), but the definitive feature
  list for what a "keyer" is expected to do.
- **Morserino-32** (oe1wkl/Morserino-32) — 350 stars, C++ firmware + open
  hardware handheld: Koch trainer (50 lessons), echo trainer (key a word back),
  CW decoder from mic with narrow filter, straight-key decoding, WinKeyer
  emulation over USB, companion web "M32 Trainer". **No LICENSE file at repo
  root** — terms must be clarified with upstream before any reuse.
- **cwdaemon** (acerion/cwdaemon) — GPL-2.0, 18 stars: the classic Unix
  UDP-controlled CW sending daemon (send-side only; the decode side lives in
  apps like fldigi). Also relevant: `N0NB/winkeydaemon` (GPL-2.0) and
  `ok2cqr/winkeyer_server` for WinKeyer hardware integration.

## 5. License & reuse matrix for `morseboy1`

This project is **ISC** (per `package.json`). ISC is compatible with MIT,
Apache-2.0, BSD and public-domain code, but **not** with GPL-2.0/3.0 code
(copyleft would force the whole ROM under GPL).

| Project | License (verified) | Reuse in this repo? |
| --- | --- | --- |
| morse-wiz | MIT (LICENSE file) | ✅ Yes — tables, Koch logic, iambic keyer |
| mashu/MorseTrainer, ecwt, partofthething, PyRSCW, OpenSkimmer, DeepCW | MIT | ✅ Yes (lesson logic, algorithm references) |
| cw-dit | README says MIT/Apache-2.0, no LICENSE file seen | ⚠️ Verify with author first |
| Crazy-Marvin/Morse (Apache-2.0, 195★, Java translator) | Apache-2.0 | ✅ Yes, but JVM-only — irrelevant to ROM |
| fldigi, xdemorse, RSCW, K3NG, cwdaemon, Dahdidahdit, KochMorse, cw-trainer, VSA, N9HO, Morse Flipper | GPL-2.0/3.0 | ❌ Study only (ideas, algorithms, UX) |
| MorseBoy (dansciurus), morse-gba, cw-rhythm-forge, Morserino-32, 9M2PJU, Morse-Pi | No license file / source private / README-only claims | ❌ No reuse without written permission |
| CW Skimmer, CWGet, LCWO.net | Proprietary / closed | ❌ Reference points only |

Rules applied: no LICENSE file = all rights reserved, even if the repo is
public; a README "MIT" badge without a LICENSE file is treated as
unverified (9M2PJU, Morse-Pi); dual-licensed projects need the license file
checked, not just the badge.

## 6. Source code excerpts (permissive licenses)

All excerpts below are from **Morse Wiz** (MIT, © 2026 Ben Mikiten (W3WIZ),
<https://github.com/benjaminmikiten/morse-wiz>). MIT permits reuse with the
copyright notice retained — if any of this is copied into `src/main.c`, add
the notice to this file or a NOTICE.

### 6.1 Morse table (`src/core/morse.c`)

Compact `char`→pattern table plus reverse lookup; notably tiny and
DMG-friendly (no malloc, `uint8_t` indices):

```c
static const morse_entry_t TABLE[] = {
    {'A', ".-"},    {'B', "-..."},  {'C', "-.-."},  {'D', "-.."},
    {'E', "."},     {'F', "..-."},  {'G', "--."},   {'H', "...."},
    {'I', ".."},    {'J', ".---"},  {'K', "-.-"},   {'L', ".-.."},
    {'M', "--"},    {'N', "-."},    {'O', "---'},   {'P', ".--."},
    {'Q', "--.-"},  {'R', ".-."},   {'S', "..."},   {'T', "-"},
    {'U', "..-"},   {'V', "...-"},  {'W', ".--"},   {'X', "-..-"},
    {'Y', "-.--"},  {'Z', "--.."},
    {'0', "-----"}, {'1', ".----"}, {'2', "..---"}, {'3', "...--"},
    {'4', "....-"}, {'5', "....."}, {'6', "-...."}, {'7', "--..."},
    {'8', "---.."}, {'9', "----."},
    {'.', ".-.-.-"}, {',', "--..--"}, {'?', "..--.."}, {'/', "-..-."},
    {'=', "-...-"},
};
```

### 6.2 Koch progression (`src/core/koch.c`)

LCWO-order string, 90%-in-window promotion, and the "one third of questions
are the newest character" bias:

```c
const char KOCH_ORDER[] = "KMURESNAPTLWI.JZ=FOY,VG5/Q92H38B?47C1D60X";

uint8_t koch_record(koch_t *k, uint8_t correct)   /* rolling window */
{
    k->answered++;
    if (correct) k->correct++;
    if (k->answered >= KOCH_WINDOW) {            /* 20 answers */
        if (k->correct >= KOCH_PASS && k->level < koch_max()) { /* 18 */
            k->level++;
            up = 1;
        }
        k->answered = 0;
        k->correct = 0;
    }
    return up;
}

char koch_pick(const koch_t *k, koch_rng_t rnd)
{
    if (rnd() % 3u == 0)                 /* 1/3 newest character … */
        return KOCH_ORDER[k->level - 1];
    return KOCH_ORDER[rnd() % k->level]; /* 2/3 review of the set */
}
```

### 6.3 Iambic keyer (`src/core/iambic.c`, abridged)

Mode-A/B squeeze paddle state machine, tick-driven (75 lines total, no
allocations) — the piece `morseboy1` would need for any future send-practice
mode:

```c
static void start(iambic_t *k, uint8_t e)
{
    k->cur = e;
    k->state = IK_MARK;
    k->remaining = (e == KEY_DIT) ? k->dit : (uint16_t)(3u * k->dit);
    k->mem = 0;
}

static uint8_t next_element(const iambic_t *k, uint8_t p)
{
    uint8_t opp = opposite(k->cur);
    if ((p & BOTH) == BOTH)      return opp;   /* squeeze */
    if (k->mode == IAMBIC_B && k->mem) return opp; /* mode-B memory */
    if (p & opp)                 return opp;
    if (p & k->cur)              return k->cur;
    return 0;                                   /* done */
}

uint8_t iambic_tick(iambic_t *k, uint8_t p)
{
    /* idle: first paddle press starts dit or dah ... */
    if (p & opposite(k->cur))
        k->mem = 1;                    /* remember squeeze during mark */
    if (--k->remaining == 0) {
        if (k->state == IK_MARK) {         /* mark → element space */
            k->state = IK_SPACE;  k->remaining = k->dit;
        } else {                           /* space → next element or idle */
            uint8_t e = next_element(k, p);
            if (e) start(k, e); else k->state = IK_IDLE;
        }
    }
    return tone;
}
```

### 6.4 Decoder algorithms worth studying (no code — see originals)

- Goertzel mark/space detection with documented fist tolerance: xdemorse
  manual (§3.2) — GPL, read the manual, not the code.
- Optimal OOK pipeline (I/Q → MA → threshold → cross-correlation): RSCW
  algorithm page (§3.3) — GPL.
- Bayesian framing of every decoder decision: AG1LE blog post
  "Towards Bayesian Morse Decoder" (2013) and fldigi `cw.cxx` (§3.1) — GPL.
- Neural decoding in-browser: DeepCW repo + `deepcw-engine` ONNX models (§3.4)
  — MIT; the only permissive *decoder* implementation found.

## 7. Observations relevant to `morseboy1`

### 7.1 Koch order differs across projects

- `morseboy1` (docs/koch-quiz-spec.md): G4FON/Coach-Morse letters-only order
  `K M R S U A P T L O W I N J E F Y V G Q Z H B C D X`, X last, 25 levels.
- morse-wiz: LCWO order, 41 chars incl. digits/punctuation, X last.
- KochMorse/Dahdidahdit/LCWO: LCWO-derived orders.
All converge on "K M first, maximally-confusable letters far apart, X/Y/Q/Z
late". No compatibility constraint exists between orders, but matching LCWO
would make progress comparable to the most popular trainer.

### 7.2 Promotion rule is a solved problem

Everyone implements the same shape: rolling window of answers, promote at ~90%
(morse-wiz 18/20, cw-trainer >90%, this repo 9/10 in a window of 10). No
project found that demotes; none that weights the new character explicitly
except morse-wiz's 1-in-3 bias (§6.2), which directly addresses the "new
character gets lost in the growing set" problem Dahdidahdit solves by playing
slower after promotions instead.

### 7.3 Feature gaps seen across the landscape (candidates, not commitments)

Everything below exists in ≥2 open-source projects and is missing here:
sending practice with keyer timing feedback (morse-wiz, K3NG, Morse Flipper),
Farnsworth spacing (morse-wiz, mashu, cw-trainer, Dahdidahdit), digit/
punctuation expansion (morse-wiz, MorseBoy, cw-trainer), word/group drills
(morse-wiz copy drill, Dahdidahdit word-Koch), progress persistence (morse-wiz
MBC5 saves — impossible on a plain DMG cartridge without hacks; MorseBoy also
resets), noise/fading simulation (mashu, Dahdidahdit — needs APU noise, see
docs/sound.md), and receive/decoding at all (this ROM is send-and-quiz only;
all decoders in §3 are PC-side).

### 7.4 What not to copy

MorseBoy's source is private (releases repo only) — its RX/TX feature split is
fine to imitate as ideas, but no code may be reused. morse-gba, MorseWave
Nexus, 9M2PJU and Morse-Pi have no verifiable license files. All GPL projects
are idea sources only; pulling any of their code into this ISC ROM would
relicense the ROM under GPL.

---

*Method note: repository stats via `api.github.com/repos/...` and
`api.github.com/search/repositories` on 2026-12-05; license fields cross-checked
against actual LICENSE files fetched via the contents/raw API. Snippet sources
fetched from `raw.githubusercontent.com/benjaminmikiten/morse-wiz/main/src/core/`.*