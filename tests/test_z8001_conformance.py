"""Conformance suite for the from-scratch Z8001 native core (milestone 1).

Encodings are assembled by LOOKING UP handlers in opmap.json (built from the
MAME Z8000 opcode table), so a test cannot encode an instruction the table
does not know about. Expected values are hand-computed from the Zilog Z8000
CPU Technical Manual and cross-checked against MAME behaviour (handlers in
src/mame z8000ops.hxx are cited in comments where they pin a convention).

[C] marks a convention taken from a textbook reading rather than verified
against MAME source or real hardware; see docs/04-conformance-suite.md.

Run:  python3 test_z8001_conformance.py
"""

import json
import os
import sys
import traceback

_HERE = os.path.dirname(os.path.abspath(__file__))
_CORE = os.path.abspath(os.path.join(_HERE, '..', 'c900', 'cpu'))
sys.path.insert(0, _CORE)

from z8001_native import (Z8001Native, MachineError, _IMPL,
                          F_C, F_Z, F_S, F_PV, F_H, F_DA, F_SEG, F_SN)

_raw = json.load(open(os.path.join(_CORE, 'opmap.json')))
if 'runs' in _raw:
    # compact run-length form -> {opcode: [handler, mnemonic]}
    OPMAP = {}
    for start, count, idx in _raw['runs']:
        for op in range(start, start + count):
            OPMAP[op] = _raw['handlers'][idx]
elif 'handlers' in _raw:
    OPMAP = {op: _raw['handlers'][idx]
             for op, idx in enumerate(_raw['ops']) if idx >= 0}
else:
    OPMAP = {int(k): v for k, v in _raw.items()}

# Base mnemonics deliberately NOT implemented. EMPTY since the
# 100%-coverage pass (3f-prep): every base the table dispatches is
# implemented, so the coverage check now fails if any family
# regresses to unimplemented. Kept as a set (not deleted) so the
# coverage test's intent stays explicit. Repeat forms (ini/otir/...)
# and byte variants share their family's base mnemonic in opmap.json,
# so they are covered by the base check; the 'rsvdXX' pseudo-mnemonics
# were table artefacts, not dispatched bases.
DEFERRED = set()


# ============================================================ assembler

def asm(handler, **fields):
    """Assemble word1 of an instruction from its MAME handler name.

    Nibble slots fill from the MSB down: prefix hex chars first, then one
    token per nibble (MAME NIB0 = bits 12-15 ... NIB3 = bits 0-3).
    Trailing operand tokens (imm8/imm16/imm32/addr) are fetched at run
    time and are NOT part of word1.
    """
    toks = handler.split('_')
    prefix = toks[0][1:]
    word = 0
    idx = 3
    for ch in prefix:
        word |= int(ch, 16) << (4 * idx)
        idx -= 1
    for tok in toks[1:]:
        shift = 4 * idx
        if handler == 'ZC_dddd_imm8' and tok == 'imm8':
            # ldb rbd,imm8: MAME GET_IMM8(0) — imm8 is the LOW BYTE of
            # word1; single-word instruction.
            word |= fields.get('imm', 0) & 0xFF
            break
        if tok in ('imm8', 'imm16', 'imm32', 'addr'):
            break                      # fetched operand: end of word1
        if idx < 0:
            break                      # further tokens belong to word2+
        if tok in ('dddd', 'ssss', 'aaaa', 'bbbb', 'rrrr', 'cccc', 'ddN0', 'ssN0'):
            v = fields[tok[0]]         # caller supplies the full nibble
        elif tok in ('imm4', 'imm4m1', 'nmin1', 'imm1or2'):
            v = fields['i']
        elif tok in ('x000', 'xxxx'):
            v = fields.get('x', 0)
        elif tok in ('0ccc',):
            v = fields['c']
        elif tok in ('1ccc',):
            v = 8 | fields['c']
        elif tok in ('00ii', '01ii'):
            v = (0 if tok == '00ii' else 4) | (fields['i'] & 3)
        elif len(tok) == 4 and all(ch in '0123456789abcdef' for ch in tok):
            v = int(tok, 2)               # fixed nibble (binary token)
        elif tok in ('0ccc',):
            v = fields['c']
        elif tok in ('1ccc',):
            v = 8 | fields['c']
        elif tok in ('00ii', '01ii'):
            v = (0 if tok == '00ii' else 4) | (fields['i'] & 3)
        elif tok in ('dsp8', 'dsp12'):
            word |= fields['dsp'] & (0xFF if tok == 'dsp8' else 0xFFF)
            break
        elif tok in ('0dsp7', '1dsp7'):
            word |= fields['dsp'] & 0x7F
            if tok == '1dsp7':
                word |= 0x80
            break
        elif tok in ('00I0', '01I0', '10I0', '11I0'):
            v = int(tok[:2], 2) << 2 | ((fields['i'] & 1) << 1)
        else:
            raise AssertionError('unhandled token %r in %s' % (tok, handler))
        if idx < 0:
            raise AssertionError('handler %s overflows word1' % handler)
        word |= (v & 15) << shift
        idx -= 1
    return word


def find_handler(base_mnem):
    """First (handler, mnemonic) whose base mnemonic matches."""
    for k, v in OPMAP.items():
        if not v[0]:
            continue
        toks = (v[1] or '').split()
        if toks and toks[0] == base_mnem:
            return v[0]
    raise AssertionError('no handler for mnemonic %r' % base_mnem)


# ============================================================ harness

FAILURES = []
PASS = [0]


def check(label, cond, detail=''):
    if cond:
        PASS[0] += 1
    else:
        FAILURES.append('%s %s' % (label, detail))
        print('FAIL: %s %s' % (label, detail))


def fresh():
    return Z8001Native(bytearray(8 << 20))


def load(c, words, addr=0):
    a = addr
    for w in words:
        c.mem[a] = (w >> 8) & 0xFF
        c.mem[a + 1] = w & 0xFF
        a += 2


def step(c, words, addr=0):
    """Load code, run exactly ONE instruction, return the cpu."""
    load(c, words, addr)
    c.pc = addr
    c.step()
    return c


def seg_pair(c, pair, seg, off):
    """Set an address register pair: segment in the even word's high byte,
    offset in the odd word (segmented convention)."""
    c.set_rw(pair & 0xE, (seg & 0x7F) << 8)
    c.set_rw((pair & 0xE) | 1, off & 0xFFFF)


# ================================================================ ALU

def test_alu_reg():
    # add rd,rs : rd = rd + rs
    c = fresh()
    c.set_rw(3, 0x1234)
    c.set_rw(5, 0x0002)
    op = asm('Z81_ssss_dddd', s=3, d=5)
    step(c, [op])
    check('add rd,rs', c.rw(5) == 0x1236, hex(c.rw(5)))

    # addb rbd,rbs : 0xF0 + 0x10 = 0x00 with C set
    c = fresh()
    c.set_rb(1, 0xF0)   # rb1 = high byte of rw(0)
    c.set_rb(9, 0x10)   # rb9 = low byte of rw(1)
    op = asm('Z80_ssss_dddd', s=1, d=9)
    step(c, [op])
    check('addb rbd,rbs', c.rb(9) == 0x00, hex(c.rb(9)))
    check('addb C', c.fcw & F_C, hex(c.fcw))

    # sub rd,rs : rd = rd - rs ; 5 - 7 = 0xFFFE with C (borrow) set
    c = fresh()
    c.set_rw(3, 7)
    c.set_rw(4, 5)
    op = asm('Z83_ssss_dddd', s=3, d=4)
    step(c, [op])
    check('sub rd,rs', c.rw(4) == 0xFFFE, hex(c.rw(4)))
    check('sub C', c.fcw & F_C, hex(c.fcw))

    # adc rd,rs : 0x7FFF + 1 = 0x8000 -> C clear, PV set (signed overflow)
    c = fresh()
    c.set_rw(3, 0x7FFF)
    c.set_rw(4, 1)
    op = asm('ZB5_ssss_dddd', s=3, d=4)
    step(c, [op])
    check('adc rd,rs', c.rw(4) == 0x8000, hex(c.rw(4)))
    check('adc PV', c.fcw & F_PV, hex(c.fcw))

    # sbc with carry-in set: 0 - 0 - 1 = 0xFFFF
    c = fresh()
    c.fcw |= F_C
    c.set_rw(3, 0)
    c.set_rw(4, 0)
    op = asm('ZB7_ssss_dddd', s=3, d=4)
    step(c, [op])
    check('sbc rd,rs', c.rw(4) == 0xFFFF, hex(c.rw(4)))


def test_alu_imm():
    # add rd,imm16
    c = fresh()
    c.set_rw(2, 0x0010)
    op = asm('Z01_0000_dddd_imm16', d=2)
    step(c, [op, 0x0020])
    check('add rd,imm16', c.rw(2) == 0x30, hex(c.rw(2)))

    # cp rd,imm16 equal -> Z set, target unchanged
    c = fresh()
    c.set_rw(2, 0x1234)
    op = asm('Z0B_0000_dddd_imm16', d=2)
    step(c, [op, 0x1234])
    check('cp rd,imm16 Z', c.fcw & F_Z, hex(c.fcw))
    check('cp no writeback', c.rw(2) == 0x1234, hex(c.rw(2)))


def test_logic():
    c = fresh()
    c.set_rw(3, 0x0F0F)
    op = asm('Z85_ssss_dddd', s=3, d=4)
    step(c, [op])
    c.set_rw(3, 0x00FF)
    op = asm('Z87_ssss_dddd', s=3, d=4)
    step(c, [op])
    check('or+and', c.rw(4) == 0x000F, hex(c.rw(4)))
    op = asm('Z89_ssss_dddd', s=4, d=4)
    step(c, [op])  # xor rd,rd = 0
    check('xor self', c.rw(4) == 0 and c.fcw & F_Z, hex(c.rw(4)))


def test_alu_ir():
    # add rd,@rs (IR): mem[pair2] + rd
    c = fresh()
    seg_pair(c, 2, 3, 0x0040)
    c.wr_w(0x030040, 0x0100)
    c.set_rw(4, 0x0021)
    op = asm('Z01_ssN0_dddd', s=2, d=4)
    step(c, [op])
    check('add rd,@rs', c.rw(4) == 0x0121, hex(c.rw(4)))


def test_alu_mem_imm():
    # cp @rd,imm16
    c = fresh()
    seg_pair(c, 4, 3, 0x0080)
    c.wr_w(0x030080, 0x0055)
    op = asm('Z0D_ddN0_0001_imm16', d=4)
    step(c, [op, 0x0055])
    check('cp @rd,imm16 Z', c.fcw & F_Z, hex(c.fcw))


# ============================================================ inc/dec/neg

def test_inc_dec():
    # inc rd,imm4m1 : inc r3,1 (cnt-1 = 0 in nibble)
    c = fresh()
    c.set_rw(3, 0x00FF)
    op = asm('ZA9_dddd_imm4m1', d=3, i=0)
    step(c, [op])
    check('inc rd,1', c.rw(3) == 0x0100, hex(c.rw(3)))

    # inc rd,3 (nibble = 2)
    c = fresh()
    c.set_rw(3, 10)
    op = asm('ZA9_dddd_imm4m1', d=3, i=2)
    step(c, [op])
    check('inc rd,3', c.rw(3) == 13, hex(c.rw(3)))

    # dec rd,2 (nibble = 1); flags must NOT include C
    c = fresh()
    c.set_rw(3, 5)
    op = asm('ZAB_dddd_imm4m1', d=3, i=1)
    step(c, [op])
    check('dec rd,2', c.rw(3) == 3, hex(c.rw(3)))
    check('dec leaves C', not (c.fcw & F_C), hex(c.fcw))


def test_neg_com_clr():
    c = fresh()
    c.set_rw(2, 0x0005)
    step(c, [asm('Z8D_dddd_0010', d=2)])          # neg r2
    check('neg rd', c.rw(2) == 0xFFFB, hex(c.rw(2)))

    c = fresh()
    c.set_rw(2, 0x00FF)
    step(c, [asm('Z8D_dddd_0000', d=2)])          # com r2
    check('com rd', c.rw(2) == 0xFF00, hex(c.rw(2)))

    c = fresh()
    c.set_rw(2, 0xBEEF)
    step(c, [asm('Z8D_dddd_1000', d=2)])           # clr r2
    check('clr rd', c.rw(2) == 0, hex(c.rw(2)))


def test_test_tset():
    c = fresh()
    c.set_rw(2, 0x0100)
    step(c, [asm('Z8D_dddd_0100', d=2)])           # test r2
    check('test rd Z clear', not (c.fcw & F_Z), hex(c.fcw))

    # tset @rd: sets Z from old value, memory becomes all-ones
    c = fresh()
    seg_pair(c, 4, 3, 0x0060)
    c.wr_w(0x030060, 0x8000)
    op = asm('Z0D_ddN0_0110', d=4)
    step(c, [op])
    check('tset mem', c.rd_w(0x030060) == 0xFFFF,
          hex(c.rd_w(0x030060)))
    check('tset S', c.fcw & F_S, hex(c.fcw))


# ============================================================ data movement

def test_ld():
    # ld rd,rs
    c = fresh()
    c.set_rw(3, 0x1234)
    step(c, [asm('ZA1_ssss_dddd', s=3, d=4)])
    check('ld rd,rs', c.rw(4) == 0x1234, hex(c.rw(4)))

    # ld rd,imm16
    c = fresh()
    step(c, [asm('Z21_0000_dddd_imm16', d=7), 0xBEEF])
    check('ld rd,imm16', c.rw(7) == 0xBEEF, hex(c.rw(7)))

    # ldb rbd,imm8 (short ZC form)
    c = fresh()
    step(c, [asm('ZC_dddd_imm8', d=10, imm=0x5A)])
    check('ldb rbd,imm8 (ZC)', c.rb(10) == 0x5A, hex(c.rb(10)))

    # ldb rbd,rbs
    c = fresh()
    c.set_rb(1, 0x77)
    step(c, [asm('ZA0_ssss_dddd', s=1, d=10)])
    check('ldb rbd,rbs', c.rb(10) == 0x77, hex(c.rb(10)))

    # ldk rd,imm4 : dst in NIB2, value in NIB3
    c = fresh()
    step(c, [asm('ZBD_dddd_imm4', d=5, i=9)])
    check('ldk rd,imm4', c.rw(5) == 9, hex(c.rw(5)))


def test_ld_ir():
    # ld rd,@rs (IR)
    c = fresh()
    seg_pair(c, 2, 3, 0x0040)
    c.wr_w(0x030040, 0xCAFE)
    step(c, [asm('Z21_ssN0_dddd', s=2, d=5)])
    check('ld rd,@rs', c.rw(5) == 0xCAFE, hex(c.rw(5)))

    # ld @rd,rs (store, IR)
    c = fresh()
    seg_pair(c, 6, 3, 0x0100)
    c.set_rw(4, 0x4242)
    step(c, [asm('Z2F_ddN0_ssss', d=6, s=4)])
    check('ld @rd,rs', c.rd_w(0x030100) == 0x4242,
          hex(c.rd_w(0x030100)))


def test_ld_da():
    # ld rd,addr (short DA word 0x3040 -> 0x030040)
    c = fresh()
    c.wr_w(0x030040, 0x1235)
    step(c, [asm('Z61_0000_dddd_addr', d=4), 0x0340])
    check('ld rd,addr', c.rw(4) == 0x1235, hex(c.rw(4)))

    # ld rd,addr (long DA: bit15 set + offset word)
    c = fresh()
    c.wr_w(0x030140, 0x7777)
    step(c, [asm('Z61_0000_dddd_addr', d=4), 0x8340, 0x0140])
    check('ld rd,addr long', c.rw(4) == 0x7777, hex(c.rw(4)))

    # ld addr,rs (store to DA)
    c = fresh()
    c.set_rw(3, 0x0F0F)
    step(c, [asm('Z6F_0000_ssss_addr', s=3), 0x0320])
    check('ld addr,rs', c.rd_w(0x030020) == 0x0F0F,
          hex(c.rd_w(0x030020)))


def test_ld_x():
    # ld rd,addr(rs) : X addressing; the nibble names the OFFSET register
    # (odd word of the pair); eff = addr_add(DA, RW(offset reg))  [MAME]
    c = fresh()
    c.set_rw(3, 0x0010)            # index offset in the odd word
    c.wr_w(0x030040, 0x600D)
    op = asm('Z61_ssN0_dddd_addr', s=3, d=4)
    step(c, [op, 0x0330])          # DA 0x0330 + rw(3)=0x10 -> 0x030040
    check('ld rd,addr(rs)', c.rw(4) == 0x600D, hex(c.rw(4)))


def test_ld_rx():
    # ld rd,rs(rx) : Z71, index register in word2 NIB1 (bits 8-11)
    c = fresh()
    seg_pair(c, 2, 3, 0x0020)      # base offset 0x20
    c.set_rw(5, 0x0008)            # index reg rw(5)
    c.wr_w(0x030028, 0xBEEF)
    op = asm('Z71_ssN0_dddd_0000_xxxx_0000_0000', s=2, d=4, x=5)
    step(c, [op, 0x0500, 0x0000, 0x0000])   # word2: idx reg 5 at bits 8-11
    check('ld rd,rs(rx)', c.rw(4) == 0xBEEF, hex(c.rw(4)))


def test_ld_idx16():
    # ld rd,rs(idx16) : Z31: base pair + fetched idx16
    c = fresh()
    seg_pair(c, 2, 3, 0x0050)
    c.wr_w(0x030060, 0x3210)
    op = asm('Z31_ssN0_dddd_imm16', s=2, d=4)
    step(c, [op, 0x0010])
    check('ld rd,rs(idx16)', c.rw(4) == 0x3210, hex(c.rw(4)))


def test_ldl_ldm():
    # ldl rrd,@rs
    c = fresh()
    seg_pair(c, 2, 3, 0x0040)
    c.wr_l(0x030040, 0x12345678)
    op = asm('Z14_ssN0_dddd', s=2, d=6)
    step(c, [op])
    check('ldl rrd,@rs', c.rl(6) == 0x12345678, hex(c.rl(6)))

    # ldm rd,@rs,n : 3 words from memory into r4,r5,r6
    c = fresh()
    seg_pair(c, 2, 3, 0x0040)
    c.wr_w(0x030040, 11)
    c.wr_w(0x030042, 22)
    c.wr_w(0x030044, 33)
    op = asm('Z1C_ssN0_0001_0000_dddd_0000_nmin1', s=2, d=4, i=2)
    step(c, [op, 0x0402])   # word2: dddd bits 8-11 = 4, nmin1 = 2 (n=3)
    check('ldm rd,@rs,n', (c.rw(4), c.rw(5), c.rw(6)) == (11, 22, 33),
          (c.rw(4), c.rw(5), c.rw(6)))


def test_lda():
    # lda prd,addr : effective address into a pair
    c = fresh()
    op = asm('Z76_0000_dddd_addr', d=6)
    step(c, [op, 0x0342])
    check('lda prd,addr', c.addr_from_reg(6) == 0x030042,
          hex(c.addr_from_reg(6)))


def test_ex():
    # ex rd,rs
    c = fresh()
    c.set_rw(2, 0x1111)
    c.set_rw(3, 0x2222)
    step(c, [asm('ZAD_ssss_dddd', s=2, d=3)])
    check('ex rd,rs', (c.rw(2), c.rw(3)) == (0x2222, 0x1111),
          (hex(c.rw(2)), hex(c.rw(3))))


# ============================================================ stack

def test_push_pop():
    # push @rd,rs : rd = stack pair (14)
    c = fresh()
    seg_pair(c, 14, 1, 0x0100)     # stack in segment 1
    c.set_rw(3, 0xABCD)
    op = asm('Z93_ddN0_ssss', d=14, s=3)
    step(c, [op])
    # pre-decrement offset word rw(15) by 2
    check('push offset', c.rw(15) == 0x00FE, hex(c.rw(15)))
    check('push value', c.rd_w(0x0100FE) == 0xABCD,
          hex(c.rd_w(0x0100FE)))

    # pop rd,@rs : post-increment
    c = fresh()
    seg_pair(c, 14, 1, 0x00FE)
    c.wr_w(0x0100FE, 0xABCD)
    op = asm('Z97_ssN0_dddd', s=14, d=3)
    step(c, [op])
    check('pop value', c.rw(3) == 0xABCD, hex(c.rw(3)))
    check('pop offset', c.rw(15) == 0x0100, hex(c.rw(15)))


# ============================================================ mult/div

def test_mult_div():
    # mult rrd,rs : 32-bit result of RL(dst) * RW(src)
    c = fresh()
    c.set_rl(6, 100)
    c.set_rw(3, 1000)
    op = asm('Z99_ssss_dddd', s=3, d=6)
    step(c, [op])
    check('mult rrd,rs', c.rl(6) == 100000, hex(c.rl(6)))

    # div rrd,rs : quotient low word, remainder high word
    c = fresh()
    c.set_rl(6, 100)
    c.set_rw(3, 7)
    op = asm('Z9B_ssss_dddd', s=3, d=6)
    step(c, [op])
    check('div quotient', c.rw(7) == 14, hex(c.rw(7)))
    check('div remainder', c.rw(6) == 2, hex(c.rw(6)))


# ============================================================ bit ops

def test_bits():
    # bit rd,imm4 : LSB numbering; bit 12 of 0x1000
    c = fresh()
    c.set_rw(2, 0x1000)
    op = asm('ZA7_dddd_imm4', d=2, i=12)
    step(c, [op])
    check('bit rd,imm4 set', not (c.fcw & F_Z), hex(c.fcw))

    c = fresh()
    c.set_rw(2, 0x0FFF)
    step(c, [asm('ZA7_dddd_imm4', d=2, i=12)])
    check('bit rd,imm4 clear', c.fcw & F_Z, hex(c.fcw))

    # set rd,imm4 / res rd,imm4
    c = fresh()
    step(c, [asm('ZA5_dddd_imm4', d=2, i=5)])
    check('set rd,imm4', c.rw(2) == 0x0020, hex(c.rw(2)))
    step(c, [asm('ZA3_dddd_imm4', d=2, i=5)])
    check('res rd,imm4', c.rw(2) == 0, hex(c.rw(2)))

    # bit rd,rs : bit number in rs, dst in word2 NIB1
    c = fresh()
    c.set_rw(3, 7)             # register holding bit number 7
    c.set_rw(2, 0x0080)
    op = asm('Z27_0000_ssss_0000_dddd_0000_0000', s=3, d=2)
    step(c, [op, 0x0200])      # word2: dddd at bits 8-11
    check('bit rd,rs', not (c.fcw & F_Z), hex(c.fcw))


# ============================================================ shifts

def test_shifts():
    # sll rd,imm8 : positive count shifts LEFT (signed imm convention)
    c = fresh()
    c.set_rw(2, 0x0001)
    op = asm('ZB3_dddd_0001_imm8', d=2)          # sll r2,1
    step(c, [op, 0x0001])
    check('sll rd,1', c.rw(2) == 0x0002, hex(c.rw(2)))

    # srl rd,imm8 : SAME opcode, negative count shifts RIGHT
    c = fresh()
    c.set_rw(2, 0x8000)
    step(c, [op, 0xFFFF])                          # signed 16-bit -1
    check('srl rd,1', c.rw(2) == 0x4000, hex(c.rw(2)))
    check('srl C out (LSB)', not (c.fcw & F_C), hex(c.fcw))

    # sla rd,imm8 / sra via sign
    c = fresh()
    c.set_rw(2, 0x8000)
    op = asm('ZB3_dddd_1001_imm8', d=2)          # sla/sra
    step(c, [op, 0xFFFF])                          # sra r2,1 (signed 16)
    check('sra rd,1', c.rw(2) == 0xC000, hex(c.rw(2)))
    c = fresh()
    c.set_rw(2, 0x0003)
    step(c, [op, 0x0002])                          # sla r2,2
    check('sla rd,2', c.rw(2) == 0x000C, hex(c.rw(2)))

    # slal/sral on a long pair
    c = fresh()
    c.set_rl(2, 0x00000001)
    op = asm('ZB3_dddd_1101_imm8', d=2)
    step(c, [op, 0x0004])
    check('slal rr,4', c.rl(2) == 0x00000010, hex(c.rl(2)))

    # slab/srab byte: count is imm8 SIGNED
    c = fresh()
    c.set_rb(2, 0x80)
    op = asm('ZB2_dddd_1001_imm8', d=2)          # slab/srab
    step(c, [op, 0x00FF])                          # srab rb2,1
    check('srab rbd,1', c.rb(2) == 0xC0, hex(c.rb(2)))


def test_shift_dyn():
    # sda rd,rs : dynamic arithmetic shift; count = SIGNED RW(rs);
    # positive -> left, negative -> right (MAME SDAW)
    c = fresh()
    c.set_rw(2, 0x8000)
    c.set_rw(3, 1)               # count +1 -> shift left
    op = asm('ZB3_dddd_1011_0000_ssss_0000_0000', d=2, s=3)
    step(c, [op, 0x0300])         # word2: ssss at bits 8-11
    check('sda rd,rs', c.rw(2) == 0x0000, hex(c.rw(2)))
    check('sda C', c.fcw & F_C, hex(c.fcw))

    # negative count -> arithmetic shift right (sign preserved)
    c = fresh()
    c.set_rw(2, 0x4000)
    c.set_rw(3, 0xFFFF)           # -1
    step(c, [op, 0x0300])
    check('sda negative', c.rw(2) == 0x2000, hex(c.rw(2)))


def test_rotates():
    # rl rd,imm1or2 : rotate left
    c = fresh()
    c.set_rw(2, 0x8001)
    op = asm('ZB3_dddd_00I0', d=2, i=0)           # rl r2,1 = 0xB300
    step(c, [op])
    check('rl rd,1', c.rw(2) == 0x0003, hex(c.rw(2)))
    check('rl C', c.fcw & F_C, hex(c.fcw))

    # rrc rd,1 : rotate right THROUGH carry (C clear): 0x0003 -> 0x0001, C out
    c = fresh()
    c.set_rw(2, 0x0003)
    op = asm('ZB3_dddd_11I0', d=2, i=0)           # rrc r2,1 = 0xB30C
    step(c, [op])
    check('rrc rd,1', c.rw(2) == 0x0001, hex(c.rw(2)))
    check('rrc C', c.fcw & F_C, hex(c.fcw))


def test_rldb_rrdb():
    # rldb rbb,rba : rotate BCD digits left (MAME ZBE)
    c = fresh()
    c.set_rb(1, 0x12)   # rb1 = high byte rw0
    c.set_rb(2, 0x34)   # rb2 = high byte rw1... a=1,b=2
    op = asm('ZBE_aaaa_bbbb', a=1, b=2)
    step(c, [op])
    # ZBE: tmp=RB(a); RB(a)=(RB(a)<<4)|(RB(b)&0x0f); RB(b)=(RB(b)&0xf0)|(tmp>>4)
    check('rldb a', c.rb(1) == 0x24, hex(c.rb(1)))
    check('rldb b', c.rb(2) == 0x31, hex(c.rb(2)))

    # rrdb (MAME ZBC)
    c = fresh()
    c.set_rb(1, 0x12)
    c.set_rb(2, 0x34)
    op = asm('ZBC_aaaa_bbbb', a=1, b=2)
    step(c, [op])
    # ZBC: tmp=RB(a); RB(a)=(RB(a)>>4)|(RB(b)<<4); RB(b)=(RB(b)&0xf0)|(tmp&0x0f)
    check('rrdb a', c.rb(1) == 0x41, hex(c.rb(1)))
    check('rrdb b', c.rb(2) == 0x32, hex(c.rb(2)))


# ============================================================ block

def test_block_ldi():
    # ldi @rd,@rs,rr : one word; cc nibble != 0 means NO repeat
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)          # src pair -> 0x030100
    seg_pair(c, 12, 3, 0x0200)          # dst pair -> 0x030200
    c.set_rw(3, 1)                       # count
    c.wr_w(0x030100, 0x7777)
    op = asm('ZBB_ssN0_0001_0000_rrrr_ddN0_x000', s=10)
    # [S: Michal Pleban's emulator + PHK's encoding table] word2:
    # cnt = bits 8-11, dst = bits 4-7, cc nibble = bits 0-3 with bit 3
    # the repeat marker (8 = single-shot LDI)
    w2 = (3 << 8) | (12 << 4) | 8           # cnt=3, dst=12, single
    step(c, [op, w2])
    check('ldi move', c.rd_w(0x030200) == 0x7777,
          hex(c.rd_w(0x030200)))
    check('ldi count', c.rw(3) == 0, hex(c.rw(3)))
    # LDI sets PV at count exhaustion and does NOT touch Z
    # [S: Michal Pleban's emulator exec_block_transfer]
    check('ldi V', c.fcw & F_PV, hex(c.fcw))
    check('ldi src advance', c.rw(11) == 0x0102, hex(c.rw(11)))
    check('ldi dst advance', c.rw(13) == 0x0202, hex(c.rw(13)))


def test_block_ldir():
    # ldir repeats while the count remains (cc nibble = 0)
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)
    seg_pair(c, 12, 3, 0x0200)
    c.set_rw(3, 3)
    for i in range(3):
        c.wr_w(0x030100 + 2 * i, 0xA000 + i)
    op = asm('ZBB_ssN0_0001_0000_rrrr_ddN0_x000', s=10)
    w2 = (3 << 8) | (12 << 4) | 0        # cc nibble 0 -> repeat
    load(c, [op, w2])
    c.pc = 0
    for _ in range(3):
        c.step()
    check('ldir moved', c.rd_w(0x030204) == 0xA002,
          hex(c.rd_w(0x030204)))
    check('ldir count', c.rw(3) == 0, hex(c.rw(3)))


def test_block_cp():
    # cpir rd,@rs,rr,cc with cc=6 (EQ): repeat until a match sets Z
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)
    c.set_rw(3, 3)                        # count
    c.set_rw(4, 0x33)                      # comparand register
    c.wr_w(0x030100, 0x11)
    c.wr_w(0x030102, 0x22)
    c.wr_w(0x030104, 0x33)
    op = asm('ZBB_ssN0_0100_0000_rrrr_dddd_cccc', s=10)
    # word2: cnt = bits 8-11, comparand reg = bits 4-7, cc nibble =
    # bits 0-3 [S: Michal Pleban's emulator exec_block_compare]
    w2 = (3 << 8) | (4 << 4) | 6           # cnt=3, rd=4, cc=6 EQ
    load(c, [op, w2])
    c.pc = 0
    for _ in range(3):
        c.step()
    check('cpir stops at match', c.rw(3) == 0, hex(c.rw(3)))
    check('cpir Z', c.fcw & F_Z, hex(c.fcw))
    check('cpir V', c.fcw & F_PV, hex(c.fcw))


# ============================================================ ldm frame

def test_ldm_store_restore_frame():
    """[S: Michal Pleban's emulator exec_ldm; found live in the 3e
    boot trace] The ROM's whole register-frame discipline depends on
    the STORE form writing r0-r15 to memory and the matching LOAD
    form restoring them, with NO post-increment of the base pair:

        sub r15,#0x20 ; ldm @r14,r0     (save, net SP = frame base)
        ldm r0,@r14 ; add r15,#0x20 ; ret   (restore in place)
    """
    # --- store form: ldm @rd,rs,n  (word1 nib3 = 1001)
    c = fresh()
    c.change_fcw(F_SEG)                      # segmented mode
    for i in range(16):                      # distinct pattern r0-r15
        c.set_rw(i, 0x1100 + i)
    seg_pair(c, 12, 0, 0x1000)               # base pair r12 -> 0x00:1000
    op = asm('Z1C_ddN0_1001_0000_ssss_0000_nmin1', d=12, s=0)
    w2 = 15                                  # word2: rs=0, n-1=15 (16 regs)
    step(c, [op, w2])
    saved = [c.rd_w(0x1000 + 2 * i) for i in range(16)]
    # r12/r13 ARE the base pair, so their stored values are the pair
    # itself (segment word 0, offset 0x1000) — the store copies the
    # registers verbatim [S: exec_ldm]
    want = [0x1100 + i for i in range(16)]
    want[12], want[13] = 0, 0x1000
    check('ldm store wrote r0-r15 to memory', saved == want, repr(saved))
    check('ldm store left the base pair alone (no post-inc)',
          c.rw(12) == (0 << 8) and c.rw(13) == 0x1000,
          '%04x %04x' % (c.rw(12), c.rw(13)))
    # --- load form restores them: ldm rd,@rs,n  (word1 nib3 = 0001)
    for i in range(16):
        c.set_rw(i, 0)                       # wipe the registers
    seg_pair(c, 12, 0, 0x1000)               # re-prime the base pair
    op = asm('Z1C_ssN0_0001_0000_dddd_0000_nmin1', s=12, d=0)
    w2 = 15                                  # word2: rd=0, n-1=15 (16 regs)
    load(c, [op, w2], 0x40)
    c.pc = 0x40
    c.step()
    got = [c.rw(i) for i in range(16)]
    # the restored r12/r13 are the frame's saved pair values; the
    # re-primed base pair lives in r12/r13 too, so after the load
    # they hold the stored frame image of the pair (0, 0x1000)
    check('ldm load restored r0-r15 from memory', got == want, repr(got))
    check('ldm load left the base pair alone (no post-inc)',
          c.rw(12) == (0 << 8) and c.rw(13) == 0x1000,
          '%04x %04x' % (c.rw(12), c.rw(13)))



# ============================================================ control

def test_jr():
    # jr cc,dsp8 : signed, word-scaled displacement
    c = fresh()
    op = asm('ZE_cccc_dsp8', c=8, dsp=4)       # jr T,+4 words
    load(c, [op, 0, 0, 0])
    c.pc = 0
    c.step()
    check('jr taken', c.pc == 10, hex(c.pc))

    c = fresh()
    op = asm('ZE_cccc_dsp8', c=0, dsp=4)        # jr F(never)
    load(c, [op, 0, 0, 0])
    c.pc = 0
    c.step()
    check('jr not taken', c.pc == 2, hex(c.pc))


def test_djnz():
    # djnz rd,dsp7 : backward only, no flags
    c = fresh()
    c.set_rw(2, 2)
    op = asm('ZF_dddd_1dsp7', d=2, dsp=2)      # pc - 2*2 = -4
    load(c, [0x8D07, 0x8D07, op, 0, 0])        # nops before/after
    c.pc = 4
    c.step()
    check('djnz taken', c.pc == 2, hex(c.pc))
    check('djnz dec', c.rw(2) == 1, hex(c.rw(2)))


def test_jp_call_ret():
    # jp cc,addr : long DA fetch
    c = fresh()
    op = asm('Z5E_0000_cccc_addr', c=8)        # jp T,addr
    step(c, [op, 0xB000, 0x0080])               # long DA -> 0x300080?? short
    # short DA word 0x0080 with seg 0 -> addr 0x0080
    c2 = fresh()
    step(c2, [asm('Z5E_0000_cccc_addr', c=8), 0x0080])
    check('jp cc,addr', c2.pc == 0x80, hex(c2.pc))

    # call addr then ret
    c = fresh()
    seg_pair(c, 14, 1, 0x0100)
    op = asm('Z5F_0000_0000_addr')              # call addr
    load(c, [op, 0x0040, 0x8D07, 0x8D07])       # call 0x40; nop; nop
    c.pc = 0
    c.step()
    check('call pushes pc', c.rd_w(0x0100FE) == 4,
          hex(c.rd_w(0x0100FE)))
    check('call target', c.pc == 0x40, hex(c.pc))
    load(c, [asm('Z9E_0000_cccc', c=8)], 0x40)  # ret T
    c.step()
    check('ret', c.pc == 4, hex(c.pc))


def test_calr():
    # calr dsp12 (MAME convention: bit11 set = forward)
    c = fresh()
    seg_pair(c, 14, 1, 0x0100)
    op = 0xD000 | 0x804                       # bit11 set, d=4 -> +4096-8
    load(c, [op, 0x8D07, 0x8D07])
    c.pc = 0
    c.step()
    check('calr forward', c.pc == (2 + 0x1000 - 8) & 0xFFFF, hex(c.pc))
    check('calr pushed', c.rd_w(0x0100FE) == 2, hex(c.rd_w(0x0100FE)))


def test_tcc():
    # tcc cc,rd : 1 if condition true, else 0 (dst at NIB2)
    c = fresh()
    c.fcw |= F_C
    op = asm('ZAF_dddd_cccc', d=4, c=7)        # cc 7 = C
    step(c, [op])
    check('tcc true', c.rw(4) == 1, hex(c.rw(4)))
    c = fresh()
    c.fcw &= ~F_C
    step(c, [op])
    check('tcc false', c.rw(4) == 0, hex(c.rw(4)))


# ============================================================ flags

def test_flag_ops():
    base = Z8001Native(bytearray(8)).fcw
    # setflg: imm4 bit0=S bit1=PV bit2=Z bit3=C; 0xC = C+Z
    c = fresh()
    op = asm('Z8D_imm4_0001', i=0xC)
    step(c, [op])
    check('setflg', (c.fcw & (F_C | F_Z)) == (F_C | F_Z), hex(c.fcw))
    # resflg clears them again
    op = asm('Z8D_imm4_0011', i=0xC)
    step(c, [op])
    check('resflg', not (c.fcw & (F_C | F_Z)), hex(c.fcw))
    # comflg toggles S
    c = fresh()
    op = asm('Z8D_imm4_0101', i=2)   # toggle S (bit1)
    step(c, [op])
    check('comflg', bool(c.fcw & F_S) != bool(base & F_S), hex(c.fcw))


# ============================================================ system

def test_ldctl():
    # ldctl rd,ctrl : read FCW (ctrl=2). FCW is architecturally 16
    # bits [S: Z8000 CPU Technical Manual table 6-2], so the register
    # must hold the low word of the core's fcw exactly.
    c = fresh()
    op = asm('Z7D_dddd_0ccc', d=4, c=2)
    step(c, [op])
    check('ldctl read FCW', c.rw(4) == c.fcw & 0xFFFF,
          'rw4=%s fcw=%s' % (hex(c.rw(4)), hex(c.fcw)))

    # ldctlb rbd,flags : fcw low byte masked to 0xFC
    c = fresh()
    c.set_rb(2, 0)
    op = asm('Z8C_dddd_0001', d=2)
    step(c, [op])
    check('ldctlb read', c.rb(2) == (c.fcw & 0xFC) & 0xFF,
          (hex(c.rb(2)), hex(c.fcw)))


def test_ldps():
    # ldps @rs (privileged): loads new PC + FCW from stack-shaped block
    c = fresh()
    seg_pair(c, 2, 3, 0x0040)
    c.wr_w(0x030040, 0x0000)               # reserved
    c.wr_w(0x030042, 0xC0C0)               # new FCW (segmented+system)
    c.wr_l(0x030044, 0x00000060)           # new PC (long form)
    op = asm('Z39_ssN0_0000', s=2)
    load(c, [op], 0)
    c.pc = 0
    try:
        c.step()
        check('ldps pc', c.pc == 0x60, hex(c.pc))
    except MachineError as e:
        check('ldps pc', False, str(e))


# ============================================================ coverage

def test_coverage():
    """Every base mnemonic in opmap must be implemented or explicitly
    deferred (raises MachineError, never silently mis-executes)."""
    bases = set()
    for k, v in OPMAP.items():
        if not v[0]:
            continue
        toks = (v[1] or '').split()
        if toks:
            bases.add(toks[0])
    unknown = bases - set(_IMPL) - DEFERRED
    check('coverage', not unknown, 'unhandled: %s' % sorted(unknown))


# ================================================== translate [ZB8, 3f]


def test_translate_trib():
    # trib @rd,@rs,rbr: mem[dst] = table[mem[dst]] in place, RH1 = xlt
    # [S: MAME ZB8_ddN0_0000_0000 handler]
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)          # data-string pair -> 0x030100
    seg_pair(c, 12, 3, 0x0000)          # table pair -> 0x030000
    for i in range(0x100):
        c.mem[0x030000 + i] = (i + 1) & 0xFF   # table[i] = i+1
    c.wr_b(0x030100, 0x40)
    c.set_rw(3, 1)                       # count
    op = asm('ZB8_ddN0_0000_0000_rrrr_ssN0_0000', d=10)
    w2 = (3 << 8) | (12 << 4) | 0        # cnt=r3, table pair=12
    step(c, [op, w2])
    check('trib translated', c.rd_b(0x030100) == 0x41,
          hex(c.rd_b(0x030100)))
    check('trib RH1', c.rb(1) == 0x41, hex(c.rb(1)))
    check('trib count', c.rw(3) == 0, hex(c.rw(3)))
    check('trib V', c.fcw & F_PV, hex(c.fcw))
    check('trib string advance', c.rw(11) == 0x0101, hex(c.rw(11)))


def test_translate_trirb():
    # trirb repeats unconditionally while the count remains
    # [S: MAME ZB8_ddN0_0100 handler: m_pc -= 4 without a Z test]
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)
    seg_pair(c, 12, 3, 0x0000)
    for i in range(0x100):
        c.mem[0x030000 + i] = (i + 1) & 0xFF
    for i in range(4):
        c.wr_b(0x030100 + i, 0x40 + i)
    c.set_rw(3, 4)
    op = asm('ZB8_ddN0_0100_0000_rrrr_ssN0_0000', d=10)
    w2 = (3 << 8) | (12 << 4) | 0
    load(c, [op, w2])
    c.pc = 0
    for _ in range(4):
        c.step()
    check('trirb translated all',
          all(c.rd_b(0x030100 + i) == 0x41 + i for i in range(4)),
          [c.rd_b(0x030100 + i) for i in range(4)])
    check('trirb RH1 = last', c.rb(1) == 0x44, hex(c.rb(1)))
    check('trirb count', c.rw(3) == 0, hex(c.rw(3)))


def test_translate_trdb():
    # trdb: the data-string register moves DOWN
    c = fresh()
    seg_pair(c, 10, 3, 0x0104)          # string end -> 0x030104
    seg_pair(c, 12, 3, 0x0000)
    for i in range(0x100):
        c.mem[0x030000 + i] = (i + 1) & 0xFF
    c.wr_b(0x030104, 0x50)
    c.set_rw(3, 1)
    op = asm('ZB8_ddN0_1000_0000_rrrr_ssN0_0000', d=10)
    w2 = (3 << 8) | (12 << 4) | 0
    step(c, [op, w2])
    check('trdb translated', c.rd_b(0x030104) == 0x51,
          hex(c.rd_b(0x030104)))
    check('trdb string down', c.rw(11) == 0x0103, hex(c.rw(11)))


def test_translate_trtib():
    # trtib: TEST only — no memory write; Z set when xlt == 0
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)
    seg_pair(c, 12, 3, 0x0000)
    c.mem[0x030000 + 0x40] = 0          # table[0x40] = 0
    c.mem[0x030000 + 0x41] = 0x99        # table[0x41] = 0x99
    c.wr_b(0x030100, 0x40)
    c.set_rw(3, 1)
    op = asm('ZB8_ddN0_0010_0000_rrrr_ssN0_0000', d=10)
    w2 = (3 << 8) | (12 << 4) | 0
    c.fcw &= ~F_Z
    step(c, [op, w2])
    check('trtib no writeback', c.rd_b(0x030100) == 0x40,
          hex(c.rd_b(0x030100)))
    check('trtib Z set on zero xlt', c.fcw & F_Z, hex(c.fcw))
    check('trtib RH1', c.rb(1) == 0, hex(c.rb(1)))
    # second byte translates nonzero: Z cleared (the string register
    # has already advanced to +1)
    c.wr_b(0x030101, 0x41)
    c.set_rw(3, 1)
    step(c, [op, w2])
    check('trtib Z cleared on nonzero xlt', not (c.fcw & F_Z), hex(c.fcw))
    check('trtib RH1 nonzero', c.rb(1) == 0x99, hex(c.rb(1)))


def test_translate_trtirb():
    # trtirb repeats while the count remains AND xlt == 0
    # [S: MAME ZB8_ddN0_0110 handler: repeats if (!xlt)]
    c = fresh()
    seg_pair(c, 10, 3, 0x0100)
    seg_pair(c, 12, 3, 0x0000)
    c.mem[0x030000 + 0x40] = 0
    c.mem[0x030000 + 0x41] = 0x99
    c.wr_b(0x030100, 0x40)
    c.wr_b(0x030101, 0x41)
    c.wr_b(0x030102, 0x41)
    c.set_rw(3, 5)
    op = asm('ZB8_ddN0_0110_0000_rrrr_ssN0_1110', d=10)
    w2 = (3 << 8) | (12 << 4) | 0xE      # repeat trailing nibble 1110
    load(c, [op, w2])
    c.pc = 0
    c.step()                             # xlt = 0 -> repeats
    check('trtirb repeats on zero xlt', c.pc == 0, hex(c.pc))
    check('trtirb count 4', c.rw(3) == 4, hex(c.rw(3)))
    c.step()                             # xlt = 0x99 -> stops
    check('trtirb stops on nonzero xlt', c.pc == 4, hex(c.pc))
    check('trtirb count 3', c.rw(3) == 3, hex(c.rw(3)))
    check('trtirb Z clear', not (c.fcw & F_Z), hex(c.fcw))
    check('trtirb V clear (count remains)', not (c.fcw & F_PV),
          hex(c.fcw))


def test_translate_trtdb():
    # trtdb: test form, data-string register moves DOWN
    c = fresh()
    seg_pair(c, 10, 3, 0x0104)
    seg_pair(c, 12, 3, 0x0000)
    c.mem[0x030000 + 0x40] = 0x99
    c.wr_b(0x030104, 0x40)
    c.set_rw(3, 1)
    op = asm('ZB8_ddN0_1010_0000_rrrr_ssN0_0000', d=10)
    w2 = (3 << 8) | (12 << 4) | 0
    step(c, [op, w2])
    check('trtdb no writeback', c.rd_b(0x030104) == 0x40,
          hex(c.rd_b(0x030104)))
    check('trtdb RH1', c.rb(1) == 0x99, hex(c.rb(1)))
    check('trtdb string down', c.rw(11) == 0x0103, hex(c.rw(11)))


TESTS = [v for k, v in sorted(globals().items()) if k.startswith('test_')]


def main():
    for fn in TESTS:
        try:
            fn()
        except Exception as e:
            FAILURES.append('%s raised %r' % (fn.__name__, e))
            print('ERROR in %s:' % fn.__name__)
            traceback.print_exc()
    print()
    print('pass: %d   fail: %d' % (PASS[0], len(FAILURES)))
    for f in FAILURES:
        print('  -', f)
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
