#!/usr/bin/env python3
"""Z8001 block I/O instruction suite (milestone 3c core work).

The boot ROM's reset path executes OUTIB at 0x0bee (streaming to an
I/O port with a register-pair address and counter), exposing a gap:
the 16 block-I/O forms (ini/inib/outi/outib, sin/sout variants, and
the dec forms ind/indb/outd/outdb + special variants) were
unimplemented in the native core.  Milestone 3e re-pinned the
semantics to Michal Pleban's emulator (exec_block_io; credited):
  register roles are SWAPPED between input and output —
    output (OUT*): memory pair = opcode nib2, port reg = word2 nib2
    input  (IN*):  port reg = opcode nib2, memory pair = word2 nib2
  word2 nib1 = counter register; word2 nib3 = cc nibble whose bit 3
  is the repeat marker (0 = repeat, pc rewound 4 bytes)
  address reg +/-1 (byte) or +/-2 (word); counter dec;
  PV set when counter reaches 0, else cleared (Z untouched).
  Privileged.

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.bus import Bus
from c900.cpu.z8001_native import Z8001Native

PASS = FAIL = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


class PortDev:
    """Scratch bus device: one port pair, records traffic."""

    def __init__(self, port, reads=()):
        self.port = port
        self.writes = []
        self.reads = list(reads)

    def read(self, mode, addr):
        if addr == self.port:
            return self.reads.pop(0) if self.reads else 0
        return 0

    def write(self, mode, addr, value):
        if addr == self.port:
            self.writes.append((mode, value & 0xFFFF))


def fresh(port=0x1234, reads=()):
    cpu = Z8001Native()
    cpu.fcw = cpu.fcw | 0xC000            # segmented + system mode
    bus = Bus(cpu)
    dev = PortDev(port, reads)
    bus.devices[(port, port)] = dev
    # no Board: the flat CPU memory is enough for fetch/data, and the
    # presence-aware PhysicalMemory would starve fetch before reset.
    # Wire the I/O callbacks straight to the bus (as Board does).
    cpu.io_read_b = lambda mode, addr: bus.read_io(mode, addr)
    cpu.io_read_w = lambda mode, addr: bus.read_io_w(mode, addr)
    cpu.io_write_b = lambda mode, addr, val: bus.write_io(mode, addr, val)
    cpu.io_write_w = lambda mode, addr, val: bus.write_io_w(mode, addr, val)
    return cpu, dev


def setup(cpu, op, w2, addr_reg, addr, port_reg, port, cnt_reg, cnt,
          data=b''):
    """Place a block-I/O instruction at 0x100 with regs primed."""
    cpu.wr_w(0x100, op)
    cpu.wr_w(0x102, w2)
    # address pair: segmented mode -> even word = seg<<8, odd = offset
    cpu.set_rw(addr_reg, ((addr & 0x7F0000) << 8) >> 16)
    cpu.set_rw(addr_reg + 1, addr & 0xFFFF)
    cpu.set_rw(port_reg, port)
    cpu.set_rw(cnt_reg, cnt)
    for i, b in enumerate(data):
        cpu.mem[addr + i] = b
    cpu.set_pc_long(0x100)
    cpu.step()
    return cpu


def test_outib_inc():
    """[S MAME] OUTIB: mem[pair] -> port, pair+1, cnt-1."""
    cpu, dev = fresh(port=0x1234)
    # Z3A_ssss_0010...: opcode = 0x3A<subop><addr-reg nib?>:
    # opcode word = 0x3A42 has nib2=4 (addr reg pair 4) — build with
    # addr reg 4, cnt reg 3, port reg 1 like the ROM's 0x0bee case
    # (word2 0x0318: cnt=3, port=1, cc=8 no-repeat).
    setup(cpu, 0x3a42, 0x0318, 4, 0x21000, 1, 0x1234, 3, 2,
          data=[0xAB, 0xCD, 0xEF])
    check('outib: byte moved to standard port',
          dev.writes == [(0, 0xAB)], repr(dev.writes))
    check('outib: addr reg advanced +1', cpu.rw(5) == 0x1001, hex(cpu.rw(5)))
    check('outib: counter decremented', cpu.rw(3) == 1, hex(cpu.rw(3)))
    check('outib: PV cleared while count remains',
          not cpu.fcw & 0x0010, hex(cpu.fcw))


def test_outib_repeat():
    """[S MAME] OUTIBR (cc=0) repeats, pc rewinds, drains the block."""
    cpu, dev = fresh(port=0x1234)
    # word2 0x0310: cnt=3, port reg=1, cc=0 -> repeat
    setup(cpu, 0x3a42, 0x0310, 4, 0x21000, 1, 0x1234, 3, 3,
          data=[0x11, 0x22, 0x33])
    # repeat form re-executes until counter reaches 0
    while cpu.pc != 0x104 and cpu.step_count < 100:
        cpu.step()
    check('outibr: all three bytes streamed',
          dev.writes == [(0, 0x11), (0, 0x22), (0, 0x33)],
          repr(dev.writes))
    check('outibr: counter exhausted', cpu.rw(3) == 0, hex(cpu.rw(3)))
    check('outibr: PV set at exhaustion (Z untouched)',
          cpu.fcw & 0x0010 == 0x0010, hex(cpu.fcw))
    check('outibr: pc past the instruction', cpu.pc == 0x104, hex(cpu.pc))


def test_inib_inc():
    """[S Michal Pleban's emulator] INIB: port -> mem[pair], pair+1, cnt-1.

    Input forms swap the roles: port = opcode nib2, memory pair =
    word2 nib2 [S: exec_block_io].
    """
    cpu, dev = fresh(port=0x1234, reads=[0x5A, 0x5B])
    # Layout (register fields index word registers directly; an
    # address pair is the even word + its successor):
    #   PORT reg  = opcode nib2 = 0 (rw0 holds 0x1234)
    #   memory    = word2 nib2 = 2 -> pair rw2/rw3 (segment/offset)
    #   counter   = word2 nib1 = 6 (rw6)
    setup(cpu, 0x3a00, 0x0628, 2, 0x21000, 0, 0x1234, 6, 2)
    check('inib: port byte stored at pair',
          cpu.mem[0x21000] == 0x5A, hex(cpu.mem[0x21000]))
    check('inib: addr reg advanced', cpu.rw(3) == 0x1001, hex(cpu.rw(3)))
    check('inib: counter decremented', cpu.rw(6) == 1, hex(cpu.rw(6)))
    check('inib: port register untouched by the transfer',
          cpu.rw(0) == 0x1234, hex(cpu.rw(0)))


def test_word_and_dec_and_special():
    """[S MAME] OUTI (word, +2), OUTDB (byte, -1), SOUTIB (mode 1)."""
    # OUTI word: Z3B_ssss_0010: opcode 0x3b42, word advance +2
    cpu, dev = fresh(port=0x0505)
    setup(cpu, 0x3b42, 0x0318, 4, 0x21000, 1, 0x0505, 3, 2,
          data=[0x12, 0x34, 0x56, 0x78])
    check('outi: word moved to port', dev.writes == [(0, 0x1234)],
          repr(dev.writes))
    check('outi: addr reg advanced +2', cpu.rw(5) == 0x1002, hex(cpu.rw(5)))
    # OUTDB dec: Z3A_ssss_1010: opcode 0x3a4a, byte, addr -1
    cpu, dev = fresh(port=0x0505)
    setup(cpu, 0x3a4a, 0x0318, 4, 0x21010, 1, 0x0505, 3, 2,
          data=[0xEE, 0xDD])
    check('outdb: byte at the pointer moved',
          dev.writes == [(0, 0xEE)], repr(dev.writes))
    check('outdb: addr reg decremented', cpu.rw(5) == 0x100F, hex(cpu.rw(5)))
    # SOUTIB special I/O: Z3A_ssss_0011: mode 1 in the write record
    cpu, dev = fresh(port=0x01FC)
    setup(cpu, 0x3a43, 0x0318, 4, 0x21000, 1, 0x01FC, 3, 2,
          data=[0x09])
    check('soutib: byte moved to special I/O port',
          dev.writes == [(1, 0x09)], repr(dev.writes))


def test_privilege():
    """[S MAME] block I/O is privileged: normal mode traps."""
    cpu, dev = fresh(port=0x1234)
    cpu.fcw = (cpu.fcw & ~0x4000)            # normal mode (SN=0)
    cpu.wr_w(0x100, 0x3a42)
    cpu.wr_w(0x102, 0x0318)
    cpu.set_pc_long(0x100)
    start_pc = cpu.pc
    cpu.step()
    check('outib in normal mode traps',
          cpu.trap_req != 0, 'no trap')
    check('no port traffic on trap', dev.writes == [], repr(dev.writes))


def main():
    test_outib_inc()
    test_outib_repeat()
    test_inib_inc()
    test_word_and_dec_and_special()
    test_privilege()
    print('block I/O suite (3c)  pass: %d   fail: %d' % (PASS, FAIL))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
