#!/usr/bin/env python3
"""Console video card suite (milestone 4b).

Validates the Tier 1 lo-res console (c900/video/lores.py): the CRTC
port protocol the boot ROM drives (register select 0x0410, data
0x0412, strobe 0x0418 with the ROM's HD6845_PARAMS table written
verbatim), the character VRAM window at physical 0x370000 (80x25
cells of char+attribute words) exposed through the board's new
device-memory regions, and the screen renderer whose geometry comes
from the 4a Crtc6545 register file.

The machine-level gate boots the real EPROMs on the lores config
and renders the banner from video RAM ("static text renders"); it
is skipped when the boot ROM dumps are absent (they are not
committed; see docs/07 §1).

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.video.lores import (
    LoresConsole, LORES_REG_PORT, LORES_DATA_PORT, LORES_STROBE_PORT,
    VRAM_BASE, VRAM_SIZE)
from c900.video.crtc6545 import Crtc6545, ROM_HD6845_PARAMS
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


def test_port_protocol():
    """ROM's CRTC init: strobe 0x00, R0-R15 via select/data, strobe
    0.28 [C — ROM 0x4232-0x4276 port trace]."""
    v = LoresConsole()
    v.write(0, LORES_STROBE_PORT, 0x00)
    for (rv) in ROM_HD6845_PARAMS:
        reg, val = rv >> 8, rv & 0xFF
        v.write(0, LORES_REG_PORT, reg)
        v.write(0, LORES_DATA_PORT, val)
    v.write(0, LORES_STROBE_PORT, 0x28)
    check('strobe 0x00 then 0x28 logged', v.strobe_log == [0x00, 0x28])
    check('CRTC R1 = 80 columns after table load',
          v.crtc.regs[1] == 0x50)
    check('CRTC R6 = 25 rows after table load',
          v.crtc.regs[6] == 0x19)
    check('CRTC R9 = 13 (14-line cells)', v.crtc.regs[9] == 0x0D)
    check('geometry 80x25 from register file',
          v.screen_geometry() == (80, 25, 0))
    # cursor update path (ROM 0x430e-0x431c): R14/R15 = word cell
    v.write(0, LORES_REG_PORT, 0x0E)
    v.write(0, LORES_DATA_PORT, 0x00)
    v.write(0, LORES_REG_PORT, 0x0F)
    v.write(0, LORES_DATA_PORT, 0xA0)
    check('cursor R14/R15 read back through ports',
          v.crtc.cursor_address == 0x00A0)
    v.write(0, LORES_REG_PORT, 0x0F)
    check('R15 reads back through the data port',
          v.read(0, LORES_DATA_PORT) == 0xA0)
    # select-port read = status register (6845-family)
    check('select-port read returns status (0x00 idle)',
          v.read(0, LORES_REG_PORT) == 0x00)


def test_vram_window():
    """The board's device-memory region makes 0x370000 present and
    routes CPU cycles into the console's VRAM."""
    cpu = Z8001Native()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    v = LoresConsole()
    board.attach(LORES_REG_PORT, LORES_STROBE_PORT, v)
    board.attach_memory(VRAM_BASE, VRAM_BASE + VRAM_SIZE, v.vram)
    mem = board.mem
    check('VRAM window absent before probe covers',
          mem._populated(VRAM_BASE - 1) is False)
    check('VRAM window populated', mem._populated(VRAM_BASE) is True)
    check('VRAM end populated', mem._populated(
        VRAM_BASE + VRAM_SIZE - 1) is True)
    check('past VRAM not populated', mem._populated(
        VRAM_BASE + VRAM_SIZE) is False)
    mem[VRAM_BASE + 0x101] = 0x43
    check('CPU write lands in console VRAM',
          v.vram[0x101] == 0x43)
    mem[VRAM_BASE + 0x101] = 0x00   # restore
    check('console VRAM write visible to CPU',
          mem[VRAM_BASE + 0x101] == 0x00)
    # reset() clears main RAM but NOT device VRAM
    v.vram[5] = 0x5A
    board.reset()
    check('reset() does not clear device VRAM', v.vram[5] == 0x5A)
    # region size mismatch rejected
    try:
        board.attach_memory(VRAM_BASE, VRAM_BASE + 8, bytearray(16))
        check('attach_memory rejects size mismatch', False)
    except ValueError:
        check('attach_memory rejects size mismatch', True)


def test_renderer():
    """Static refresh: cells (char, attr) render to text lines with
    geometry from the CRTC; blank fill renders as spaces."""
    v = LoresConsole()
    # program geometry as the ROM does
    for rv in ROM_HD6845_PARAMS:
        reg, val = rv >> 8, rv & 0xFF
        v.write(0, LORES_REG_PORT, reg)
        v.write(0, LORES_DATA_PORT, val)
    # stamp "Hi" at row 1 col 0: word cells (char, attr)
    base = (0 + 1 * 80 + 0) * 2
    v.vram[base] = ord('H')
    v.vram[base + 1] = 0x20
    v.vram[base + 2] = ord('i')
    v.vram[base + 3] = 0x20
    # lores_setup blank fill: char 0x07, attr 0x20 [C]
    for i in range(0, 160, 2):
        v.vram[0 * 160 + i] = 0x07
        v.vram[0 * 160 + i + 1] = 0x20
    lines = v.text()
    check('renderer returns R6 rows', len(lines) == 25)
    check('renderer rows are R1 wide', all(len(l) == 80
                                           for l in lines))
    check('row 0 blank fill renders as spaces', lines[0] == ' ' * 80)
    check('text renders at the stamped cell',
          lines[1].startswith('Hi '))
    check('joined text has the banner line',
          'Hi' in v.text_joined())


def test_lores_gate():
    """Real-ROM gate: boot the lores config and render the ROM's
    diagnostics from video RAM [C — the diagnostics console goes
    to the video screen when the probe answers (NSPOFF=2)].

    Tier-2 note (5c): the CIO register tests now PASS against the
    live register files, so the ROM no longer drops into the
    "Manual boot required" failure handler — it runs straight
    through the diagnostics to "Automatic boot in progress" and
    chain-loads Coherent from the attached disk [C: 5c boot
    traces; the interactive monitor is only reached when a
    diagnostic fails]."""
    if not HAVE_ROMS:
        skip('lores boot gate')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(config='lores',
                                   boot_roms=(ROM_LO, ROM_HI))
    check('board.video is the console', board.video is not None)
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
    check('screen has 25 rows', len(lines) == 25, str(len(lines)))
    check('banner renders from video RAM',
          'Commodore C900 diagnostics V1.0 (6/14/85)' in text,
          repr(lines[1][:50]))
    check('memory-test line renders',
          'Memory test: 1024K OK' in text)
    check('CIO1 register-test line renders OK',
          'CIO1 (U78) register test: OK' in text)
    check('CIO2 register-test line renders OK',
          'CIO2 (U66) register test: OK' in text)
    # CRTC was programmed by the ROM through the ports
    check('ROM programmed CRTC R1/R6',
          board.video.crtc.regs[1] == 0x50 and
          board.video.crtc.regs[6] == 0x19)
    # cursor sits past the last text (blink position)
    check('CRTC cursor advanced past the text',
          board.video.crtc.cursor_address >= 7 * 80,
          hex(board.video.crtc.cursor_address))


def test_attributes():
    """6a-2: attribute decoding and rendering. Effect bit meanings
    are [S — docs/07 §19]; the two observed attrs 0x20 (ROM) and
    0x07 (Coherent) must decode as normal text [C]."""
    v = LoresConsole()
    for rv in ROM_HD6845_PARAMS:
        reg, val = rv >> 8, rv & 0xFF
        v.write(0, LORES_REG_PORT, reg)
        v.write(0, LORES_DATA_PORT, val)
    # observed attributes render as normal (no effects) [C]
    check('ROM boot attr 0x20 decodes as normal',
          LoresConsole.attr_flags(0x20) == {
              'flash': False, 'reverse': False,
              'underline': False, 'half_bright': False})
    check('Coherent attr 0x07 decodes as normal',
          LoresConsole.attr_flags(0x07) == {
              'flash': False, 'reverse': False,
              'underline': False, 'half_bright': False})
    check('attr 0x80 decodes as flash',
          LoresConsole.attr_flags(0x80)['flash'] is True)
    check('attr 0x40 decodes as reverse',
          LoresConsole.attr_flags(0x40)['reverse'] is True)
    check('attr 0x10 decodes as underline',
          LoresConsole.attr_flags(0x10)['underline'] is True)
    check('attr 0x08 decodes as half-brightness',
          LoresConsole.attr_flags(0x08)['half_bright'] is True)
    # attribute effects appear on rendered output: stamp "RV"
    # at row 2 col 0 with reverse (0x40) and flash (0x80) attrs
    base = (2 * 80 + 0) * 2
    v.vram[base] = ord('R')
    v.vram[base + 1] = 0x40
    v.vram[base + 2] = ord('V')
    v.vram[base + 3] = 0x80
    grid = v.render()
    check('render() applies reverse to the cell',
          grid[2][0] == ('R', {'flash': False, 'reverse': True,
                              'underline': False,
                              'half_bright': False}))
    check('render() applies flash to the cell',
          grid[2][1] == ('V', {'flash': True, 'reverse': False,
                              'underline': False,
                              'half_bright': False}))
    # byte-order auto-detection: the Coherent lo-res kernel writes
    # cells byte-swapped vs the ROM console [C — docs/07 §19]
    check('ROM-order stamp auto-detected as rom',
          v.cell_order() == 'rom')
    check('ROM-order cells() returns (char, attr)',
          v.cells()[2][0] == (ord('R'), 0x40))
    check('console_text decodes ROM-order text',
          v.console_text()[2].startswith('RV '))
    # clear and stamp the same text in Coherent order
    v2 = LoresConsole()
    for rv in ROM_HD6845_PARAMS:
        reg, val = rv >> 8, rv & 0xFF
        v2.write(0, LORES_REG_PORT, reg)
        v2.write(0, LORES_DATA_PORT, val)
    base = (2 * 80 + 0) * 2
    v2.vram[base] = 0x07            # attr in low byte
    v2.vram[base + 1] = ord('H')    # char in high byte
    v2.vram[base + 2] = 0x07
    v2.vram[base + 3] = ord('i')
    check('Coherent-order stamp auto-detected as coherent',
          v2.cell_order() == 'coherent')
    check('Coherent-order cells() returns (char, attr)',
          v2.cells()[2][0] == (ord('H'), 0x07))
    check('console_text decodes Coherent-order text',
          v2.console_text()[2].startswith('Hi '))
    check('Coherent-order render carries the attr',
          v2.render()[2][0] == ('H', LoresConsole.attr_flags(0x07)))


def test_coherent_lores_gate():
    """Real-ROM gate (6a): boot the committed Vol1.Low.Res image on
    the lores config — the Coherent lo-res kernel boots fully to
    its console [C — docs/07 §19 census boot], writes its screen
    byte-swapped with attr 0x07 everywhere, and never touches the
    8563 color-option block. Skipped when the ROMs/image are
    absent (not committed)."""
    image = os.path.join(HERE, '..', 'assets',
                         'Coherent.0.7.3.Vol1.Low.Res.bin')
    if not HAVE_ROMS or not os.path.exists(image):
        skip('Coherent lo-res boot gate')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(config='lores',
                                   boot_roms=(ROM_LO, ROM_HI),
                                   hd_image=image, floppy_image=image)
    steps = 0
    while steps < 9_600_000:
        board.step()
        steps += 1
        if steps % 50_000 == 0:
            if 'login:' in board.video.console_text_joined():
                break
    check('Low.Res boots on the lores config to the idle park',
          cpu.pc == 0x300fc2, 'steps=%d pc=%06x' % (steps, cpu.pc))
    text = board.video.console_text_joined()
    check('Coherent screen decodes under auto-detected order',
          'Coherent login:' in text, repr(text[-120:]))
    check('byte order auto-detected as coherent',
          board.video.cell_order() == 'coherent')
    check('cursor sits just past the login prompt',
          board.video.crtc.cursor_address == 0x60,
          hex(board.video.crtc.cursor_address))
    grid = board.video.cells()
    nonblank = [(ch, a) for row in grid for (ch, a) in row
                if ch != 0x20 and ch != 0x07]
    check('every Coherent-written cell carries attr 0x07',
          nonblank and all(a == 0x07 for (_c, a) in nonblank),
          repr(sorted(set(a for _c, a in nonblank))))

    # Shift, key release and Backspace on the lo-res console
    # (handover item 8): log in as root on the video getty, then
    # type a shifted, piped line [C: kernel ktab + Port A ISR,
    # docs/07 §15.7].
    from c900.keyboard import text_events
    kb = board.keyboard

    def type_text(text):
        for code, is_break in text_events(text):
            (kb.release if is_break else kb.press)(chr(code))
            for _ in range(600_000):
                board.step()
                if not kb._ready:
                    break
            for _ in range(100_000):
                board.step()
        for _ in range(4_000_000):
            board.step()

    type_text('root\r')
    type_text('echo Ab\bCd | cat\r')
    rows = [l.strip() for l in board.video.console_text()]
    check("lo-res console: '# echo ACd | cat' typed (capitals, "
          'Shift release, Backspace, |)',
          '# echo ACd | cat' in rows, repr([r for r in rows if r]))
    check("lo-res console: pipe output 'ACd' on its own row",
          'ACd' in rows, repr([r for r in rows if r]))


def main():
    test_port_protocol()
    test_vram_window()
    test_renderer()
    test_attributes()
    test_lores_gate()
    test_coherent_lores_gate()
    print('\ntest_video_lores: %d pass, %d fail, %d skipped'
          % (PASS, FAIL, SKIPPED))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
