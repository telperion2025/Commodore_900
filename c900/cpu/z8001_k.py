"""Z8001 CPU kernel: flags, traps, PSA offsets, the generic form
decoder, the opmap-driven opcode table and the shared ALU / memory
helper kernels for the from-scratch CPU core.

Split out of z8001_native.py at milestone 5c (2026-12-06): the Vibe
Work GitHub push pipeline truncates files near 64 KB, and the core
had outgrown that boundary — no single module may cross it.

House doctrine: clean-room semantics written against the Zilog Z8000
CPU Technical Manual (March 1981), cross-checked against the
BSD-3-Clause MAME Z8000 core (Juergen Buchmueller, Ernesto Corvi).
Memory conventions: words big-endian; segmented linear = (seg & 0x7F)
<< 16 | offset; non-segmented accesses use the PC's segment.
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
TRAP_VI = 7               # external vectored interrupt (machine layer)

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
# Per-device VI PC slots: psa + 0x3C + 2*vector [S: Pleban cpu.c -
# V_BASE = 0x001E words, scaled by 2 for the segmented Z8001]. Vector 0
# (the Coherent clock) uses the fixed PSA VI entry instead.
VI_PERVEC = 0x3C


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


