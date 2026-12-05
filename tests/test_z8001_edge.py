"""Edge-case suite for the from-scratch Z8001 native core.

Companion to test_z8001_conformance.py: instead of one representative
case per family, this suite pins BOUNDARY behaviour — flag edges, width
and packing corners, addressing-edge arithmetic, branch-distance limits,
stack alignment, and trap edges.

Expected values are MAME-pinned (z8000ops.hxx / z8000cpu.h, BSD-3-Clause,
credited in README) or hand-computed from the Zilog Z8000 manual; a [C]
mark means the expectation is a convention taken from a textbook reading
rather than a verified hardware fact.

Run:  python3 tests/test_z8001_edge.py   (exit 0 = all green)
"""

import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'c900', 'cpu'))
sys.path.insert(0, os.path.dirname(__file__))

import _z8001_kit as K                     # noqa: E402
from z8001_native import (                 # noqa: E402
    Z8001Native, MachineError,
    TRAP_RESERVED, TRAP_PRIVILEGED,
)

asm, step, check, summary = K.asm, K.step, K.check, K.summary


def fresh():
    """Non-segmented, non-system core (K.fresh() boots with FCW=0xc000:
    segmented+system mode, the machine reset image)."""
    c = K.fresh()
    c.fcw = 0
    return c

F_C, F_Z, F_S, F_PV = 0x80, 0x40, 0x20, 0x10
F_DA, F_H = 0x08, 0x04
F_VIE, F_NVIE, F_SN = 0x1000, 0x0800, 0x4000


# ============================================================ arithmetic

def test_add_flag_boundaries():
    # word: 0x7FFF + 1 -> signed overflow, no carry
    c = fresh()
    c.set_rw(2, 0x7FFF)
    step(c, [asm('Z01_0000_dddd_imm16', d=2), 0x0001])
    check('add 0x7FFF+1 V', c.fcw & F_PV, hex(c.fcw))
    check('add 0x7FFF+1 no C', not (c.fcw & F_C), hex(c.fcw))
    check('add 0x7FFF+1 S', c.fcw & F_S, hex(c.fcw))

    # word: 0xFFFF + 1 -> carry + zero
    c = fresh()
    c.set_rw(2, 0xFFFF)
    step(c, [asm('Z01_0000_dddd_imm16', d=2), 0x0001])
    check('add 0xFFFF+1 C', c.fcw & F_C, hex(c.fcw))
    check('add 0xFFFF+1 Z', c.fcw & F_Z, hex(c.fcw))

    # byte: 0x08 + 0x08 -> half-carry, DA cleared (MAME ADDB CLR_DA)
    c = fresh()
    c.fcw = F_DA
    c.set_rw(2, 0x0800)                     # low byte 0x00, high byte 0x08
    c.set_rb(2, 0x08)
    step(c, [asm('Z00_0000_dddd_imm8', d=2), 0x0008])
    check('addb H', c.fcw & F_H, hex(c.fcw))
    check('addb clears DA', not (c.fcw & F_DA), hex(c.fcw))

    # byte sub: 0x00 - 0x01 -> H + DA set (MAME SUBB SET_DA, CHK_SUBB_H)
    c = fresh()
    c.set_rb(2, 0x00)
    step(c, [asm('Z02_0000_dddd_imm8', d=2), 0x0001])
    check('subb 0-1 H', c.fcw & F_H, hex(c.fcw))
    check('subb sets DA', c.fcw & F_DA, hex(c.fcw))
    check('subb 0-1 C', c.fcw & F_C, hex(c.fcw))


def test_inc_dec_leave_c():
    # MAME INCW/DECW: flags -ZSV only, C untouched
    c = fresh()
    c.fcw = F_C
    c.set_rw(2, 0x00FE)
    step(c, [asm('ZA9_dddd_imm4m1', d=2, i=0)])      # inc r2,#1
    check('inc C untouched', c.fcw & F_C, hex(c.fcw))
    check('inc value', c.rw(2) == 0x00FF, hex(c.rw(2)))

    c = fresh()
    c.fcw = F_C
    c.set_rw(2, 0x0000)
    step(c, [asm('ZAB_dddd_imm4m1', d=2, i=0)])      # dec r2,#1
    check('dec C untouched', c.fcw & F_C, hex(c.fcw))
    check('dec 0-1 no V (fits)', not (c.fcw & F_PV), hex(c.fcw))

    c = fresh()
    c.set_rw(2, 0x8000)
    step(c, [asm('ZAB_dddd_imm4m1', d=2, i=0)])      # dec r2,#1
    check('dec 0x8000-1 sets V', c.fcw & F_PV, hex(c.fcw))
    check('dec 0x8000-1 result', c.rw(2) == 0x7FFF, hex(c.rw(2)))


def test_neg_carry_rule():
    # Z8000 manual: NEG sets C iff operand != 0
    c = fresh()
    c.set_rw(2, 0x0005)
    step(c, [asm('Z8D_dddd_0010', d=2)])
    check('neg 5 C', c.fcw & F_C, hex(c.fcw))
    check('neg 5 value', c.rw(2) == 0xFFFB, hex(c.rw(2)))

    c = fresh()
    c.set_rw(2, 0x0000)
    step(c, [asm('Z8D_dddd_0010', d=2)])
    check('neg 0 C clear', not (c.fcw & F_C), hex(c.fcw))
    check('neg 0 Z', c.fcw & F_Z, hex(c.fcw))


def test_logical_flag_conventions():
    # word COM: clears Z|S only — pre-set PV and C survive (MAME COMW)
    c = fresh()
    c.fcw = F_PV | F_C
    c.set_rw(2, 0xFFFF)
    step(c, [asm('Z8D_dddd_0000', d=2)])
    check('com word PV untouched', c.fcw & F_PV, hex(c.fcw))
    check('com word C untouched', c.fcw & F_C, hex(c.fcw))
    check('com word Z', c.fcw & F_Z, hex(c.fcw))

    # byte COMB: PV = even parity of 0x00 (MAME CLR_ZSP + parity table)
    c = fresh()
    c.set_rb(2, 0xFF)
    step(c, [asm('Z8C_dddd_0000', d=2)])
    check('comb result', c.rb(2) == 0x00, hex(c.rb(2)))
    check('comb PV (parity even)', c.fcw & F_PV, hex(c.fcw))

    # word TEST: clears Z,S only (MAME TESTW CLR_ZS)
    c = fresh()
    c.fcw = F_PV | F_C
    c.set_rw(2, 0x0000)
    step(c, [asm('Z8D_dddd_0100', d=2)])
    check('test Z', c.fcw & F_Z, hex(c.fcw))
    check('test PV untouched', c.fcw & F_PV, hex(c.fcw))


def test_cp_leaves_h_da():
    # MAME CPB/CPW: CLR_CZSV only; H and DA untouched (unlike subb)
    c = fresh()
    c.fcw = F_H | F_DA
    c.set_rw(2, 0x0005)
    c.set_rw(3, 0x0003)
    step(c, [asm('Z8B_ssss_dddd', s=3, d=2)])
    check('cp H untouched', c.fcw & F_H, hex(c.fcw))
    check('cp DA untouched', c.fcw & F_DA, hex(c.fcw))
    check('cp no writeback', c.rw(2) == 0x0005, hex(c.rw(2)))

    # cpb @rd,imm8 (Z0C_ddN0_0001_imm8): same rule on the memory form
    c = fresh()
    c.fcw = F_H | F_DA
    c.set_rw(4, 0x0300)
    c.wr_b(0x0300, 0x22)                   # byte at addr 0x0300
    step(c, [asm('Z0C_ddN0_0001_imm8', d=4), 0x0022])
    check('cpb @rd Z', c.fcw & F_Z, hex(c.fcw))
    check('cpb @rd H untouched', c.fcw & F_H, hex(c.fcw))


def test_dab_mame_exact():
    # MAME ZB0: low fix if H set or low nibble > 9; high fix (sets C) if
    # C set or high nibble (AFTER low fix) > 9; direction from DA.
    # 0x9A add-direction: low A>9 -> +6 = 0xA0; high A>9 -> +0x60 -> 0x00, C
    c = fresh()
    c.set_rb(2, 0x9A)
    step(c, [asm('ZB0_dddd_0000', d=2)])
    check('dab 0x9A -> 0x00', c.rb(2) == 0x00, hex(c.rb(2)))
    check('dab 0x9A C', c.fcw & F_C, hex(c.fcw))
    check('dab 0x9A Z', c.fcw & F_Z, hex(c.fcw))

    # subtract direction (DA set) with C set: 0x86 - 0x60 = 0x26
    c = fresh()
    c.fcw = F_DA | F_C
    c.set_rb(2, 0x86)
    step(c, [asm('ZB0_dddd_0000', d=2)])
    check('dab sub 0x86 -> 0x26', c.rb(2) == 0x26, hex(c.rb(2)))

    # no fix needed: valid BCD stays
    c = fresh()
    c.set_rb(2, 0x25)
    step(c, [asm('ZB0_dddd_0000', d=2)])
    check('dab 0x25 unchanged', c.rb(2) == 0x25, hex(c.rb(2)))
    check('dab 0x25 C clear', not (c.fcw & F_C), hex(c.fcw))


# ====================================================== shift / rotate

def test_shift_corners():
    # sll rd,imm8 count 1: C = shifted-out msb
    c = fresh()
    c.set_rw(2, 0x8000)
    step(c, [asm('ZB3_dddd_0001_imm8', d=2), 0x0001])
    check('sll 0x8000,#1 value', c.rw(2) == 0x0000, hex(c.rw(2)))
    check('sll 0x8000,#1 C', c.fcw & F_C, hex(c.fcw))

    # count 16: word fully shifted out
    c = fresh()
    c.set_rw(2, 0xFFFF)
    step(c, [asm('ZB3_dddd_0001_imm8', d=2), 0x0010])
    check('sll #16 value', c.rw(2) == 0x0000, hex(c.rw(2)))
    check('sll #16 Z', c.fcw & F_Z, hex(c.fcw))

    # count 0 (imm8 0x00, top bit clear): value unchanged
    c = fresh()
    c.set_rw(2, 0x1234)
    step(c, [asm('ZB3_dddd_0001_imm8', d=2), 0x0000])
    check('sll #0 unchanged', c.rw(2) == 0x1234, hex(c.rw(2)))

    # negative static immediate selects srl (MAME GET_IMM16 S16 sign on
    # the WORD form: the count is the full signed 16-bit imm):
    # imm 0xFFFF -> srl by 1: 0x0001 -> 0, C set
    c = fresh()
    c.set_rw(2, 0x0001)
    step(c, [asm('ZB3_dddd_0001_imm8', d=2), 0xFFFF])
    check('imm16 sign selects srl', c.rw(2) == 0x0000, hex(c.rw(2)))
    check('srl 0x0001,#1 C (bit out)', c.fcw & F_C, hex(c.fcw))


def test_rr_carry_convention():
    # MAME RRW: C mirrors the SIGN of the final result (SET_SC), not the
    # rotated-out bit. 0x0002 -> 0x0001: bit out was 0, sign clear: no C.
    c = fresh()
    c.set_rw(2, 0x0002)
    step(c, [asm('ZB3_dddd_01I0', d=2, i=0)])       # rr rd,#1
    check('rr 0x0002 value', c.rw(2) == 0x0001, hex(c.rw(2)))
    check('rr 0x0002 C clear', not (c.fcw & F_C), hex(c.fcw))

    # 0x0001 -> 0x8000: sign set -> C set with S
    c = fresh()
    c.set_rw(2, 0x0001)
    step(c, [asm('ZB3_dddd_01I0', d=2, i=0)])
    check('rr 0x0001 value', c.rw(2) == 0x8000, hex(c.rw(2)))
    check('rr 0x0001 C==S', (c.fcw & F_C) and (c.fcw & F_S), hex(c.fcw))

    # count 2 (i bit 1): 0x0003 -> 0xC000 sign set
    c = fresh()
    c.set_rw(2, 0x0003)
    step(c, [asm('ZB3_dddd_01I0', d=2, i=1)])
    check('rr #2 value', c.rw(2) == 0xC000, hex(c.rw(2)))
    check('rr #2 C', c.fcw & F_C, hex(c.fcw))


def test_rlc_carry_in_order():
    # MAME RLCW reads GET_C BEFORE clearing flags: C=1, value 0 -> 0x0001
    c = fresh()
    c.fcw = F_C
    c.set_rw(2, 0x0000)
    step(c, [asm('ZB3_dddd_10I0', d=2, i=0)])       # rlc rd,#1
    check('rlc carry-in value', c.rw(2) == 0x0001, hex(c.rw(2)))
    check('rlc C now clear', not (c.fcw & F_C), hex(c.fcw))


# ================================================ mult / div 17-bit rule

def test_mult_truncation():
    # MAME MULTW(uint16_t dest, uint16_t value): the LONG register is
    # truncated to its LOW WORD before the signed multiply.
    c = fresh()
    c.set_rw(10, 0xDEAD)                   # high word (ignored)
    c.set_rw(11, 0xFFFF)                    # low word = -1
    c.set_rw(3, 0x0002)
    step(c, [asm('Z99_ssss_dddd', s=3, d=10)])      # mult rr10,r3
    check('mult low-word truncation',
          c.rl(10) == 0xFFFFFFFE, hex(c.rl(10)))


def test_div_case4_and_zero():
    # DIVW CASE 4 (MAME comment): quotient out of 16-bit range but the
    # halved value fits -> V, S (sign of FULL quotient), C; low word kept.
    c = fresh()
    c.set_rw(6, 0xFFFF)                     # RL(6) = 0xFFFF0000 = -65536
    c.set_rw(7, 0x0000)
    c.set_rw(3, 0x0001)
    step(c, [asm('Z9B_ssss_dddd', s=3, d=6)])       # div rr6,r3
    check('div case4 V', c.fcw & F_PV, hex(c.fcw))
    check('div case4 S', c.fcw & F_S, hex(c.fcw))
    check('div case4 C', c.fcw & F_C, hex(c.fcw))
    check('div case4 Z clear', not (c.fcw & F_Z), hex(c.fcw))
    check('div case4 low word', c.rw(7) == 0x0000, hex(c.rw(7)))

    # in-range divide: 100 / 7 = 14 rem 2; low=quot, high=rem
    c = fresh()
    c.set_rw(6, 0x0000)
    c.set_rw(7, 100)
    c.set_rw(3, 7)
    step(c, [asm('Z9B_ssss_dddd', s=3, d=6)])
    check('div quot', c.rw(7) == 14, hex(c.rw(7)))
    check('div rem', c.rw(6) == 2, hex(c.rw(6)))

    # divide by zero: Z+V set, destination unchanged
    c = fresh()
    c.set_rw(6, 0x1234)
    c.set_rw(7, 0x5678)
    c.set_rw(3, 0x0000)
    step(c, [asm('Z9B_ssss_dddd', s=3, d=6)])
    check('div0 Z', c.fcw & F_Z, hex(c.fcw))
    check('div0 V', c.fcw & F_PV, hex(c.fcw))
    check('div0 dest unchanged', c.rw(6) == 0x1234 and c.rw(7) == 0x5678,
          '%04x%04x' % (c.rw(6), c.rw(7)))


# ================================================== width / packing

def test_width_packing():
    # byte registers share words: rb n<8 is the HIGH byte of word n,
    # rb n>=8 is the LOW byte of word (n & 7) (MAME RB macro, big-endian)
    c = fresh()
    c.set_rw(2, 0x0000)
    c.set_rb(2, 0xAB)                       # n<8 -> high byte
    check('rb<8 is high byte', c.rw(2) == 0xAB00, hex(c.rw(2)))
    c.set_rb(10, 0xCD)                      # n=10 -> low byte of word 2
    check('rb>=8 is low byte', c.rw(2) == 0xABCD, hex(c.rw(2)))

    # big-endian memory: word 0x1234 at 0x100 -> bytes 12 34
    c = fresh()
    c.wr_w(0x100, 0x1234)
    check('memory big-endian hi', c.rd_b(0x100) == 0x12, hex(c.rd_b(0x100)))
    check('memory big-endian lo', c.rd_b(0x101) == 0x34, hex(c.rd_b(0x101)))

    # long packing: RL even word is high, odd word low
    c = fresh()
    c.set_rl(8, 0xCAFEBABE)
    check('rl packing', c.rw(8) == 0xCAFE and c.rw(9) == 0xBABE,
          '%04x %04x' % (c.rw(8), c.rw(9)))


def test_exts_word_selection():
    # MAME exts: sign bit comes from the LOW word of the long register
    c = fresh()
    c.set_rw(10, 0x0000)                    # high word positive
    c.set_rw(11, 0x8001)                    # low word negative
    step(c, [asm('ZB1_dddd_1010', d=10)])
    check('exts uses low word', c.rw(10) == 0xFFFF and c.rw(11) == 0x8001,
          '%04x %04x' % (c.rw(10), c.rw(11)))

    c = fresh()
    c.set_rw(10, 0x0000)
    c.set_rw(11, 0x7FFF)
    step(c, [asm('ZB1_dddd_1010', d=10)])
    check('exts positive low word', c.rw(10) == 0x0000, hex(c.rw(10)))

    # extsb: low byte of the WORD register (not byte-register numbering)
    c = fresh()
    c.set_rw(2, 0xFF80)
    step(c, [asm('ZB1_dddd_0000', d=2)])
    check('extsb word low byte', c.rw(2) == 0xFF80, hex(c.rw(2)))

    c = fresh()
    c.set_rw(2, 0xFF7F)
    step(c, [asm('ZB1_dddd_0000', d=2)])
    check('extsb positive byte', c.rw(2) == 0x007F, hex(c.rw(2)))


# ================================================== addressing edges

def test_ldb_zc_single_word():
    # ldb rbd,imm8 (ZC): imm8 is the LOW BYTE of word1 — one-word op
    c = fresh()
    step(c, [asm('ZC_dddd_imm8', d=10, imm=0x5A)])
    check('ldb ZC value', c.rb(10) == 0x5A, hex(c.rb(10)))
    check('ldb ZC single word', c.pc == 0x0002, hex(c.pc))


def test_lda_addr_rs_ordering():
    # lda prd,addr(rs): MAME saves RW(src) FIRST, stores raw addr, then
    # adds the saved value. dst == src must still add the ORIGINAL value.
    c = fresh()
    c.set_rw(5, 0x1234)
    step(c, [asm('Z76_ssN0_dddd_addr', s=5, d=5), 0x0100])
    check('lda dst==src', c.rw(5) == (0x0100 + 0x1234) & 0xFFFF,
          hex(c.rw(5)))


def test_base_offset_addr_forms():
    # cp addr(rd),imm16: addr = fetched + RW(rd) (MAME Z4D addr_add)
    c = fresh()
    c.set_rw(4, 0x0010)
    c.wr_w(0x0510, 0x1234)
    step(c, [asm('Z4D_ddN0_0001_addr_imm16', d=4), 0x0500, 0x1234])
    check('cp addr(rd) Z', c.fcw & F_Z, hex(c.fcw))
    check('cp addr(rd) 3 words', c.pc == 0x0006, hex(c.pc))

    # set addr(rd),imm4: OR bit into mem[fetched + RW(rd)]
    c = fresh()
    c.set_rw(4, 0x0010)
    c.wr_w(0x0610, 0x00F0)
    step(c, [asm('Z65_ddN0_imm4_addr', d=4, i=3), 0x0600])
    check('set addr(rd)', c.rd_w(0x0610) == 0x00F8, hex(c.rd_w(0x0610)))

    # inc addr(rd),imm4m1
    c = fresh()
    c.set_rw(4, 0x0010)
    c.wr_w(0x0710, 0x00FF)
    step(c, [asm('Z69_ddN0_imm4m1_addr', d=4, i=0), 0x0700])
    check('inc addr(rd)', c.rd_w(0x0710) == 0x0100, hex(c.rd_w(0x0710)))


# ================================================== stack alignment

def test_push_pop_odd_sp_alignment():
    # MAME ADD_ALIGNED16: sp += delta - (sp & 1) — an ODD stack pointer
    # is word-aligned before the push (pushes to 0x1FFE, pops to 0x2000)
    c = fresh()
    c.set_rw(15, 0x2001)                    # odd SP (non-seg stack = r15)
    c.set_rw(3, 0xBEEF)
    step(c, [asm('Z93_ddN0_ssss', d=15, s=3)])      # push @r15,r3
    check('push odd SP write addr', c.rd_w(0x1FFE) == 0xBEEF,
          hex(c.rd_w(0x1FFE)))
    check('push odd SP aligns down', c.rw(15) == 0x1FFE, hex(c.rw(15)))

    c = fresh()
    c.set_rw(15, 0x1FFF)                    # odd SP
    c.wr_w(0x1FFE, 0xBEEF)
    step(c, [asm('Z97_ssN0_dddd', s=15, d=3)])      # pop r3,@r15
    check('pop odd SP value', c.rw(3) == 0xBEEF, hex(c.rw(3)))
    check('pop odd SP aligns up', c.rw(15) == 0x2000, hex(c.rw(15)))


def test_pushl_popl_indirect_forms():
    # pushl @rd,@rs (Z11): value comes from MEMORY at addr_from_reg(src)
    c = fresh()
    c.set_rw(15, 0x2100)
    c.set_rw(4, 0x0300)
    c.wr_l(0x0300, 0x11223344)
    step(c, [asm('Z11_ddN0_ssN0', d=15, s=4)])
    check('pushl @rd,@rs', c.rd_l(0x20FC) == 0x11223344,
          hex(c.rd_l(0x20FC)))

    # popl @rd,@rs (Z15): long popped from src stack lands in MEMORY at
    # addr_from_reg(dst) (MAME WRIR_L)
    c = fresh()
    c.set_rw(15, 0x20FC)
    c.set_rw(4, 0x0300)
    c.wr_l(0x20FC, 0xCAFEBABE)
    step(c, [asm('Z15_ssN0_ddN0', s=15, d=4)])
    check('popl @rd,@rs to memory', c.rd_l(0x0300) == 0xCAFEBABE,
          hex(c.rd_l(0x0300)))
    check('popl stack advanced', c.rw(15) == 0x2100, hex(c.rw(15)))


# ================================================== branch distances

def test_jr_disp8_boundaries():
    # jr disp8: pc = return addr + dsp*2 (signed 8-bit). cc 0 is ALWAYS
    # FALSE (MAME z8000cpu.h #define CC0 (0)); cc 8 is always true.
    c = fresh()
    step(c, [asm('ZE_cccc_dsp8', c=0, dsp=0x7F)], addr=0x1000)
    check('jr cc=0 never jumps', c.pc == 0x1002, hex(c.pc))

    c = fresh()
    step(c, [asm('ZE_cccc_dsp8', c=8, dsp=0x7F)], addr=0x1000)
    check('jr +127', c.pc == 0x1000 + 2 + 254, hex(c.pc))

    c = fresh()
    step(c, [asm('ZE_cccc_dsp8', c=8, dsp=0x80)], addr=0x1000)  # -128
    check('jr -128', c.pc == 0x1000 + 2 - 256, hex(c.pc))

    c = fresh()
    step(c, [asm('ZE_cccc_dsp8', c=8, dsp=0)], addr=0x1000)
    check('jr 0 lands on next insn', c.pc == 0x1002, hex(c.pc))


def test_calr_encoding_edges():
    # calr (ZD_dsp12): bit11 clear = backward -2*d; bit11 set =
    # forward 4096 - 2*(d & 0x7FF). Target computed from the RETURN
    # address (start + 2); return address is pushed first (MAME ZD).
    c = fresh()
    c.set_rw(15, 0x1000)
    step(c, [asm('ZD_dsp12', dsp=0x800)], addr=0x1000)
    check('calr forward max', c.pc == 0x1000 + 2 + 4096, hex(c.pc))
    check('calr pushed return addr', c.rd_w(0x0FFE) == 0x1002,
          hex(c.rd_w(0x0FFE)))

    c = fresh()
    step(c, [asm('ZD_dsp12', dsp=0x7FF)], addr=0x1000)
    check('calr backward max', c.pc == 0x1000 + 2 - 4094, hex(c.pc))

    c = fresh()
    step(c, [asm('ZD_dsp12', dsp=0xFFF)], addr=0x1000)
    check('calr forward min (+2)', c.pc == 0x1000 + 2 + 2, hex(c.pc))


def test_djnz_no_jump_on_zero():
    # djnz rd,dsp7: decrements; jumps only while result != 0 (MAME:
    # backward-only displacement, no flags)
    c = fresh()
    c.set_rw(2, 0x0001)
    step(c, [asm('ZF_dddd_1dsp7', d=2, dsp=0x00)], addr=0x1000)
    check('djnz decrements', c.rw(2) == 0, hex(c.rw(2)))
    check('djnz no jump on zero', c.pc == 0x1002, hex(c.pc))

    c = fresh()
    c.set_rw(2, 0x0002)
    step(c, [asm('ZF_dddd_1dsp7', d=2, dsp=0x04)], addr=0x1000)
    check('djnz jumps when nonzero', c.pc == 0x1002 - 8, hex(c.pc))


# ================================================== interrupts / traps

def test_di_ei_bits():
    # MAME Z7C: di i2 CLEARS the enable bits NOT named in i2
    # (fcw &= (i2<<11)|0xe7ff); ei i2 SETS the bits not named
    # (fcw |= (~i2<<11)&0x1800). di 0 disables both, di 3 is a nop,
    # ei 1 enables VIE (bit12) only.
    # di/ei are privileged: they need F_SN (system mode) set, otherwise
    # the core raises the privileged trap and the FCW is untouched.
    c = fresh()
    c.fcw = F_SN | F_VIE | F_NVIE
    step(c, [asm('Z7C_0000_00ii', i=0)])            # di 0
    check('di 0 clears both', not (c.fcw & (F_VIE | F_NVIE)), hex(c.fcw))

    c = fresh()
    c.fcw = F_SN | F_VIE | F_NVIE
    step(c, [asm('Z7C_0000_00ii', i=3)])            # di 3
    check('di 3 is a no-op', c.fcw & (F_VIE | F_NVIE), hex(c.fcw))

    c = fresh()
    c.fcw = F_SN
    step(c, [asm('Z7C_0000_01ii', i=1)])            # ei 1
    check('ei 1 sets VIE only', c.fcw & F_VIE and not (c.fcw & F_NVIE),
          hex(c.fcw))

    c = fresh()
    c.fcw = F_SN
    step(c, [asm('Z7C_0000_01ii', i=0)])            # ei 0
    check('ei 0 sets both', c.fcw & (F_VIE | F_NVIE), hex(c.fcw))

    # outside system mode the privileged trap leaves the FCW untouched
    c = fresh()
    c.fcw = F_VIE | F_NVIE
    step(c, [asm('Z7C_0000_00ii', i=0)])            # di 0, normal mode
    check('di traps outside system mode', c.fcw == F_VIE | F_NVIE,
          hex(c.fcw))


def test_reserved_trap_pc_rollback():
    # an unmapped opcode raises the reserved trap with PC rolled back to
    # the instruction start (native convention, documented in docs/05)
    w = None
    for cand in range(0x0E00, 0x10000):
        if cand not in K.OPMAP:
            w = cand
            break
    check('found unmapped opcode', w is not None, repr(w))
    c = fresh()
    step(c, [w], addr=0x1000)
    check('reserved trap raised', c.trap_req == TRAP_RESERVED,
          repr(c.trap_req))
    check('reserved trap PC rollback', c.pc == 0x1000, hex(c.pc))


def test_multibus_privileged():
    # The multibus family (mset/mres/mbit/mreq) is PRIVILEGED
    # [S: Zilog Z8000 CPU Technical Manual privileged-instruction
    # table; MAME z8000ops.hxx S_N checks]. Found by the restored
    # differential oracle (2026-12-06): the native core executed
    # them in normal mode while the port trapped. In normal mode
    # they must raise TRAP_PRIVILEGED with flags untouched; in
    # system mode mbit sets S and mreq sets S+Z (C900 MI pin tied
    # asserted, grant immediate [S: Pleban]).
    c = fresh()
    step(c, [asm('Z7B_0000_1000')])                 # mset, normal mode
    check('mset traps outside system mode',
          c.trap_req == TRAP_PRIVILEGED, repr(c.trap_req))
    c = fresh()
    step(c, [asm('Z7B_0000_1001')])                 # mres, normal mode
    check('mres traps outside system mode',
          c.trap_req == TRAP_PRIVILEGED, repr(c.trap_req))
    c = fresh()
    step(c, [asm('Z7B_0000_1010')])                 # mbit, normal mode
    check('mbit traps outside system mode',
          c.trap_req == TRAP_PRIVILEGED, repr(c.trap_req))
    c = fresh()
    step(c, [asm('Z7B_dddd_1101', d=0)])            # mreq, normal mode
    check('mreq traps outside system mode',
          c.trap_req == TRAP_PRIVILEGED, repr(c.trap_req))

    c = fresh()
    c.fcw = F_SN
    step(c, [asm('Z7B_0000_1010')])                 # mbit, system mode
    check('mbit sets S (MI tied asserted)', c.fcw & F_SN and c.fcw & F_S,
          hex(c.fcw))
    c = fresh()
    c.fcw = F_SN
    step(c, [asm('Z7B_dddd_1101', d=0)])            # mreq, system mode
    check('mreq granted: S and Z set',
          c.fcw & F_SN and c.fcw & F_S and c.fcw & F_Z, hex(c.fcw))


def main():
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith('test_') and callable(f)]
    crashed = []
    for name, fn in tests:
        try:
            fn()
        except Exception:
            crashed.append(name)
            print('CRASH in %s:' % name)
            traceback.print_exc()
    rc = summary('z8001 edge suite')
    if crashed:
        print('crashed tests: %s' % ', '.join(crashed))
        rc = 1
    sys.exit(rc)


if __name__ == '__main__':
    main()
