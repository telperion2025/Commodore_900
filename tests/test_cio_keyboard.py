#!/usr/bin/env python3
"""Z8036 CIO + keyboard input suite (milestone 3f).

Validates the Tier 1 CIO model (c900/cio.py): the zero-read
register-file contract that the boot ROM's "CIO1 (U78) register
test" relies on, the CIO1 keyboard channel protocol that the
ROM's getchar (0x104a) drives (poll port 0x0011 bit 1, read key
from 0x001B, aux status at 0x001F), and the CIO2 block placement
around the Z8010 MMU SIO port-lows 0xF8/0xFC.

Also validates the Tier 2 SCC (c900/serial.py): RR0 Tx-empty
status, WR2/RR2 vector readback, channel A data capture.

The machine-level inject gate boots the real EPROMs and drives
getchar to completion; it is skipped when the boot ROM dumps are
absent (they are not committed; see docs/07 §1).

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.cio import (Z8036CIO, CIO2_RANGES, KBD_STATUS, KBD_DATA,
                      KBD_AUX, KEY_READY)
from c900.serial import SccConsole, SCC_STATUS, SCC_VECTOR, SCC_DATA, TX_EMPTY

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


def skip(label):
    global SKIPPED
    SKIPPED += 1
    print('SKIP: %s (boot ROMs not in assets/roms/)' % label)


def test_zero_read_contract():
    """Every CIO read returns 0x00 outside the keyboard channel."""
    for dev, name in ((Z8036CIO(name='C1', keyboard=False), 'CIO2'),
                      (Z8036CIO(name='C1', keyboard=True), 'CIO1')):
        for port in (0x0001, 0x0003, 0x0011, 0x0041, 0x004F, 0x007F):
            if name == 'CIO1' and port in (KBD_STATUS, KBD_DATA, KBD_AUX):
                continue    # keyboard channel: separate checks
            dev.write(0, port, 0xA5)          # writes are logged...
            check('%s port 0x%04x reads 0x00 after write' % (name, port),
                  dev.read(0, port) == 0x00)  # ...but not read back


def test_keyboard_channel():
    """getchar protocol: poll 0x11 bit 1, key at 0x1B, aux at 0x1F."""
    k = Z8036CIO(name='C1', keyboard=True)
    check('idle status port reads 0x00', k.read(0, KBD_STATUS) == 0x00)
    k.press('\r')
    check('key ready reported as bit 1 (0x02)',
          k.read(0, KBD_STATUS) == KEY_READY)
    check('data port hands the 7-bit key code',
          k.read(0, KBD_DATA) == 0x0D)
    check('reading the data port consumes the key',
          k.read(0, KBD_STATUS) == 0x00)
    check('empty data port reads 0x00', k.read(0, KBD_DATA) == 0x00)
    k.press('~')                        # 0x7E: ROM masks 0x7F
    check('key code masked to 7 bits',
          k.read(0, KBD_DATA) == 0x7E)
    k.press('A')
    k.press('B')
    check('aux status port bit 2 clear (accept)',
          k.read(0, KBD_AUX) == 0x00)
    check('keys are delivered in order',
          k.read(0, KBD_DATA) == ord('A')
          and k.read(0, KBD_DATA) == ord('B'))
    try:
        k2 = Z8036CIO(name='C2', keyboard=False)
        k2.press('x')
        check('press on a keyboard-less CIO raises', False)
    except ValueError:
        check('press on a keyboard-less CIO raises', True)


def test_write_logging():
    k = Z8036CIO(name='C1', keyboard=True)
    k.write(0, 0x0011, 0x20)            # getchar's strobe [C]
    check('strobes to the status port are logged, not stateful',
          k.writes.get(0x0011) == 0x20 and k.read(0, KBD_STATUS) == 0x00)


def test_cio2_ranges():
    """CIO2 must not shadow the MMU SIO port-lows 0xF8/0xFC."""
    covered = set()
    for lo, hi in CIO2_RANGES:
        covered.update(range(lo, hi + 1))
    check('CIO2 covers 0x0080-0x00F7 and 0x00FD-0x00FF',
          covered == set(range(0x0080, 0x00F8)) | set(range(0x00FD, 0x0100)))
    check('CIO2 leaves the MMU ports 0x00F8/0x00FC unshadowed',
          0x00F8 not in covered and 0x00FC not in covered)


def test_scc_tier2():
    """RR0 Tx-empty, WR2/RR2 vector readback, channel A data."""
    s = SccConsole()
    check('RR0 reads Tx-empty 0x04', s.read(0, SCC_STATUS) == TX_EMPTY)
    check('RR2 reads the vector back before any write',
          s.read(0, SCC_VECTOR) == 0x00)
    s.write(0, SCC_VECTOR, 0x14)         # the boot ROM's WR2 value [C]
    check('RR2 reads back the WR2 vector',
          s.read(0, SCC_VECTOR) == 0x14)
    s.write(0, SCC_DATA, ord('A'))
    s.write(0, SCC_DATA, ord('\n'))
    check('channel A data writes are captured',
          s.text().endswith('A\n'))
    check('RR0 keeps reporting Tx-empty after transmit',
          s.read(0, SCC_STATUS) == TX_EMPTY)
    check('RR8 with no injected char reads 0x00',
          s.read(0, SCC_DATA) == 0x00)
    s.send('Z')
    check('harness-injected char arrives once at RR8',
          s.read(0, SCC_DATA) == ord('Z') and s.read(0, SCC_DATA) == 0x00)


def test_machine_wiring():
    """make_machine exposes the CIOs; the bus routes their ports."""
    from c900.machine import make_machine
    cpu, bus, board = make_machine()
    check('board.keyboard is the CIO1 device',
          isinstance(board.keyboard, Z8036CIO) and board.keyboard.keyboard)
    devs = {id(dev) for (lo, hi), dev in bus.devices.items()
            if isinstance(dev, Z8036CIO)}
    check('two Z8036 CIO devices attached (CIO2 spans two ranges)',
          len(devs) == 2)
    hits = [(lo, hi) for (lo, hi), dev in bus.devices.items()
            if dev is board.keyboard]
    check('CIO1 attached at 0x0000-0x007F',
          hits and hits[0] == (0x0000, 0x007F), str(hits))
    ranges = sorted((lo, hi) for (lo, hi), dev in bus.devices.items()
                    if isinstance(dev, Z8036CIO) and not dev.keyboard)
    check('CIO2 attached around the MMU SIO ports',
          ranges == sorted(CIO2_RANGES), str(ranges))


def test_real_rom_inject_gate():
    """Boot the real EPROMs and drive getchar to completion.

    The ROM's diagnostics mainline calls getchar twice after the
    "CIO1 (U78) register test" banner; two injected CRs must both
    be consumed [C: 0x04be/0x04c8 call sites, return 0x04c4/0x04ce].
    """
    if not HAVE_ROMS:
        skip('keyboard inject gate')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(
        boot_roms=(ROM_LO, ROM_HI), ram_kb=1024)
    steps = 0
    while steps < 7_000_000 and cpu.pc != 0x107a:   # getchar wait loop
        cpu.step()
        steps += 1
    check('boot reaches the getchar wait loop (pc=0x107a)',
          cpu.pc == 0x107a, 'pc=%04x' % cpu.pc)
    text = board.scc_console.text()
    check('diagnostics banner on the serial console',
          'Commodore C900 diagnostics V1.0 (6/14/85)' in text
          and 'Memory test: 1024K OK' in text
          and 'CIO1 (U78) register test:' in text)
    board.keyboard.press('\r')
    hit = None
    for i in range(400_000):        # getchar #1 returns to 0x04c4
        pc = cpu.pc
        cpu.step()
        if pc == 0x04c4:
            hit = i
            break
    check('first CR consumed by getchar (return to 0x04c4)',
          hit is not None)
    board.keyboard.press('\r')
    hit2 = None
    for i in range(400_000):        # getchar #2 returns to 0x04ce
        pc = cpu.pc
        cpu.step()
        if pc == 0x04ce:
            hit2 = i
            break
    check('second CR consumed by getchar (return to 0x04ce)',
          hit2 is not None)


def main():
    test_zero_read_contract()
    test_keyboard_channel()
    test_write_logging()
    test_cio2_ranges()
    test_scc_tier2()
    test_machine_wiring()
    test_real_rom_inject_gate()
    print('CIO keyboard suite (3f)  pass: %d   fail: %d   skip: %d'
          % (PASS, FAIL, SKIPPED))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
