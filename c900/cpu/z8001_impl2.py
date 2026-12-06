"""Z8001 instruction implementations, part 2: translate, control
flow, flags, system instructions (IRET/LDPS/SC/HALT/DI/EI), misc
and I/O.

Split out of z8001_native.py at milestone 5c (2026-12-06, ~64 KB push
boundary); semantics and provenance comments unchanged.  Registers
into z8001_k._IMPL via _I at import time.
"""

try:                                         # package import (normal)
    from .z8001_k import *                    # noqa: F401,F403
    from .z8001_k import _I, _IMPL, _fetch_words  # noqa: F401
except ImportError:                           # top-level import (tests)
    from z8001_k import *                     # noqa: F401,F403
    from z8001_k import _I, _IMPL, _fetch_words  # noqa: F401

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
    # MAME Z7B order: pop the tag word, pop FCW (value only), pop the
    # PC as a long/word per the CURRENT (handler) seg_mode, set PC,
    # THEN install the popped FCW [C: the Coherent kernel's clock VI
    # handler and syscall IRET both rely on this exact order].
    if c._priv():
        return
    c.popw()                      # tag / vector word
    fcw = c.popw()
    if c.seg_mode():              # CURRENT mode decides the PC form
        c.set_pc_long(c.popl())
    else:
        c.set_pc(c.popw())
    c.change_fcw(fcw)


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
            c.psapoff = v     # full 16-bit offset [S: Pleban cpu.c LDCTL
                              # case 5: psap = (psap & 0xFFFF0000) | val;
                              # the PSA need not be 256-byte aligned -
                              # the Coherent kernel's PSA sits at offset
                              # 0x608, not 0x600]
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
            v = c.psapoff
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
    # [C 5c]: TWO fixes.
    #  (a) The immediate form (handler Z79_0000_0000_addr) takes its
    #      address operand from the instruction stream (a 2-word
    #      segmented address) via fetch_addr, not from a register
    #      pair - the Coherent kernel's user-mode switch at 0x3008f8
    #      is written with an immediate.
    #  (b) BOTH new_fcw and new_pc are read BEFORE change_fcw: the
    #      old order switched to the new (user) FCW first, so the PC
    #      read was MMU-suppressed (A_SYS violation in normal mode)
    #      and the PC loaded as 0.
    if c._priv():
        return
    if f.handler == 'Z79_0000_0000_addr':
        a = c.fetch_addr()
    else:
        a = c.addr_from_reg((op >> 4) & 15)
    seg = c.seg_mode()            # descriptor form follows the OLD mode
    if seg:
        new_fcw = c.rd_w(c.addr_add(a, 2))
        new_pc = c.rd_l(c.addr_add(a, 4))
    else:
        new_fcw = c.rd_w(a)
        new_pc = c.rd_w(c.addr_add(a, 2))
    c.change_fcw(new_fcw)
    if seg:
        c.set_pc_long(new_pc)
    else:
        c.set_pc(new_pc)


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

