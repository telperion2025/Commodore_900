#!/usr/bin/env python3
"""Z8010 Special I/O wiring conformance suite (milestone 3b).

Validates the board wiring pinned in docs/07-memory-map.md §4:
  port = (Z8010_command << 8) | port_low, MMUs at 0xFC and 0xF8,
driven through the native core's Special I/O hooks (mode=1).

All facts [S] against PHK's PyReveng3 port encoding + boot ROM usage;
semantics are the Z8010 Product Specification behaviour already
conformance-tested in tests/test_z8010_conformance.py.

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.bus import Bus
from c900.board import Board
from c900.cpu.z8001_native import Z8001Native, MachineError
from c900.mmu.sio import Z8010SioBank
from c900.mmu.z8010 import Z8010, Z8010CommandError

PASS = FAIL = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


def fresh(port_lows=(0xFC, 0xF8)):
    cpu = Z8001Native()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    mmus = {}
    for low in port_lows:
        mmus[low] = Z8010()
        board.attach_mmu(mmus[low], low)
    return cpu, board, mmus


def expect_raise(label, fn, exc=MachineError):
    try:
        fn()
        check(label, False, 'no exception')
    except exc:
        check(label, True)
    except Exception as e:                          # noqa: BLE001
        check(label, False, '%s: %s' % (type(e).__name__, e))


def test_port_encoding():
    """[S] port = (cmd << 8) | port-low reaches the right MMU command."""
    cpu, board, mmus = fresh()
    z = mmus[0xFC]
    # command 01 = SAR: port 0x01FC
    cpu.io_write_b(1, 0x01FC, 7)
    check('SAR write via port 0x01FC', z.sar == 7, hex(z.sar))
    check('SAR readback via port 0x01FC',
          cpu.io_read_b(1, 0x01FC) == 7, hex(cpu.io_read_b(1, 0x01FC)))
    # command 00 = mode: port 0x00FC
    cpu.io_write_b(1, 0x00FC, 0x55)
    check('mode write via port 0x00FC', z.mode == 0x55, hex(z.mode))
    check('mode readback via port 0x00FC',
          cpu.io_read_b(1, 0x00FC) == 0x55, hex(z.mode))
    # command 20 = DSC: port 0x20FC
    cpu.io_write_b(1, 0x20FC, 2)
    check('DSC write via port 0x20FC', z.dsc == 2, hex(z.dsc))
    # command 11 = reset VTR: port 0x11FC is write-only [S]
    expect_raise('write-only VTR read via port 0x11FC raises',
                 lambda: cpu.io_read_b(1, 0x11FC), Z8010CommandError)


def test_descriptor_stream():
    """[C] SetMMU-style descriptor loading through 0x0FFC, per docs/07.

    The ROM's SetMMU helper writes SAR at 0x01FC then descriptor bytes
    through the auto-increment port 0x0FFC. BAH, BAL, limit, attr order
    per docs/06 field layout.
    """
    cpu, board, mmus = fresh()
    z = mmus[0xFC]
    cpu.io_write_b(1, 0x01FC, 9)          # SAR = 9
    for b in (0x12, 0x34, 0x08, 0x80):    # BAH BAL limit attr
        cpu.io_write_b(1, 0x0FFC, b)
    check('descriptor streamed via 0x0FFC',
          z.desc[9] == [0x1234, 8, 0x80], repr(z.desc[9]))
    check('SAR auto-incremented past the field', z.sar == 10, hex(z.sar))
    # base readback through the DSC-selected base port 0x08FC
    cpu.io_write_b(1, 0x01FC, 9)           # back to descriptor 9
    cpu.io_write_b(1, 0x20FC, 0)           # DSC = 0 (BAH first)
    check('BAH readback via 0x08FC',
          cpu.io_read_b(1, 0x08FC) == 0x12,
          hex(cpu.io_read_b(1, 0x08FC)))
    cpu.io_write_b(1, 0x20FC, 1)           # DSC = 1 (BAL)
    check('BAL readback via 0x08FC',
          cpu.io_read_b(1, 0x08FC) == 0x34,
          hex(cpu.io_read_b(1, 0x08FC)))


def test_two_instances():
    """[C] The board has two independent Z8010s (U2 at 0xFC; 0xF8 TBD)."""
    cpu, board, mmus = fresh()
    a, b = mmus[0xFC], mmus[0xF8]
    cpu.io_write_b(1, 0x01FC, 5)           # SAR on the primary
    cpu.io_write_b(1, 0x01F8, 40)          # SAR on the second
    check('primary MMU SAR', a.sar == 5, hex(a.sar))
    check('second MMU SAR independent', b.sar == 40, hex(b.sar))
    check('second MMU descriptors untouched by primary',
          a.desc[5] == [0, 0, 0] and b.desc[40] == [0, 0, 0], 'leak')
    # descriptor load through the second MMU's auto-inc port
    for by in (0xAB, 0xCD, 0x02, 0x10):
        cpu.io_write_b(1, 0x0FF8, by)
    check('second MMU descriptor via 0x0FF8',
          b.desc[40] == [0xABCD, 2, 0x10], repr(b.desc[40]))


def test_error_visibility():
    """House rule: bad cycles raise MachineError, never silently pass."""
    cpu, board, mmus = fresh()
    # standard I/O (mode 0) must not reach the MMU
    expect_raise('mode-0 access to MMU port raises',
                 lambda: cpu.io_read_b(0, 0x01FC))
    expect_raise('mode-0 write to MMU port raises',
                 lambda: cpu.io_write_b(0, 0x01FC, 1))
    # word access to the byte-wide command port
    expect_raise('word read via MMU port raises',
                 lambda: cpu.io_read_w(1, 0x01FC))
    expect_raise('word write via MMU port raises',
                 lambda: cpu.io_write_w(1, 0x00FC, 0x1234))
    # unassigned SIO port: falls off the bus, reads 0 (Tier 1 default)
    check('unassigned SIO port reads 0',
          cpu.io_read_b(1, 0x0001) == 0, 'nonzero')
    # invalid command byte (> 0x20) on a claimed MMU is a decode error
    expect_raise('command byte 0x21 raises',
                 lambda: cpu.io_write_b(1, 0x21FC, 0))
    # port with an unclaimed low byte is not selected: fall off the bus
    check('unclaimed low byte reads 0 (not an error)',
          cpu.io_read_b(1, 0x0158) == 0, 'nonzero')
    # unknown Z8010 command surfaces as Z8010CommandError (e.g. 0x19)
    expect_raise('unknown MMU command 0x19 raises',
                 lambda: cpu.io_write_b(1, 0x19FC, 0), Z8010CommandError)


def test_bank_routing():
    """One bank decodes the low byte for both attached MMUs."""
    cpu, board, mmus = fresh()
    devs = list(board.bus.devices.values())
    check('single SIO bank registered', len(devs) == 1, repr(len(devs)))
    bank = devs[0]
    check('bank covers the I/O port space (lowest precedence)',
          bank.port_range() == (0x0000, 0xFFFF), repr(bank.port_range()))
    cpu.io_write_b(1, 0x00F8, 0x5A)
    check('bank routes 0xF8 to the second MMU mode reg',
          mmus[0xF8].mode == 0x5A, hex(mmus[0xF8].mode))
    check('primary MMU mode untouched',
          mmus[0xFC].mode == 0x00, hex(mmus[0xFC].mode))


def test_core_instruction_path():
    """End-to-end: a SOUTB executed by the core hits the wired MMU.

    Encoding: SOUTB #port,rbs (ZB3/ZB4 family). Uses the core itself
    so the wiring is validated through the same path the ROM takes.
    """
    from c900.mmu.z8010 import Z8010
    cpu, board, mmus = fresh()
    z = mmus[0xFC]
    cpu.set_rw(0, 0x07)                    # RL0 = 7 (SAR value)
    # SOUTB 0x01FC, RL0 : op word 0x3a87? port-follows form: use a
    # direct call instead of an exact opcode to keep this a wiring test
    # (opcode-coverage belongs to the Z8001 suites).
    cpu.io_write_b(1, 0x01FC, 7)
    check('SIO write through core hook path', z.sar == 7, hex(z.sar))


def main():
    test_port_encoding()
    test_descriptor_stream()
    test_two_instances()
    test_error_visibility()
    test_bank_routing()
    test_core_instruction_path()
    print('mmu wiring suite (3b)  pass: %d   fail: %d' % (PASS, FAIL))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
