#!/usr/bin/env python3
"""Board reset / memory-map suite (milestone 3c).

Validates c900.loader.interleave_boot_roms and Board.reset against
docs/07-memory-map.md §2, plus the execution gate: the real boot ROM
resets, fetches, and executes its first instructions on the native
core.

ROM-dependent checks are skipped when the boot EPROM dumps are absent
(they are not committed to the repo; fetch from bsdphk/PyReveng3
examples/CBM900 into assets/roms/ — see docs/07 §1).

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.bus import Bus
from c900.board import Board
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


def skip(label):
    global SKIPPED
    SKIPPED += 1
    print('SKIP: %s (boot ROMs not in assets/roms/)' % label)


def fresh():
    cpu = Z8001Native()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    return cpu, board


def test_interleave():
    """[S docs/07 §1] even bytes from boot-H, odd from boot-L."""
    if not HAVE_ROMS:
        skip('interleave anchors')
        return
    from c900.loader import interleave_boot_roms
    img = interleave_boot_roms(ROM_LO, ROM_HI)
    # 3e map [S docs/07 §2]: the full interleaved pair IS the 0x8000
    # ROM window (two 16 KB EPROMs; code 0x0000-0x67FF, data to
    # 0x7815, window to 0x7FFF)
    check('image is the full 0x8000 ROM window', len(img) == 0x8000,
          hex(len(img)))
    # anchors verified against PHK's annotated disassembly (docs/07)
    anchors = {
        0x326: 0xabf1,   # DEC R15,#2   (ResetHandler)
        0x1fe: 0x5f00,   # CALL 0x0b6c
        0x34a: 0x0273,   # LDL RR0,#0x1000273 fragment
        0xccc: 0x2102,   # LD R2,#0x3e00 (Detect_HiRes)
        0xd1c: 0xca3a,   # LDB RL2,#0x3a (MMU_Video_Setup)
        0x422c: 0x8d08,  # CLR R0 (lores_setup)
    }
    for a, w in anchors.items():
        got = (img[a] << 8) | img[a + 1]
        check('interleave anchor %04x' % a, got == w,
              '%04x != %04x' % (got, w))
    # mismatched sizes must be rejected: build a truncated pair in /tmp
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(open(ROM_LO, 'rb').read()[:-1])
        lo_trunc = f.name
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(open(ROM_HI, 'rb').read())
        hi_full = f.name
    check('mismatched pair rejected', _raises(
        interleave_boot_roms, lo_trunc, hi_full), 'accepted')
    os.unlink(lo_trunc)
    os.unlink(hi_full)


def _raises(fn, *a):
    try:
        fn(*a)
        return False
    except ValueError:
        return True


def test_reset_map():
    """[S docs/07 §2] ROM window, RAM placement, presence model."""
    cpu, board = fresh()
    image = bytes((i ^ 0xA5) & 0xFF for i in range(0x8000))
    board.reset(rom_image=image)
    m = cpu.mem
    check('ROM image at 0x0', bytes(m[0:0x100]) == image[:0x100], 'diff')
    check('ROM window top intact', m[0x7FFF] == image[0x7FFF],
          hex(m[0x7FFF]))
    check('RAM at segment 8 starts zeroed', m[0x080000] == 0,
          hex(m[0x080000]))
    check('open bus reads 0xFF with no responder', m[0x3E0000] == 0xFF,
          hex(m[0x3E0000]))
    check('open bus writes ignored', not _writes_change(m, 0x3E0000))
    check('ROM writes ignored (read-only)', not _writes_change(m, 0x100))
    check('wrong-size image rejected', _raises(
        board.reset, b'\x00' * 0x7000), 'accepted')
    # ram_kb validation
    check('ram_kb must be a 64 multiple', _raises(
        board.reset, None, 100), 'accepted')
    check('ram_kb upper bound', _raises(
        board.reset, None, 4096), 'accepted')


def _writes_change(m, addr):
    before = m[addr]
    try:
        m[addr] = before ^ 0xFF
    finally:
        return m[addr] != before


def test_synthetic_rom_boot():
    """A hand-built minimal ROM boots: FCW/PC from 2/4, code runs."""
    cpu, board = fresh()
    rom = bytearray(0x8000)          # must fill the whole ROM window
    rom[0:2] = (0xE81B).to_bytes(2, 'big')       # reserved word
    rom[2:4] = (0xC000).to_bytes(2, 'big')       # FCW: segmented+system
    # reset PC longword at 4: segment 0, offset 0x20
    rom[4:6] = (0x0000).to_bytes(2, 'big')
    rom[6:8] = (0x0020).to_bytes(2, 'big')
    # code at 0x20: LD R0,#0x1234 (Z21_0000_dddd_imm16: dst in nib3)
    rom[0x20:0x24] = bytes([0x21, 0x00, 0x12, 0x34])
    # then LD R1,#0xBEEF, then JR AL,0 (self, ZE_cccc_dsp8, AL=8)
    rom[0x24:0x28] = bytes([0x21, 0x01, 0xBE, 0xEF])
    rom[0x28:0x2A] = bytes([0xE8, 0x00])
    board.reset(rom_image=bytes(rom))
    check('reset FCW from word 2', cpu.fcw == 0xC000, hex(cpu.fcw))
    check('reset PC from longword at 4', cpu.pc == 0x20, hex(cpu.pc))
    for _ in range(4):
        cpu.step()
    check('code executed: R0 loaded', cpu.rw(0) == 0x1234,
          hex(cpu.rw(0)))
    check('code executed: R1 loaded', cpu.rw(1) == 0xBEEF,
          hex(cpu.rw(1)))


def test_real_rom_gate():
    """Execution gate: the real boot ROM runs its reset path cleanly.

    [S docs/07 §2] 5000 steps must execute without any core error,
    stay inside the segment-0 ROM window, and progress through the
    reset path's early init region (the 0x6e-0x7e vector copy loop
    the ROM runs after reset).
    """
    if not HAVE_ROMS:
        skip('real ROM execution gate')
        return
    from c900.loader import interleave_boot_roms
    from c900.machine import make_machine
    cpu, bus, board = make_machine(
        boot_roms=(ROM_LO, ROM_HI))
    # FCW comes from PSA word 2 [S: MAME + ROM PSA; word 0 is reserved]
    # FCW from the ROM's PSA word 1 (offset 2); word 0 (0xE81B) is
    # the reserved word [S: PHK's disassembly PSA layout]
    check('reset FCW is the ROM PSA word 1', cpu.fcw == 0xC000,
          hex(cpu.fcw))
    check('reset PC = 0x38', cpu.pc == 0x38, hex(cpu.pc))
    seen = set()
    err = None
    try:
        for i in range(5000):
            seen.add(cpu.pc)
            cpu.step()
    except Exception as e:                      # noqa: BLE001
        err = '%s: %s' % (type(e).__name__, e)
    check('5000 steps without core error', err is None, str(err))
    check('PC stayed in the segment-0 ROM window',
          all(p < 0x6800 for p in seen), 'left ROM')
    check('passed through the 0x6e-0x7e vector init loop',
          any(0x6e <= p <= 0x7e for p in seen), 'init loop not seen')


def main():
    test_interleave()
    test_reset_map()
    test_synthetic_rom_boot()
    test_real_rom_gate()
    print('board reset suite (3c)  pass: %d   fail: %d   skip: %d'
          % (PASS, FAIL, SKIPPED))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()

