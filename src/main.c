/* SPDX-License-Identifier: GPL-3.0-or-later */
/* morseboy1 — minimal Game Boy (DMG) demo built with GBDK-2020.
 *
 * Five screens:
 *
 *   Splash screen (SCREEN_SPLASH): a pixel-art vintage radio (10x7
 *   tiles of generated art, see the splash-art block below) with the
 *   title "morseboy1" beneath it and a blinking "press start" prompt.
 *   It is the launch screen (old-game style): shown once at boot,
 *   press start to enter the menu. There is no back navigation from
 *   the menu to this screen. The radio's dial carries the namesake:
 *   the SOS pattern drawn as dots-and-dashes, with frequency ticks
 *   and a tuning needle above them.
 *
 *   Menu (SCREEN_MENU): a four-item list — "ref", "quiz", "level",
 *   "send" — navigable with up/down, the current selection marked with
 *   a ">" arrow. Pressing A opens the selected screen; B does nothing
 *   (the welcome screen is one-way).
 *
 *   Reference screen (SCREEN_REF): shows one alphabet letter with its
 *   Morse code beneath it. Left/right cycles through all 26 letters
 *   (hold to keep cycling); Start plays the Morse code of the current
 *   letter (see play_morse()); B returns to the menu.
 *
 *   Quiz screen (SCREEN_QUIZ): the "listen quiz", a recognition version
 *   of the Koch method (docs/koch-quiz-spec.md). A letter is played in
 *   Morse — drawn from the current level's set (level N is the first
 *   N+1 letters of the Koch order K M R S U A P T L O W I N J E F Y V G
 *   Q Z H B C D X, so level 1 = K M and level 25 = all 26) — and the
 *   player picks it from the letters on screen: a 2x2 grid of four for
 *   a set of 4+ (answer plus three distractors from the set), or one
 *   row of 2 or 3 for the two small sets. Unknown letters never appear.
 *   A rolling window of the last 10 answers promotes one level on a
 *   correct answer once 9 of the 10 are right (no demotion); the
 *   feedback box then reads "LEVEL UP: ADD X" (or "ALL 26 LEARNED" once,
 *   when the 25th/last letter X is added). Top line: "lv N  score C/T"
 *   (level + session score), line 2: "new X" (the newest letter of the
 *   set, "new KM" on level 1). After a pick the result stays up for
 *   ~2.5 s in an inverted box (white on black, one-tile border), then
 *   the next letter is played at once. Up/down/left/right move the
 *   selection (one-row grids wrap left/right), A confirms the pick,
 *   Start replays the letter (blocking, like the reference screen), B
 *   returns to the menu. The A keyer is muted on this screen.
 *
 *   Send screen (SCREEN_SEND): the decoder trainer — the player sends,
 *   the ROM listens (docs/plan-send-decoder.md). Holding A sounds the
 *   keyer tone (the send screen owns the APU, like the quiz); the
 *   state machine classifies each element as dot/dash from the hold
 *   length, joins elements into a letter across short gaps, and decodes
 *   it against the A..Z table when the letter gap expires (or the
 *   4-element buffer fills). The centre shows the current element
 *   buffer with a live prefix-match letter, decoded letters appear with
 *   their element string and accumulate in a received line, and an
 *   unmatchable pattern appends "?" with an inverted flash of the
 *   element line. Start replays the last decoded letter (blocking);
 *   B returns to the menu, silencing any in-flight element.
 *
 *   Level screen (SCREEN_LEVEL): "start level" header, the current
 *   choice as "lv N", and the level's letter set wrapped from row 7
 *   ("set K M R S ..."). Left/right change the level 1..25 (hold to
 *   repeat, like the reference screen); A starts the quiz at that
 *   level, B returns to the menu. The A press that opens this screen is
 *   shielded for one frame (level_fresh), so it cannot also start the
 *   quiz. The choice is remembered in plain RAM (resets to 1 on
 *   power-off) and is also the level the "quiz" menu item starts at.
 *
 * Morse keyer: holding the A button sounds a ~500 Hz square wave (a
 * classic CW keyer tone); the tone lasts exactly as long as A is held,
 * on every screen except the quiz (there A is the answer key and the
 * buzz would sit on top of the Morse playback) and the send screen
 * (there the send state machine owns the APU exclusively, tone following
 * the filtered hold).
 * On the menu, pressing A also opens the selected screen. On the
 * reference screen, pressing Start plays the Morse code of the current
 * letter with play_morse(), blocking the main loop for the duration;
 * on the quiz screen, Start plays the current quiz letter the same way
 * (replay).
 *
 * Start, B and A navigation actions are debounced: the DMG joypad
 * auto-repeats a held button (33f initial delay, then a 9f cycle), so a
 * press edge alone would still fire rapidly while the button is held.
 * An action press is therefore only accepted when the button has been
 * fully released for KEY_DEBOUNCE frames.
 */

#include <gbdk/platform.h>
#include <gbdk/console.h>
#include <gbdk/font.h>
#include <stdio.h>
#include <string.h>
#include <rand.h>

/* --- Splash screen art ----------------------------------------------------
 *
 * Generated radio art: tools/make_splash_art.py -> assets/splash_radio.png
 * -> png2asset -> src/splash_radio.c (tiles + 10x7 tile map, committed;
 * regenerate with `make tiles`). The PNG
 * palette order is the DMG BGP index order, so no palette code is needed.
 */
#define SPLASH_TILE_BASE 0x66
#define SPLASH_TILES     70  /* 10x7 tiles, 16 bytes each */
extern const uint8_t splash_radio_tiles[SPLASH_TILES * 16];
extern const unsigned char splash_radio_map[SPLASH_TILES];

/* --- International Morse code for A..Z (index 0 = 'A', 25 = 'Z') ------- */
static const char *const MORSE[26] = {
    ".-",   /* A */
    "-...", /* B */
    "-.-.", /* C */
    "-..",  /* D */
    ".",    /* E */
    "..-.", /* F */
    "--.",  /* G */
    "....", /* H */
    "..",   /* I */
    ".---", /* J */
    "-.-",  /* K */
    ".-..", /* L */
    "--",   /* M */
    "-.",   /* N */
    "---",  /* O */
    ".--.", /* P */
    "--.-", /* Q */
    ".-.",  /* R */
    "...",  /* S */
    "-",    /* T */
    "..-",  /* U */
    "...-", /* V */
    ".--",  /* W */
    "-..-", /* X */
    "-.--", /* Y */
    "--..", /* Z */
};

/* --- Screens -----------------------------------------------------------
 *
 * All screens use the 20x18 character grid of the DMG console.
 */
#define SCREEN_SPLASH 0
#define SCREEN_MENU   1
#define SCREEN_REF    2
#define SCREEN_QUIZ   3
#define SCREEN_LEVEL  4
#define SCREEN_SEND   5

/* Menu items, in list order (row = 5 + index). */
#define MENU_ITEMS    4
static const char *const MENU_LABELS[MENU_ITEMS] = {
    "ref",  /* -> reference screen */
    "quiz", /* -> listen quiz screen */
    "level",/* -> level screen */
    "send"  /* -> decoder trainer (send) screen */
};

/* Splash screen: the radio art at tile-map (5,2)-(14,8), the title on
 * row 10 (centered on the radio's width), the prompt on row 12. The
 * prompt is redrawn in place by the main loop's blink (see below). */
static void draw_splash(void) {
    cls();
    set_bkg_data(SPLASH_TILE_BASE, SPLASH_TILES, splash_radio_tiles);
    set_bkg_based_tiles(5, 2, 10, 7, splash_radio_map, SPLASH_TILE_BASE);
    gotoxy(5, 10);
    printf("morseboy1");
    gotoxy(4, 12);
    printf("press start");
}

static void draw_menu(uint8_t sel) {
    uint8_t i;
    cls();
    gotoxy(8, 3);
    printf("menu");
    // Item text starts at column 7; the selection arrow sits in column 5.
    for (i = 0; i < MENU_ITEMS; i++) {
        gotoxy(7, (uint8_t)(5 + i));
        printf("%s", MENU_LABELS[i]);
    }
    gotoxy(5, (uint8_t)(5 + sel));
    putchar('>');
}

static void draw_alphabet(uint8_t idx) {
    const char *code = MORSE[idx];
    uint8_t len = 0;
    while (code[len]) len++;
    cls();
    // Letter on the right-middle column (the 20-column grid has no exact
    // center; column 10 looks centered for a single glyph).
    gotoxy(10, 5);
    putchar('A' + idx);
    // Code centered under the letter, small position counter top-left.
    gotoxy((uint8_t)(10 - (len - 1) / 2), 6);
    printf("%s", code);
    gotoxy(0, 0);
    printf("%d/26", idx + 1);
}

/* --- Koch quiz state ----------------------------------------------------
 *
 * The quiz is a recognition version of the Koch method (full spec in
 * docs/koch-quiz-spec.md): letters are played at a fixed 12 WPM, the
 * question pool is the whole set learned so far, and a rolling window
 * of the last 10 answers promotes one level on a correct answer once
 * 9 of the 10 are right (no demotion, at most one level per answer).
 * The state is plain RAM — there is no battery, so it resets on power-off
 * and the starting level is chosen on the level screen each session.
 */

/* Koch letter order (G4FON / Coach Morse, letters only) as A..Z indices:
 * level N is the set of the first N+1 letters — level 1 is the initial
 * pair K M, each level adds one letter, level 25 is all 26. */
static const uint8_t KOCH[26] = {
    10, 12, 17, 18, 20,  /* K M R S U */
     0, 15, 19, 11, 14,  /* A P T L O */
    22,  8, 13,  9,  4,  /* W I N J E */
     5, 24, 21,  6, 16,  /* F Y V G Q */
    25,  7,  1,  2,  3,  /* Z H B C D */
    23                      /* X */
};

/* --- Morse tone (sound channel 1, square wave) ---------------------------
 *
 * Channel 1's 11-bit period value d (NR13 = low 8 bits, NR14 bits 0..2)
 * gives a tone frequency of 131072 / (2048 - d) Hz: the period divider
 * is clocked at 1048576 Hz and the pulse wave is 8 samples long (Pan
 * docs). d = 1786 (0x6FA) gives 131072/262, about 500 Hz — a classic
 * Morse keyer pitch. (The higher the period value, the higher the
 * frequency.)
 *
 * Hardware quirks (Pan docs):
 *  - The APU is off by default and the sound registers are read-only
 *    until it is powered on by writing NR52 with bit 7 set. tone_on()
 *    therefore raises that bit first, then configures the channel.
 *    tone_off() powers the APU off, which stops channel 1 immediately
 *    and clears the channel state for the next press.
 *  - A channel is enabled by writing NR14 with bit 7 (the trigger) set;
 *    NR52's "channel on" bits are read-only. With the length timer
 *    disabled (NR14 bit 6 = 0) the tone continues until the APU is
 *    powered off, so one trigger per key press is enough — the tone
 *    lasts exactly as long as A is held.
 *  - NR12 sets a constant full volume (envelope disabled); the trigger
 *    reloads the volume from NR12 on each key press.
 */
#define TONE_NR11      0x30   /* NR11: 50% duty; length field unused (timer disabled) */
#define TONE_NR12      0xF0   /* NR12: VVVV=7 full volume, no envelope (EPPP=0) */
#define TONE_NR13      0xFA   /* NR13: period low  (d = 0x6FA = 1786, ~500 Hz) */
#define TONE_NR14      0x86   /* NR14: trigger (bit 7) + length off (bit 6) + period high 0b110 */
#define TONE_PAN       0x11   /* NR51: channel 1 to both speakers */
#define TONE_MASTER    0x77   /* NR50: master volume 7 left, 7 right */
#define TONE_NR52_ON   0x80   /* NR52: APU power on (bit 7) */
#define TONE_NR52_OFF  0x00   /* NR52: APU power off */

/* Key debounce: minimum frames the button must read as released before
 * a press edge is accepted. Must exceed the hardware repeat cycle (9f),
 * whose internal release phase is far shorter. */
#define KEY_DEBOUNCE 12

static void tone_on(void) {
    NR52_REG = TONE_NR52_ON;   /* power the APU on; other sound regs are read-only until this */
    NR10_REG = 0x00;           /* no period sweep */
    NR11_REG = TONE_NR11;
    NR12_REG = TONE_NR12;
    NR13_REG = TONE_NR13;
    NR14_REG = TONE_NR14;      /* trigger: channel 1 starts the tone */
    NR51_REG = TONE_PAN;       /* pan channel 1 to both speakers */
    NR50_REG = TONE_MASTER;
}

static void tone_off(void) {
    NR52_REG = TONE_NR52_OFF;  /* APU off: stops channel 1 immediately */
}

/* --- Morse playback -------------------------------------------------------
 *
 * play_morse() sounds a Morse string (dot = '.', dash = '-') on the
 * keyer tone with classic proportions: a dash is three dot-lengths, and
 * every element — including the last of the string — is followed by one
 * dot-length of silence. It is blocking: it waits each element and gap
 * out in a vsync() loop, so the caller yields the main loop for the
 * duration of the whole string (up to ~1.4 s for Q, "--.-": 84 frames).
 *
 * Speed: one dot-length = TONE_UNIT vblanks, 6 frames, about 100 ms
 * (~12 WPM) — comfortable for learning.
 */
#define TONE_UNIT 6  /* frames (vblanks) per dot-length, ~100 ms */

static void wait_frames(uint8_t n) {
    while (n > 0) {
        n--;
        vsync();
    }
}

static void play_morse(const char *code) {
    while (*code) {
        tone_on();
        wait_frames(*code == '-' ? TONE_UNIT * 3 : TONE_UNIT);
        tone_off();
        wait_frames(TONE_UNIT);  /* gap after each element */
        code++;
    }
}

/* --- Quiz (listen quiz) ---------------------------------------------------
 *
 * A letter is picked uniformly at random from the current level's set
 * (Koch[0..quiz_level], see the Koch block above) and its Morse code is
 * played with play_morse() (blocking; the APU is off when it returns),
 * then the set's letters are drawn as the options: a 2x2 grid of the
 * answer plus three distinct distractors for a set of 4+, or one centered
 * row of 2 or 3 letters for the two small sets. The pool is rotated by a
 * random offset for every size, so the answer is never in a fixed slot
 * (and the small sets' row order never encodes the answer).
 *
 * Controls: up/down/left/right move the selection (press edge only — no
 * hold-repeat; one-row grids wrap left/right, up/down is ignored), A
 * confirms the pick — and skips the feedback box (the next question
 * starts at once), Start replays the letter (handled in main's Start
 * block, like the reference screen), B returns to the menu (handled in
 * main's B block).
 *
 * Scoring and progression: quiz_total counts every answered question
 * ("seen"), quiz_correct the right ones; the screen shows "lv N  score
 * C/T" and the newest letter of the set ("new X"). Each answer is pushed
 * into the rolling 10-answer window (quiz_window, reset on level change);
 * a correct answer with a full window and >= 9 right promotes one level
 * (quiz_judge), which sets the feedback line to "LEVEL UP: ADD X" — or
 * "ALL 26 LEARNED" once, when the promotion completes the alphabet. The
 * result stays up for QUIZ_FEEDBACK_FRAMES (~2.5 s) in an inverted box
 * (white on black with a one-tile border, drawn with the recoloured
 * font, see draw_feedback_box()) reading "CORRECT", "WRONG, IT WAS X",
 * "LEVEL UP: ADD X" or "ALL 26 LEARNED". Then the next question starts,
 * which plays its letter at once — so the tone is the cue that the new
 * question is up. An A press (press edge, debounced like the confirm)
 * skips the box early: the next question starts on that frame.
 */
#define QUIZ_ANSWER     0 /* state: waiting for the player's pick */
#define QUIZ_FEEDBACK   1 /* state: showing the feedback box */
#define QUIZ_FEEDBACK_FRAMES 150 /* frames the feedback box stays up */
#define QUIZ_PROMOTE    9  /* right answers in a full window to promote */
#define QUIZ_MAX_LEVEL  25 /* the level holding all 26 letters */

/* First of the two DIV_REG samples <rand.h> recommends for seeding: read
 * when Start opens the menu, mixed with a second sample in quiz_start(). */
static uint8_t rand_seed_hi = 0;

static uint8_t quiz_level = 1;  /* Koch level 1..25 (set by quiz_start) */
static uint8_t quiz_qsize = 2;  /* set size of the current question (the
                                  level when it was posed) — the option
                                  layout must not change mid-question when
                                  a promotion raises quiz_level */
static uint8_t quiz_total = 0;  /* questions answered (seen), all levels */
static uint8_t quiz_correct = 0;/* right picks */
static uint8_t quiz_answer = 0; /* A..Z index of the current letter */
static uint8_t quiz_opts[4];    /* A..Z index of the grid options (set size) */
static uint8_t quiz_sel = 0;    /* selected option, 0..set size-1 */
static uint8_t quiz_fresh = 0;  /* 1 on the frame quiz_start() ran */
static uint8_t quiz_state = QUIZ_ANSWER;
static uint8_t quiz_feedback = 0;/* frames of feedback left */
static char quiz_msg[16];        /* feedback-box line of the current box */

/* Rolling window of the last 10 answers of the current level (1 =
 * correct): full with >= QUIZ_PROMOTE right, a correct answer promotes
 * and the window resets for the new level. */
static uint8_t quiz_window[10];
static uint8_t quiz_wcount = 0;   /* answers in the window, <= 10 */
static uint8_t quiz_wcorrect = 0; /* right answers in the window */
static uint8_t quiz_all26 = 0;    /* "ALL 26 LEARNED" already shown */

static uint8_t start_level = 1;   /* level-screen selection 1..25; also the
                                    level the "quiz" menu item starts at
                                    (plain RAM, resets to 1 on power-off) */
static uint8_t level_fresh = 0;   /* 1 on the frame after entry: shields A */

/* Option grid: 2x2, letters at (6,6) (15,6) (6,11) (15,11); the
 * selection mark sits one column left of the letter. Rows 7-9 (between
 * the two option rows) hold the inverted feedback box, row 1/14/15 the
 * score and hints. */
static const uint8_t QUIZ_COL[4] = {6, 15, 6, 15};
static const uint8_t QUIZ_ROW[4] = {6, 6, 11, 11};

#define QUIZ_DRAW_ANSWER  0 /* mark: ">" on the selected option */
#define QUIZ_DRAW_FEEDBACK 1 /* inverted feedback box (quiz_msg) */

/* Inverted (white-on-black) feedback box.
 *
 * GBDK's font system (gbdk/font.h) loads a recoloured copy of the
 * console font instead of building the tiles by hand. The plain console
 * font is loaded at boot; the inverted copy is loaded on the first quiz
 * start (quiz_start), because its slot is occupied by the splash radio
 * art until then:
 *
 *   font_init();
 *   font_color(DMG_BLACK, DMG_WHITE);   // foreground dark, background light
 *   console_font = font_load(font_ibm); // base tile 0x00: the plain font
 *   // ... boot: draw_splash() blits the radio art to base tile 0x66 ...
 *   font_color(DMG_WHITE, DMG_BLACK);   // foreground light, background dark
 *   inv_font = font_load(font_ibm);     // base tile 0x66: white on black
 *   font_set(console_font);             // normal text uses the plain font
 *
 * The first font_load after font_init() lands at base tile 0x00 (the same
 * slot the console font already occupies, so normal text is unchanged);
 * the second lands at 0x66-0xCB, replacing the splash radio's 70 tiles
 * (0x66-0xA5) — the splash is gone by the first quiz, so that is fine.
 * With font_color(white, black) the
 * recoloured font's glyphs are palette index 0 (lightest) on a field of
 * index 3 (darkest) — a bit-wise invert of the plain font — and its space
 * glyph is a solid black tile. Both loads take the GBDK-2020 102-tile IBM
 * font (the count lives in the font data, so a 96-tile font from an older
 * GBDK would put the second load at 0x60 instead), leaving 0xCC-0xFF of
 * the tile space free. INV_FONT_BASE in tools/screenshot.py must track
 * this base tile.
 *
 * draw_feedback_box() switches to inv_font and prints the line with one
 * leading and one trailing space: the space glyphs are the solid black
 * fill, so the three-row box (a space row above and below the text row)
 * reads as one black rectangle with white text, then switches back to the
 * console font. The console does the tile-map writes with its own VRAM-safe
 * timing, so no hand-written waits are needed. */
static font_t console_font;  /* plain console font, base tile 0x00 */
static font_t inv_font;      /* recoloured white-on-black font, base tile 0x66 */

/* --- Centered dot/dash glyph patch ---------------------------------------
 *
 * The stock IBM glyphs sit at different heights — '.' on the baseline,
 * '-' at mid-height — so a code string like ".-." reads ragged. After
 * each font_load() both tiles are redrawn as 2px-tall marks centred on
 * rows 3-4 of the 8x8 cell: the dot a 2x2 block (cols 3-4), the dash a
 * 6x2 bar (cols 1-6), so dots and dashes share one level (the splash
 * art's dial pattern uses the same idea at pixel scale).
 *
 * The font maps character c to tile base + (c - 0x20) — the mapping
 * tools/screenshot.py decodes tile rows with — so '-' is tile 0x0D and
 * '.' is 0x0E: adjacent, and one two-tile set_bkg_data() covers both.
 *
 * Tile data is the on-VRAM format (docs/pixel-verification.md): 16 bytes
 * per tile, two bytes per row — low bitplane then high — bit 7 the
 * leftmost pixel. The console font paints glyphs in palette index 3
 * (DMG_BLACK, 0b11) on index 0 (DMG_WHITE, 0b00); the inverted font the
 * other way round (see the feedback-box comment above), so each glyph
 * exists in two colourings below. font_load() copies the tiles once and
 * font_set() never rewrites tile data, so the patch survives font
 * switches. */
#define CONSOLE_FONT_BASE 0x00 /* first font_load after font_init() */
#define INV_FONT_BASE     0x66 /* second font_load; the splash art's slot */
#define MORSE_DASH_TILE   0x0D /* '-' = 0x2D - 0x20 */
#define MORSE_DOT_TILE    0x0E /* '.' = 0x2E - 0x20 */

/* Dash tile then dot tile, for set_bkg_data(base + MORSE_DASH_TILE, 2, ..).
 * Plain: glyph bytes 0xFF/0xFF (index 3) on 0x00/0x00 (index 0). */
static const uint8_t morse_tiles_plain[32] = {
    /* '-' — 6x2 bar on rows 3-4 (bytes 6-9), cols 1-6 (mask 0x7E) */
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x7E, 0x7E,
    0x7E, 0x7E,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    /* '.' — 2x2 block on rows 3-4, cols 3-4 (mask 0x18) */
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x18, 0x18,
    0x18, 0x18,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
};

/* Inverted: glyph bytes 0x00/0x00 (index 0) on 0xFF/0xFF (index 3). */
static const uint8_t morse_tiles_inv[32] = {
    /* '-' */
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0x81, 0x81,
    0x81, 0x81,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    /* '.' */
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xE7, 0xE7,
    0xE7, 0xE7,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
};

/* Redraw the '-' and '.' glyph tiles of the font at `base` (the two tiles
 * are adjacent, dash first). Call right after font_load(), inside the
 * surrounding DISPLAY_OFF window like the load itself. */
static void patch_morse_glyphs(uint8_t base, const uint8_t *tiles) {
    set_bkg_data((uint8_t)(base + MORSE_DASH_TILE), 2, tiles);
}

/* Draw the feedback line as an inverted box: white text on a solid black
 * field, three rows tall, centered, with a one-tile border (the border and
 * the word padding are the font's solid black space glyph). It fits between
 * the option rows (6 and 11): longest line "WRONG, IT WAS X" is 15 chars,
 * 17 wide with padding, leaving one column of margin each side. */
static void draw_feedback_box(const char *s) {
    uint8_t len = 0;
    while (s[len]) len++;
    uint8_t w = (uint8_t)(len + 2);
    uint8_t x0 = (uint8_t)((20 - w) / 2);
    uint8_t i;
    font_set(inv_font);
    gotoxy(x0, 7);              /* top border: w solid-black spaces */
    for (i = 0; i < w; i++)
        putchar(' ');
    gotoxy(x0, 8);              /* text row: space, line, space */
    putchar(' ');
    for (i = 0; i < len; i++)
        putchar(s[i]);
    putchar(' ');
    gotoxy(x0, 9);              /* bottom border: w solid-black spaces */
    for (i = 0; i < w; i++)
        putchar(' ');
    font_set(console_font);
}

static void draw_quiz(uint8_t mode) {
    uint8_t size = quiz_qsize;
    /* How many options are actually on screen: the 2x2 grid always shows
     * four (the answer plus three distractors), the small sets show all
     * of their letters. The layout arrays hold four at most, so this is
     * the loop bound for the option draws below. */
    uint8_t nopt = (size >= 4) ? 4 : size;
    uint8_t cols[4], rows[4];
    uint8_t i, len = 0;
    char line[24];
    cls();
    /* Row 1: level + session score, centered. It is at most 20 chars
     * ("lv 25  score 255/255"), so it always fits on one line. */
    sprintf(line, "lv %u  score %u/%u", quiz_level, quiz_correct, quiz_total);
    while (line[len]) len++;
    gotoxy((uint8_t)((20 - len) / 2), 1);
    printf("%s", line);
    /* Row 2: the letter most recently added to the set (level 1 is the
     * initial pair, so it shows both). */
    gotoxy(7, 2);
    if (quiz_level == 1) {
        printf("new KM");
    } else {
        printf("new %c", (char)('A' + KOCH[quiz_level]));
    }
    /* Option layout: the 2x2 grid for a set of 4+; one centered row for
     * the two small sets (docs/koch-quiz-spec.md section 7.1). It is
     * derived from the question's own set size (quiz_qsize), so a
     * promotion mid-feedback keeps the answered question's options as
     * they were on screen. */
    if (size >= 4) {
        for (i = 0; i < 4; i++) {
            cols[i] = QUIZ_COL[i];
            rows[i] = QUIZ_ROW[i];
        }
    } else if (size == 3) {
        cols[0] = 7;  cols[1] = 10; cols[2] = 13;
        rows[0] = 6;  rows[1] = 6;  rows[2] = 6;
    } else { /* size == 2 */
        /* Three-column spacing (like the size-3 row): the selection mark
         * is drawn one column left of the letter, so adjacent columns
         * would let option 1's mark overwrite option 0's letter. */
        cols[0] = 8;  cols[1] = 11;
        rows[0] = 6;  rows[1] = 6;
    }
    for (i = 0; i < nopt; i++) {
        gotoxy(cols[i], rows[i]);
        putchar((char)('A' + quiz_opts[i]));
    }
    if (mode == QUIZ_DRAW_ANSWER) {
        gotoxy((uint8_t)(cols[quiz_sel] - 1), rows[quiz_sel]);
        putchar('>');
    } else { /* QUIZ_DRAW_FEEDBACK */
        draw_feedback_box(quiz_msg);
    }
    gotoxy(3, 14);
    printf("A:pick B:menu");
    gotoxy(4, 15);
    printf("start:replay");
}

/* Push one answer into the rolling 10-answer window; the oldest drops
 * out once the window is full. */
static void quiz_record(uint8_t ok) {
    uint8_t i;
    if (quiz_wcount < 10) {
        quiz_window[quiz_wcount] = ok;
        quiz_wcount++;
    } else {
        quiz_wcorrect -= quiz_window[0];
        for (i = 0; i < 9; i++)
            quiz_window[i] = quiz_window[i + 1];
        quiz_window[9] = ok;
    }
    if (ok) quiz_wcorrect++;
}

/* Choose the feedback line for one answered question and apply the Koch
 * promotion rule: on a correct answer, a full window with
 * >= QUIZ_PROMOTE right raises the level by one (at most one per answer,
 * never demoted) and the window resets for the new level. */
static void quiz_judge(uint8_t ok) {
    if (ok && quiz_wcount == 10 && quiz_wcorrect >= QUIZ_PROMOTE
            && quiz_level < QUIZ_MAX_LEVEL) {
        quiz_level++;
        quiz_wcount = 0;
        quiz_wcorrect = 0;
        if (quiz_level == QUIZ_MAX_LEVEL) {
            /* The promotion added the last letter (X). */
            if (!quiz_all26) {
                strcpy(quiz_msg, "ALL 26 LEARNED");
                quiz_all26 = 1;
            } else {
                strcpy(quiz_msg, "CORRECT");
            }
        } else {
            sprintf(quiz_msg, "LEVEL UP: ADD %c", (char)('A' + KOCH[quiz_level]));
        }
    } else if (ok) {
        strcpy(quiz_msg, "CORRECT");
    } else {
        sprintf(quiz_msg, "WRONG, IT WAS %c", (char)('A' + quiz_answer));
    }
}

static void quiz_new_question(void) {
    uint8_t size = (uint8_t)(quiz_level + 1);
    uint8_t pool[4];
    quiz_qsize = size;
    uint8_t used[26];
    uint8_t i;
    uint8_t j, n;
    for (i = 0; i < 26; i++) used[i] = 0;
    /* Answer: uniform from the current level's set. */
    quiz_answer = KOCH[rand() % size];
    used[quiz_answer] = 1;
    pool[0] = quiz_answer;
    /* The rest of the options come from the same set, so no unknown
     * letter ever appears on screen. */
    i = 1;
    while (i < size && i < 4) {
        uint8_t d = KOCH[rand() % size];
        if (!used[d]) {
            used[d] = 1;
            pool[i] = d;
            i++;
        }
    }
    /* Rotate the pool so the answer is not always in slot 0. For a set
     * of 4+ this is the grid's existing rotation; for the small sets it
     * also shuffles the one-row order, which previously sat answer-first
     * and so let the row itself reveal the answer (level 1's row read
     * "K M" or "M K": the first letter was always the played one). */
    n = (uint8_t)((size >= 4) ? 4 : size);
    i = (uint8_t)(rand() % n);
    for (j = 0; j < n; j++)
        quiz_opts[j] = pool[(uint8_t)(1 + j + i) % n];
    quiz_sel = 0;
    draw_quiz(QUIZ_DRAW_ANSWER);
    play_morse(MORSE[quiz_answer]); /* blocking; leaves the APU off */
}

/* Load the inverted feedback font (white on black) on first use, not at
 * boot: it lands at base tile 0x66 — the slot of the second font_load —
 * which is exactly where the splash radio's tiles sit, so the radio art
 * is replaced by the font the first time an inverted surface is set up
 * (the first quiz, or entering the send screen, which both pre-load it).
 * A second load would
 * advance the base to 0xCC, so this must run at most once; the inv_font
 * guard makes every later call a no-op. font_load() selects the font it
 * loads, so restore the console font afterwards. The LCD is off while
 * the 102 tiles are written, so no half-updated pattern. INV_FONT_BASE
 * in tools/screenshot.py must track this base. */
static void load_inv_font(void) {
    if (inv_font != 0) return;
    DISPLAY_OFF;
    font_color(DMG_WHITE, DMG_BLACK);
    inv_font = font_load(font_ibm);
    patch_morse_glyphs(INV_FONT_BASE, morse_tiles_inv);
    font_set(console_font);
    DISPLAY_ON;
}

static void quiz_start(uint8_t level) {
    load_inv_font();
    quiz_level = level;
    quiz_total = 0;
    quiz_correct = 0;
    quiz_wcount = 0;
    quiz_wcorrect = 0;
    quiz_all26 = 0;
    quiz_state = QUIZ_ANSWER;
    quiz_feedback = 0;
    quiz_qsize = 2; /* quiz_new_question() sets the real size */
    /* The quiz is opened with an A press; that same press must not count
     * as the answer to question 1. quiz_fresh shields the entry frame
     * (the menu/level-screen handler and the quiz handler run in the
     * same loop iteration, so the press edge is still live there). */
    quiz_fresh = 1;
    initrand((uint16_t)(((uint16_t)rand_seed_hi << 8) | DIV_REG));
    quiz_new_question();
}

/* --- Send screen (decoder trainer) ----------------------------------------
 *
 * The player taps Morse on A: the ROM sounds the keyer tone while the
 * button is held and classifies each element as dot/dash from the hold
 * length, joins elements into letters with the standard CW gap
 * proportions, decodes against the A..Z table and shows the result live.
 * The quiz is the recognition counterpart; here the player sends and the
 * ROM listens.
 *
 * Constants (docs/plan-send-decoder.md §2), in vblank frames at 60 Hz:
 *   TONE_UNIT       6   one dot length (~100 ms, shared with the keyer)
 *   SEND_DASH_MIN   12  hold >= this classifies the element as a dash
 *   SEND_GLUE_F      4  false-release window: a release shorter than this
 *                       is absorbed as one continuous hold (PyBoy emits no
 *                       false releases; real hardware buttons can bounce)
 *   SEND_INTRA_MAX  12  a press this soon after the element commit keeps
 *                       the letter open (generator intra-letter gap is 6f)
 *   SEND_LETTER_GAP 15  silence this long ends the letter even if the
 *                       player keeps tapping (generator letter gap 18f,
 *                       word gap 42f, both land past it)
 *
 * The element buffer holds at most 4 elements (every A..Z code is <= 4);
 * filling it force-decodes without waiting for the gap timer. A buffer
 * that matches no code appends '?' and flashes the element line inverted
 * for ~30 frames. Start replays the last decoded letter (blocking); B
 * silences the keyer, discards the in-flight letter and returns to the
 * menu. This screen owns the APU exclusively: the generic A-keyer branch
 * in main() skips it, so the tone follows the filtered hold exactly.
 */

#define SEND_IDLE      0 /* waiting for the first element of a letter */
#define SEND_TONING    1 /* A held: keyer tone on, counting the hold */
#define SEND_GLUE      2 /* A released: false-release window, then commit */
#define SEND_GAP       3 /* element committed, letter still open */

#define SEND_DASH_MIN   (2 * TONE_UNIT)      /* 12f: hold >= this = dash */
#define SEND_GLUE_F     4                    /* false-release window */
#define SEND_INTRA_MAX  (2 * TONE_UNIT)      /* 12f: press soon = same letter */
#define SEND_LETTER_GAP ((TONE_UNIT * 5) / 2) /* 15f: silence ends the letter */
#define SEND_BUF_MAX    4                    /* longest A..Z code, in elements */
#define SEND_FLASH      30                   /* '?' flash, in frames */
#define SEND_RX_MAX     60                   /* received line capacity */

typedef struct {
    uint8_t state;          /* SEND_IDLE / TONING / GLUE / GAP */
    uint8_t hold;           /* frames A has been held in this element */
    uint8_t glue;           /* frames since the release opened the window */
    uint8_t gap;            /* frames of silence since the last release */
    uint8_t buf[SEND_BUF_MAX]; /* element buffer: 0 = dot, 1 = dash */
    uint8_t buflen;
    uint8_t fresh;          /* 1 on the frame after entry: shields the A
                               press that opened the screen */
    uint8_t flash;          /* '?' feedback: frames left, 0 = off */
    uint8_t last;           /* last decoded letter index, 0xFF = none */
    char rx[SEND_RX_MAX + 1]; /* received line, NUL-terminated */
} SendState;

static SendState send;

/* Append one char to the received line; when full, the oldest scrolls
 * off the left end (memmove keeps the line NUL-terminated). Display
 * only: never feeds any other screen. */
static void send_rx_append(char c) {
    uint8_t len = (uint8_t)strlen(send.rx);
    if (len >= SEND_RX_MAX) {
        /* Scroll the oldest char off the left end. The memmove shifts
         * SEND_RX_MAX-1 bytes, leaving rx[SEND_RX_MAX-1] stale, so drop the
         * count here rather than re-running strlen (which would still see
         * that stale byte and let the append write past the NUL). */
        memmove(send.rx, send.rx + 1, SEND_RX_MAX - 1);
        len--;
    }
    send.rx[len] = c;
    send.rx[len + 1] = '\0';
}

/* The unique A..Z letter whose code starts with the element buffer, or
 * 0xFF when the buffer is not a prefix of exactly one code (zero or
 * several matches). Drives the live prefix preview while a letter is in
 * flight; a full buffer that matches nothing is the '?' case. A match
 * alone does not end the scan: a second match means ambiguity ('*'),
 * so the loop bails out as soon as one shows up. */
static uint8_t send_prefix(void) {
    uint8_t i, k, found = 0xFF;
    for (i = 0; i < 26; i++) {
        const char *code = MORSE[i];
        for (k = 0; k < send.buflen; k++)
            if (code[k] != (send.buf[k] ? '-' : '.')) break;
        if (k != send.buflen) continue;
        if (found != 0xFF) return 0xFF; /* second match: ambiguous */
        found = i;
    }
    return found;
}

/* --- Send-screen drawing --------------------------------------------------
 *
 * Full redraw on entry (send_start); afterwards only the rows whose
 * content changed (element commit, decode, flash start/end) are redrawn,
 * the same dirty-flag discipline as the quiz feedback box. The keyer tone
 * is owned by the state machine in main(), never by the drawing code.
 */

/* Row 5: the element buffer, joined with spaces ("- . ."), centered.
 * Clears the row first so a shrinking buffer leaves no stale glyphs. */
static void send_draw_buf(void) {
    char line[2 * SEND_BUF_MAX];
    uint8_t i, len = 0;
    for (i = 0; i < send.buflen; i++) {
        if (i) line[len++] = ' ';
        line[len++] = send.buf[i] ? '-' : '.';
    }
    line[len] = '\0';
    gotoxy(0, 5);
    puts("                    ");
    if (len) {
        gotoxy((20 - len) / 2, 5);
        puts(line);
    }
}

/* Rows 7-8: the decode row. While a letter is in flight (buffer
 * non-empty) it shows the live prefix match ('*' when the buffer is no
 * prefix of exactly one code); once idle it shows the last decoded
 * letter with its element string under it, and keeps it until the next
 * letter's first element commits. */
static void send_draw_decode(void) {
    char code[SEND_BUF_MAX + 1];
    uint8_t i, idx;
    gotoxy(0, 8);
    puts("                    ");
    if (send.buflen) {
        idx = send_prefix();
        gotoxy(10, 7);
        putchar(idx == 0xFF ? '*' : (char)('A' + idx));
        return;
    }
    if (send.last == 0xFF) {
        gotoxy(10, 7);
        putchar(' ');
        return;
    }
    gotoxy(10, 7);
    putchar((char)('A' + send.last));
    for (i = 0; MORSE[send.last][i] != '\0'; i++)
        code[i] = MORSE[send.last][i];
    code[i] = '\0';
    gotoxy((uint8_t)(10 - (strlen(code) - 1) / 2), 8);
    puts(code);
}

/* Rows 10..: the received line as one text flow, wrapping past column 19
 * onto the next row (the flow starts at row 10, column 0). */
static void send_draw_rx(void) {
    uint8_t i, x = 0, y = 10;
    uint8_t len = (uint8_t)strlen(send.rx);
    for (i = 0; i < len; i++) {
        if (x >= 20) { x = 0; y++; }
        gotoxy(x, y);
        putchar(send.rx[i]);
        x++;
    }
}

static void draw_send(void) {
    cls();
    gotoxy(8, 1);
    puts("send");
    send_draw_buf();
    send_draw_decode();
    send_draw_rx();
    gotoxy(1, 17);
    puts("b:menu  start:play");
}

/* Inverted redraw of row 5 for the '?' flash: the failed element string
 * white-on-black via the quiz's inverted font, with one space of padding
 * each side (the space glyph is the solid black fill), centered like
 * draw_feedback_box() — the same idiom at a smaller scale, one row.
 * The caller must still hold the failed buffer: send_decode() calls this
 * before clearing it. */
static void send_draw_flash(void) {
    /* The padding spaces are part of the string so the whole flash is one
     * puts(): GBDK-2020's puts() leaves the cursor at the START OF THE NEXT
     * LINE, so a putchar(' ') after puts() would land at (0, y+1) and paint
     * a stray solid-black inverted-space tile off the left edge (row 6). */
    char line[2 * SEND_BUF_MAX + 3]; /* " " + elements + " " + NUL */
    uint8_t i, len = 0, w, x0;
    line[len++] = ' ';
    for (i = 0; i < send.buflen; i++) {
        if (i) line[len++] = ' ';
        line[len++] = send.buf[i] ? '-' : '.';
    }
    line[len++] = ' ';
    line[len] = '\0';
    w = len;
    x0 = (uint8_t)((20 - w) / 2);
    load_inv_font();
    font_set(inv_font);
    gotoxy(x0, 5);
    puts(line);
    font_set(console_font);
}

/* Decode the element buffer against the table. At a letter boundary the
 * buffer is a complete letter, so match it *exactly* against the codes —
 * a full "..." is S, not the ambiguous prefix it shares with V ("...-").
 * (The live preview in send_draw_decode() keeps using the prefix match,
 * where the ambiguity is meaningful: "..." could still become V.) A match
 * appends the letter and keeps it on the decode row; no exact match
 * appends '?' and starts the inverted flash of the element line. Clears
 * the buffer. */
static void send_decode(void) {
    uint8_t i, idx = 0xFF;
    for (i = 0; i < 26; i++) {
        const char *code = MORSE[i];
        uint8_t k = 0;
        while (k < send.buflen && code[k] != '\0' &&
               code[k] == (send.buf[k] ? '-' : '.'))
            k++;
        if (k == send.buflen && code[k] == '\0') { idx = i; break; }
    }
    if (idx != 0xFF) {
        send.last = idx;
        send_rx_append((char)('A' + idx));
    } else {
        send.last = 0xFF;
        send_rx_append('?');
        send.flash = SEND_FLASH;
        send_draw_flash(); /* row 5 still holds the failed pattern */
    }
    send.buflen = 0;
    send_draw_rx(); /* the rx line only ever grows or scrolls */
}

/* Reset the screen on entry: all send state is plain RAM, so this also
 * defines the power-off reset. The entry frame itself is shielded with
 * send.fresh (the menu handler and this screen's handler run in the same
 * loop iteration, so the opening press edge is still live here). */
static void send_start(void) {
    uint8_t i;
    /* Pre-load the inverted '?' font here, at entry, exactly as quiz_start
     * does. Loading it lazily from send_draw_flash() would stall the frame
     * that first decodes a '?' (the 102-tile VRAM write), freezing the keyer
     * mid-letter; at entry the cost is absorbed by the screen transition. */
    load_inv_font();
    send.state = SEND_IDLE;
    send.hold = 0;
    send.glue = 0;
    send.gap = 0;
    send.buflen = 0;
    send.flash = 0;
    send.last = 0xFF;
    send.rx[0] = '\0';
    for (i = 0; i < SEND_BUF_MAX; i++) send.buf[i] = 0;
    send.fresh = 1;
    draw_send();
}

/* --- Level screen ---------------------------------------------------------
 *
 * "start level" header (row 4), the choice as "lv N" (row 6, centered)
 * and the level's letter set wrapped from row 7 as one text flow
 * ("set K M R S ..."), the hint line on row 15. Left/right change the
 * level 1..25 with hold-repeat (main loop), A starts the quiz at that
 * level, B returns to the menu. The screen doubles as a letter-set
 * reference for any level.
 */

/* Put one character of the set flow, wrapping past column 19 onto the
 * next row (the flow starts at row 7, column 0). */
static void lvl_put(uint8_t *x, uint8_t *y, char c) {
    if (*x >= 20) {
        *x = 0;
        (*y)++;
    }
    gotoxy(*x, *y);
    putchar(c);
    (*x)++;
}

static void draw_level(void) {
    uint8_t size = (uint8_t)(start_level + 1);
    uint8_t i, x = 0, y = 7;
    uint8_t len = 0;
    char line[8];
    cls();
    gotoxy(4, 4);
    printf("start level");
    sprintf(line, "lv %u", start_level);
    while (line[len]) len++;
    gotoxy((uint8_t)((20 - len) / 2), 6);
    printf("%s", line);
    lvl_put(&x, &y, 's');
    lvl_put(&x, &y, 'e');
    lvl_put(&x, &y, 't');
    lvl_put(&x, &y, ' ');
    for (i = 0; i < size; i++) {
        lvl_put(&x, &y, (char)('A' + KOCH[i]));
        if (i + 1 < size) lvl_put(&x, &y, ' ');
    }
    gotoxy(3, 15);
    printf("A:start B:menu");
}

void main(void) {
    // Four-shade DMG palette: the splash radio art uses light gray
    // (index 1) and dark gray (index 2). The console font's glyphs use
    // only indices 0 and 3, so every text screen renders exactly as it
    // did under the old two-color palette (index 1 was white then).
    BGP_REG = DMG_PALETTE(DMG_WHITE, DMG_LITE_GRAY, DMG_DARK_GRAY, DMG_BLACK);

    // Turn the LCD off so VRAM writes are deterministic. The boot ROM
    // leaves its logo on screen: scroll registers are mid-animation and
    // tile-map entries sit around the middle of the screen.
    DISPLAY_OFF;
    SCX_REG = 0;
    SCY_REG = 0;

    // Load the console font at base tile 0x00 (see the feedback-box
    // comment above for the inverted font). Only the console font is
    // loaded at boot: the second font_load would land at base tile 0x66,
    // exactly where draw_splash() blits the radio art, so the inverted
    // font is deferred to the first quiz start (quiz_start).
    font_init();
    font_color(DMG_BLACK, DMG_WHITE);
    console_font = font_load(font_ibm);
    patch_morse_glyphs(CONSOLE_FONT_BASE, morse_tiles_plain);

    draw_splash();

    DISPLAY_ON;

    uint8_t screen = SCREEN_SPLASH;
    uint8_t splash_blink = 0;  /* frame counter for the splash prompt blink */
    uint8_t splash_prompt = 1; /* "press start" text currently on screen */
    uint8_t menu_sel = 0;      /* menu selection: index into MENU_LABELS */
    uint8_t letter = 0;        /* A..Z index on the reference screen */
    uint8_t tone_playing = 0;
    uint8_t jprev = 0;         /* previous frame's joypad, for press edges */
    uint8_t rep_left = 8;      /* hold-repeat countdowns (frames) for left/right */
    uint8_t rep_right = 8;
    uint8_t start_quiet = 0xFF;/* frames since Start/B/A last read as released */
    uint8_t b_quiet = 0xFF;
    uint8_t a_quiet = 0xFF;

    /* Statics are zero-initialised; levels are 1-based. */
    start_level = 1;

    while (1) {
        vsync();
        uint8_t j = joypad();
        uint8_t pressed = (uint8_t)(j & ~jprev);
        jprev = j;

        /* A: keyer tone, on every screen except the quiz and the send
         * screen (level-based: on while held). On the quiz screen A is the
         * answer key, so the buzz would sit on top of the Morse playback;
         * on the send screen the send state machine owns the APU
         * exclusively, so the tone follows its filtered hold exactly. */
        if (screen != SCREEN_QUIZ && screen != SCREEN_SEND) {
            if (j & J_A) {
                if (!tone_playing) {
                    tone_on();
                    tone_playing = 1;
                }
            } else {
                if (tone_playing) {
                    tone_off();
                    tone_playing = 0;
                }
            }
        }

        /* Splash screen: blink the "press start" prompt every 30 frames
         * (0.5 s on, 0.5 s off); 11 spaces clear the line. The splash is
         * one-way (Start leaves it, nothing returns to it), so no other
         * state lives here. */
        if (screen == SCREEN_SPLASH) {
            if (++splash_blink == 30) {
                splash_blink = 0;
                splash_prompt = !splash_prompt;
                gotoxy(4, 12);
                printf("%s", splash_prompt ? "press start" : "           ");
            }
        }

        /* Start: open the menu from the splash screen. Press edge only,
         * debounced by the release window: holding Start (including the
         * hardware auto-repeat) fires exactly once. */
        if (j & J_START) {
            if ((pressed & J_START) && start_quiet >= KEY_DEBOUNCE) {
                if (screen == SCREEN_SPLASH) {
                    rand_seed_hi = DIV_REG; /* first RNG seed sample */
                    screen = SCREEN_MENU;
                    draw_menu(menu_sel);
                } else if (screen == SCREEN_REF) {
                    /* Play the Morse code of the current letter. This
                     * blocks, and play_morse() ends with the APU off,
                     * so drop the keyer flag: if A is also held, the
                     * keyer tone simply comes back on next frame. */
                    play_morse(MORSE[letter]);
                    tone_playing = 0;
                } else if (screen == SCREEN_QUIZ) {
                    /* Replay the current quiz letter (same blocking
                     * pattern as the reference screen). Skipped while
                     * the feedback box is up. */
                    if (quiz_state == QUIZ_ANSWER) {
                        play_morse(MORSE[quiz_answer]);
                        tone_playing = 0;
                    }
                } else if (screen == SCREEN_SEND) {
                    /* Replay the last decoded letter (same blocking
                     * pattern as the reference screen); skipped when
                     * nothing has decoded yet. play_morse() leaves the
                     * APU off, so drop the keyer flag and reset the
                     * in-flight letter: the playback owns the APU, so
                     * any element being held is discarded. */
                    if (send.last != 0xFF) {
                        play_morse(MORSE[send.last]);
                        tone_playing = 0;
                        send.state = SEND_IDLE;
                        send.buflen = 0;
                        send.hold = 0;
                        send.glue = 0;
                        send.gap = 0;
                        send.flash = 0;
                        send_draw_buf();
                        send_draw_decode();
                    }
                }
            }
            start_quiet = 0;
        } else {
            if (start_quiet < 0xFF) {
                start_quiet++;
            }
        }

        /* B: back from a mode to the menu. The splash screen is the
         * welcome/launch screen, so B does nothing on the menu.
         * Debounced like Start. */
        if (j & J_B) {
            if ((pressed & J_B) && b_quiet >= KEY_DEBOUNCE) {
                if (screen == SCREEN_SEND) {
                    /* B mid-element or mid-letter: silence the keyer
                     * (the send machine owns it here) and discard the
                     * in-flight letter; the screen resets on entry
                     * anyway. */
                    tone_off();
                    tone_playing = 0;
                }
                if (screen == SCREEN_REF || screen == SCREEN_QUIZ
                        || screen == SCREEN_LEVEL || screen == SCREEN_SEND) {
                    screen = SCREEN_MENU;
                    draw_menu(menu_sel);
                }
            }
            b_quiet = 0;
        } else {
            if (b_quiet < 0xFF) {
                b_quiet++;
            }
        }

        /* Menu: up/down move the selection (press edge only — the list
         * is short, so no hold-repeat), A opens the selected screen. */
        if (screen == SCREEN_MENU) {
            if (pressed & J_UP) {
                menu_sel = (uint8_t)((menu_sel + MENU_ITEMS - 1) % MENU_ITEMS);
                draw_menu(menu_sel);
            } else if (pressed & J_DOWN) {
                menu_sel = (uint8_t)((menu_sel + 1) % MENU_ITEMS);
                draw_menu(menu_sel);
            }
            if ((j & J_A) && (pressed & J_A) && a_quiet >= KEY_DEBOUNCE) {
                if (menu_sel == 0) {
                    screen = SCREEN_REF;
                    draw_alphabet(letter);
                } else if (menu_sel == 1) {
                    screen = SCREEN_QUIZ;
                    /* Starts at the level-screen selection (default 1) and
                     * plays the first letter (blocking), like the
                     * reference screen's Start. */
                    quiz_start(start_level);
                    tone_playing = 0; /* play_morse() left the APU off */
                } else if (menu_sel == 2) {
                    screen = SCREEN_LEVEL;
                    draw_level();
                    level_fresh = 1;
                } else {
                    screen = SCREEN_SEND;
                    send_start();
                }
            }
        }
        /* Reference screen: left/right cycle letters. A fresh press moves
         * immediately; holding repeats every 8 frames. */
        if (screen == SCREEN_REF) {
            if (j & J_LEFT) {
                if ((pressed & J_LEFT) || rep_left == 0) {
                    letter = (uint8_t)((letter + 25) % 26);
                    draw_alphabet(letter);
                    rep_left = 8;
                } else {
                    rep_left--;
                }
            } else {
                rep_left = 8;
            }
            if (j & J_RIGHT) {
                if ((pressed & J_RIGHT) || rep_right == 0) {
                    letter = (uint8_t)((letter + 1) % 26);
                    draw_alphabet(letter);
                    rep_right = 8;
                } else {
                    rep_right--;
                }
            } else {
                rep_right = 8;
            }
        }

        /* Level screen: left/right change the start level 1..25 (clamp at
         * the ends, hold-repeat like the reference screen), A starts the
         * quiz at that level (debounced like the menu). */
        if (screen == SCREEN_LEVEL) {
            if (level_fresh) {
                level_fresh = 0;   /* swallow the A that opened this screen */
            } else if ((j & J_A) && (pressed & J_A) && a_quiet >= KEY_DEBOUNCE) {
                screen = SCREEN_QUIZ;
                quiz_start(start_level);
                tone_playing = 0; /* play_morse() left the APU off */
            } else if (j & J_LEFT) {
                if ((pressed & J_LEFT) || rep_left == 0) {
                    if (start_level > 1) {
                        start_level--;
                        draw_level();
                    }
                    rep_left = 8;
                } else {
                    rep_left--;
                }
            } else {
                rep_left = 8;
            }
            if (j & J_RIGHT) {
                if ((pressed & J_RIGHT) || rep_right == 0) {
                    if (start_level < 25) {
                        start_level++;
                        draw_level();
                    }
                    rep_right = 8;
                } else {
                    rep_right--;
                }
            } else {
                rep_right = 8;
            }
        }

        /* Quiz: up/down/left/right move the selection (press edge only —
         * the 2x2 grid toggles, the one-row grids wrap within the row,
         * up/down is ignored there), A confirms the pick (debounced like
         * the menu). During the feedback box A skips it (next question at
         * once) and B leaves (above); other input is ignored. */
        if (screen == SCREEN_QUIZ) {
            if (quiz_fresh) {
                quiz_fresh = 0; /* entry frame: ignore the opening A press */
            } else if (quiz_state == QUIZ_ANSWER) {
                uint8_t size = (uint8_t)(quiz_level + 1);
                uint8_t moved = 0;
                if (size >= 4) {
                    if (pressed & (J_UP | J_DOWN)) {
                        quiz_sel = (uint8_t)(quiz_sel ^ 2);
                        moved = 1;
                    } else if (pressed & (J_LEFT | J_RIGHT)) {
                        quiz_sel = (uint8_t)(quiz_sel ^ 1);
                        moved = 1;
                    }
                } else if (pressed & J_LEFT) {
                    quiz_sel = (uint8_t)((quiz_sel + size - 1) % size);
                    moved = 1;
                } else if (pressed & J_RIGHT) {
                    quiz_sel = (uint8_t)((quiz_sel + 1) % size);
                    moved = 1;
                }
                if (moved)
                    draw_quiz(QUIZ_DRAW_ANSWER);
                if ((pressed & J_A) && a_quiet >= KEY_DEBOUNCE) {
                    uint8_t ok = (uint8_t)(quiz_opts[quiz_sel] == quiz_answer);
                    quiz_total++;
                    if (ok) quiz_correct++;
                    quiz_record(ok);
                    quiz_judge(ok); /* may promote and set quiz_msg */
                    quiz_state = QUIZ_FEEDBACK;
                    quiz_feedback = QUIZ_FEEDBACK_FRAMES;
                    draw_quiz(QUIZ_DRAW_FEEDBACK);
                }
            } else if (quiz_feedback > 0) {
                if ((pressed & J_A) && a_quiet >= KEY_DEBOUNCE) {
                    /* A skips the feedback box: the next question starts
                     * at once (its letter plays immediately). The confirm
                     * press that raised the box is absorbed by the
                     * debounce (a_quiet zeroed on its frame), so only a
                     * fresh press skips. */
                    quiz_state = QUIZ_ANSWER;
                    quiz_new_question(); /* draws the grid, plays the letter */
                } else {
                    quiz_feedback--;
                    if (quiz_feedback == 0) {
                        quiz_state = QUIZ_ANSWER;
                        quiz_new_question(); /* draws the grid, plays the letter */
                    }
                }
            }
        }

        /* Send screen: the decoder trainer's state machine. The player
         * taps Morse on A; the generic keyer branch above skips this
         * screen entirely, so the tone invariant below owns the APU: the
         * keyer sounds only while an element is in flight (TONING/GLUE),
         * which also mutes the stale tone if the opening press is still
         * held on the frame after entry. Element classification: a hold
         * of SEND_DASH_MIN frames or more is a dash, less is a dot. A
         * release shorter than the glue window is a false release (button
         * bounce) and is absorbed — the hold resumes on re-press. The gap
         * counter runs from the release, not from the element commit, so
         * the generator's 18-frame letter gap reaches SEND_LETTER_GAP
         * with frames to spare while its 6-frame intra-letter gap stays
         * under SEND_INTRA_MAX. Element presses are deliberately not
         * debounced: the intra-letter gap is shorter than the debounce
         * window. */
        if (screen == SCREEN_SEND) {
            if (send.fresh) {
                send.fresh = 0; /* entry frame: ignore the opening A press */
            } else {
                uint8_t a = (uint8_t)(j & J_A);
                /* '?' flash countdown: when it expires, restore row 5.
                 * An element commit cancels the flash instead (row 5 is
                 * redrawn with the new buffer anyway). */
                if (send.flash && --send.flash == 0)
                    send_draw_buf();
                switch (send.state) {
                case SEND_IDLE:
                    if (pressed & J_A) {
                        send.state = SEND_TONING;
                        send.hold = 1; /* this frame counts */
                    }
                    break;
                case SEND_TONING:
                    if (a) {
                        /* Clamp at 255: hold is a uint8_t, and an
                         * unclamped 256+ frame hold (~4.3 s) would wrap
                         * to 0 and could commit as a dot on release. */
                        if (send.hold < 255) send.hold++;
                    } else {
                        send.state = SEND_GLUE;
                        send.glue = 0;
                        send.gap = 0; /* silence runs from the release */
                    }
                    break;
                case SEND_GLUE:
                    if (a) {
                        /* false release inside the window: one continuous
                         * hold, resume counting on the re-press frame */
                        send.state = SEND_TONING;
                        if (send.hold < 255) send.hold++; /* clamped, as in TONING */
                    } else if (++send.glue >= SEND_GLUE_F) {
                        /* window expired: commit the element with the
                         * hold time recorded before the glue opened */
                        send.buf[send.buflen++] =
                            (uint8_t)(send.hold >= SEND_DASH_MIN);
                        if (send.flash) send.flash = 0;
                        if (send.buflen == SEND_BUF_MAX) {
                            /* every A..Z code is <= 4 elements: force
                             * the decode instead of waiting for a gap */
                            send_decode();
                            send.state = SEND_IDLE;
                        } else {
                            send.state = SEND_GAP;
                        }
                        if (!send.flash) send_draw_buf();
                        send_draw_decode();
                    }
                    break;
                case SEND_GAP:
                    if (pressed & J_A) {
                        if (send.gap < SEND_INTRA_MAX) {
                            /* next element of the same letter */
                            send.state = SEND_TONING;
                            send.hold = 1;
                        } else {
                            /* the letter is over: decode what is
                             * buffered, and this press opens the next */
                            send_decode();
                            send.state = SEND_TONING;
                            send.hold = 1;
                            if (!send.flash) send_draw_buf();
                            send_draw_decode();
                        }
                    } else {
                        send.gap++;
                        if (send.gap >= SEND_LETTER_GAP) {
                            send_decode();
                            send.state = SEND_IDLE;
                            if (!send.flash) send_draw_buf();
                            send_draw_decode();
                        }
                    }
                    break;
                }
            }
            /* Tone invariant: keyer on only while an element is in flight
             * (TONING/GLUE), checked after the switch so a transition takes
             * effect on the same frame it is made. It also runs on the
             * entry frame, where the fresh shield skips the switch: that
             * mutes the stale menu-keyer tone when the opening press is
             * still held on the frame after entry. */
            if (send.state == SEND_TONING || send.state == SEND_GLUE) {
                if (!tone_playing) {
                    tone_on();
                    tone_playing = 1;
                }
            } else {
                if (tone_playing) {
                    tone_off();
                    tone_playing = 0;
                }
            }
        }

        /* A's release-window update runs last, after every handler that
         * debounces on a_quiet (the menu's A-open and the quiz's A-confirm):
         * updating before them would zero a_quiet on the very frame A is
         * pressed, rejecting the press edge. */
        if (j & J_A) {
            a_quiet = 0;
        } else {
            if (a_quiet < 0xFF) {
                a_quiet++;
            }
        }
    }
}
