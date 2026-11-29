"""Shared stdlib-only test kit for the Z8001 native core test harnesses.

Extracted from tests/test_z8001_conformance.py (milestone 1) so the edge
suite and the differential harness share one opcode-table loader and one
handler-name assembler. Python stdlib only, per house conventions.

Opcode-table facts derive from the MAME Z8000 core (BSD-3-Clause).
"""

import json
import os
import sys

_CORE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                         '..', 'c900', 'cpu'))
if _CORE_DIR not in sys.path:
    sys.path.insert(0, _CORE_DIR)

from z8001_native import (Z8001Native, MachineError, _IMPL,     # noqa: F401
                          F_C, F_Z, F_S, F_PV, F_DA, F_H, F_SEG, F_SN)


def load_opmap():
    """opcode -> [handler, mnemonic] from the compact run-length opmap."""
    with open(os.path.join(_CORE_DIR, 'opmap.json')) as f:
        raw = json.load(f)
    ops = {}
    for start, count, idx in raw['runs']:
        for op in range(start, start + count):
            ops[op] = raw['handlers'][idx]
    return ops


OPMAP = load_opmap()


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
        elif tok == '0ccc':
            v = fields['c']
        elif tok == '1ccc':
            v = 8 | fields['c']
        elif tok in ('00ii', '01ii'):
            v = (0 if tok == '00ii' else 4) | (fields['i'] & 3)
        elif len(tok) == 4 and all(ch in '0123456789abcdef' for ch in tok):
            v = int(tok, 2)               # fixed nibble (binary token)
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


def handlers_for(base_mnem):
    """All distinct handler names for a base mnemonic."""
    seen = []
    for handler, mnem in OPMAP.values():
        toks = (mnem or '').split()
        if toks and toks[0] == base_mnem and handler not in seen:
            seen.append(handler)
    return seen


# ============================================================ harness

PASS = [0]
FAILURES = []


def check(label, cond, detail=''):
    if cond:
        PASS[0] += 1
    else:
        FAILURES.append('%s %s' % (label, detail))
        print('FAIL: %s %s' % (label, detail))


def summary(name):
    print('%s  pass: %d   fail: %d' % (name, PASS[0], len(FAILURES)))
    if FAILURES:
        for f in FAILURES:
            print('  - %s' % f)
    return 1 if FAILURES else 0


def fresh(mem_bytes=8 << 20):
    return Z8001Native(bytearray(mem_bytes))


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
    """Segmented address register pair: segment in the even word's high
    byte, offset in the odd word."""
    c.set_rw(pair & 0xE, (seg & 0x7F) << 8)
    c.set_rw((pair & 0xE) | 1, off & 0xFFFF)


def flags(c, mask):
    """Extract (C,Z,S,PV,H) booleans from fcw, selected by mask bits."""
    return (bool(c.fcw & F_C), bool(c.fcw & F_Z), bool(c.fcw & F_S),
            bool(c.fcw & F_PV), bool(c.fcw & F_H))
