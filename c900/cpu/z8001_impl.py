"""Z8001 instruction implementations, part 1: ALU, LD, EX, stack,
mult/div, memory-dst, bit ops, shifts/rotates and the block families.

Split out of z8001_native.py at milestone 5c (2026-12-06, ~64 KB push
boundary); semantics and provenance comments unchanged.  Registers
into z8001_k._IMPL via _I at import time.
"""

try:
    from .z8001_k import *                   # noqa: F401,F403
except ImportError:
    from z8001_k import *                    # noqa: F401,F403
try:
    from .z8001_k import (_I, _IMPL, _fetch_words, _rd, _wr, _greg, _sreg,
                          _src_value, _k_cp, _alu, _SIZE)  # noqa: F401
except ImportError:
    from z8001_k import (_I, _IMPL, _fetch_words, _rd, _wr, _greg, _sreg,
                         _src_value, _k_cp, _alu, _SIZE)  # noqa: F401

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


