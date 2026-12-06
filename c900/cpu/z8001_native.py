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

Module layout since 5c (the ~64 KB push-truncation boundary): this
module carries the Z8001Native class; the kernel (constants, forms,
opcode table, helper kernels) lives in z8001_k.py; the instruction
implementations in z8001_impl.py / z8001_impl2.py, which register
into _IMPL when imported at the bottom of this file.  Everything the
tests import from here (constants, MachineError, _IMPL) is
re-exported, so the module split is invisible to importers.

Memory conventions (project-wide):
- words stored big-endian (matches MAME z8000 and the repo's ROM loader)
- segmented addresses: linear = (seg & 0x7F) << 16 | offset
- non-segmented data accesses use the PC's segment
"""

try:                                        # package import (normal)
    from .z8001_k import *                   # noqa: F401,F403
    from .z8001_k import _build_table, _IMPL, _I  # noqa: F401 (tests)
except ImportError:                          # top-level import (the test
    from z8001_k import *                    # noqa: F401,F403 path hack)
    from z8001_k import _build_table, _IMPL, _I  # noqa: F401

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
        self.vi_line = False       # external VI request line (level-sensitive)
        self.vi_vector = 0         # device vector byte latched with the line
        self.vi_taken = False      # a VI accept cycle ran this step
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
        """PSA base linear address [S: Pleban cpu.c psap (internal form,
        seg<<16|off); corroborated by the Coherent 0.7.2 kernel's PSA
        table at logical 0x300608 = physical 0x80608]. PSAPSEG keeps the
        segment number in bits 14:8 (segmented register form, so shift
        left by 8, not 16); PSAPOFF carries the FULL 16-bit offset -
        the kernel's PSA sits at offset 0x608, not a 256-byte boundary."""
        return ((self.psapseg & 0x7F00) << 8) | (self.psapoff & 0xFFFF)

    def _psa_pc(self, entry):
        """PSA-entry program counter [S: Pleban cpu.c handle_interrupts
        + cpu_reset; MAME Z8001 reset]. Two words: PC-seg at entry+4
        with the 7-bit segment number in bits 14:8, PC-off at entry+6.
        NOT the register-packed long form used on the stack."""
        pcseg = self.rd_w(self.addr_add(entry, 4))
        pcoff = self.rd_w(self.addr_add(entry, 6))
        return (((pcseg & 0x7F00) << 8) | (pcoff & 0xFFFF)) & 0x7FFFFF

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
        new_pc = self._psa_pc(entry)   # two-word form [S: Pleban cpu.c]
        self.change_fcw(new_fcw)
        self.pc = new_pc
        self.pc_b15 = 0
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

    def request_vi(self, vector):
        """Machine layer: an external device asserts the VI line with
        its vector [S: Pleban cpu.c vi_line/vi_vector, level-sensitive;
        the board re-samples the line every step before step()]."""
        self.vi_line = True
        self.vi_vector = vector & 0xFF

    def _deliver_vi(self):
        """Vectored-interrupt accept cycle [S: Pleban cpu.c
        handle_interrupts, corroborated by the Coherent kernel's IRET
        pop order and md.s vecs_ dispatch]: push PC, old FCW, then the
        device vector word; load the handler FCW from the fixed PSA VI
        entry (+2) and the PC from the per-vector slot
        psa + VI_PERVEC + 2*vector (two-word form); vector 0 (the
        clock) uses the fixed VI entry's PC instead."""
        old_fcw = self.fcw
        vec = self.vi_vector
        self.change_fcw(old_fcw | F_SN | F_SEG)
        self.push_pc()
        self.pushw(old_fcw)
        self.pushw(vec)
        base = self.psa_base()
        entry = (base + PSA_VI) & 0x7FFFFF
        new_fcw = self.rd_w(self.addr_add(entry, 2))
        if vec == 0:
            new_pc = self._psa_pc(entry)
        else:
            slot = (base + VI_PERVEC + 2 * vec) & 0x7FFFFF
            pcseg = self.rd_w(slot)
            pcoff = self.rd_w(self.addr_add(slot, 2))
            new_pc = (((pcseg & 0x7F00) << 8) | (pcoff & 0xFFFF)) & 0x7FFFFF
        self.change_fcw(new_fcw)
        self.pc = new_pc
        self.pc_b15 = 0
        self.last_trap = TRAP_VI
        self.vi_taken = True
        self.vi_line = False

    def _priv(self):
        if not self.sys_mode():
            self.trap_req = TRAP_PRIVILEGED
            return True
        return False

    # ---------------------------------------------------------- step

    def reset(self):
        self.regs = [0] * 16
        # reset vectoring [S: Pleban cpu.c cpu_reset + the C900 ROM PSA:
        # FCW at word 2 (0xC000 in the real ROM), PC-seg at 4 / PC-off
        # at 6 in the two-word PSA form; word 0 reserved]
        self.change_fcw(self.rd_w(2))
        self.pc = self._psa_pc(0)
        self.pc_b15 = 0
        self.halt = False
        self.trap_req = 0
        self.trap_tag = 0
        self.trap_op_word = 0
        self.vi_line = False
        self.vi_vector = 0
        self.vi_taken = False
        self.last_trap = 0

    def step(self):
        self.vi_taken = False
        # External VI: level-sensitive line, gated by FCW VIE; taken
        # at the instruction boundary, below any pending internal/MMU
        # trap (priority EPU > TRAP > SYSCALL > SEGTRAP > NMI > NVI >
        # VI) [S: Pleban cpu.c handle_interrupts]. The accept cycle
        # consumes the step and wakes a halted CPU.
        if (self.vi_line and (self.fcw & F_VIE)
                and not self.trap_req):
            self._deliver_vi()
            self.halt = False
            self.step_count += 1
            return 1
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



# Instruction implementations register themselves into _IMPL via _I at
# import time; imported at the BOTTOM so z8001_k is fully initialised
# first (no import cycle).
try:
    from . import z8001_impl, z8001_impl2     # noqa: E402,F401
except ImportError:
    import z8001_impl, z8001_impl2            # noqa: E402,F401
