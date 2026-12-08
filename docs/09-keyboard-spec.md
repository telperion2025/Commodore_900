# 09 — Commodore 900 Keyboard Specification

*Compiled 2026-12-08 from a single photograph of a C900 keyboard (see
"Source photograph" at the end). Keys are listed left to right, row by row,
within each cluster. Ambiguities from photo analysis are explicitly flagged —
**verify flagged items against a second photo before hardcoding scancodes.**

## Overview

- Full-size desktop keyboard, beige two-tone keycaps, coiled cable exiting top
  centre, Commodore logo at top left.
- Regions: a **15-key function row** across the top, a **~53-key alphanumeric
  block**, a small **3-column cursor cluster**, and a **numeric keypad** with
  programmable keys.
- Approximate total: **~91 keys**.
- Legend style is **UK/ISO**: `£` and `#` on the 3 key, `@` on 2, `~`/`#` on
  its own key right of the quote key.
- One LED indicator only (Caps Lock). No Num Lock / Scroll Lock lights.

## 1. Function key row (15 keys, evenly spaced)

| # | Legend | Secondary legend |
|---|--------|------------------|
| 1 | F1 | — |
| 2 | F2 | — |
| 3 | F3 | — |
| 4 | F4 | — |
| 5 | F5 | — |
| 6 | F6 | — |
| 7 | F7 | — |
| 8 | F8 | — |
| 9 | F9 | — |
| 10 | F10 | — |
| 11 | F11 | Help |
| 12 | F12 | Clear/Home |
| 13 | F13 | Pop/Push |
| 14 | F14 | Screen/Print |
| 15 | F15 | Stop/Continue |

The last five carry dual legends: the upper five double as editing/system
actions in applications. No keys to the right of F15; no LEDs in this row.

## 2. Alphanumeric block (5 rows, ~53 keys)

**Row 1 (number row):** `Esc`, `! 1`, `@ 2`, `£ # 3`, `$ 4`, `% 5`, `^ 6`,
`& 7`, `* 8`, `( 9`, `) 0`, `_ -`, `+ =`, `Delete`, `\ |`
*(The 3 key has three stacked legends: £, #, 3.)*

**Row 2:** `Tab`, `Q`, `W`, `E`, `R`, `T`, `Y`, `U`, `I`, `O`, `P`, `{ [`, `} ]`

**Row 3 (home row):** **`Ctrl`**, `A`, `S`, `D`, `F`, `G`, `H`, `J`, `K`,
`L`, `: ;`, `" '`, `~ #`

**Row 4:** `Shift`, `Z`, `X`, `C`, `V`, `B`, `N`, `M`, `< ,`, `> .`, `? /`, `Shift`

**Row 5 (bottom):** `Alt`, `Spacebar`, `Caps Lock` (small LED above it)

Key points:

- **Ctrl sits at the caps-position, left of A** (like the original PC/XT, not
  bottom-corner). There is **no right-hand Ctrl**.
- **Alt is bottom-left only**; no right-hand Alt/AltGr.
- **Caps Lock is to the RIGHT of the spacebar** (opposite of the 101-key
  convention) and is oversized.
- **No Return/Enter key in the alphanumeric block.** Enter exists only on the
  keypad. *(Flagged: no L-shaped or tall Enter visible anywhere in the block.)*
- The number row ends in `Delete` (where 101-key boards put Backspace)
  followed by `\ |`. *(Flagged: analysis was inconsistent on whether one or
  both of these keys exist as shown; both are listed.)*

## 3. Cursor cluster (3 columns, between main block and keypad)

| Row | Keys |
|-----|------|
| 1 | `Del` |
| 2 | `↑` |
| 3 | `←` `↓` `→` |

A vertical column of `Del` and `↑` above an inverted-T arrow pad.

## 4. Numeric keypad (4 columns × 5 rows)

| Row | Col 1 | Col 2 | Col 3 | Col 4 |
|-----|-------|-------|-------|-------|
| 1 | `CE` | `PF1` | `PF2` | `PF3` |
| 2 | `PF4` | `7` | `8` | `9` |
| 3 | `-` | `4` | `5` | `6` |
| 4 | `+` | `1` | `2` | `3` |
| 5 | `0` (wide) | `.` | `Enter` (tall) | — |

*(Flagged: the exact placement of `CE`, `PF4`, `-`, `+`, the wide `0` and tall
`Enter` varied between readings; the grouping above is the most consistent
reconstruction.)*

Distinctive keypad features:

- **PF1–PF4**: programmable function keys on the keypad itself.
- **CE**: Clear Entry, a calculator-style key absent from PC keyboards.
- **No `*` or `/` keys** on the keypad (arithmetic is `-`, `+` and `Enter` only).
- **No Num Lock**: the digits are unshifted and permanent.

---

# Differences vs the contemporary 101-key ("Enhanced AT") keyboard

## Keys the C900 has that the 101-key does not

| C900 key | Purpose |
|----------|---------|
| F13–F15 | Three extra function keys (101 stops at F12) |
| PF1–PF4 | Programmable function keys on the keypad |
| CE | Calculator-style Clear Entry |
| `Del` above cursor pad | Distinct from the number-row `Delete` |

## Keys the 101-key has that the C900 lacks

- **Right-hand Ctrl and Alt** — C900 has only one of each, both on the left
  (Ctrl up on the home row, PC/XT-style).
- **Dedicated Backspace distinct from Delete**.
- **The 6-key editing cluster** (Insert, Home, Page Up/Down, End, Delete) —
  covered instead by F11–F15 secondary legends plus the small cursor cluster.
- **Print Screen, Scroll Lock, Pause/SysRq** — F14 (Screen/Print) and F15
  (Stop/Continue) are the functional analogues.
- **Num Lock** and its LED.
- **Keypad `*` and `/`**.
- **A second Enter** in the main block.

## Layout and positional differences

| Aspect | Commodore 900 | 101-key |
|--------|---------------|---------|
| Function keys | 15, evenly spaced in one row | 12, split into groups |
| Caps Lock | Right of spacebar, oversized, with LED | Left of spacebar (A-position) |
| Ctrl | Left of A on home row | Bottom-left corner |
| Alt | Bottom-left only | Both bottom corners |
| Main Enter | None (keypad only) | Right of quote key |
| Legends | UK/ISO (£ # 3, @ on 2, ~ # key) | Typically US ANSI in period |
| LEDs | 1 (Caps Lock) | 3 (Num, Caps, Scroll) |
| Total keys | ~91 | 101 |

## Design philosophy

- **C900**: a workstation keyboard descended from Lisp/CADM/HP-style
  conventions — programmable PF and 15 function keys, calculator keypad,
  minimal modifier redundancy, editing delegated to application-level F-key
  legends.
- **101-key**: the IBM PC consolidation — symmetric dual modifiers, a fixed
  6-key editing block, F1–F12 grouping, lock keys that became PC standards.

---

# Reference comparison: Amiga 1000 / 2000 keyboards

Suggested as a contemporary reference point (same era, Commodore, also a
non-101 layout). Summary from AmigaOS documentation and general knowledge;
**confirm against photos before relying on the fine detail.**

Similarities to the C900 philosophy:

- Workstation/home-computer conventions rather than PC conventions: no
  Num Lock, no dedicated 6-key editing block, keypad without a full operator
  set.
- UK/international variants existed; raw key codes identical across national
  layouts (AmigaOS Keymap Library docs).

Key contrasts with the C900:

| Aspect | Amiga 1000 / 2000 | Commodore 900 |
|--------|-------------------|---------------|
| Ctrl | Bottom-left corner | Left of A (caps-position) |
| Caps Lock | Left of A (caps-position) — the mirror image of the C900 | Right of spacebar |
| Modifier extras | Dedicated `Amiga` keys flanking the space | None — Alt only, bottom-left |
| Enter keys | Both `Enter` (main block, raw $43) and `Return` (keypad, raw $44) | Keypad only |
| Backspace | Present (raw $41) | Merged into number-row `Delete` |
| Editing keys | `Del` (raw $46) plus arrows; A2000 adds a `Help` key | Del + arrows; Help delegated to F11 |
| Keypad operators | A1000 keypad famously carried `[` `]` brackets; A500/2000 `/` and `*` | Only `-`, `+`, `Enter` |
| Function keys | None printed on A1000 keycaps (raw codes reserved); no F-key row | 15 printed F-keys |

Useful takeaway for the emulator: the Amiga shows a contemporary Commodore
house style of "one modifier set + application-defined function keys", which
the C900 follows even more strictly; the C900's unusual Ctrl/Caps positions
are its most emulator-visible quirk alongside the 15-key function row.

---

# Source photograph

- **File:** `assets/keyboard/C900_keyboard.jpg` (this filename is expected;
  the binary is committed separately — see the note below).
- **Provenance:** single photo, Pentax K-1, EXIF datetime 2020-03-06,
  1600×1067, 300 DPI, 708,888 bytes.
- **MD5:** `435c053fc1c60678feba70f6166fe14f`
- **SHA-256:** `852fe6fa0979036d4b97a609f2feffeae2008dc8daf961a4c12637ab523860f4`

> **Committing the photo:** the GitHub connector available to the agent
> transit-encodes file content as UTF-8, which corrupts binary data (verified:
> a 768-byte binary round-trip test came back as 1152 bytes). The original
> JPEG is therefore committed from a local clone with:
>
> ```sh
> cp <photo> assets/keyboard/C900_keyboard.jpg
> git add assets/keyboard/C900_keyboard.jpg
> git commit -m "Add C900 keyboard reference photograph (md5 435c053f...)"
> ```
>
> Verify afterwards with `md5sum assets/keyboard/C900_keyboard.jpg`
> (expected `435c053fc1c60678feba70f6166fe14f`). An archival copy is kept in
> the project Knowledge base (c900-emulator topic, hardware/ subfolder).
