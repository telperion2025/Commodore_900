#!/usr/bin/env python3
"""Hi-res console video card suite (milestone 4c).

Validates the Tier 1 hi-res card (c900/video/hires.py): the bitmap
VRAM window at physical 0x3E0000 (0x19000 bytes = 1024x800 1bpp)
exposed through the board's device-memory regions, the chargen
extraction from the boot ROM (66-byte records at ROM 0x45FE, word 4
= (code << 8) | 0x0010, pixel words 9..30), and the template-match
screen renderer (64 columns x 24 rows, rows at window offset
0x1200 + n*0x1000, 128-byte scanlines).

The machine-level gate boots the real EPROMs on the hires config
(the FIRST video probe at segment 0x3E answers, NSPOFF=1) and
renders the diagnostics banner from the bitmap. 5c: the CIO
register tests now pass, so the ROM auto-boots (the old 4c
keystroke-echo gate is unreachable — keyboard interactivity now
lives in the Coherent session and is gated by the login-shell
suite). Skipped when the boot ROM dumps are absent (not committed;
see docs/07 §1).

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.video.hires import (
    HiResConsole, VRAM_BASE, VRAM_SIZE, SCANLINE, ROW_BASE, ROW_PITCH,
    ROW_SCANLINES, COLS, CHARGEN, GLYPH_BYTES)
from c900.board import Board, PhysicalMemory
from c900.bus import Bus
from c900.cpu.z8001_native import Z8001Native

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = os.path.join(HERE, '..', 'assets', 'roms')
ROM_LO = os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')
ROM_HI = os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')
HAVE_ROMS = os.path.exists(ROM_LO) and os.path.exists(ROM_HI)

PASS = FAIL = SKIPPED = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


def skip(name):
    global SKIPPED
    SKIPPED += 1
    print('SKIP: %s (boot ROMs not in assets/roms/)' % name)


def _rom_image():
    from c900.loader import interleave_boot_roms
    return interleave_boot_roms(ROM_LO, ROM_HI)


def _synthetic_console():
    """A HiResConsole with synthetic chargen templates (no ROM):
    a 'block' glyph (all-ones) and a 'bar' glyph (left half)."""
    v = HiResConsole()
    block = tuple([0xFFFF] * ROW_SCANLINES)
    bar = tuple([0xFF00] * ROW_SCANLINES)
    v.templates = {ord('#'): block, ord('|'): bar}
    v._rev = {block: ord('#'), bar: ord('|')}
    return v


def test_constants():
    """Pinned hi-res card facts [C — probe + boot traces]."""
    check('VRAM window at physical 0x3E0000', VRAM_BASE == 0x3E0000)
    check('VRAM size 0x19000 (1024x800 1bpp)', VRAM_SIZE == 0x19000)
    check('scanline 128 bytes (1024 px)', SCANLINE == 0x80)
    check('text row 0 at window offset 0x1200', ROW_BASE == 0x1200)
    check('row pitch 0x1000 (32 scanlines)', ROW_PITCH == 0x1000)
    check('glyph box height 22 scanlines', ROW_SCANLINES == 22)
    check('64 columns of 2-byte cells', COLS == 64)
    check('chargen base in the ROM image', CHARGEN == 0x45FE)
    check('chargen record 66 bytes', GLYPH_BYTES == 66)
    # 64 cols x 2 bytes = one scanline exactly
    check('64 cells tile the scanline', COLS * 2 == SCANLINE)
    # 24 rows of glyph boxes fit the window
    check('24 rows fit the window',
          ROW_BASE + 23 * ROW_PITCH + ROW_SCANLINES * SCANLINE
          <= VRAM_SIZE <
          ROW_BASE + 24 * ROW_PITCH + ROW_SCANLINES * SCANLINE)


def test_geometry():
    """screen_geometry() derives (64, 24) from the pinned layout."""
    v = _synthetic_console()
    check('geometry is 64x24', v.screen_geometry() == (64, 24))


def test_vram_window():
    """The board's device-memory region makes 0x3E0000 present and
    routes CPU cycles into the card's bitmap."""
    cpu = Z8001Native()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    v = HiResConsole()
    board.attach_memory(VRAM_BASE, VRAM_BASE + VRAM_SIZE, v.vram)
    mem = board.mem
    check('bitmap absent before probe covers',
          mem._populated(VRAM_BASE - 1) is False)
    check('bitmap populated', mem._populated(VRAM_BASE) is True)
    check('bitmap end populated', mem._populated(
        VRAM_BASE + VRAM_SIZE - 1) is True)
    check('past bitmap not populated', mem._populated(
        VRAM_BASE + VRAM_SIZE) is False)
    # the glyph console writes words (big-endian) through here
    mem[VRAM_BASE + 0x1200] = 0xFF
    mem[VRAM_BASE + 0x1201] = 0xFF
    check('CPU write lands in the bitmap',
          v.vram[0x1200] == 0xFF and v.vram[0x1201] == 0xFF)
    v.vram[0x1200] = 0
    check('bitmap write visible to CPU', mem[VRAM_BASE + 0x1200] == 0)
    # reset() clears main RAM but NOT device VRAM
    v.vram[5] = 0x5A
    board.reset()
    check('reset() does not clear device VRAM', v.vram[5] == 0x5A)


def test_chargen():
    """Chargen extraction from the real boot ROM [C]."""
    if not HAVE_ROMS:
        skip('chargen extraction')
        return
    image = _rom_image()
    v = HiResConsole(rom_image=image)
    check('95 printable templates extracted', len(v.templates) == 95)
    # header word 4 identifies each record [C: (code << 8) | 0x0010]
    check("space template extracted", 0x20 in v.templates)
    check("template for 'A' extracted", ord('A') in v.templates)
    # 'a' record words 15..26, pinned from the ROM dump [C]
    a = v.templates[ord('a')]
    check("'a' pixel words 15..26 match the dump",
          list(a[6:18]) == [0x0FF0, 0x0FF0, 0x003C, 0x003C, 0x0FFC,
                            0x0FFC, 0x3C3C, 0x3C3C, 0x3C3C, 0x3C3C,
                            0x0FCF, 0x0FCF], str([hex(w) for w in a]))
    # a corrupt header is rejected
    bad = bytearray(image)
    base = CHARGEN + 0x20 * GLYPH_BYTES
    bad[base + 8] ^= 0xFF
    try:
        HiResConsole(rom_image=bytes(bad))
        check('corrupt chargen header rejected', False)
    except ValueError:
        check('corrupt chargen header rejected', True)
    # an image too small for the chargen is rejected
    try:
        HiResConsole(rom_image=image[:0x4000])
        check('short image rejected', False)
    except ValueError:
        check('short image rejected', True)


def test_renderer():
    """Static refresh with synthetic chargen: stamp a cell, decode
    the grid by strict template match."""
    v = _synthetic_console()
    lines = v.text()
    check('renderer returns 24 rows', len(lines) == 24)
    check('renderer rows are 64 wide', all(len(l) == 64 for l in lines))
    check('empty bitmap renders blank', lines[0] == ' ' * 64)
    v.stamp(0, 0, ord('#'))
    v.stamp(1, 3, ord('|'))
    v.stamp(23, 63, ord('#'))
    lines = v.text()
    check('stamped glyph decodes by template match',
          lines[0][0] == '#', repr(lines[0][:4]))
    check('glyph at row 1 col 3 decodes', lines[1][3] == '|')
    check('last cell (row 23 col 63) decodes', lines[23][63] == '#')
    check('other cells stay blank', lines[0][1] == ' ')
    check('joined text carries the row', '#' in v.text_joined())
    # an unmatched non-empty cell decodes to '?'
    v.vram[ROW_BASE + 2 * ROW_PITCH + 0] = 0x12
    lines = v.text()
    check('unmatched cell decodes to ?', lines[2][0] == '?')
    # cell_words reads back the stamped words
    v2 = _synthetic_console()
    v2.stamp(0, 5, ord('|'))
    check('cell_words returns the stamped template',
          v2.cell_words(0, 5) == v2.templates[ord('|')])


def test_hires_gate():
    """Real-ROM gate (milestone 4c, 5c expectations): boot the
    hires config — the FIRST video probe at segment 0x3E answers
    (NSPOFF=1), the ROM programs MMU 0x3A/0x3B over the window and
    the monitor's glyph console renders boot text into the bitmap.

    Tier-2 note (5c): the CIO register tests now PASS, so the ROM
    runs straight through the diagnostics (no "Manual boot
    required" failure handler and no getchar wait) to the
    automatic boot [C: 5c boot traces]. Keyboard interactivity
    moved into the Coherent session and is gated by the
    login-shell suite (the kernel's own font defeats the ROM
    chargen decoder)."""
    if not HAVE_ROMS:
        skip('hires boot gate')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(config='hires',
                                   boot_roms=(ROM_LO, ROM_HI))
    check('board.video is the hi-res console',
          board.video is not None)
    check('hires console has chargen templates',
          len(board.video.templates) == 95)
    steps = 0
    text = ''
    while steps < 9_000_000:
        board.step()
        steps += 1
        if steps % 100_000 == 0:
            text = board.video.text_joined()
            if 'Automatic boot in progress' in text:
                break
    lines = text.split('\n')
    check('boot reaches the automatic-boot line',
          'Automatic boot in progress' in text,
          'steps=%d pc=%06x' % (steps, cpu.pc))
    check('screen has 24 rows', len(lines) == 24, str(len(lines)))
    check('banner renders from the bitmap',
          'Commodore C900 diagnostics V1.0 (6/14/85)' in text,
          repr(lines[0][:50]))
    check('memory-test line renders',
          'Memory test: 1024K OK' in text)
    check('CIO1 register-test line renders OK',
          'CIO1 (U78) register test: OK' in text)
    check('CIO2 register-test line renders OK',
          'CIO2 (U66) register test: OK' in text)
    check('SCC register-test line renders OK',
          'SCC  (U74) register test: OK' in text)
    check('MMU test line renders OK',
          'MMU  (U2) test: OK' in text)


def main():
    test_constants()
    test_geometry()
    test_vram_window()
    test_chargen()
    test_renderer()
    test_hires_gate()
    print('\ntest_video_hires: %d pass, %d fail, %d skipped'
          % (PASS, FAIL, SKIPPED))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
