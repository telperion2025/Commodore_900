#!/usr/bin/env python3
"""Trap-delivery / segment-trap-acknowledge suite (milestone 3d).

Validates the architectural trap cycle (PSA vectoring, program-status
push, mode switch) and the machine-layer Z8010 segment-trap
acknowledge: request from the MMU, acknowledge data on the cycle,
delivery through the SEGTRAP PSA entry, VTR retention, re-arm.

Arbiters [S]: MAME z8000 core (BSD-3-Clause) — trap cycle shape and
PSA vector offsets (RST/EPU/TRAP/SYSCALL/SEGTRAP/NMI/NVI/VI at
psap + 8*n/2) — corroborated by the C900 boot ROM's own PSA at
0x0000-0x0037 (reserved word at +0, FCW at +2, PC long at +4,
interleave-verified against PHK's disassembly).

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.bus import Bus
from c900.board import Board
from c900.cpu.z8001_native import (
    Z8001Native, F_SEG, F_SN, F_EPU,
    TRAP_RESERVED, TRAP_PRIVILEGED, TRAP_SYSCALL, TRAP_SEGMENT,
    TRAP_EPU, TRAP_BREAKPOINT,
    PSA_TRAP, PSA_SYSCALL, PSA_SEGTRAP, PSA_EPU)
from c900.mmu.z8010 import Z8010, M_MSEN, M_TRNS, M_ID, A_RD, A_SYS, V_RDV, V_SYSV

FAILURES = []
_OK = [0]


def check(label, ok, detail=''):
    if ok:
        _OK[0] += 1
        print('  ok: %s' % label)
    else:
        print('FAIL: %s  %s' % (label, detail))
        FAILURES.append(label)


def psa_entry(mem, base, fcw, seg, off):
    """Write one 8-byte PSA entry: reserved word, FCW, PC long."""
    mem[base] = 0
    mem[base + 1] = 0
    mem[base + 2] = (fcw >> 8) & 0xFF
    mem[base + 3] = fcw & 0xFF
    mem[base + 4] = 0x80 | ((seg >> 8) & 0x7F)   # PC long, bit31 = B15 [S]
    mem[base + 5] = seg & 0xFF
    mem[base + 6] = (off >> 8) & 0xFF
    mem[base + 7] = off & 0xFF


def words_at(mem, addr, words):
    for i, w in enumerate(words):
        a = addr + 2 * i
        mem[a] = (w >> 8) & 0xFF
        mem[a + 1] = w & 0xFF


# =====================================================================
# 1. Internal trap cycle (privileged) — cpu-level, no MMU
# =====================================================================

def test_privileged_trap_cycle():
    """HALT outside system mode: full architectural cycle at the next
    instruction boundary [S MAME Interrupt() Z8000_TRAP branch]."""
    cpu = Z8001Native()
    m = cpu.mem
    # PSA at 0 (default PSAP): TRAP entry at +0x10 -> handler 0x1000,
    # whose first word is a marker LD R9,#0xBEEF (no flag side-effects)
    psa_entry(m, PSA_TRAP, 0xC000, 0, 0x1000)
    words_at(m, 0x1000, [0x2109, 0xBEEF])
    # code at 0x2000: HALT (Z7A_0000_0000), privileged outside system mode
    words_at(m, 0x2000, [0x7A00, 0x8D00])     # HALT, NOP
    # enter segmented NORMAL mode, THEN arm the system stack: NSPSEG/
    # NSPOFF hold the system-mode stack while the CPU is in normal mode
    # [S: change_fcw swaps them across the mode boundary]
    cpu.change_fcw(F_SEG)
    cpu.nspseg = 0x0100
    cpu.nspoff = 0x8000
    cpu.set_pc(0x2000)
    cpu.step()
    check('privileged trap requested', cpu.trap_req == TRAP_PRIVILEGED,
          repr(cpu.trap_req))
    check('faulting PC rewound', cpu.pc == 0x2000, hex(cpu.pc))
    # one step delivers AND executes the handler's first instruction
    # [S: MAME execute_run checks irq_req then executes one instruction]
    cpu.step()
    check('delivered via TRAP vector (handler runs)',
          cpu.pc == 0x1004 and cpu.rw(9) == 0xBEEF,
          '%s r9=%s' % (hex(cpu.pc), hex(cpu.rw(9))))
    check('new FCW from PSA entry', cpu.fcw == 0xC000, hex(cpu.fcw))
    check('mode switched to segmented system',
          cpu.seg_mode() and cpu.sys_mode(), hex(cpu.fcw))
    check('request cleared', cpu.trap_req == 0, repr(cpu.trap_req))
    check('last trap recorded', cpu.last_trap == TRAP_PRIVILEGED,
          repr(cpu.last_trap))
    # system stack after the push cycle: SP=0x7FF8, layout
    # [SP]=opcode word, [SP+2]=old FCW, [SP+4]=PC long (hi, lo) [S MAME]
    check('SP after 4 pushed words', cpu.rw(15) == 0x7FF8,
          hex(cpu.rw(15)))
    sp = (1 << 16) | cpu.rw(15)
    check('stack: opcode word on top', cpu.rd_w(sp) == 0x7A00,
          hex(cpu.rd_w(sp)))
    check('stack: old FCW', cpu.rd_w(sp + 2) == F_SEG,
          hex(cpu.rd_w(sp + 2)))
    check('stack: pushed PC = faulting instruction',
          cpu.rd_w(sp + 4) == 0x0000 and cpu.rd_w(sp + 6) == 0x2000,
          '%04x %04x' % (cpu.rd_w(sp + 4), cpu.rd_w(sp + 6)))


# =====================================================================
# 2. Reserved-opcode trap — same vector as privileged [S MAME]
# =====================================================================

def test_reserved_trap_cycle():
    cpu = Z8001Native()
    m = cpu.mem
    psa_entry(m, PSA_TRAP, 0xC000, 0, 0x1000)
    words_at(m, 0x1000, [0x2109, 0xBEEF])
    bad = next(w for w in range(0x10000) if cpu._table[w] is None)
    words_at(m, 0x2000, [bad])
    cpu.change_fcw(F_SEG)
    cpu.nspseg = 0x0100
    cpu.nspoff = 0x8000
    cpu.set_pc(0x2000)
    cpu.step()
    check('reserved trap requested', cpu.trap_req == TRAP_RESERVED,
          repr(cpu.trap_req))
    cpu.step()
    check('reserved trap delivered via TRAP vector',
          cpu.pc == 0x1004 and cpu.rw(9) == 0xBEEF, hex(cpu.pc))
    sp = (1 << 16) | cpu.rw(15)
    check('stack: bad opcode word on top', cpu.rd_w(sp) == bad,
          hex(cpu.rd_w(sp)))
    check('last trap recorded', cpu.last_trap == TRAP_RESERVED,
          repr(cpu.last_trap))


# =====================================================================
# 3. SYSCALL trap — vector +0x18, pushed PC = next instruction
# =====================================================================

def test_syscall_trap_cycle():
    cpu = Z8001Native()
    m = cpu.mem
    psa_entry(m, PSA_SYSCALL, 0xC000, 0, 0x1400)
    words_at(m, 0x1400, [0x2108, 0xCAFE])
    cpu.change_fcw(F_SEG | F_SN)          # system mode already
    cpu.set_rw(14, 0x0100)                # system stack seg 1
    cpu.set_rw(15, 0x8000)
    words_at(m, 0x2000, [0x7F00, 0x8D00]) # SC, NOP
    cpu.set_pc(0x2000)
    cpu.step()
    check('syscall trap requested', cpu.trap_req == TRAP_SYSCALL,
          repr(cpu.trap_req))
    cpu.step()
    check('delivered via SYSCALL vector',
          cpu.pc == 0x1404 and cpu.rw(8) == 0xCAFE,
          '%s r8=%s' % (hex(cpu.pc), hex(cpu.rw(8))))
    sp = (1 << 16) | cpu.rw(15)
    check('pushed PC = next instruction',
          cpu.rd_w(sp + 6) == 0x2002, hex(cpu.rd_w(sp + 6)))


# =====================================================================
# 4. Segment trap acknowledge — the 3d machine-layer cycle
# =====================================================================

def segtrap_machine(mode_extra=0):
    """Board + one Z8010 with translation on; descriptors:
       seg 0 RW (code/PSA), seg 1 RW (system stack), seg 2 read-only,
       seg 3 system-only. Returns (cpu, board, mmu).

    3e note: Board installs the presence-aware PhysicalMemory, which
    ignores writes to unpopulated segments (no RAM until reset).  The
    synthetic machine here lives in segments 0-3, so the harness
    widens the population window to cover the test fixtures [C test
    override, not a machine-map claim]."""
    cpu = Z8001Native()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    board.mem.ram_seg_lo = 0            # harness: populate the
    board.mem.ram_seg_hi = 0x0F         # synthetic fixture segments
    mmu = Z8010()
    board.attach_mmu(mmu, 0xFC, name='MMU_U2')
    mmu.mode = M_MSEN | M_TRNS | mode_extra
    mmu.desc[0] = [0x0000, 0x3F, 0x00]    # seg 0: RW, offsets 0..0x3FFF
    mmu.desc[1] = [0x0100, 0xFF, 0x00]    # seg 1: RW, whole segment
                                         # (system stack lives at 0x8000;
                                         # a short limit would SLV the
                                         # trap-cycle pushes themselves)
    mmu.desc[2] = [0x0500, 0x3F, A_RD]     # seg 2: read-only
    mmu.desc[3] = [0x0600, 0x3F, A_SYS]    # seg 3: system-only
    return cpu, board, mmu


def test_segment_trap_ack():
    """Write to a read-only segment: violation latched, write
    suppressed, acknowledge delivers the SEGTRAP vector with the
    mode-register identity as the third pushed word [S MAME Z8000_SEGTRAP
    branch + docs/06 §3]; VTR retains the details, request re-arms."""
    cpu, board, mmu = segtrap_machine(mode_extra=0x03)   # M_ID = 3
    m = cpu.mem
    psa_entry(m, PSA_SEGTRAP, 0xC000, 0, 0x3000)
    words_at(m, 0x3000, [0x2107, 0x1234])  # handler marker LD R7,#0x1234
    cpu.change_fcw(F_SEG | F_SN)
    cpu.set_rw(14, 0x0100)                 # system stack seg 1
    cpu.set_rw(15, 0x8000)
    # code at seg 0 / 0x2000: LDB addr,imm8 (Z4C_0000_0101, word1 0x4C05):
    # write 0xAA to segment 2 offset 0x0100; then NOP
    words_at(m, 0x2000, [0x4C05, 0x8200, 0x0100, 0x00AA, 0x8D00])
    cpu.set_pc(0x2000)
    board.step()                           # execute the violating LDB
    check('violation latched: V_RDV', bool(mmu.vtr & V_RDV),
          hex(mmu.vtr))
    check('segment trap requested', mmu.segment_trap, repr(mmu.segment_trap))
    check('request not yet delivered', cpu.trap_req == 0,
          repr(cpu.trap_req))
    # suppressed write never reached the physical mapping
    check('suppressed write', m[0x050100] == 0, hex(m[0x050100]))
    board.step()                           # acknowledge + deliver
    check('delivered via SEGTRAP vector (handler runs)',
          cpu.pc == 0x3004 and cpu.rw(7) == 0x1234,
          '%s r7=%s' % (hex(cpu.pc), hex(cpu.rw(7))))
    check('new FCW from SEGTRAP entry', cpu.fcw == 0xC000, hex(cpu.fcw))
    check('request re-armed', mmu.segment_trap is False,
          repr(mmu.segment_trap))
    check('acknowledge logged',
          board.segtrap_log == [('MMU_U2', (M_MSEN | M_TRNS | 0x03) & 0xFF)],
          repr(board.segtrap_log))
    check('VTR retains violation after ack', bool(mmu.vtr & V_RDV),
          hex(mmu.vtr))
    check('last trap recorded', cpu.last_trap == TRAP_SEGMENT,
          repr(cpu.last_trap))
    # stack: third word = acknowledge data (mode register: M_ID=3) [S MAME]
    sp = (1 << 16) | cpu.rw(15)
    check('stack: ack data on top',
          cpu.rd_w(sp) == (M_MSEN | M_TRNS | 0x03), hex(cpu.rd_w(sp)))
    check('stack: old FCW', cpu.rd_w(sp + 2) == (F_SEG | F_SN),
          hex(cpu.rd_w(sp + 2)))
    check('stack: pushed PC = next instruction (faulting one completed)',
          cpu.rd_w(sp + 4) == 0x0000 and cpu.rd_w(sp + 6) == 0x2008,
          '%04x %04x' % (cpu.rd_w(sp + 4), cpu.rd_w(sp + 6)))
    # VIOlation address latched for the handler (segment 2, off hi 0x01)
    check('violation segment latched', mmu.v_seg == 2, repr(mmu.v_seg))
    # re-arm: VTR reset command re-enables delivery [C docs/06]
    from c900.mmu.z8010 import cmd_write
    cmd_write(mmu, 0x11, 0)
    check('VTR reset clears violation', mmu.vtr == 0, hex(mmu.vtr))


def test_system_only_violation_normal_mode():
    """Normal-mode read of a system-only segment: suppressed read
    returns the pinned 0 [C: suppressed cycles never reach the bus
    and read as 0 in the core — a distinct case from open-bus 0xFF,
    which is the no-responder value of the PRESENCE model],
    SYSV latched, trap delivered."""
    cpu, board, mmu = segtrap_machine()
    m = cpu.mem
    psa_entry(m, PSA_SEGTRAP, 0xC000, 0, 0x3000)
    words_at(m, 0x3000, [0x2107, 0x1234])
    # code: LDB rbd,addr (Z60_0000_dddd): read from seg 3 offset 0x0100
    words_at(m, 0x2000, [0x6001, 0x8300, 0x0100])
    cpu.change_fcw(F_SEG)                 # NORMAL mode: SYSV applies
    cpu.nspseg = 0x0100                   # arm the system stack while in
    cpu.nspoff = 0x8000                   # normal mode [S change_fcw]
    cpu.set_pc(0x2000)
    board.step()
    check('SYSV latched', bool(mmu.vtr & V_SYSV), hex(mmu.vtr))
    check('suppressed read returns 0', cpu.rb(1) == 0, hex(cpu.rb(1)))
    board.step()
    check('segment trap delivered (handler runs)',
          cpu.pc == 0x3004 and cpu.rw(7) == 0x1234,
          '%s r7=%s' % (hex(cpu.pc), hex(cpu.rw(7))))


def test_translation_passthrough():
    """MMU attached but translation disabled (reset state): the
    synthetic boot code runs unchanged — the path is a no-op when the
    MMU is off [S docs/06 _translate_active]."""
    cpu = Z8001Native()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    board.attach_mmu(Z8010(), 0xFC, name='MMU_U2')   # mode 0 = off
    rom = bytearray(0x8000)               # 3e: image must fill the
                                           # whole 0x8000 ROM window
    psa_entry(rom, 0, 0xC000, 0, 0x20)     # RST entry: FCW@2, PC@4
    words_at(rom, 0x20, [0x2100, 0x1234])   # LD R0,#0x1234
    board.reset(rom_image=bytes(rom))     # reset places the ROM and
    # populates the real RAM segments; the harness adds the low
    # synthetic segments (0-7) the pass-through code area needs [C]
    board.mem.ram_seg_lo = 0
    board.run(2)
    check('reset FCW from PSA word 2', cpu.fcw == 0xC000, hex(cpu.fcw))
    check('pass-through boot code ran', cpu.rw(0) == 0x1234,
          hex(cpu.rw(0)))
    check('no traps raised', cpu.trap_req == 0 and not board.segtrap_log,
          repr((cpu.trap_req, board.segtrap_log)))


def test_mmu_translated_boot():
    """Translation ON (MSEN|TRNS, identity descriptors): the same code
    still runs and lands at the same physical bytes — translation
    arithmetic in the fetch/data path end to end."""
    cpu, board, mmu = segtrap_machine()    # descriptors map seg0->0x0
    m = cpu.mem
    psa_entry(m, 0, 0xC000, 0, 0x20)
    words_at(m, 0x20, [0x2100, 0x1234])
    cpu.change_fcw(0xC000)                 # keep MMU state: no board.reset
    cpu.set_pc_long(0x80000020)
    board.run(2)
    check('translated boot code ran', cpu.rw(0) == 0x1234,
          hex(cpu.rw(0)))
    check('no violations with identity map', mmu.vtr == 0, hex(mmu.vtr))


# =====================================================================
# 8. Real-ROM 3d gate: the boot ROM enables the MMU and its own
#    diagnostic raises a segment trap that the board must deliver
#    through the acknowledge cycle without derailing the boot.
# =====================================================================

ROM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '..', 'assets', 'roms')
ROM_LO = os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')
ROM_HI = os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')


def test_real_rom_segment_trap():
    if not (os.path.exists(ROM_LO) and os.path.exists(ROM_HI)):
        print('SKIP: real-ROM segment trap gate (boot ROMs not in '
              'assets/roms/)')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(boot_roms=(ROM_LO, ROM_HI))
    check('real ROM reset FCW = PSA word 2', cpu.fcw == 0xC000,
          hex(cpu.fcw))
    seen = set()
    err = None
    try:
        for _ in range(400000):
            board.step()
            seen.add(cpu.pc)
    except Exception as e:                      # noqa: BLE001
        err = '%s: %s' % (type(e).__name__, e)
    check('400k board steps without core error', err is None, str(err))
    check('reached the RAM_check loop',
          any(0x0dc0 <= p <= 0x0dcc for p in seen), 'RAM_check not seen')
    mmu = board.mmus[0][0]
    check('ROM enabled translation (MSEN seen)',
          bool(mmu.mode & 0x80), hex(mmu.mode))
    # 3e re-pin: with the single-Z8010 wiring and the corrected DSC
    # byte protocol, the ROM programs its descriptors CORRECTLY and
    # the boot raises NO segment violation on the way to the
    # keyboard-wait getchar gate (verified live over the full ~6.3M
    # step march: vtr stays 0, segtrap_log empty).  The 3d-era
    # "ROM raised a trap within 400k" expectation was pinning the
    # old two-MMU wiring bug (SLV at the first translated fetch).
    # The ROM's deliberate trap diagnostic sits beyond the getchar
    # keyboard-wait [TBD 3f: SCC Rx-ready / keyboard input].
    check('no spurious violation on the way to the getchar gate',
          mmu.vtr == 0 and not board.segtrap_log,
          'vtr=%s log=%r' % (hex(mmu.vtr), board.segtrap_log))
    check('trap request not pending', mmu.segment_trap is False,
          repr(mmu.segment_trap))




# =====================================================================
# 9. EPU escape trap (extended instructions) [S MAME CHECK_EXT_INSTR]
# =====================================================================

def test_ext_epu_trap_cycle():
    """ext0e imm8 with the EPA/EPU enable flag CLEAR: the architectural
    extended-instruction trap via the EPU PSA entry.  The pushed PC
    points at the SECOND word (the word after the opcode) so a software
    EPU emulator can decode the rest; the opcode word is the third
    pushed word [S MAME Interrupt() Z8000_EPU branch]."""
    cpu = Z8001Native()
    m = cpu.mem
    psa_entry(m, PSA_EPU, 0xC000, 0, 0x1000)
    words_at(m, 0x1000, [0x2109, 0xBEEF])       # handler: ld r9,#0xBEEF
    # code at 0x2000: 0x0E55 (ext0e 0x55), 0x8D00 (NOP)
    words_at(m, 0x2000, [0x0E55, 0x8D00])
    cpu.change_fcw(F_SEG)                        # EPU flag clear
    cpu.nspseg = 0x0100
    cpu.nspoff = 0x8000
    cpu.set_pc(0x2000)
    cpu.step()
    check('EPU trap requested', cpu.trap_req == TRAP_EPU,
          repr(cpu.trap_req))
    check('PC left at the second word (0x2002)',
          cpu.pc == 0x2002, hex(cpu.pc))
    cpu.step()
    check('delivered via EPU vector (handler runs)',
          cpu.pc == 0x1004 and cpu.rw(9) == 0xBEEF,
          '%s r9=%s' % (hex(cpu.pc), hex(cpu.rw(9))))
    check('new FCW from EPU PSA entry', cpu.fcw == 0xC000, hex(cpu.fcw))
    check('request cleared', cpu.trap_req == 0, repr(cpu.trap_req))
    check('last trap recorded', cpu.last_trap == TRAP_EPU,
          repr(cpu.last_trap))
    # stack layout [SP]=opcode word, [SP+2]=old FCW, [SP+4..]=PC long
    sp = (1 << 16) | cpu.rw(15)
    check('stack: opcode word on top', cpu.rd_w(sp) == 0x0E55,
          hex(cpu.rd_w(sp)))
    check('stack: pushed PC = 0x2002 (second word)',
          cpu.rd_w(sp + 4) == 0x0000 and cpu.rd_w(sp + 6) == 0x2002,
          '%04x %04x' % (cpu.rd_w(sp + 4), cpu.rd_w(sp + 6)))


def test_ext_epu_enabled_noop():
    """With F_EPU SET the escape is consumed with no effect (no EPU is
    attached on the C900) [S MAME: the EPU code paths are no-ops]."""
    cpu = Z8001Native()
    m = cpu.mem
    words_at(m, 0x2000, [0x0E55, 0x8D00, 0x8D00])
    cpu.change_fcw(F_SEG | F_EPU)
    cpu.set_pc(0x2000)
    cpu.step()
    check('ext0e enabled: no trap', cpu.trap_req == 0, repr(cpu.trap_req))
    check('ext0e enabled: single-word consume', cpu.pc == 0x2002,
          hex(cpu.pc))


def test_bpt_trap_cycle():
    """BPT (opcode 0x3600 exactly) raises the TRAP-type trap and is
    delivered via the TRAP PSA entry — NOT the EPU entry
    [S MAME Z36_0000_0000 sets Z8000_TRAP]."""
    cpu = Z8001Native()
    m = cpu.mem
    psa_entry(m, PSA_TRAP, 0xC000, 0, 0x1000)
    words_at(m, 0x1000, [0x2109, 0xBEEF])
    words_at(m, 0x2000, [0x3600, 0x8D00])
    cpu.change_fcw(F_SEG)
    cpu.nspseg = 0x0100
    cpu.nspoff = 0x8000
    cpu.set_pc(0x2000)
    cpu.step()
    check('bpt trap requested', cpu.trap_req == TRAP_BREAKPOINT,
          repr(cpu.trap_req))
    cpu.step()
    check('delivered via TRAP vector (handler runs)',
          cpu.pc == 0x1004 and cpu.rw(9) == 0xBEEF,
          '%s r9=%s' % (hex(cpu.pc), hex(cpu.rw(9))))
    sp = (1 << 16) | cpu.rw(15)
    check('stack: bpt opcode word on top', cpu.rd_w(sp) == 0x3600,
          hex(cpu.rd_w(sp)))



# =====================================================================

if __name__ == '__main__':
    tests = [
        test_privileged_trap_cycle,
        test_reserved_trap_cycle,
        test_syscall_trap_cycle,
        test_segment_trap_ack,
        test_system_only_violation_normal_mode,
        test_translation_passthrough,
        test_mmu_translated_boot,
        test_real_rom_segment_trap,
        test_ext_epu_trap_cycle,
        test_ext_epu_enabled_noop,
        test_bpt_trap_cycle,
    ]
    for t in tests:
        print(t.__name__)
        t()
    print('\ntrap-ack suite (3f)  pass: %d   fail: %d'
          % (_OK[0], len(FAILURES)))
    sys.exit(1 if FAILURES else 0)
