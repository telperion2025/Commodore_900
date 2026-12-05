"""Z8001 CPU core — from-scratch implementation for the Commodore 900 emulator.

House doctrine: clean-room semantics written against the Zilog Z8000 CPU
Technical Manual (March 1981) and cross-checked against the BSD-3-Clause MAME
Z8000 core (credit: Juergen Buchmueller, Ernesto Corvi), which is used as the
behavioural reference where the manual scan is ambiguous.  The instruction
ENCODINGS (opcode bit layouts) are hardware facts; they are driven from
opmap.json (generated from the MAME opcode table) by a generic form decoder
that reads the MAME handler-name layout spec (nibble tokens in sequence:
word1 NIB2, NIB3, then word2 NIB0..NIB3, then trailing fetched operands).

Tier 1: functional / instruction-accurate; no cycle timing.
Unimplemented families raise MachineError (visible, never silent) — the house
rule: never guess hardware.

Memory conventions (project-wide):
- words stored big-endian (matches MAME z8000 and the repo's ROM loader)
- segmented addresses: linear = (seg & 0x7F) << 16 | offset
- non-segmented data accesses use the PC's segment
"""

import json
import os

# ------------------------------------------------------------------ flags

F_C = 0x0080
F_Z = 0x0040
F_S = 0x0020
F_PV = 0x0010
F_DA = 0x0008
F_H = 0x0004

F_SEG = 0x8000
F_SN = 0x4000
F_EPU = 0x2000
F_VIE = 0x1000
F_NVIE = 0x0800

FLAG_MASK4 = F_C | F_Z | F_S | F_PV   # setflg/resflg/comflg operate on these

TRAP_RESERVED = 1
TRAP_PRIVILEGED = 2
TRAP_SYSCALL = 3
TRAP_BREAKPOINT = 4
TRAP_EPU = 5
TRAP_SEGMENT = 6          # Z8010 segment trap (machine layer requests)

# PSA vector-table offsets (Z8001, 8-byte entries) [S: MAME z8000cpu.h
# (RST/EPU/TRAP/SYSCALL/SEGTRAP/NMI/NVI/VI = psap + 2*n) AND the C900
# boot ROM's own PSA at 0x0000-0x0037, interleave-verified: every
# entry has a reserved word at +0, FCW at +2, PC long at +4].
PSA_RST = 0x00
PSA_EPU = 0x08
PSA_TRAP = 0x10           # privileged AND reserved instruction trap
PSA_SYSCALL = 0x18
PSA_SEGTRAP = 0x20
PSA_NMI = 0x28
PSA_NVI = 0x30
PSA_VI = 0x38


class MachineError(Exception):
    """Visible error: unimplemented or invalid machine behaviour."""


def s8(v):
    v &= 0xFF
    return v - 0x100 if v & 0x80 else v


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    return v - 0x100000000 if v & 0x80000000 else v


def s64(v):
    return v - 0x10000000000000000 if v & (1 << 63) else v


def parity_even(v):
    return bin(v & 0xFF).count('1') % 2 == 0


# ================================================================== form
# The MAME handler name is a complete layout spec, e.g.
#   Z41_ssN0_dddd_addr        word1: src(base) in NIB2, dst in NIB3; DA/X addr
#   Z1C_ssN0_0001_0000_dddd_0000_nmin1
#                             word1: src in NIB2, 0001 in NIB3;
#                             word2: dst in NIB1, count-1 in NIB3
# Token kinds:
#   dddd/ddN0/ssss/ssN0/aaaa/rrrr : register nibbles ('N' = indirect pair flag)
#   cccc : condition code nibble
#   imm4 / imm4m1 / nmin1 : in-word nibble constants (value, value+1, value+1)
#   imm1or2 : count 1 or 2 selected by bit 1 of the same nibble
#   4 hex digits : fixed bits
# Trailing tokens (always last, fetched in order after any register words):
#   imm8 imm16 imm32 addr


class Form:
    __slots__ = ('handler', 'fields', 'maxnib', 'trailing')

    def __init__(self, handler):
        self.handler = handler
        self.fields = {}      # letter -> (nibpos, has_N)
        self.trailing = []    # operand kinds: 'imm8','imm16','imm32','addr'
        # Prefix hex nibbles occupy the TOP of word1 (bits 12-15, 8-11...).
        # c.nib() positions count from the LSB (pos 3 = bits 0-3), so the
        # first token sits at pos == number of prefix nibbles: 2 for Z8D/ZB3/
        # ZA1-style prefixes, 1 for ZC/ZE/ZD/ZF-style single-nibble prefixes.
        nib = len(handler.split('_')[0][1:])
        for tok in handler.split('_')[1:]:
            if tok in ('imm8', 'imm16', 'imm32', 'addr'):
                # Fetched operands are NOT part of the nibble layout; all
                # remaining tokens are trailing too (they always come last).
                self.trailing.append(tok)
                continue
            elif tok in ('dddd', 'ssss', 'aaaa', 'rrrr'):
                self.fields[tok[0]] = (nib, False)
            elif tok in ('ddN0', 'ssN0'):
                self.fields[tok[0]] = (nib, True)
            elif tok in ('cccc',):
                self.fields['c'] = (nib, False)
            elif tok in ('imm4', 'imm4m1', 'nmin1', 'imm1or2'):
                self.fields.setdefault('x', []).append((tok, nib))
            else:
                pass  # fixed nibble / specials (dsp7 etc.) — checked by mnem
            nib += 1
        self.maxnib = nib - 1


# ================================================================== core

class Z8001Native:
    MEM_SIZE = 8 << 20

    def __init__(self, mem=None, opmap_path=None):
        self.mem = mem if mem is not None else bytearray(self.MEM_SIZE)
        self.regs = [0] * 16
        self.fcw = F_SEG | F_SN
        self.pc = 0
        self.pc_b15 = 0
        self.addr_b15 = 0
        self.refresh = 0
        self.psapseg = 0
        self.psapoff = 0
        self.nspseg = 0
        self.nspoff = 0
        self.halt = False
        self.trap_req = 0
        self.trap_tag = 0          # 3rd pushed word: ack data (segment trap)
        self.trap_op_word = 0      # 3rd pushed word: opcode (internal traps)
        self.mo = False            # multi-micro output pin (MSET/MRES)
        self.mi = True             # multi-micro input: tied asserted [S: Pleban]
        self.last_trap = 0         # last delivered trap type (0 = none)
        self.mem_xlate = None      # board hook: (addr, is_fetch, is_write)
                                   # -> (phys, suppress); None = direct
        self.io_read_b = lambda mode, addr: 0
        self.io_read_w = lambda mode, addr: 0
        self.io_write_b = lambda mode, addr, val: None
        self.io_write_w = lambda mode, addr, val: None
        self.step_count = 0
        self._table = _build_table(opmap_path)
        self._forms = {}

    # ---------------------------------------------------------- registers

    def rb(self, n):
        n &= 15
        r = n & 7
        return (self.regs[r] >> 8) & 0xFF if n < 8 else self.regs[r] & 0xFF

    def set_rb(self, n, v):
        n &= 15
        r = n & 7
        v &= 0xFF
        if n < 8:
            self.regs[r] = (self.regs[r] & 0x00FF) | (v << 8)
        else:
            self.regs[r] = (self.regs[r] & 0xFF00) | v

    def rw(self, n):
        return self.regs[n & 15]

    def set_rw(self, n, v):
        self.regs[n & 15] = v & 0xFFFF

    def rl(self, n):
        n &= 0xE
        return (self.regs[n] << 16) | self.regs[n + 1]

    def set_rl(self, n, v):
        n &= 0xE
        self.regs[n] = (v >> 16) & 0xFFFF
        self.regs[n + 1] = v & 0xFFFF

    def rq(self, n):
        n &= 0xC
        return ((self.regs[n] << 48) | (self.regs[n + 1] << 32) |
                (self.regs[n + 2] << 16) | self.regs[n + 3])

    def set_rq(self, n, v):
        n &= 0xC
        v &= 0xFFFFFFFFFFFFFFFF
        for i in range(4):
            self.regs[n + i] = (v >> (48 - 16 * i)) & 0xFFFF

    def seg_mode(self):
        return bool(self.fcw & F_SEG)

    def sys_mode(self):
        return bool(self.fcw & F_SN)

    # ---------------------------------------------------------- memory

    def _adj(self, addr):
        a = addr & 0x7FFFFF
        if not self.seg_mode():
            return ((a & 0xFFFF) | (self.pc & 0x7F0000)) & 0x7FFFFF
        return a

    def _xlate(self, addr, is_fetch, is_write):
        """One CPU memory cycle through the board hook (Z8010 in path).

        Returns (physical, suppress). Logical address = the segmented
        (seg<<16)|off address (non-segmented accesses already carry the
        PC's segment from _adj, matching the Z8001's implicit-segment
        rule) [C pinned]. Suppress semantics [S docs/06]: a suppressed
        write must not reach memory; a suppressed read returns the
        open-bus value (pinned 0 here, [TBD 3e] vs 0xFF).
        """
        if self.mem_xlate is None:
            return addr, False
        return self.mem_xlate(addr, is_fetch, is_write)

    def rd_b(self, addr):
        a, sup = self._xlate(self._adj(addr), False, False)
        return 0 if sup else self.mem[a]

    def rd_w(self, addr):
        a, sup = self._xlate(self._adj(addr), False, False)
        a &= 0x7FFFFE
        return 0 if sup else (self.mem[a] << 8) | self.mem[a + 1]

    def rd_l(self, addr):
        return (self.rd_w(addr) << 16) | self.rd_w(self.addr_add(addr, 2))

    def wr_b(self, addr, v):
        a, sup = self._xlate(self._adj(addr), False, True)
        if not sup:
            self.mem[a] = v & 0xFF

    def wr_w(self, addr, v):
        a, sup = self._xlate(self._adj(addr), False, True)
        v &= 0xFFFF
        if not sup:
            a &= 0x7FFFFE
            self.mem[a] = v >> 8
            self.mem[a + 1] = v & 0xFF

    def wr_l(self, addr, v):
        self.wr_w(addr, (v >> 16) & 0xFFFF)
        self.wr_w(self.addr_add(addr, 2), v & 0xFFFF)

    @staticmethod
    def addr_add(addr, d):
        return (addr & 0xFFFF0000) | ((addr + d) & 0xFFFF)

    @staticmethod
    def addr_sub(addr, d):
        return (addr & 0xFFFF0000) | ((addr - d) & 0xFFFF)

    def addr_from_reg(self, reg):
        if self.seg_mode():
            a = self.rl(reg)
            return ((a & 0x7F000000) >> 8) | (a & 0xFFFF)
        return self.rw(reg)

    def addr_to_reg(self, reg, addr):
        """Store a linear address into a register pair (LDA etc.)."""
        if self.seg_mode():
            # seg in even word high byte, offset in odd word:
            self.set_rw(reg & 0xE, ((addr & 0x7F0000) << 8) >> 16)
            self.set_rw((reg & 0xE) | 1, addr & 0xFFFF)
        else:
            self.set_rw(reg, addr)

    def add_to_addr_reg(self, reg, d):
        if self.seg_mode():
            reg |= 1
        self.set_rw(reg, (self.rw(reg) + d) & 0xFFFF)

    def sub_from_addr_reg(self, reg, d):
        if self.seg_mode():
            reg |= 1
        self.set_rw(reg, (self.rw(reg) - d) & 0xFFFF)

    def sp_reg(self):
        return 14 if self.seg_mode() else 15

    # ---------------------------------------------------------- code fetch

    def _advance(self, n=2):
        if self.seg_mode():
            self.pc = (self.pc & ~0xFFFF) | ((self.pc + n) & 0xFFFF)
        else:
            self.pc = (self.pc + n) & 0x7FFFFF

    def fetch_w(self):
        a, sup = self._xlate(self.pc & 0x7FFFFF, True, False)
        w = 0 if sup else ((self.mem[a] << 8) | self.mem[a + 1])
        self._advance(2)
        return w

    def fetch_addr(self):
        """Immediate address operand (MAME get_addr_operand)."""
        seg = self.fetch_w()
        if self.seg_mode():
            self.addr_b15 = (seg >> 15) & 1
            if seg & 0x8000:
                return ((seg & 0x7F00) << 8) | self.fetch_w()
            return ((seg & 0x7F00) << 8) | (seg & 0xFF)
        return seg

    # ---------------------------------------------------------- pc helpers

    def set_pc(self, addr):
        if self.seg_mode():
            self.pc = addr & 0x7FFFFF
        else:
            self.pc = (self.pc & 0xFFFF0000) | (addr & 0xFFFF)

    def set_pc_long(self, segaddr):
        self.pc_b15 = (segaddr >> 31) & 1
        self.pc = (((segaddr & 0x7F000000) >> 8) | (segaddr & 0xFFFF)) & 0x7FFFFF

    def set_pc_reg(self, reg):
        if self.seg_mode():
            self.set_pc_long(self.rl(reg))
        else:
            self.set_pc(self.rw(reg))

    def set_pc_addr(self, addr):
        if self.seg_mode():
            self.pc_b15 = self.addr_b15
        self.set_pc(addr)

    def make_seg_pc(self, addr):
        return (((addr & 0x7F0000) << 8) | (0x80000000 if self.pc_b15 else 0)
                | (addr & 0xFFFF))

    # ---------------------------------------------------------- conditions

    def cc(self, n):
        c = bool(self.fcw & F_C)
        z = bool(self.fcw & F_Z)
        s = bool(self.fcw & F_S)
        v = bool(self.fcw & F_PV)
        return (False, v != s, z or (v != s), z or c, v, s, z, c,
                True, v == s, (not z) and (v == s), (not z) and (not c),
                not v, not s, not z, not c)[n & 15]

    # ---------------------------------------------------------- flag kernels

    def _zs(self, res, bits, mask):
        res &= mask
        if res == 0:
            self.fcw |= F_Z
        elif res & (1 << (bits - 1)):
            self.fcw |= F_S

    def _zsp(self, res):
        res &= 0xFF
        if res == 0:
            self.fcw |= F_Z
        elif res & 0x80:
            self.fcw |= F_S
        if parity_even(res):
            self.fcw |= F_PV

    def k_add(self, d, v, mask, bits, byte, cin=0):
        r = d + v + cin
        res = r & mask
        # MAME ADDW/ADDL: CLR_CZSV (H, DA untouched; byte-only flags)
        if byte:
            self.fcw &= ~(F_C | F_Z | F_S | F_PV | F_H | F_DA)
        else:
            self.fcw &= ~(F_C | F_Z | F_S | F_PV)
        self._zs(res, bits, mask)
        if r > mask:
            self.fcw |= F_C
        if (~(d ^ v)) & (d ^ res) & (1 << (bits - 1)):
            self.fcw |= F_PV
        if byte:
            # MAME ADDB/ADCB: CLR_DA (DAB adjusts subtraction only);
            # SUBB/SBCB: SET_DA.
            self.fcw &= ~F_DA
            if (res & 15) < (d & 15) or ((res & 15) == (d & 15) and (v & 15) and cin):
                self.fcw |= F_H
        return res

    def k_sub(self, d, v, mask, bits, byte, cin=0):
        r = d - v - cin
        res = r & mask
        # MAME SUBW/SUBL: CLR_CZSV (H, DA untouched; byte-only flags)
        if byte:
            self.fcw &= ~(F_C | F_Z | F_S | F_PV | F_H | F_DA)
        else:
            self.fcw &= ~(F_C | F_Z | F_S | F_PV)
        self._zs(res, bits, mask)
        if r < 0:
            self.fcw |= F_C
        if (d ^ v) & (d ^ res) & (1 << (bits - 1)):
            self.fcw |= F_PV
        if byte:
            self.fcw |= F_DA
            if (res & 15) > (d & 15) or ((res & 15) == (d & 15) and (v & 15) and cin):
                self.fcw |= F_H
        return res

    def k_logic(self, res, mask, bits, byte):
        # MAME ANDW/ORW/XORW/COMW: CLR_ZS only (PV and C, H untouched);
        # byte forms ANDB/ORB/XORB/COMB: CLR_ZSP + parity (CHK_XXXB_ZSP).
        res &= mask
        if byte:
            self.fcw &= ~(F_Z | F_S | F_PV)
            self._zsp(res)
        else:
            self.fcw &= ~(F_Z | F_S)
            self._zs(res, bits, mask)
        return res

    def k_inc(self, d, v, mask, bits):
        res = (d + v) & mask
        self.fcw &= ~(F_Z | F_S | F_PV)
        self._zs(res, bits, mask)
        if (~(d ^ v)) & (d ^ res) & (1 << (bits - 1)):
            self.fcw |= F_PV
        return res

    def k_dec(self, d, v, mask, bits):
        res = (d - v) & mask
        self.fcw &= ~(F_Z | F_S | F_PV)
        self._zs(res, bits, mask)
        if (d ^ v) & (d ^ res) & (1 << (bits - 1)):
            self.fcw |= F_PV
        return res

    def k_neg(self, d, mask, bits):
        res = (-d) & mask
        self.fcw &= ~(F_C | F_Z | F_S | F_PV)
        self._zs(res, bits, mask)
        if res:
            self.fcw |= F_C
        if res == (mask >> 1) + 1:
            self.fcw |= F_PV
        return res

    def k_test(self, res, mask, bits, byte):
        # MAME TESTB: CLR_ZSP + parity; TESTW/TESTL: CLR_ZS only.
        if byte:
            self.fcw &= ~(F_Z | F_S | F_PV)
            self._zsp(res)
        else:
            self.fcw &= ~(F_Z | F_S)
            self._zs(res & mask, bits, mask)

    # ---------------------------------------------------------- stack

    def pushw(self, val):
        # MAME PUSHW(SP): segmented -> ADD_ALIGNED16(RW(SP|1), -2), store
        # via WRIR_W(SP) = addr_from_reg(14); non-segmented ->
        # ADD_ALIGNED16(RW(15), -2), store via addr_from_reg(15) = RW(15).
        sp = self.sp_reg()
        off = (sp | 1) if self.seg_mode() else sp
        self.set_rw(off, (self.rw(off) - 2 - (self.rw(off) & 1)) & 0xFFFF)
        self.wr_w(self.addr_from_reg(sp), val)

    def popw(self):
        sp = self.sp_reg()
        val = self.rd_w(self.addr_from_reg(sp))
        off = (sp | 1) if self.seg_mode() else sp
        self.set_rw(off, (self.rw(off) + 2 - (self.rw(off) & 1)) & 0xFFFF)
        return val

    def pushl(self, val):
        self.pushw(val & 0xFFFF)
        self.pushw((val >> 16) & 0xFFFF)

    def popl(self):
        hi = self.popw()
        lo = self.popw()
        return (hi << 16) | lo

    def push_pc(self):
        if self.seg_mode():
            self.pushl(self.make_seg_pc(self.pc))
        else:
            self.pushw(self.pc)

    # ---------------------------------------------------------- fcw / traps

    def change_fcw(self, fcw):
        fcw &= 0xFFFF
        if (fcw ^ self.fcw) & F_SN:
            t = self.rw(15)
            self.set_rw(15, self.nspoff)
            self.nspoff = t
        if fcw & F_SN:
            if not (self.fcw & F_SN) or ((fcw ^ self.fcw) & F_SEG):
                t = self.rw(14)
                self.set_rw(14, self.nspseg)
                self.nspseg = t
        elif (self.fcw & F_SN) and (self.fcw & F_SEG):
            t = self.rw(14)
            self.set_rw(14, self.nspseg)
            self.nspseg = t
        self.fcw = fcw

    def psa_base(self):
        """PSA base linear address [S: MAME PSA_ADDR, Z8001]."""
        return ((self.psapseg & 0x7F) << 16) | (self.psapoff & 0xFF00)

    def _deliver_trap(self):
        """Architectural trap cycle [S: MAME z8000.cpp Interrupt(), BSD-3,
        corroborated by the C900 boot ROM's own PSA at 0x0-0x37]:
          1. switch FCW to old|SN|SEG (segmented system mode)
          2. push old PC (segmented long), old FCW, then a third word
             (faulting opcode word for internal traps; the segment-trap
             acknowledge data for segment traps)
          3. load new FCW/PC from the PSA vector entry (FCW at +2,
             PC long at +4)
        """
        t = self.trap_req
        vec = {TRAP_RESERVED: PSA_TRAP,      # [S MAME: invalid opcodes set
                                              # the same Z8000_TRAP request]
               TRAP_PRIVILEGED: PSA_TRAP,
               TRAP_SYSCALL: PSA_SYSCALL,
               TRAP_BREAKPOINT: PSA_TRAP,    # [S: MAME Z36_0000_0000 sets
                                              # Z8000_TRAP; bpt is opcode
                                              # 0x3600 exactly, and the
                                              # reserved 0x36xx escapes
                                              # no-op instead]
               TRAP_EPU: PSA_EPU,
               TRAP_SEGMENT: PSA_SEGTRAP}[t]
        third = self.trap_tag if t == TRAP_SEGMENT else self.trap_op_word
        old_fcw = self.fcw
        self.change_fcw(old_fcw | F_SN | F_SEG)
        self.push_pc()
        self.pushw(old_fcw)
        self.pushw(third)
        entry = (self.psa_base() + vec) & 0x7FFFFF
        new_fcw = self.rd_w(self.addr_add(entry, 2))
        new_pc = self.rd_l(self.addr_add(entry, 4))
        self.change_fcw(new_fcw)
        self.set_pc_long(new_pc)
        self.trap_req = 0
        self.trap_tag = 0
        self.trap_op_word = 0
        self.last_trap = t

    def request_segment_trap(self, ack_word):
        """Machine layer: Z8010 raised STB; ack_word is the data the MMU
        drives during the acknowledge cycle (mode-register identity,
        pinned [C]); delivered as the third pushed word [S MAME]."""
        if not self.trap_req:
            self.trap_req = TRAP_SEGMENT
            self.trap_tag = ack_word & 0xFFFF

    def _priv(self):
        if not self.sys_mode():
            self.trap_req = TRAP_PRIVILEGED
            return True
        return False

    # ---------------------------------------------------------- step

    def reset(self):
        self.regs = [0] * 16
        # reset vectoring [S: MAME z8001 reset + the C900 ROM PSA: FCW at
        # word 2 (0xC000 in the real ROM), PC long at 4; word 0 reserved]
        self.change_fcw(self.rd_w(2))
        self.set_pc_long(self.rd_l(4))
        self.halt = False
        self.trap_req = 0
        self.trap_tag = 0
        self.trap_op_word = 0
        self.last_trap = 0

    def step(self):
        if self.halt:
            return 0
        if self.trap_req:
            self._deliver_trap()      # at the instruction boundary [S MAME]
        self.step_count += 1
        start = self.pc
        op = self.fetch_w()
        entry = self._table[op]
        if entry is None:
            self.pc = start
            self.trap_req = TRAP_RESERVED
            self.trap_op_word = op
            return 1
        mnem, form = entry
        try:
            fn = _IMPL[mnem]
        except KeyError:
            raise MachineError(
                'Z8001Native: unimplemented family %r at %06x (op %04x, form %s)'
                % (mnem, start, op, form.handler))
        fn(self, op, form)
        if self.trap_req == TRAP_PRIVILEGED:
            self.pc = start  # privileged trap PC = instruction start
        if self.trap_req and self.trap_req != TRAP_SEGMENT:
            self.trap_op_word = op   # 3rd pushed word [S MAME]
        return 1

    def run(self, n):
        for _ in range(n):
            if not self.step():
                break

    # ---------------------------------------------------------- decode aids

    def nib(self, words, pos):
        """Nibble value: words[0]=opcode word, words[1]=second word ..."""
        w = words[pos // 4]
        return (w >> (4 * (3 - pos % 4))) & 15


# ================================================================= table

def _build_table(opmap_path=None):
    if opmap_path is None:
        opmap_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  'opmap.json')
    with open(opmap_path) as f:
        raw = json.load(f)
    table = [None] * 65536
    if isinstance(raw, dict) and 'runs' in raw:
        # compact run-length form: {"handlers": [[name, mnem], ...],
        #  "runs": [[start, count, handler_idx], ...]}
        for start, count, idx in raw['runs']:
            handler, mnem = raw['handlers'][idx]
            base = mnem.split()[0].lower().rstrip(',')
            form = Form(handler)
            for op in range(start, start + count):
                table[op] = (base, form)
    elif isinstance(raw, dict) and 'handlers' in raw:
        # compact form: {"handlers": [[name, mnem], ...], "ops": [idx| -1]}
        handlers = raw['handlers']
        for op, idx in enumerate(raw['ops']):
            if idx < 0:
                continue
            handler, mnem = handlers[idx][0], handlers[idx][1]
            if handler == 'zinvalid' or not mnem:
                continue
            base = mnem.split()[0].lower().rstrip(',')
            table[op] = (base, Form(handler))
    else:
        for k, entry in raw.items():
            handler, mnem = entry[0], entry[1]
            op = int(k)
            if handler == 'zinvalid' or not mnem:
                continue
            base = mnem.split()[0].lower().rstrip(',')
            table[op] = (base, Form(handler))
    return table


_IMPL = {}


def _I(*names):
    def deco(fn):
        for n in names:
            _IMPL[n] = fn
        return fn
    return deco


# ================================================================= helpers
# Operand resolution driven by the Form plan. words[0] is the opcode word;
# additional words are fetched lazily as the plan demands.

_SIZE = {'b': (0xFF, 8, True), 'w': (0xFFFF, 16, False),
         'l': (0xFFFFFFFF, 32, False), 'q': (0xFFFFFFFFFFFFFFFF, 64, False)}
_GET = 'bwlq'
_REGFN = {'b': 'rb', 'w': 'rw', 'l': 'rl', 'q': 'rq'}


def _fetch_words(c, form, words):
    """Fetch the extra instruction words the plan's register fields need."""
    need = form.maxnib // 4
    while len(words) <= need:
        words.append(c.fetch_w())


def _rd(c, size, addr):
    return (c.rd_b, c.rd_w, c.rd_l, c.rq)[_GET.index(size)](addr)


def _wr(c, size, addr, v):
    (c.wr_b, c.wr_w, c.wr_l, lambda a, v: None)[_GET.index(size)](addr, v)


def _greg(c, size, n):
    return getattr(c, _REGFN[size])(n)


def _sreg(c, size, n, v):
    getattr(c, 'set_' + _REGFN[size])(n, v)


def _src_value(c, op, form, words, size):
    """Resolve a two-operand ALU/LD source per the plan.
    Returns (value, mem_addr_or_None) where mem_addr is set when the source
    was memory (used by read-modify-write dst forms)."""
    _fetch_words(c, form, words)
    if 'imm' in form.handler or form.trailing:
        for t in form.trailing:
            if t == 'imm8':
                return c.fetch_w() & 0xFF, None
            if t == 'imm16':
                return c.fetch_w(), None
            if t == 'imm32':
                return (c.fetch_w() << 16) | c.fetch_w(), None
            if t == 'addr':
                addr = c.fetch_addr()
                if 's' in form.fields and form.fields['s'][1]:
                    base = c.nib(words, form.fields['s'][0])
                    addr = c.addr_add(addr, c.rw(base))
                return _rd(c, size, addr), addr
    if 's' in form.fields:
        pos, isN = form.fields['s']
        reg = c.nib(words, pos)
        if isN:
            addr = c.addr_from_reg(reg)
            return _rd(c, size, addr), addr
        return _greg(c, size, reg), None
    raise MachineError('no source in form %s' % form.handler)


# ================================================================= ALU

_ALU = {
    'add': lambda c, d, v, m, b, by: c.k_add(d, v, m, b, by),
    'adc': None,  # filled below (needs carry-in)
    'sub': lambda c, d, v, m, b, by: c.k_sub(d, v, m, b, by),
    'sbc': None,
    'cp': None,
    'and': lambda c, d, v, m, b, by: c.k_logic(d & v, m, b, by),
    'or': lambda c, d, v, m, b, by: c.k_logic(d | v, m, b, by),
    'xor': lambda c, d, v, m, b, by: c.k_logic(d ^ v, m, b, by),
}


def _k_cp(c, d, v, mask, bits):
    """MAME CPB/CPW/CPL: CLR_CZSV, set ZS, borrow-C, overflow-V.
    H and DA are NOT touched."""
    r = d - v
    res = r & mask
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    c._zs(res, bits, mask)
    if r < 0:
        c.fcw |= F_C
    if (d ^ v) & (d ^ res) & (1 << (bits - 1)):
        c.fcw |= F_PV


def _alu(c, op, form, base, size, writeback=True):
    mask, bits, byte = _SIZE[size]
    if base == 'cp' and 'addr' in form.trailing:
        # all cp with direct-address operands:
        #   cpb addr,imm8      Z4C_0000_0001_addr_imm8 (mem - imm)
        #   cp  addr,imm16     Z4D_0000_0001_addr_imm16 (mem - imm)
        #   cpb addr(rd),imm8  Z4C_ddN0_0001_addr_imm8  (mem[addr+RW(dst)] - imm)
        #   cp  addr(rd),imm16 Z4D_ddN0_0001_addr_imm16
        #   cpb rbd,addr       Z4A_0000_dddd_addr (reg - mem)
        #   cpb rbd,addr(rs)   Z4A_ssN0_dddd_addr (reg - mem[addr+RW(src)])
        words = [op]
        _fetch_words(c, form, words)
        addr = c.fetch_addr()
        dfield = form.fields.get('d')
        sfield = form.fields.get('s')
        if sfield and sfield[1]:
            addr = c.addr_add(addr, c.rw(c.nib(words, sfield[0])))
        elif dfield and dfield[1]:
            addr = c.addr_add(addr, c.rw(c.nib(words, dfield[0])))
        if 'imm8' in form.trailing or 'imm16' in form.trailing:
            src = c.fetch_w()
            if 'imm8' in form.trailing:
                src &= 0xFF
            d = _rd(c, size, addr)
        else:
            d = _greg(c, size, c.nib(words, dfield[0]))
            src = _rd(c, size, addr)
        _k_cp(c, d, src, mask, bits)
        return
    if 'd' not in form.fields:
        # direct-address cp form: cpb addr,imm8 / cp addr,imm16
        # (MAME Z4C/Z4D_0000_0001_addr_imm*: GET_ADDR then GET_IMMx,
        #  compare memory against the immediate, no writeback).
        addr = c.fetch_addr()
        if 'imm8' in form.trailing:
            src = c.fetch_w() & 0xFF
        else:
            src = c.fetch_w()
        d = _rd(c, size, addr)
        _k_cp(c, d, src, mask, bits)
        return
    words = [op]
    src, _ = _src_value(c, op, form, words, size)
    dpos, dN = form.fields['d']
    dst = c.nib(words, dpos)
    d = _greg(c, size, dst)
    if base == 'adc':
        res = c.k_add(d, src, mask, bits, byte, cin=1 if c.fcw & F_C else 0)
    elif base == 'sbc':
        res = c.k_sub(d, src, mask, bits, byte, cin=1 if c.fcw & F_C else 0)
    elif base == 'cp':
        _k_cp(c, d, src, mask, bits)
        return
    else:
        res = _ALU[base](c, d, src, mask, bits, byte)
    if writeback:
        _sreg(c, size, dst, res)


@_I('addb')
def i_addb(c, op, f):
    _alu(c, op, f, 'add', 'b')


@_I('add')
def i_add(c, op, f):
    _alu(c, op, f, 'add', 'w')


@_I('addl')
def i_addl(c, op, f):
    _alu(c, op, f, 'add', 'l')


@_I('adcb')
def i_adcb(c, op, f):
    _alu(c, op, f, 'adc', 'b')


@_I('adc')
def i_adc(c, op, f):
    _alu(c, op, f, 'adc', 'w')


@_I('subb')
def i_subb(c, op, f):
    _alu(c, op, f, 'sub', 'b')


@_I('sub')
def i_sub(c, op, f):
    _alu(c, op, f, 'sub', 'w')


@_I('subl')
def i_subl(c, op, f):
    _alu(c, op, f, 'sub', 'l')


@_I('sbcb')
def i_sbcb(c, op, f):
    _alu(c, op, f, 'sbc', 'b')


@_I('sbc')
def i_sbc(c, op, f):
    _alu(c, op, f, 'sbc', 'w')


@_I('cpb')
def i_cpb(c, op, f):
    if f.handler == 'Z0C_ddN0_0001_imm8':
        # cpb @rd,imm8 ONLY: compare memory with immediate
        # (MAME CPB: no H/DA touch)
        mask, bits, byte = _SIZE['b']
        reg = (op >> 4) & 15
        a = c.addr_from_reg(reg)
        d = c.rd_b(a)
        v = c.fetch_w() & 0xFF
        _k_cp(c, d, v, mask, bits)
    else:
        _alu(c, op, f, 'cp', 'b')


@_I('cp')
def i_cp(c, op, f):
    if f.handler == 'Z0D_ddN0_0001_imm16':
        # cp @rd,imm16 ONLY (MAME CPW: no H/DA touch)
        mask, bits, byte = _SIZE['w']
        reg = (op >> 4) & 15
        a = c.addr_from_reg(reg)
        d = c.rd_w(a)
        v = c.fetch_w()
        _k_cp(c, d, v, mask, bits)
    else:
        _alu(c, op, f, 'cp', 'w')


@_I('cpl')
def i_cpl(c, op, f):
    _alu(c, op, f, 'cp', 'l')


@_I('andb')
def i_andb(c, op, f):
    _alu(c, op, f, 'and', 'b')


@_I('and')
def i_and(c, op, f):
    _alu(c, op, f, 'and', 'w')


@_I('orb')
def i_orb(c, op, f):
    _alu(c, op, f, 'or', 'b')


@_I('or')
def i_or(c, op, f):
    _alu(c, op, f, 'or', 'w')


@_I('xorb')
def i_xorb(c, op, f):
    _alu(c, op, f, 'xor', 'b')


@_I('xor')
def i_xor(c, op, f):
    _alu(c, op, f, 'xor', 'w')


# ================================================================= LD

def _ld(c, op, f, size):
    """LD/LDB/LDL, all forms.

    Form shapes (from opmap):
      ZA1_ssss_dddd               rd,rs          (reg move; s=NIB2, d=NIB3)
      Z21_0000_dddd_imm16         rd,imm16       (load immediate)
      Z2F_ddN0_ssss               @rd,rs         (store indirect)
      Z0D_ddN0_0101_imm16         @rd,imm16      (store immediate indirect)
      Z61_0000_dddd_addr          rd,addr        (load DA)
      Z61_ssN0_dddd_addr          rd,addr(rs)    (load X: addr + RW(base))
      Z6F_0000_ssss_addr          addr,rs        (store DA)
      Z6F_ddN0_ssss_addr          addr(rd),rs    (store X)
      Z4D_0000_0101_addr_imm16    addr,imm16     (store imm to DA)
      Z4D_ddN0_0101_addr_imm16    addr(rd),imm16
      Z4E_ddN0_ssN0_addr          addr(rd),rbs   (store X, value = plain reg)
      Z30_ssN0_dddd_imm16         rd,rs(idx16)   (load: pair + idx16)
      Z33_ddN0_ssss_imm16         rd(idx16),rs   (store: pair + idx16)
      Z71_ssN0_dddd_0000_xxxx…   rd,rs(rx)      (load: pair + RW(rx))
      Z73_ddN0_ssss_0000_xxxx…    rd(rx),rs      (store: pair + RW(rx))
    """
    words = [op]
    _fetch_words(c, f, words)
    d = f.fields.get('d')
    s = f.fields.get('s')
    trail = f.trailing

    if f.handler == 'ZC_dddd_imm8':
        # ldb rbd,imm8: immediate embedded in the LOW BYTE of word1
        # (MAME ZC_dddd_imm8: GET_IMM8(0); RB(dst) = imm8)
        c.set_rb(c.nib(words, d[0]), op & 0xFF)
        return
    if trail == ['imm8'] or trail == ['imm16'] or trail == ['imm32']:
        # immediate load (rd,imm) OR store-indirect (@rd,imm) OR
        # indexed forms where the reg nibble carries the N flag
        if d and d[1] and s is not None:
            # store rd(idx16),rs : value from s, addr = pair(d) + idx16
            idx = c.fetch_w()
            addr = c.addr_add(c.addr_from_reg(c.nib(words, d[0])), idx)
            _wr(c, size, addr, _greg(c, size, c.nib(words, s[0])))
        elif d and d[1]:   # ld @rd,imm : store immediate to pair memory
            val = (c.fetch_w() if trail[0] != 'imm32'
                   else ((c.fetch_w() << 16) | c.fetch_w()))
            if trail[0] == 'imm8':
                val &= 0xFF
            _wr(c, size, c.addr_from_reg(c.nib(words, d[0])), val)
        elif s and s[1]:  # rd,rs(idx16)
            base = c.nib(words, s[0])
            idx = c.fetch_w()
            reg = c.nib(words, d[0])
            _sreg(c, size, reg,
                  _rd(c, size, c.addr_add(c.addr_from_reg(base), idx)))
        else:             # rd,imm
            if trail[0] == 'imm32':
                val = (c.fetch_w() << 16) | c.fetch_w()
            elif trail[0] == 'imm8':
                val = c.fetch_w() & 0xFF
            else:
                val = c.fetch_w()
            _sreg(c, size, c.nib(words, d[0]), val)
        return

    if 'addr' in trail:
        addr = c.fetch_addr()
        if d and d[1]:
            # store X: addr(rd) — value from s (plain reg) or trailing imm
            addr = c.addr_add(addr, c.rw(c.nib(words, d[0])))
            if 'imm16' in trail or 'imm8' in trail:
                val = c.fetch_w()
                if 'imm8' in trail:
                    val &= 0xFF
            else:
                val = _greg(c, size, c.nib(words, s[0]))
            _wr(c, size, addr, val)
        elif 'imm16' in trail or 'imm8' in trail:
            # store DA: addr,imm — no register fields at all
            val = c.fetch_w()
            if 'imm8' in trail:
                val &= 0xFF
            _wr(c, size, addr, val)
        elif s and s[1]:
            # load X: addr(rs)
            addr = c.addr_add(addr, c.rw(c.nib(words, s[0])))
            _sreg(c, size, c.nib(words, d[0]), _rd(c, size, addr))
        elif d is None and s is not None:
            # store DA: addr,rs
            _wr(c, size, addr, _greg(c, size, c.nib(words, s[0])))
        elif d is not None:
            # load DA: rd,addr
            _sreg(c, size, c.nib(words, d[0]), _rd(c, size, addr))
        else:
            raise MachineError('ld addr form %s' % f.handler)
        return

    if 'xxxx' in f.handler:
        # register-indexed: word2 = 0000 xxxx 0000 0000, index reg in NIB1
        idx_reg = c.nib(words, 5)
        index = c.rw(idx_reg)
        if s and s[1]:    # rd,rs(rx): load
            base = c.nib(words, s[0])
            _sreg(c, size, c.nib(words, d[0]),
                  _rd(c, size, c.addr_add(c.addr_from_reg(base), index)))
        elif d and d[1]:  # rd(rx),rs: store
            base = c.nib(words, d[0])
            _wr(c, size, c.addr_add(c.addr_from_reg(base), index),
                _greg(c, size, c.nib(words, s[0])))
        else:
            raise MachineError('ld rx form %s' % f.handler)
        return

    # no trailing operand: reg/IR forms
    if s is None:
        raise MachineError('ld form %s' % f.handler)
    if d and d[1]:      # @rd,rs : store indirect
        _wr(c, size, c.addr_from_reg(c.nib(words, d[0])),
            _greg(c, size, c.nib(words, s[0])))
    elif s[1]:          # rd,@rs : load indirect
        _sreg(c, size, c.nib(words, d[0]),
              _rd(c, size, c.addr_from_reg(c.nib(words, s[0]))))
    else:               # rd,rs : register move
        _sreg(c, size, c.nib(words, d[0]),
              _greg(c, size, c.nib(words, s[0])))


@_I('ldb')
def i_ldb(c, op, f):
    _ld(c, op, f, 'b')


@_I('ld')
def i_ld(c, op, f):
    _ld(c, op, f, 'w')


@_I('ldl')
def i_ldl(c, op, f):
    _ld(c, op, f, 'l')


@_I('ldk')
def i_ldk(c, op, f):
    # ldk rd,imm4 : MAME GET_DST(NIB2)=dst, GET_IMM4(NIB3)=value
    c.set_rw((op >> 4) & 15, op & 15)


@_I('ldar')
def i_ldar(c, op, f):
    # ldar prd,dsp16 : PC-relative segmented address into pair
    dsp = s16(c.fetch_w())
    c.addr_to_reg(op & 15, c.addr_add(c.pc, dsp))


@_I('ldr')
def i_ldr(c, op, f):
    # ldr rd,dsp16 / ldr dsp16,rs : PC-relative word load or store
    dsp = s16(c.fetch_w())
    a = c.addr_add(c.pc, dsp)
    if 'ssss' in f.handler:      # store form: reg holds the value
        c.wr_w(a, c.rw(op & 15))
    else:
        c.set_rw(op & 15, c.rd_w(a))


@_I('ldrb')
def i_ldrb(c, op, f):
    dsp = s16(c.fetch_w())
    a = c.addr_add(c.pc, dsp)
    if 'ssss' in f.handler:
        c.wr_b(a, c.rb(op & 15))
    else:
        c.set_rb(op & 15, c.rd_b(a))


@_I('ldrl')
def i_ldrl(c, op, f):
    dsp = s16(c.fetch_w())
    a = c.addr_add(c.pc, dsp)
    if 'ssss' in f.handler:
        c.wr_l(a, c.rl(op & 15))
    else:
        c.set_rl(op & 15, c.rd_l(a))


@_I('lda')
def i_lda(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    dpos, dN = f.fields['d']
    dst = c.nib(words, dpos)
    if 'imm16' in f.handler:
        # lda prd,rs(idx16)
        spos, _ = f.fields['s']
        src = c.nib(words, spos)
        idx = s16(c.fetch_w())
        if c.seg_mode():
            c.set_rl(dst, c.rl(src))
        else:
            c.set_rw(dst, c.rw(src))
        c.add_to_addr_reg(dst, idx)
    elif 'xxxx' in f.handler:
        # lda prd,rs(rx) : index register in word2 NIB1
        spos, _ = f.fields['s']
        src = c.nib(words, spos)
        idx_reg = c.nib(words, 5)
        index = c.rw(idx_reg)
        if c.seg_mode():
            c.set_rl(dst, c.rl(src))
        else:
            c.set_rw(dst, c.rw(src))
        c.add_to_addr_reg(dst, index)
    elif 'addr' in f.trailing:
        addr = c.fetch_addr()
        # Z76_ssN0_dddd_addr lda prd,addr(rs): MAME saves RW(src) FIRST
        # (dst may equal src), stores the RAW address, THEN adds the saved
        # RW(src) to the destination address register (uint16 addend).
        base = None
        if 's' in f.fields and f.fields['s'][1]:
            base = c.nib(words, f.fields['s'][0])
            temp = c.rw(base)
        c.addr_to_reg(dst, addr)
        if base is not None:
            c.add_to_addr_reg(dst, temp)
    else:
        raise MachineError('lda form %s' % f.handler)


@_I('ldm')
def i_ldm(c, op, f):
    """LDM load/store multiple [S: MAME z8000 LDM family, BSD-3].

    Word1 NIB3 selects the direction: 0001 = load multiple (memory
    -> registers), 1001 = store multiple (registers -> memory).
    Word2 carries the first register in bits 8-11 (destination for
    loads, source for stores) and n-1 in bits 0-3.

    The register-indirect base lives in word1 NIB2 (@rs / @rd), in
    the EVEN register of the pair; LDM has NO auto-increment forms
    (see the NOTE below).  The real C900 boot ROM's
    entire register-frame discipline is built on the store form:
    `sub r15,#0x20; ldm @r14+,r0` saves r0-r15 in place (net SP
    unchanged), and the matching `ldm r0,@r14+` epilogue restores
    them.  Treating the store form as a load wiped r0-r15 with
    open-bus garbage at every frame save (found live: SCC-putchar
    backend at 0x0bc8)."""
    words = [op, c.fetch_w()]
    subop = op & 15
    reg = (words[1] >> 8) & 15
    cnt = (words[1] & 15) + 1
    if 'addr' in f.trailing:
        # DA/X forms: ldm rd,addr,n (load) / ldm addr,rs,n (store)
        addr = c.fetch_addr()
        if 's' in f.fields and f.fields['s'][1]:
            base = c.nib(words, f.fields['s'][0])
            addr = c.addr_add(addr, c.rw(base))
        if subop == 1:
            while cnt:
                c.set_rw(reg, c.rd_w(addr))
                addr = c.addr_add(addr, 2)
                reg = (reg + 1) & 15
                cnt -= 1
        else:
            while cnt:
                c.wr_w(addr, c.rw(reg))
                addr = c.addr_add(addr, 2)
                reg = (reg + 1) & 15
                cnt -= 1
    else:
        # register-indirect forms: base pair in word1 NIB2; the pair
        # lives in the EVEN register (nib & 0xE), the N bit (nib & 1)
        # selects post-increment
        pair = c.nib(words, 2)
        addr = c.addr_from_reg(pair & 0xE)
        if subop == 1:
            # ldm rd,@rs,n : load multiple from [pair]
            while cnt:
                c.set_rw(reg, c.rd_w(addr))
                addr = c.addr_add(addr, 2)
                reg = (reg + 1) & 15
                cnt -= 1
        else:
            # ldm @rd,rs,n : store multiple to [pair]
            while cnt:
                c.wr_w(addr, c.rw(reg))
                addr = c.addr_add(addr, 2)
                reg = (reg + 1) & 15
                cnt -= 1
        # NOTE: no post-increment.  LDM has no auto-increment forms
        # [S: Michal Pleban's emulator src/cpu.c exec_ldm — and the
        # boot ROM's own frame discipline confirms it: `sub r15,#0x20;
        # ldm @r14,r0` saves r0-r15 at [r15] leaving r15 at the frame
        # base, and the epilogue `ldm r0,@r14; add r15,#0x20; ret`
        # restores in place, the add releasing the frame].  The low
        # bit of NIB2 selects the pair's even register, not an
        # auto-increment flag.


# ================================================================= EX

@_I('ex')
def i_ex(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    dpos, dN = f.fields['d']
    dst = c.nib(words, dpos)
    src, src_addr = _src_value(c, op, f, words, 'w')
    if src_addr is None and 's' in f.fields and not f.fields['s'][1]:
        # ex rd,rs — register/register
        sreg = c.nib(words, f.fields['s'][0])
        a, b = c.rw(dst), c.rw(sreg)
        c.set_rw(dst, b)
        c.set_rw(sreg, a)
    else:
        mem = c.rd_w(src_addr)
        reg = c.rw(dst)
        c.set_rw(dst, mem)
        c.wr_w(src_addr, reg)


@_I('exb')
def i_exb(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    dpos, dN = f.fields['d']
    dst = c.nib(words, dpos)
    src, src_addr = _src_value(c, op, f, words, 'b')
    if src_addr is None and 's' in f.fields and not f.fields['s'][1]:
        sreg = c.nib(words, f.fields['s'][0])
        a, b = c.rb(dst), c.rb(sreg)
        c.set_rb(dst, b)
        c.set_rb(sreg, a)
    else:
        mem = c.rd_b(src_addr)
        reg = c.rb(dst)
        c.set_rb(dst, mem)
        c.wr_b(src_addr, reg)


# ================================================================= stack
# PUSHW/POPW semantics (MAME): pre-decrement the pair's offset word by 2
# (4 for long), store/load, post-increment after pop.

def _push_pair_w(c, reg, val):
    # MAME PUSHW: ADD_ALIGNED16(RW(dst | 1), -2) segmented / RW(dst), -2
    # otherwise, THEN WRIR_W via addr_from_reg(dst) (RL pair seg mode).
    # MAME ADD_ALIGNED16(x, v): x += v - (x & 1) — word-aligns an odd SP
    if c.seg_mode():
        sp = c.rw(reg | 1)
        c.set_rw(reg | 1, (sp - 2 - (sp & 1)) & 0xFFFF)
    else:
        sp = c.rw(reg)
        c.set_rw(reg, (sp - 2 - (sp & 1)) & 0xFFFF)
    c.wr_w(c.addr_from_reg(reg), val)


def _push_pair_l(c, reg, val):
    # MAME ADD_ALIGNED16(x, v): x += v - (x & 1) — word-aligns an odd SP
    if c.seg_mode():
        sp = c.rw(reg | 1)
        c.set_rw(reg | 1, (sp - 4 - (sp & 1)) & 0xFFFF)
    else:
        sp = c.rw(reg)
        c.set_rw(reg, (sp - 4 - (sp & 1)) & 0xFFFF)
    c.wr_l(c.addr_from_reg(reg), val)


def _pop_pair_w(c, reg):
    val = c.rd_w(c.addr_from_reg(reg))
    if c.seg_mode():
        sp = c.rw(reg | 1)
        c.set_rw(reg | 1, (sp + 2 - (sp & 1)) & 0xFFFF)
    else:
        sp = c.rw(reg)
        c.set_rw(reg, (sp + 2 - (sp & 1)) & 0xFFFF)
    return val


def _pop_pair_l(c, reg):
    val = c.rd_l(c.addr_from_reg(reg))
    if c.seg_mode():
        sp = c.rw(reg | 1)
        c.set_rw(reg | 1, (sp + 4 - (sp & 1)) & 0xFFFF)
    else:
        sp = c.rw(reg)
        c.set_rw(reg, (sp + 4 - (sp & 1)) & 0xFFFF)
    return val


@_I('push')
def i_push(c, op, f):
    """push rd,imm16 / push @rd,rs / push @rd,@rs / push @rd,addr[+X]."""
    words = [op]
    _fetch_words(c, f, words)
    d = f.fields.get('d')
    s = f.fields.get('s')
    if 'imm16' in f.handler:
        val = c.fetch_w()
    elif 'addr' in f.trailing:
        addr = c.fetch_addr()
        if s and s[1]:
            addr = c.addr_add(addr, c.rw(c.nib(words, s[0])))
        val = c.rd_w(addr)
    elif s is not None:
        sreg = c.nib(words, s[0])
        val = c.rd_w(c.addr_from_reg(sreg)) if s[1] else c.rw(sreg)
    else:
        raise MachineError('push form %s' % f.handler)
    _push_pair_w(c, c.nib(words, d[0]), val)


@_I('pushl')
def i_pushl(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    d = f.fields.get('d')
    s = f.fields.get('s')
    if 'imm32' in f.handler:
        hi = c.fetch_w()
        lo = c.fetch_w()
        val = (hi << 16) | lo
    elif 'addr' in f.trailing:
        addr = c.fetch_addr()
        if s and s[1]:
            addr = c.addr_add(addr, c.rw(c.nib(words, s[0])))
        val = c.rd_l(addr)
    elif s is not None:
        sreg = c.nib(words, s[0])
        # ssN0 (indirect) source: MAME RDIR_L(src); plain rs: RL(src)
        val = c.rd_l(c.addr_from_reg(sreg)) if s[1] else c.rl(sreg)
    else:
        raise MachineError('pushl form %s' % f.handler)
    _push_pair_l(c, c.nib(words, d[0]), val)


@_I('pop')
def i_pop(c, op, f):
    """pop @rs,rd / pop addr,@rs."""
    words = [op]
    _fetch_words(c, f, words)
    d = f.fields.get('d')
    s = f.fields.get('s')
    val = _pop_pair_w(c, c.nib(words, s[0]))
    if 'addr' in f.trailing:
        addr = c.fetch_addr()
        if d and d[1]:
            addr = c.addr_add(addr, c.rw(c.nib(words, d[0]))
)
        c.wr_w(addr, val)
    elif d and d[1]:
        # Z17_ssN0_ddN0 pop @rd,@rs: MAME WRIR_W(dst, POPW(src))
        c.wr_w(c.addr_from_reg(c.nib(words, d[0])), val)
    else:
        c.set_rw(c.nib(words, d[0]), val)


@_I('popl')
def i_popl(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    d = f.fields.get('d')
    s = f.fields.get('s')
    val = _pop_pair_l(c, c.nib(words, s[0]))
    if 'addr' in f.trailing:
        addr = c.fetch_addr()
        if d and d[1]:
            addr = c.addr_add(addr, c.rw(c.nib(words, d[0])))
        c.wr_l(addr, val)
    elif d and d[1]:
        # Z15_ssN0_ddN0 popl @rd,@rs: MAME WRIR_L(dst, POPL(src))
        c.wr_l(c.addr_from_reg(c.nib(words, d[0])), val)
    else:
        c.set_rl(c.nib(words, d[0]), val)


# ================================================================= mult/div

@_I('mult')
def i_mult(c, op, f):
    # mult rrd,rs: multiplicand is the LONG register (MAME MULTW(RL(dst),RW(src)))
    words = [op]
    _fetch_words(c, f, words)
    src, _ = _src_value(c, op, f, words, 'w')
    dst = c.nib(words, f.fields['d'][0])
    # MAME MULTW(uint16_t dest, uint16_t value): the LONG register is
    # truncated to its low word before the signed multiply.
    res = s16(c.rl(dst) & 0xFFFF) * s16(src)
    c.set_rl(dst, res & 0xFFFFFFFF)
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    c._zs(res & 0xFFFFFFFF, 32, 0xFFFFFFFF)
    if res < -0x8000 or res >= 0x8000:
        c.fcw |= F_C


@_I('multl')
def i_multl(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    src, _ = _src_value(c, op, f, words, 'l')
    dst = c.nib(words, f.fields['d'][0])
    # MAME MULTL(uint32_t dest, uint32_t value): RQ(dst) truncated to the
    # low long before the signed 64-bit multiply.
    res = s32(c.rq(dst) & 0xFFFFFFFF) * s32(src)
    c.set_rq(dst, res & 0xFFFFFFFFFFFFFFFF)
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    c._zs(res & 0xFFFFFFFFFFFFFFFF, 64, 0xFFFFFFFFFFFFFFFF)
    if res < -0x80000000 or res >= 0x80000000:
        c.fcw |= F_C


def _div_generic(c, dest, val, bits, setres):
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    if val == 0:
        c.fcw |= F_Z | F_PV
        return
    qsign = (dest < 0) != (val < 0)
    q = abs(dest) // abs(val)
    rem = abs(dest) % abs(val)
    if qsign:
        q = -q
    if dest < 0:
        rem = -rem
    lim = (1 << (bits - 1)) - 1
    if q < -(1 << (bits - 1)) or q > lim:
        c.fcw |= F_PV
        half = q >> 1
        if -(1 << (bits - 1)) <= half <= lim:
            if q < 0:
                c.fcw |= F_S
            c.fcw |= F_C
    else:
        c._zs(q, bits, (1 << bits) - 1)
    setres(rem, q)


@_I('div')
def i_div(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    src, _ = _src_value(c, op, f, words, 'w')
    dst = c.nib(words, f.fields['d'][0])
    _div_generic(c, s32(c.rl(dst)), s16(src), 16,
                 lambda rem, q: c.set_rl(dst, ((rem & 0xFFFF) << 16) | (q & 0xFFFF)))


@_I('divl')
def i_divl(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    src, _ = _src_value(c, op, f, words, 'l')
    dst = c.nib(words, f.fields['d'][0])
    _div_generic(c, s64(c.rq(dst)), s32(src), 32,
                 lambda rem, q: c.set_rq(
                     dst, ((rem & 0xFFFFFFFF) << 32) | (q & 0xFFFFFFFF)))


# ======================================================== memory-dst ops

def _memdst(c, op, f, size, kernel, writeback=True):
    """Memory-destination ops. dst = @rd pair, DA/X address, or plain
    register (the 0x8C/0x8D register forms: com rbd, clr rd, tset rd, ...).
    kernel(c, v) returns the new value (None for flag-only ops)."""
    words = [op]
    _fetch_words(c, f, words)
    dfield = f.fields.get('d')
    if dfield is None:
        # direct-address form (com addr, clr addr, ...): destination is the
        # fetched address itself; no register dst (MAME Z4C/Z4D _0000_*_addr).
        addr = c.fetch_addr()
        v = _rd(c, size, addr)
        r = kernel(c, v)
        if writeback and r is not None:
            _wr(c, size, addr, r)
        return
    dpos, dN = dfield
    reg = c.nib(words, dpos)
    if not dN and 'addr' not in f.trailing:
        # register destination (e.g. clr rd at 0x8D08)
        v = _greg(c, size, reg)
        r = kernel(c, v)
        if writeback and r is not None:
            _sreg(c, size, reg, r)
        return
    if dN and 'addr' in f.trailing:
        # base+offset: fetched address + RW(dst) (MAME addr_add(addr, RW(dst)))
        addr = c.fetch_addr()
        addr = c.addr_add(addr, c.rw(reg))
    elif dN:
        addr = c.addr_from_reg(reg)
    else:
        addr = c.fetch_addr()
        if 's' in f.fields and f.fields['s'][1]:
            base = c.nib(words, f.fields['s'][0])
            addr = c.addr_add(addr, c.rw(base))
    v = _rd(c, size, addr)
    r = kernel(c, v)
    if writeback and r is not None:
        _wr(c, size, addr, r)


def _k_comb(c, v, mask, bits, byte):
    return c.k_logic(~v & mask, mask, bits, byte)


def _k_neg(c, v, mask, bits):
    return c.k_neg(v, mask, bits)


def _k_clr(c, v):
    return 0


def _k_test(c, v, mask, bits, byte):
    c.k_test(v, mask, bits, byte)
    return None


def _k_tset(c, v, bit, mask):
    # MAME tset: S set from the MSB, memory/register becomes ALL ONES
    c.fcw &= ~F_S
    if v & bit:
        c.fcw |= F_S
    return mask


def _reg_memop(name, size, kernel, writeback=True):
    def fn(c, op, f):
        _memdst(c, op, f, size, kernel, writeback)
    fn.__name__ = 'i_' + name
    _IMPL[name] = fn


_reg_memop('comb', 'b', lambda c, v: c.k_logic(~v & 0xFF, 0xFF, 8, True))
_reg_memop('com', 'w', lambda c, v: c.k_logic(~v & 0xFFFF, 0xFFFF, 16, False))
_reg_memop('negb', 'b', lambda c, v: c.k_neg(v, 0xFF, 8))
_reg_memop('neg', 'w', lambda c, v: c.k_neg(v, 0xFFFF, 16))
_reg_memop('clrb', 'b', lambda c, v: 0)
_reg_memop('clr', 'w', lambda c, v: 0)
_reg_memop('testb', 'b', lambda c, v: (c.k_test(v, 0xFF, 8, True), None)[1], False)
_reg_memop('test', 'w', lambda c, v: (c.k_test(v, 0xFFFF, 16, False), None)[1], False)
_reg_memop('testl', 'l', lambda c, v: (c.k_test(v, 0xFFFFFFFF, 32, False), None)[1], False)
_reg_memop('tsetb', 'b', lambda c, v: _k_tset(c, v, 0x80, 0xFF))
_reg_memop('tset', 'w', lambda c, v: _k_tset(c, v, 0x8000, 0xFFFF))


# inc/dec — register form: reg in NIB2, count-1 in NIB3.
# memory form: base in NIB2 (ddN0/0000), count-1 in NIB3, addr trailing.

def _incdec(c, op, f, size, up):
    mask, bits, byte = _SIZE[size]
    reg = (op >> 4) & 15
    cnt = (op & 15) + 1
    words = [op]
    _fetch_words(c, f, words)
    # NB: direct-address forms (Z68/Z69/Z6A/Z6B_0000_imm4m1_addr) have no
    # 'd' field; the addr path below never needs one.
    if 'addr' in f.trailing:
        addr = c.fetch_addr()
        if 's' in f.fields and f.fields['s'][1]:
            base = c.nib(words, f.fields['s'][0])
            addr = c.addr_add(addr, c.rw(base))
        elif f.fields.get('d', (0, 0))[1]:
            # ddN0 + addr: MAME Z68-6B addr_add(addr, RW(dst))
            addr = c.addr_add(addr, c.rw(c.nib(words, f.fields['d'][0])))
        v = _rd(c, size, addr)
        res = c.k_inc(v, cnt, mask, bits) if up else c.k_dec(v, cnt, mask, bits)
        _wr(c, size, addr, res)
    elif f.fields.get('d', (0, 0))[1]:
        # ddN0-indirect (Z28/Z29/Z2A/Z2B_ddN0_imm4m1): inc/dec the
        # memory word/byte at addr_from_reg(dst) (MAME WRIR_*).
        reg = (op >> 4) & 15
        addr = c.addr_from_reg(reg)
        v = _rd(c, size, addr)
        res = c.k_inc(v, cnt, mask, bits) if up else c.k_dec(v, cnt, mask, bits)
        _wr(c, size, addr, res)
    else:
        v = _greg(c, size, reg)
        res = c.k_inc(v, cnt, mask, bits) if up else c.k_dec(v, cnt, mask, bits)
        _sreg(c, size, reg, res)


@_I('incb')
def i_incb(c, op, f):
    _incdec(c, op, f, 'b', True)


@_I('inc')
def i_inc(c, op, f):
    _incdec(c, op, f, 'w', True)


@_I('decb')
def i_decb(c, op, f):
    _incdec(c, op, f, 'b', False)


@_I('dec')
def i_dec(c, op, f):
    _incdec(c, op, f, 'w', False)


# ================================================================= bit ops

def _bitop(c, op, f, base, size):
    """Bit numbering is LSB-based (MAME GET_BIT: 1 << (op & 15)).

    Forms: bit addr,imm4 / bit addr(rd),imm4 / bit rd,imm4 / bit rd,rs
    (rs = register holding the bit number; dst in word2 NIB1).
    """
    mask, bits, byte = _SIZE[size]
    words = [op]
    _fetch_words(c, f, words)
    if 'addr' in f.trailing or ('imm4' in f.handler and 'ssss' not in f.handler
                                and '0000_ssss' not in f.handler):
        if 'addr' in f.trailing:
            bit = op & 15
            addr = c.fetch_addr()
            if 's' in f.fields and f.fields['s'][1]:
                base_reg = c.nib(words, f.fields['s'][0])
                addr = c.addr_add(addr, c.rw(base_reg))
            elif f.fields.get('d', (0, 0))[1]:
                # ddN0 + addr: MAME Z64-67 addr_add(addr, RW(dst))
                addr = c.addr_add(addr, c.rw((op >> 4) & 15))
            v = _rd(c, size, addr)
            target = ('mem', addr)
        elif f.fields['d'][1]:
            # ddN0-indirect: bit/res/set addr(rd),imm4 — memory through
            # the register pair (MAME Z22..Z27 ddN0_imm4: RDMEM at
            # addr_from_reg(dst), OR/AND, write back).
            bit = op & 15
            dst = (op >> 4) & 15
            addr = c.addr_from_reg(dst)
            v = _rd(c, size, addr)
            target = ('mem', addr)
        else:
            # ZA7-style: bit rd,imm4 — dst reg in NIB2, bit in NIB3
            bit = op & 15
            dst = (op >> 4) & 15
            v = _greg(c, size, dst)
            target = ('reg', dst)
        bm = 1 << bit
    else:
        # register form: word1 NIB3 = rs (bit-number register),
        # word2 NIB1 = dst. MAME: 1 << (RW(src) & 15)
        sreg = c.nib(words, f.fields['s'][0])
        bit = c.rw(sreg) & 15
        dst = c.nib(words, f.fields['d'][0])
        v = _greg(c, size, dst)
        bm = 1 << bit
        target = ('reg', dst)
    if base == 'bit':
        c.fcw &= ~F_Z
        if not (v & bm):
            c.fcw |= F_Z
    elif base == 'res':
        r = v & ~bm
    else:
        r = v | bm
    if base != 'bit':
        if target[0] == 'reg':
            _sreg(c, size, target[1], r)
        else:
            _wr(c, size, target[1], r)


@_I('bitb')
def i_bitb(c, op, f):
    _bitop(c, op, f, 'bit', 'b')


@_I('bit')
def i_bit(c, op, f):
    _bitop(c, op, f, 'bit', 'w')


@_I('resb')
def i_resb(c, op, f):
    _bitop(c, op, f, 'res', 'b')


@_I('res')
def i_res(c, op, f):
    _bitop(c, op, f, 'res', 'w')


@_I('setb')
def i_setb(c, op, f):
    _bitop(c, op, f, 'set', 'b')


@_I('set')
def i_set(c, op, f):
    _bitop(c, op, f, 'set', 'w')


# ============================================================ shifts/rotates

def _shift_static(c, op, f, kind, size):
    """Static shifts. SLL/SRL share one opcode (imm is SIGNED: negative
    count shifts right); same for SLA/SRA, SLLB/SRLB, SLAB/SRAB,
    SLLL/SRLL, SLAL/SRAL (MAME ZB2/ZB3 handlers)."""
    mask, bits, byte = _SIZE[size]
    raw = c.fetch_w()
    cnt = s8(raw & 0xFF) if size == 'b' else s16(raw)
    if cnt < 0:
        cnt = -cnt
        kind = {'sll': 'srl', 'sla': 'sra'}[kind]
    # MAME's shift kernels take a uint8_t count (SLLW(RW, imm) truncates);
    # e.g. word sll #256 is a no-op on MAME. Match that exactly.
    cnt &= 0xFF
    dst = (op >> 4) & 15
    res = _greg(c, size, dst)
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    v = 0
    cbit = 0
    for _ in range(cnt):
        prev = res
        if kind in ('sll', 'sla'):
            cbit = res & (1 << (bits - 1))
            res = (res << 1) & mask
        elif kind == 'srl':
            cbit = res & 1
            res >>= 1
        elif kind == 'sra':
            cbit = res & 1
            res = (res >> 1) | (res & (1 << (bits - 1)))
        v |= (res ^ prev) & (1 << (bits - 1))
    c._zs(res, bits, mask)
    if cbit:
        c.fcw |= F_C
    if v:
        c.fcw |= F_PV
    _sreg(c, size, dst, res)


@_I('sllb')
def i_sllb(c, op, f):
    _shift_static(c, op, f, 'sll', 'b')


@_I('slab')
def i_slab(c, op, f):
    _shift_static(c, op, f, 'sla', 'b')


@_I('sll')
def i_sll(c, op, f):
    _shift_static(c, op, f, 'sll', 'w')


@_I('sla')
def i_sla(c, op, f):
    _shift_static(c, op, f, 'sla', 'w')


@_I('slll')
def i_slll(c, op, f):
    _shift_static(c, op, f, 'sll', 'l')


@_I('slal')
def i_slal(c, op, f):
    _shift_static(c, op, f, 'sla', 'l')


def _shift_dyn(c, op, f, kind, size):
    """sda/sdl family: count in a word register, signed (negative reverses)."""
    mask, bits, byte = _SIZE[size]
    words = [op]
    _fetch_words(c, f, words)
    dst = c.nib(words, f.fields['d'][0])
    cnt = s8(c.rw(c.nib(words, f.fields['s'][0])))
    res = _greg(c, size, dst)
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    v = 0
    cbit = 0
    for _ in range(abs(cnt)):
        prev = res
        if cnt > 0:
            cbit = res & (1 << (bits - 1))
            res = (res << 1) & mask
        else:
            cbit = res & 1
            if kind == 'sda':
                res = (res >> 1) | (res & (1 << (bits - 1)))
            else:
                res >>= 1
        v |= (res ^ prev) & (1 << (bits - 1))
    c._zs(res, bits, mask)
    if cbit:
        c.fcw |= F_C
    if v:
        c.fcw |= F_PV
    _sreg(c, size, dst, res)


@_I('sdab')
def i_sdab(c, op, f):
    _shift_dyn(c, op, f, 'sda', 'b')


@_I('sdlb')
def i_sdlb(c, op, f):
    _shift_dyn(c, op, f, 'sdl', 'b')


@_I('sda')
def i_sda(c, op, f):
    _shift_dyn(c, op, f, 'sda', 'w')


@_I('sdl')
def i_sdl(c, op, f):
    _shift_dyn(c, op, f, 'sdl', 'w')


@_I('sdal')
def i_sdal(c, op, f):
    _shift_dyn(c, op, f, 'sda', 'l')


@_I('sdll')
def i_sdll(c, op, f):
    _shift_dyn(c, op, f, 'sdl', 'l')


def _rot(c, op, f, kind, size):
    """imm1or2 rotates: count = 1 or 2 selected by bit 1 of NIB3."""
    mask, bits, byte = _SIZE[size]
    cnt = 1 + ((op >> 1) & 1)
    dst = (op >> 4) & 15
    res = _greg(c, size, dst)
    carry_in = c.fcw & F_C          # MAME reads GET_C before clearing flags
    c.fcw &= ~(F_C | F_Z | F_S | F_PV)
    v = 0
    first = True
    while cnt > 0:
        prev = res
        if kind == 'rl':
            # msb wraps to lsb; C gets the original msb (MAME RLW)
            msb = res & (1 << (bits - 1))
            res = ((res << 1) | (1 if msb else 0)) & mask
            if msb:
                c.fcw |= F_C
            else:
                c.fcw &= ~F_C
        elif kind == 'rlc':
            # MAME RLCW: result = (dest << 1) | GET_C with GET_C read
            # BEFORE the flag clear; on the second rotate the C produced
            # by the first rotate feeds the carry-in.
            cin = (1 if carry_in else 0) if first else (1 if c.fcw & F_C else 0)
            msb = res & (1 << (bits - 1))
            res = ((res << 1) | cin) & mask
            if msb:
                c.fcw |= F_C
            else:
                c.fcw &= ~F_C
        elif kind == 'rr':
            # MAME RRW: lsb wraps to msb; the rotated-out bit does NOT
            # go to C. C is set (with S, SET_SC) from the FINAL result's
            # sign bit only.
            lsb = res & 1
            res = (res >> 1) | (lsb << (bits - 1))
        else:  # rrc (MAME RRCW: (dest >> 1) | (GET_C << 15))
            cin = (1 if carry_in else 0) if first else (1 if c.fcw & F_C else 0)
            lsb = res & 1
            res = (res >> 1) | (cin << (bits - 1))
            if lsb:
                c.fcw |= F_C
            else:
                c.fcw &= ~F_C
        v |= (res ^ prev) & (1 << (bits - 1))
        first = False
        cnt -= 1
    c._zs(res, bits, mask)
    if kind == 'rr':
        # MAME RRB/RRW: SET_SC — C mirrors the sign flag of the result
        if res & (1 << (bits - 1)):
            c.fcw |= F_C
    if v:
        c.fcw |= F_PV
    _sreg(c, size, dst, res)


@_I('rlb')
def i_rlb(c, op, f):
    _rot(c, op, f, 'rl', 'b')


@_I('rl')
def i_rl(c, op, f):
    _rot(c, op, f, 'rl', 'w')


@_I('rlcb')
def i_rlcb(c, op, f):
    _rot(c, op, f, 'rlc', 'b')


@_I('rlc')
def i_rlc(c, op, f):
    _rot(c, op, f, 'rlc', 'w')


@_I('rrb')
def i_rrb(c, op, f):
    _rot(c, op, f, 'rr', 'b')


@_I('rr')
def i_rr(c, op, f):
    _rot(c, op, f, 'rr', 'w')


@_I('rrcb')
def i_rrcb(c, op, f):
    _rot(c, op, f, 'rrc', 'b')


@_I('rrc')
def i_rrc(c, op, f):
    _rot(c, op, f, 'rrc', 'w')


@_I('rldb')
def i_rldb(c, op, f):
    # rldb rbb,rba : rotate BCD digits left between byte regs
    a = (op >> 4) & 15
    b = op & 15
    tmp = c.rb(a)
    c.set_rb(a, ((c.rb(a) << 4) | (c.rb(b) & 0x0F)) & 0xFF)
    c.set_rb(b, (c.rb(b) & 0xF0) | (tmp >> 4))
    c.fcw &= ~(F_Z | F_S)
    if not c.rb(b):
        c.fcw |= F_Z
    elif c.rb(b) & 0x80:
        c.fcw |= F_S


@_I('rrdb')
def i_rrdb(c, op, f):
    a = (op >> 4) & 15
    b = op & 15
    tmp = c.rb(a)
    c.set_rb(a, ((c.rb(a) >> 4) | (c.rb(b) << 4)) & 0xFF)
    c.set_rb(b, (c.rb(b) & 0xF0) | (tmp & 0x0F))
    c.fcw &= ~(F_Z | F_S)
    if not c.rb(b):
        c.fcw |= F_Z
    elif c.rb(b) & 0x80:
        c.fcw |= F_S


# ================================================================= block

def _block_move(c, op, down, size='w'):
    """ldi/ldir/ldd/lddr (+ byte forms ldib/ldibr/lddb/lddrb).

    MAME: WRIR_W(dst, RDIR_W(src)); src/dst addr regs advance +2/+1
    (word/byte, ldi) or -2/-1 (ldd); count reg decrements; when it
    reaches 0, PV is set, else cleared (Z is not touched); repeat
    (pc -= 4) iff count remains and the word2 trailing nibble's bit 3
    is 0 (PHK's encoding table: LDI ends ...1000, LDIR ends ...0000 —
    the condition/repeat nibble is word2 bits 0-3, NOT bits 12-15)."""
    w2 = c.fetch_w()
    src_reg = (op >> 4) & 15
    cnt = (w2 >> 8) & 15
    dst_reg = (w2 >> 4) & 15
    cc = w2 & 15
    step = 1 if size == 'b' else 2
    sa, da = c.addr_from_reg(src_reg), c.addr_from_reg(dst_reg)
    if size == 'b':
        c.wr_b(da, c.rd_b(sa))
    else:
        c.wr_w(da, c.rd_w(sa))
    if down:
        step = -step
    c.add_to_addr_reg(src_reg, step)
    c.add_to_addr_reg(dst_reg, step)
    new_cnt = (c.rw(cnt) - 1) & 0xFFFF
    c.set_rw(cnt, new_cnt)
    # [S: Michal Pleban's emulator exec_block_transfer]: PV is set when
    # the count reaches 0, else cleared; Z is NOT touched by the
    # transfer family (MAME sets both PV and Z — divergence documented
    # in docs/04-conformance-suite.md).
    if new_cnt:
        c.fcw &= ~F_PV
        if not (cc & 8):
            c._advance(-4)
    else:
        c.fcw |= F_PV


def _block_cp(c, op, down, repeat, size='w'):
    """cpi/cpir/cpd/cpdr (+ byte forms cpib/cpirb/cpdb/cpdrb) rbd,@rs,rr,cc.

    [S: Michal Pleban's emulator exec_block_compare]: word2 layout is
    cnt = bits 8-11, cmpReg = bits 4-7, cc = bits 0-3.  The compare
    sets C/S/PV via subtraction; Z is set when the cc condition is
    met, else cleared; the src addr reg advances +1/+2 or -1/-2;
    the count decrements and PV is set when it reaches 0, else
    cleared; repeat (pc -= 4) while count nonzero and Z clear."""
    w2 = c.fetch_w()
    src_reg = (op >> 4) & 15
    cnt = (w2 >> 8) & 15
    dst = (w2 >> 4) & 15
    cc = w2 & 15
    step = 1 if size == 'b' else 2
    sa = c.addr_from_reg(src_reg)
    if size == 'b':
        c.k_sub(c.rb(dst), c.rd_b(sa), 0xFF, 8, False)
    else:
        c.k_sub(c.rw(dst), c.rd_w(sa), 0xFFFF, 16, False)
    if c.cc(cc):
        c.fcw |= F_Z
    else:
        c.fcw &= ~F_Z
    if down:
        step = -step
    c.add_to_addr_reg(src_reg, step)
    new_cnt = (c.rw(cnt) - 1) & 0xFFFF
    c.set_rw(cnt, new_cnt)
    if new_cnt:
        c.fcw &= ~F_PV
        if repeat and not (c.fcw & F_Z):
            c._advance(-4)
    else:
        c.fcw |= F_PV


def _block_string(c, op, down, repeat, size='w'):
    """cpsi/cpsir/cpsd/cpsdr @rd,@rs,rr,cc — compare two MEMORY strings.

    [S: Michal Pleban's emulator exec_block_string]: BOTH operands are
    memory address-pair registers — src pair in word1 NIB2 (ssN0),
    dst pair in word2 bits 4-7 (ddN0); count in word2 bits 8-11,
    cc in word2 bits 0-3.  One byte/word is read from each string,
    compared (subtraction sets C/S/PV); Z is set when the cc condition
    is met, else cleared; BOTH address regs advance +1/+2 (inc forms)
    or -1/-2 (dec forms); count decrements, PV set at 0, else cleared;
    repeat while count nonzero and Z clear."""
    w2 = c.fetch_w()
    src_reg = (op >> 4) & 15
    cnt = (w2 >> 8) & 15
    dst_reg = (w2 >> 4) & 15
    cc = w2 & 15
    step = 1 if size == 'b' else 2
    sa, da = c.addr_from_reg(src_reg), c.addr_from_reg(dst_reg)
    # operand order dst - src [S: MAME z8000ops.hxx CPW(RDIR_W(dst),
    # RDIR_W(src)); Michal Pleban's emulator agrees]
    if size == 'b':
        c.k_sub(c.rd_b(da), c.rd_b(sa), 0xFF, 8, False)
    else:
        c.k_sub(c.rd_w(da), c.rd_w(sa), 0xFFFF, 16, False)
    if c.cc(cc):
        c.fcw |= F_Z
    else:
        c.fcw &= ~F_Z
    if down:
        step = -step
    c.add_to_addr_reg(src_reg, step)
    c.add_to_addr_reg(dst_reg, step)
    new_cnt = (c.rw(cnt) - 1) & 0xFFFF
    c.set_rw(cnt, new_cnt)
    if new_cnt:
        c.fcw &= ~F_PV
        if repeat and not (c.fcw & F_Z):
            c._advance(-4)
    else:
        c.fcw |= F_PV


@_I('ldi', 'ldib', 'ldd', 'lddb')
def i_block_move(c, op, f):
    # word1 NIB3 sub-op: 0001 = ldi/ldir (up), 1001 = ldd/lddr (down);
    # byte vs word from the handler prefix (ZBA = byte, ZBB = word)
    size = 'b' if f.handler.startswith('ZBA') else 'w'
    down = '_1001_' in f.handler
    _block_move(c, op, down, size)


@_I('cpi', 'cpir', 'cpd', 'cpdr',
    'cpib', 'cpirb', 'cpdb', 'cpdrb')
def i_block_cp(c, op, f):
    # word1 NIB3 sub-op: 0000 cpi, 0100 cpir, 1000 cpd, 1100 cpdr
    size = 'b' if f.handler.startswith('ZBA') else 'w'
    down = '_1000_' in f.handler or '_1100_' in f.handler
    repeat = '_0100_' in f.handler or '_1100_' in f.handler
    _block_cp(c, op, down, repeat, size)


@_I('cpsi', 'cpsir', 'cpsd', 'cpsdr',
    'cpsib', 'cpsirb', 'cpsdb', 'cpsdrb')
def i_block_string(c, op, f):
    # word1 NIB3 sub-op: 0010 cpsi, 0110 cpsir, 1010 cpsd, 1110 cpsdr
    size = 'b' if f.handler.startswith('ZBA') else 'w'
    down = '_1010_' in f.handler or '_1110_' in f.handler
    repeat = '_0110_' in f.handler or '_1110_' in f.handler
    _block_string(c, op, down, repeat, size)


# ============================================== translate [ZB8, MAME]
# [S: MAME z8000ops.hxx ZB8_* handlers, BSD-3].  Two-word encoding:
# word1 = B8 ddN0 subop; word2 = count in bits 8-11, the translate
# TABLE address-pair in bits 4-7, trailing 0000 (or 1110 for the
# repeat test forms).  The translated byte always lands in RH1
# (c.rb(1), MAME RB(1)).  Byte-only family.


def _tr_test(c, op, down, repeat):
    """trtib/trtirb/trtdb/trtdrb @rd,@rs,rr — translate and TEST.

    xlt = mem[table + mem[dst]]; Z is set when xlt == 0, else cleared;
    RH1 = xlt; the data-string register advances +1 (inc forms) or
    -1 (dec forms); PV is set when the count reaches 0, else cleared;
    repeat (pc -= 4) while the count is nonzero and xlt == 0."""
    w2 = c.fetch_w()
    dst_reg = (op >> 4) & 15
    cnt = (w2 >> 8) & 15
    tbl = (w2 >> 4) & 15
    da = c.addr_from_reg(dst_reg)
    xlt = c.rd_b(c.addr_add(c.addr_from_reg(tbl), c.rd_b(da)))
    if xlt:
        c.fcw &= ~F_Z
    else:
        c.fcw |= F_Z
    c.set_rb(1, xlt)
    if down:
        c.sub_from_addr_reg(dst_reg, 1)
    else:
        c.add_to_addr_reg(dst_reg, 1)
    new_cnt = (c.rw(cnt) - 1) & 0xFFFF
    c.set_rw(cnt, new_cnt)
    if new_cnt:
        c.fcw &= ~F_PV
        if repeat and not xlt:
            c._advance(-4)
    else:
        c.fcw |= F_PV


def _tr_inplace(c, op, down, repeat):
    """trib/trirb/trdb/trdrb @rd,@rs,rbr — translate IN PLACE.

    xlt = mem[table + mem[dst]] replaces mem[dst]; RH1 is destroyed
    (loaded with xlt); the data-string register advances +1/-1; PV is
    set when the count reaches 0, else cleared; the repeat forms
    (trirb/trdrb) repeat (pc -= 4) unconditionally while the count is
    nonzero.  Z is not touched [S: MAME handlers set no Z here;
    manual scan ambiguous [C]]."""
    w2 = c.fetch_w()
    dst_reg = (op >> 4) & 15
    cnt = (w2 >> 8) & 15
    tbl = (w2 >> 4) & 15
    da = c.addr_from_reg(dst_reg)
    xlt = c.rd_b(c.addr_add(c.addr_from_reg(tbl), c.rd_b(da)))
    c.wr_b(da, xlt)
    c.set_rb(1, xlt)
    if down:
        c.sub_from_addr_reg(dst_reg, 1)
    else:
        c.add_to_addr_reg(dst_reg, 1)
    new_cnt = (c.rw(cnt) - 1) & 0xFFFF
    c.set_rw(cnt, new_cnt)
    if new_cnt:
        c.fcw &= ~F_PV
        if repeat:
            c._advance(-4)
    else:
        c.fcw |= F_PV


@_I('trib', 'trdb')
def i_tr_inplace(c, op, f):
    # word1 NIB3 sub-op: 0000 trib, 0100 trirb, 1000 trdb, 1100 trdrb
    down = '_1000_' in f.handler or '_1100_' in f.handler
    repeat = '_0100_' in f.handler or '_1100_' in f.handler
    _tr_inplace(c, op, down, repeat)


@_I('trirb', 'trdrb')
def i_tr_inplace_rep(c, op, f):
    down = '_1100_' in f.handler
    _tr_inplace(c, op, down, True)


@_I('trtib', 'trtdb')
def i_tr_test(c, op, f):
    # word1 NIB3 sub-op: 0010 trtib, 0110 trtirb, 1010 trtdb, 1110 trtdrb
    down = '_1010_' in f.handler or '_1110_' in f.handler
    _tr_test(c, op, down, False)


@_I('trtirb', 'trtdrb')
def i_tr_test_rep(c, op, f):
    down = '_1110_' in f.handler
    _tr_test(c, op, down, True)


# ================================================================= control

@_I('jr')
def i_jr(c, op, f):
    # disp8 is SIGNED and word-scaled (MAME GET_DSP8: dsp8 * 2)
    cond = (op >> 8) & 15
    dsp = s8(op & 0xFF) * 2
    if c.cc(cond):
        c.set_pc(c.addr_add(c.pc, dsp))


@_I('djnz')
def i_djnz(c, op, f):
    # disp7 is unsigned, BACKWARD only (MAME: addr_sub(pc, 2*dsp7));
    # the decrement does NOT touch the flags
    d = (op >> 8) & 15
    dsp = 2 * (op & 0x7F)
    v = (c.rw(d) - 1) & 0xFFFF
    c.set_rw(d, v)
    if v != 0:
        c.set_pc(c.addr_sub(c.pc, dsp))


@_I('dbjnz')
def i_dbjnz(c, op, f):
    d = (op >> 8) & 15
    dsp = 2 * (op & 0x7F)
    v = (c.rb(d) - 1) & 0xFF
    c.set_rb(d, v)
    if v != 0:
        c.set_pc(c.addr_sub(c.pc, dsp))


@_I('calr')
def i_calr(c, op, f):
    # MAME convention (exec + dasm agree): bit11 clear -> dsp = -2*d
    # (backward); bit11 set -> dsp = 4096 - 2*(d & 2047) (forward).
    # NOTE: this is NOT plain two's-complement; flagged [C] in
    # 04-conformance-suite.md pending verification against real hardware.
    d = op & 0xFFF
    if d & 0x800:
        dsp = 0x1000 - 2 * (d & 0x7FF)
    else:
        dsp = -2 * (d & 0x7FF)
    c.push_pc()
    c.set_pc(c.addr_add(c.pc, dsp))


@_I('jp')
def i_jp(c, op, f):
    # The address operand is ALWAYS part of the instruction stream,
    # whether or not the condition holds — fetch it before testing
    # the condition, or a not-taken jump leaves the pc misaligned
    # (found live in the C900 boot ROM: a conditional jp over a
    # 2-word address operand resynced 4 bytes late).
    words = [op]
    _fetch_words(c, f, words)
    cond = c.nib(words, f.fields['c'][0])
    if 'addr' in f.trailing:
        addr = c.fetch_addr()
        if 's' in f.fields and f.fields['s'][1]:
            base = c.nib(words, f.fields['s'][0])
            addr = c.addr_add(addr, c.rw(base))
        if c.cc(cond):
            c.set_pc_addr(addr)
    else:
        # jp cc,rd
        if c.cc(cond):
            dpos, dN = f.fields['d']
            c.set_pc_reg(c.nib(words, dpos))


@_I('call')
def i_call(c, op, f):
    words = [op]
    _fetch_words(c, f, words)
    if 'addr' in f.trailing:
        addr = c.fetch_addr()
        if 's' in f.fields and f.fields['s'][1]:
            base = c.nib(words, f.fields['s'][0])
            addr = c.addr_add(addr, c.rw(base))
        c.push_pc()
        c.set_pc_addr(addr)
    else:
        # call @rd
        dpos, dN = f.fields['d']
        c.push_pc()
        c.set_pc_reg(c.nib(words, dpos))


@_I('ret')
def i_ret(c, op, f):
    cond = op & 15
    if c.cc(cond):
        if c.seg_mode():
            c.set_pc_long(c.popl())
        else:
            c.set_pc(c.popw())


@_I('iret')
def i_iret(c, op, f):
    if c._priv():
        return
    if c.seg_mode():
        c.set_pc_long(c.popl())
    else:
        c.set_pc(c.popw())
    c.change_fcw(c.popw())


@_I('halt')
def i_halt(c, op, f):
    if c._priv():
        return
    c.halt = True


@_I('nop')
def i_nop(c, op, f):
    pass


@_I('sc')
def i_sc(c, op, f):
    c.trap_req = TRAP_SYSCALL


@_I('bpt')
def i_bpt(c, op, f):
    c.trap_req = TRAP_BREAKPOINT


# ------------------------------------------------ EPU escapes [Z0E/Z0F/Z4F/Z8E/Z8F]
# [S: MAME CHECK_EXT_INSTR, BSD-3].  Extended-processor instructions:
# when the EPA/EPU enable flag (F_EPU) is clear they raise the
# extended-instruction trap (EPU PSA vector), pushing the opcode word
# as the third stack word, so a software EPU emulator can decode the
# rest from the saved state.  The C900 has no EPU, so the flag-set
# path is a no-op.  ext0e/0f/8e/8f carry an 8-bit EPU code in the
# instruction word's low byte (MAME GET_IMM8(0) — single word); the
# Z4F family must NOT fetch any trailing words before raising the
# trap: the architectural trap PC points at the SECOND word, where
# software (e.g. WEGA's FP emulator) decodes the rest from the saved
# PC [S: annotated during opmap generation, corroborated by MAME
# Z4F_ext which fetches nothing].

@_I('ext0e', 'ext0f', 'ext8e', 'ext8f', 'extended')
def i_ext(c, op, f):
    if not (c.fcw & F_EPU):
        c.trap_req = TRAP_EPU
    # F_EPU set: no EPU is attached (C900); the escape is consumed
    # with no effect.  [TBD 3f+]: a future board could attach a
    # software EPU behind this flag.


# ================================================================= flags

@_I('setflg')
def i_setflg(c, op, f):
    c.fcw |= op & FLAG_MASK4


@_I('resflg')
def i_resflg(c, op, f):
    c.fcw &= ~(op & FLAG_MASK4)


@_I('comflg')
def i_comflg(c, op, f):
    c.fcw ^= op & FLAG_MASK4


@_I('tcc')
def i_tcc(c, op, f):
    # MAME ZAF: destination is only written when the condition is TRUE,
    # and it is an OR with 1 (bit 0 set), not an assignment.
    cond = op & 15
    d = (op >> 4) & 15
    if c.cc(cond):
        c.set_rw(d, c.rw(d) | 1)


@_I('tccb')
def i_tccb(c, op, f):
    cond = op & 15
    d = (op >> 4) & 15
    if c.cc(cond):
        c.set_rb(d, c.rb(d) | 1)


# ================================================================= system

# ------------------------------------------------ multi-micro [Z7B]
# C900 wiring [S: Michal Pleban's emulator ClsMultiProc]: the MI
# (multi-micro input) pin is tied asserted on the C900 board, so MBIT
# always sees the pin low and sets S; MREQ's request/grant handshake
# completes immediately (single micro on the bus), taking the
# granted path and setting S and Z.  Exact pin semantics are
# [TBD 3f] pending the schematics.

@_I('mset')
def i_mset(c, op, f):
    # claim the shared resource: drive MO (multi-micro output) low.
    # PRIVILEGED [S: Zilog Z8000 CPU Technical Manual privileged-
    # instruction table; MAME z8000ops.hxx MSET's S_N check]
    if c._priv():
        return
    c.mo = True


@_I('mres')
def i_mres(c, op, f):
    # release the shared resource: MO returns high. PRIVILEGED [S: as mset]
    if c._priv():
        return
    c.mo = False


@_I('mbit')
def i_mbit(c, op, f):
    # test MI: set S when the pin is asserted (tied low on the C900).
    # PRIVILEGED [S: as mset]
    if c._priv():
        return
    if c.mi:
        c.fcw |= F_S
    else:
        c.fcw &= ~F_S


@_I('mreq')
def i_mreq(c, op, f):
    # request: drive MO low, wait for MI; on the C900 the grant is
    # immediate (single micro), so the granted path sets S and Z.
    # PRIVILEGED [S: as mset]
    if c._priv():
        return
    c.mo = True
    if c.mi:
        c.fcw |= F_S | F_Z
    else:
        c.fcw &= ~(F_S | F_Z)


@_I('ldctl')
def i_ldctl(c, op, f):
    if c._priv():
        return
    ctrl = op & 7
    reg = (op >> 4) & 15
    if op & 0x0008:   # ldctl ctrl,rs (write)
        v = c.rw(reg)
        if ctrl == 2:
            c.change_fcw(v)
        elif ctrl == 3:
            c.refresh = v
        elif ctrl == 4:
            c.psapseg = v
        elif ctrl == 5:
            c.psapoff = (c.psapoff & ~0xFF00) | (v & 0xFF00)
        elif ctrl == 6:
            c.nspseg = v
        elif ctrl == 7:
            c.nspoff = v
    else:             # ldctl rd,ctrl (read)
        if ctrl == 2:
            v = c.fcw
        elif ctrl == 3:
            v = c.refresh
        elif ctrl == 4:
            v = c.psapseg
        elif ctrl == 5:
            v = c.psapoff & 0xFF00
        elif ctrl == 6:
            v = c.nspseg
        elif ctrl == 7:
            v = c.nspoff
        else:
            v = 0
        c.set_rw(reg, v)


@_I('ldctlb')
def i_ldctlb(c, op, f):
    if c._priv():
        return
    reg = (op >> 4) & 15
    if op & 0x0008:   # ldctlb flags,rbd
        c.fcw = (c.fcw & 0xFF00) | (c.rb(reg) & 0xFC)
    else:             # ldctlb rbd,flags
        c.set_rb(reg, c.fcw & 0xFC)


@_I('ldps')
def i_ldps(c, op, f):
    # MAME Z39: segmented: fcw = word at addr+2, pc = LONG at addr+4;
    # non-segmented: fcw = word at addr, pc = word at addr+2.
    if c._priv():
        return
    a = c.addr_from_reg((op >> 4) & 15)
    if c.seg_mode():
        new_fcw = c.rd_w(c.addr_add(a, 2))
        c.change_fcw(new_fcw)
        c.set_pc_long(c.rd_l(c.addr_add(a, 4)))
    else:
        new_fcw = c.rd_w(a)
        c.change_fcw(new_fcw)
        c.set_pc(c.rd_w(c.addr_add(a, 2)))


@_I('di')
def i_di(c, op, f):
    # MAME Z7C_0000_00ii: i2 in NIB3 (bits 0-1 of the opcode word);
    # di i2 keeps the interrupt-enable bits NAMED by i2 (bit0 -> NVIE
    # bit11, bit1 -> VIE bit12) and clears the rest: di 0 disables both,
    # di 3 is a no-op.
    if c._priv():
        return
    i2 = op & 3
    c.change_fcw(c.fcw & ((i2 << 11) | 0xE7FF))


@_I('ei')
def i_ei(c, op, f):
    # MAME Z7C_0000_01ii: fcw |= ((~i2) << 11) & 0x1800: i2 bit0 -> NVIE
    # (bit11), bit1 -> VIE (bit12); the bits NAMED in i2 are the ones left
    # alone (ei 0 enables both, ei 1 enables VIE only, ei 3 is a no-op).
    if c._priv():
        return
    i2 = op & 3
    c.change_fcw(c.fcw | (((~i2) & 3) << 11))


# ================================================================= misc

@_I('extsb')
def i_extsb(c, op, f):
    # MAME ZB1_dddd_0000: RW(dst) = (int16_t)(int8_t)RW(dst)
    # (low byte of the WORD register, not byte-register numbering)
    d = (op >> 4) & 15
    c.set_rw(d, s8(c.rw(d) & 0xFF) & 0xFFFF)


@_I('exts')
def i_exts(c, op, f):
    # MAME ZB1_dddd_1010: RL(dst) = (int32_t)(int16_t)RL(dst)
    # (sign bit comes from the LOW word of the long register)
    d = (op >> 4) & 15
    c.set_rl(d, s16(c.rw((d & 0xE) + 1)) & 0xFFFFFFFF)


@_I('extsl')
def i_extsl(c, op, f):
    # MAME ZB1_dddd_0111: RQ(dst) = (int64_t)(int32_t)RQ(dst)
    # (sign bit from the LOW long of the quad register)
    d = (op >> 4) & 15
    c.set_rq(d, s32(c.rl((d & 0xC) + 2)) & 0xFFFFFFFFFFFFFFFF)


@_I('dab')
def i_dab(c, op, f):
    # MAME ZB0_dddd_0000: direction from DA; low fix on H or nibble>9;
    # high fix (sets C) on C or high nibble>9 checked AFTER low fix.
    d = (op >> 4) & 15
    result = c.rb(d)
    subtract = bool(c.fcw & F_DA)
    if (c.fcw & F_H) or ((result & 0x0F) > 0x09):
        result = (result - 0x06) if subtract else (result + 0x06)
    highfix = bool(c.fcw & F_C) or (((result >> 4) & 0x0F) > 0x09)
    if highfix:
        result = (result - 0x60) if subtract else (result + 0x60)
    result &= 0xFF
    c.fcw &= ~(F_C | F_Z | F_S)
    c._zs(result, 8, 0xFF)
    if highfix:
        c.fcw |= F_C
    c.set_rb(d, result)


# ================================================================= I/O

def _io(c, op, f, is_in, size, special):
    """I/O forms:
      Z3B/Z3A_dddd_0100_imm16  in/inb rd,imm16      (dst at NIB2)
      Z3B/Z3A_ssss_0110_imm16  out/outb imm16,rs    (src at NIB2)
      Z3B/Z3A_dddd_0101_imm16  sin/sinb            (special I/O)
      Z3B/Z3A_ssss_0111_imm16  sout/soutb
      Z3D/Z3C_ssss_dddd        in/inb rd,@rs        (port in rs, dst NIB3)
      Z3F/Z3E_dddd_ssss        out/outb @rd,rs      (port pair rd, src NIB3)
    """
    mode = 1 if special else 0
    words = [op]
    if f.trailing:                       # imm16 port operand
        port = c.fetch_w()
        key = 'd' if is_in else 's'
        reg = c.nib(words, f.fields[key][0])
    else:                                  # register-indirect port
        if is_in:
            port = c.rw(c.nib(words, f.fields['s'][0]))
            reg = c.nib(words, f.fields['d'][0])
        else:
            port = c.rw(c.nib(words, f.fields['d'][0]))
            reg = c.nib(words, f.fields['s'][0])
    if is_in:
        v = c.io_read_b(mode, port) if size == 'b' else c.io_read_w(mode, port)
        (c.set_rb if size == 'b' else c.set_rw)(reg, v)
    else:
        v = c.rb(reg) if size == 'b' else c.rw(reg)
        if size == 'b':
            c.io_write_b(mode, port, v)
        else:
            c.io_write_w(mode, port, v)


@_I('in')
def i_in(c, op, f):
    if c._priv():
        return
    _io(c, op, f, True, 'w', False)


@_I('inb')
def i_inb(c, op, f):
    if c._priv():
        return
    _io(c, op, f, True, 'b', False)


@_I('out')
def i_out(c, op, f):
    if c._priv():
        return
    _io(c, op, f, False, 'w', False)


@_I('outb')
def i_outb(c, op, f):
    if c._priv():
        return
    _io(c, op, f, False, 'b', False)


@_I('sin')
def i_sin(c, op, f):
    _io(c, op, f, True, 'w', True)


@_I('sinb')
def i_sinb(c, op, f):
    _io(c, op, f, True, 'b', True)


@_I('sout')
def i_sout(c, op, f):
    _io(c, op, f, False, 'w', True)


@_I('soutb')
def i_soutb(c, op, f):
    _io(c, op, f, False, 'b', True)


# ------------------------------------------------- block I/O [MAME Z3A/Z3B]

def _block_io(c, op, f, is_in, size, special, down):
    """Block I/O: ini/inib/outi/outib (+ s/dec variants).

    [S: Michal Pleban's emulator exec_block_io + PHK's encoding table].
    Two-word encoding, word2 layout: count in bits 8-11 (aaaa),
    the SECOND address/port register in bits 4-7 (dddd), the
    condition/repeat nibble in bits 0-3 (repeat forms encode bit 3
    of this nibble as 0; non-repeat as 1).

    The two registers swap roles by direction [S: Pleban]:
      IN  (ini/inib):  port  = word1 NIB2 pair (ssN0),
                       memory = word2 bits 4-7 pair (ddN0)
      OUT (outi/outib): memory = word1 NIB2 pair (ssN0),
                       port  = word2 bits 4-7 pair (ddN0)
    One byte/word transfers between the port and memory[address];
    the memory-side register advances +1/+2 (inc forms) or -1/-2
    (dec forms); the counter decrements; PV is set when the counter
    reaches 0, else cleared (Z is NOT touched — MAME divergence,
    docs/04); the instruction repeats (pc rewound 4 bytes) while
    the counter is nonzero and the cc nibble's bit 3 is 0.
    Privileged: normal mode traps.
    """
    if c._priv():
        return
    w2 = c.fetch_w()
    reg1 = (op >> 4) & 15          # word1 NIB2 pair
    cnt = (w2 >> 8) & 15
    reg2 = (w2 >> 4) & 15          # word2 bits 4-7 pair
    cc = w2 & 15
    mode = 1 if special else 0
    step = 2 if size == 'w' else 1
    if is_in:
        port_reg, addr_reg = reg1, reg2
    else:
        addr_reg, port_reg = reg1, reg2
    addr = c.addr_from_reg(addr_reg)
    if is_in:
        v = (c.io_read_b(mode, c.rw(port_reg)) if size == 'b'
             else c.io_read_w(mode, c.rw(port_reg)))
        if size == 'b':
            c.wr_b(addr, v)
        else:
            c.wr_w(addr, v)
    else:
        v = c.rd_b(addr) if size == 'b' else c.rd_w(addr)
        if size == 'b':
            c.io_write_b(mode, c.rw(port_reg), v)
        else:
            c.io_write_w(mode, c.rw(port_reg), v)
    if down:
        c.sub_from_addr_reg(addr_reg, step)
    else:
        c.add_to_addr_reg(addr_reg, step)
    new_cnt = (c.rw(cnt) - 1) & 0xFFFF
    c.set_rw(cnt, new_cnt)
    if new_cnt:
        c.fcw &= ~F_PV
        if not (cc & 8):
            c._advance(-4)
    else:
        c.fcw |= F_PV


for _mnem, _in, _sz, _sp, _dn in (
        ('inib', True, 'b', False, False),
        ('sinib', True, 'b', True, False),
        ('outib', False, 'b', False, False),
        ('soutib', False, 'b', True, False),
        ('indb', True, 'b', False, True),
        ('sindb', True, 'b', True, True),
        ('outdb', False, 'b', False, True),
        ('soutdb', False, 'b', True, True),
        ('ini', True, 'w', False, False),
        ('sini', True, 'w', True, False),
        ('outi', False, 'w', False, False),
        ('souti', False, 'w', True, False),
        ('ind', True, 'w', False, True),
        ('sind', True, 'w', True, True),
        ('outd', False, 'w', False, True),
        ('soutd', False, 'w', True, True),
):
    _I(_mnem)(eval(  # noqa: S307  (closed, trusted namespace)
        'lambda c, op, f: _block_io(c, op, f, %r, %r, %r, %r)'
        % (_in, _sz, _sp, _dn)))

