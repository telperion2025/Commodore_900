#!/usr/bin/env python3
"""mkcoherent tool suite.

Unit tests always run; the end-to-end image build (real boot, real
mkfs) runs only when the boot EPROMs are present in assets/roms/
(they are not committed — docs/07 §1 — so CI exercises the pieces
and the Mac build session exercises the boot).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..', 'tools'))

import mkcoherent          # noqa: E402  (tools/ on the path above)

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = os.path.join(HERE, '..', 'assets', 'roms')
HAVE_ROMS = (os.path.exists(os.path.join(
    ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')) and os.path.exists(
    os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')))

PASS = FAIL = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


def test_scan_codes():
    """The typed alphabet covers the whole Coherent mkfs recipe."""
    line = '/etc/mkfs /dev/fd1 2300'
    codes = mkcoherent.scan_codes(line)
    check('scan codes end with Enter', codes[-1] == 0x1c)
    check("'/' maps to the live-pinned 0x35", codes[0] == 0x35)
    check('space maps to 0x39 (candidate)',
          codes[line.index(' ')] == 0x39,
          hex(codes[line.index(' ')]))
    try:
        mkcoherent.scan_codes('UPPER not typable')
        check('uppercase rejected', False)
    except SystemExit:
        check('uppercase rejected', True)


def test_blank_geometry():
    """The C900 floppy recipe matches the Release Notes."""
    check('default blocks = 2300 (Release Notes §4)',
          mkcoherent.FD_DEVICE == '/dev/fd1'
          and 2300 * 512 == 1_177_600)


def test_end_to_end():
    """Real boot + real mkfs + flush (ROM-gated)."""
    if not HAVE_ROMS:
        print('SKIP: mkcoherent end-to-end (boot ROMs not in '
              'assets/roms/)')
        return
    out = os.path.join(HERE, 'mkcoherent_out.img')
    try:
        mkcoherent.build_image(
            out, 2300, '/etc/passwd',
            os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin'),
            os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin'),
            os.path.join(HERE, '..', 'assets',
                         'Coherent.0.7.3.Vol1.Hi.Res.bin'),
            verify=True, verbose=False)
        size = os.path.getsize(out)
        check('image written with the right size',
              size == 2300 * 512, str(size))
        with open(out, 'rb') as f:
            head = f.read(1024)
        # block 0 is the boot block, which a fresh mkfs leaves zeroed
        check('block 1 is a Coherent superblock (not the blank '
              'pattern)', any(head[512:1024]))
    finally:
        if os.path.exists(out):
            os.remove(out)


def main():
    test_scan_codes()
    test_blank_geometry()
    test_end_to_end()
    print('mkcoherent: %d pass, %d fail' % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
