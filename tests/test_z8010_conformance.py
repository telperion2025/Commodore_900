#!/usr/bin/env python3
"""Z8010 MMU conformance suite (milestone 2).

Checks the c900/mmu/z8010.py Tier 2 model against the Zilog Z8010
Product Specification (Apr 1985). Marks: [S] = datasheet fact, [C] =
pinned choice documented in docs/06-z8010-mmu.md. Stdlib only.

Source: Zilog Z8010 Z8000 MMU Product Specification, April 1985
(bitsavers), re-confirmed in the 1988 Zilog Z8000 Family Data Book.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..')))

from c900.mmu.z8010 import (                       # noqa: E402
    Z8010, cmd_read, cmd_write, Z8010CommandError,
    A_REF, A_CHG, A_DIRW, A_DMAI, A_EXC, A_CPUI, A_SYS, A_RD,
    M_MSEN, M_TRNS, M_URS, M_MST, M_NMS,
    V_FAIL, V_SWW, V_PWW, V_EXCV, V_CPUIV, V_SLV, V_SYSV, V_RDV,
)

_PASS = _FAIL = 0
_FAILS = []


def check(label, cond, detail=''):
    global _PASS, _FAIL
    if cond:
        _PASS += 1
    else:
        _FAIL += 1
        print('FAIL: %s  %s' % (label, detail))
        _FAILS.append(label)


def fresh():
    z = Z8010()
    # standard enabled/translating single-table system-mode MMU
    cmd_write(z, 0x00, M_MSEN | M_TRNS)
    return z


def set_desc(z, seg, base, limit, attr):
    """Load one descriptor through the command interface (proves the
    load path while setting up)."""
    cmd_write(z, 0x01, seg)              # SAR
    cmd_write(z, 0x20, 0)                # DSC = BAH
    cmd_write(z, 0x0B, base >> 8)
    cmd_write(z, 0x0B, base & 0xFF)
    cmd_write(z, 0x0B, limit)
    cmd_write(z, 0x0B, attr)


# ================================================== translation

def test_translation_arithmetic():
    # [S] physical = base(bits 8-23) + offset hi byte, offset low byte
    # bypasses; segments are 256-byte aligned.
    z = fresh()
    set_desc(z, 5, 0x1234, 10, 0)
    p, fl, sup = z.translate(5, 0x0000)
    check('base only', p == 0x123400, hex(p))
    p, _, _ = z.translate(5, 0x0201)
    check('base + offset carry into hi', p == 0x123601, hex(p))
    p, _, _ = z.translate(5, 0x00FF)
    check('low byte bypasses', p == 0x1234FF, hex(p))
    # [C] bit-24 carry dropped: base 0xFFFF + offset hi 0x01 wraps to 0
    set_desc(z, 6, 0xFFFF, 255, 0)
    p, _, _ = z.translate(6, 0x0100)
    check('bit-24 carry dropped', p == 0x000000, hex(p))
    set_desc(z, 7, 0xFFFF, 255, 0)
    p, _, _ = z.translate(7, 0x00FF)
    check('top of physical space', p == 0xFFFFFF, hex(p))


def test_limit_ranges():
    # [S] normal segment: legal offsets 0..256N+255
    z = fresh()
    set_desc(z, 2, 0x0100, 0, 0)          # N=0: one 256-byte block
    _, fl, _ = z.translate(2, 0x00FF)
    check('N=0 last legal offset ok', fl == 0, hex(fl))
    _, fl, sup = z.translate(2, 0x0100)
    check('N=0 one past legal -> SLV', fl == V_SLV, hex(fl))
    check('SLV suppresses', sup, 'no suppress')
    cmd_write(z, 0x11, 0)                   # VTR is device-global [S]
    set_desc(z, 3, 0x0100, 255, 0)        # N=255: full 64K
    _, fl, _ = z.translate(3, 0xFFFF)
    check('N=255 offset FFFF ok', fl == 0, hex(fl))
    # [S] DIRW: legal 256N..65535
    set_desc(z, 4, 0x0100, 1, A_DIRW)     # stack: 0x100..0xFFFF
    _, fl, _ = z.translate(4, 0x0100)
    check('DIRW lowest legal ok', fl == 0, hex(fl))
    _, fl, _ = z.translate(4, 0x00FF)
    check('DIRW below legal -> SLV', fl == V_SLV, hex(fl))
    _, fl, _ = z.translate(4, 0xFFFF)
    check('DIRW top legal ok', fl == 0, hex(fl))


def test_attribute_matrix():
    # [S] each protection attribute x access type
    z = fresh()
    set_desc(z, 1, 0x0000, 255, A_RD)
    _, fl, sup = z.translate(1, 0x0000, is_write=True)
    check('RD write -> RDV + suppress', fl == V_RDV and sup, hex(fl))
    _, fl, _ = z.translate(1, 0x0000)
    check('RD read ok', fl == 0, hex(fl))

    z = fresh()
    set_desc(z, 1, 0, 255, A_SYS)
    _, fl, _ = z.translate(1, 0, ns_normal=True)
    check('SYS normal access -> SYSV', fl == V_SYSV, hex(fl))
    _, fl, _ = z.translate(1, 0)
    check('SYS system access ok', fl == 0, hex(fl))

    z = fresh()
    set_desc(z, 1, 0, 255, A_CPUI)
    _, fl, _ = z.translate(1, 0)
    check('CPUI CPU access -> CPUIV', fl == V_CPUIV, hex(fl))
    _, fl, sup = z.translate(1, 0, is_dma=True)
    check('CPUI DMA access ok, no suppress', fl == 0 and not sup,
          hex(fl))

    z = fresh()
    set_desc(z, 1, 0, 255, A_DMAI)
    _, fl, sup = z.translate(1, 0, is_dma=True)
    check('DMAI DMA -> suppress only, no VTR', sup and fl == 0 and
          z.vtr == 0, 'vtr %02x' % z.vtr)
    _, fl, _ = z.translate(1, 0)
    check('DMAI CPU access ok', fl == 0, hex(fl))

    z = fresh()
    set_desc(z, 1, 0, 255, A_EXC)
    _, fl, _ = z.translate(1, 0x0000)
    check('EXC data access -> EXCV', fl == V_EXCV, hex(fl))
    _, fl, _ = z.translate(1, 0x0000, is_fetch_or_rel=True)
    check('EXC fetch access ok', fl == 0, hex(fl))
    _, fl, _ = z.translate(1, 0x0000, is_fetch_or_rel=True, is_write=True)
    # [C] fetch/relative cycles are treated as legal regardless of the
    # R/W line: real fetch and relative-mode cycles are never writes.
    check('EXC fetch/rel cycle legal regardless of R/W [C]',
          fl == 0, hex(fl))


def test_ref_chg_bookkeeping():
    # [S] REF on any clean access, CHG on clean writes; violations and
    # pass-through do not touch them. [C] warnings still count (the
    # write proceeds).
    z = fresh()
    set_desc(z, 1, 0, 255, 0)
    z.translate(1, 0x10)
    check('REF set on read', z.desc[1][2] & A_REF, hex(z.desc[1][2]))
    check('CHG clear after read', not z.desc[1][2] & A_CHG,
          hex(z.desc[1][2]))
    z.translate(1, 0x10, is_write=True)
    check('CHG set on write', z.desc[1][2] & A_CHG, hex(z.desc[1][2]))
    z = fresh()
    set_desc(z, 1, 0, 255, A_RD)
    z.translate(1, 0, is_write=True)          # violation
    check('violation sets no REF', not z.desc[1][2] & A_REF,
          hex(z.desc[1][2]))
    z = fresh()
    set_desc(z, 1, 0x0100, 1, A_DIRW)
    cmd_write(z, 0x11, 0)                    # clean VTR
    z.translate(1, 0x100, is_write=True)     # warning write (N=1)
    check('warning write still sets REF/CHG [C]',
          z.desc[1][2] & A_REF and z.desc[1][2] & A_CHG,
          hex(z.desc[1][2]))


def test_passthrough_and_gating():
    # [S] TRNS=0: segment number zero-extended, no checks, no REF/CHG
    z = Z8010()
    cmd_write(z, 0x00, M_MSEN)               # enabled, not translating
    set_desc(z, 1, 0xBEEF, 0, A_RD | A_SYS)
    p, fl, sup = z.translate(1, 0x1234, ns_normal=True, is_write=True)
    check('pass-through address', p == 0x11234, hex(p))
    check('pass-through no checks', fl == 0 and not sup, hex(fl))
    check('pass-through no REF', not z.desc[1][2] & A_REF,
          hex(z.desc[1][2]))
    # [S] MSEN=0: MMU off the path entirely
    z = Z8010()
    p, fl, _ = z.translate(2, 0xBEEF)
    check('disabled MMU bypass', p == 0x2BEEF and fl == 0, hex(p))
    # [S] URS gating: SN6 must match
    z = fresh()
    set_desc(z, 1, 0x1000, 255, 0)
    p, _, _ = z.translate(1, 0)
    check('URS=0 translates low half', p == 0x100000, hex(p))
    # slot 65&63 == slot 1: set_desc(z,65,..) OVERWRITES descriptor 1,
    # so translate the low half first [C]
    set_desc(z, 65, 0x2000, 255, 0)
    p, fl, _ = z.translate(65, 0)
    check('URS=0 bypasses high half', p == (65 << 16) and fl == 0,
          hex(p))
    # [S] MST/NMS gating
    z = fresh()
    cmd_write(z, 0x00, M_MSEN | M_TRNS | M_MST)   # NMS=0: system table
    set_desc(z, 1, 0x3000, 255, 0)
    p, _, _ = z.translate(1, 0)
    check('MST/NMS=0 system access translates', p == 0x300000, hex(p))
    p, _, _ = z.translate(1, 0, ns_normal=True)
    check('MST/NMS=0 normal access bypasses', p == 0x10000, hex(p))


# ================================================== status latching

def test_vtr_latching():
    z = fresh()
    set_desc(z, 1, 0, 255, A_RD)
    z.note_instruction(0x0A, 0x1234)
    z.translate(1, 0x0055, is_write=True)
    check('RDV latched', z.vtr & V_RDV, hex(z.vtr))
    check('violation segment latched', z.v_seg == 1, hex(z.v_seg))
    check('violation offset hi latched', z.v_off_hi == 0x00, hex(z.v_off_hi))
    check('instruction segment latched', z.i_seg == 0x0A, hex(z.i_seg))
    check('instruction offset latched', z.i_off_hi == 0x12, hex(z.i_off_hi))
    check('segment trap raised', z.segment_trap, 'no trap')
    # a second violation does NOT re-latch the instruction address [S]
    z.note_instruction(0x0B, 0x9999)
    set_desc(z, 2, 0, 255, A_RD)
    fl = z.translate(2, 0x0011, is_write=True)[1]
    check('second violation latches FAIL', fl & V_FAIL, hex(fl))
    check('instruction latch still first', z.i_seg == 0x0A, hex(z.i_seg))
    # [S] once FAIL is set, no further trap requests
    z.segment_trap = False
    z.translate(2, 0x0012, is_write=True)
    check('FAIL blocks further traps', not z.segment_trap, 'trap raised')
    # [S] VTR reset clears everything and re-arms
    cmd_write(z, 0x11, 0)
    check('VTR reset clears', z.vtr == 0, hex(z.vtr))
    check('VTR reset re-arms trap', not z.segment_trap, 'trap stuck')
    z.translate(2, 0x0012, is_write=True)
    check('trap re-raised after reset', z.segment_trap, 'no trap')
    # individual resets [S]
    z.vtr |= V_SWW | V_FAIL
    cmd_write(z, 0x13, 0)
    check('SWW reset', not z.vtr & V_SWW, hex(z.vtr))
    cmd_write(z, 0x14, 0)
    check('FAIL reset', not z.vtr & V_FAIL, hex(z.vtr))


def test_write_warning_flow():
    # [S] PWW: DIRW write to the lowest 256-byte legal block traps but
    # does not suppress
    z = fresh()
    set_desc(z, 4, 0x0100, 1, A_DIRW)      # legal 0x100..0xFFFF
    p, fl, sup = z.translate(4, 0x0100, is_write=True)
    check('PWW warning flags', fl == V_PWW, hex(fl))
    check('PWW does not suppress', not sup, 'suppressed')
    check('PWW traps', z.segment_trap, 'no trap')
    check('PWW physical still translated', p == 0x010100, hex(p))
    _, fl, _ = z.translate(4, 0x0200, is_write=True)
    check('write above warning block ok', fl == 0, hex(fl))
    # [S] SWW: system-mode warning on a flagged VTR; first SWW traps,
    # subsequent warnings do not
    cmd_write(z, 0x11, 0)
    set_desc(z, 2, 0x0100, 255, A_SYS)    # force a prior SYSV flag
    z.translate(2, 0, ns_normal=True)
    fl = z.translate(4, 0x0100, is_write=True)[1]
    check('SWW on flagged VTR', fl == V_SWW, hex(fl))
    z.segment_trap = False
    fl = z.translate(4, 0x0101, is_write=True)[1]
    check('second warning no trap, no new flag',
          fl == 0 and not z.segment_trap, hex(fl))
    # [S] Normal-mode warning on a flagged VTR -> FAIL
    cmd_write(z, 0x11, 0)
    z.translate(2, 0, ns_normal=True)     # SYSV flag set
    fl = z.translate(4, 0x0100, is_write=True, ns_normal=True)[1]
    check('Normal-mode warning on flagged VTR -> FAIL',
          fl == V_FAIL, hex(fl))


def test_bus_status():
    # [C] layout: bits 2-0 status code, bit3 R/W (1=read), bit4 N/S
    z = fresh()
    set_desc(z, 1, 0, 255, A_RD)
    z.translate(1, 0, is_write=True, status=5)
    check('bus status: code + write + system',
          z.bus_status == 5, hex(z.bus_status))
    cmd_write(z, 0x11, 0)
    # a clean read latches nothing; use a normal-mode access to a
    # system-only segment so a read violation is actually detected
    set_desc(z, 1, 0, 255, A_SYS)
    z.translate(1, 0, is_write=False, ns_normal=True, status=2)
    check('bus status: code + read + normal',
          z.bus_status == 2 | 0x08 | 0x10, hex(z.bus_status))


# ================================================== command interface

def test_command_interface():
    z = fresh()
    # control registers [S]
    cmd_write(z, 0x00, 0xC5)
    check('mode readback', cmd_read(z, 0x00) == 0xC5,
          hex(cmd_read(z, 0x00)))
    cmd_write(z, 0x01, 0x33)
    check('SAR is 6 bits', cmd_read(z, 0x01) == 0x33 & 63,
          hex(cmd_read(z, 0x01)))
    cmd_write(z, 0x20, 3)
    check('DSC readback', cmd_read(z, 0x20) == 3, hex(cmd_read(z, 0x20)))
    # base field via DSC selector [S: 0=BAH, 1=BAL]
    cmd_write(z, 0x01, 7)
    cmd_write(z, 0x20, 0)
    cmd_write(z, 0x08, 0x12)
    cmd_write(z, 0x20, 1)
    cmd_write(z, 0x08, 0x34)
    check('base via DSC', z.desc[7][0] == 0x1234, hex(z.desc[7][0]))
    cmd_write(z, 0x20, 0)
    check('BAH read', cmd_read(z, 0x08) == 0x12, hex(cmd_read(z, 0x08)))
    # whole descriptor walk [S: base, limit, attr order; DSC advance C]
    cmd_write(z, 0x01, 9)
    cmd_write(z, 0x20, 0)
    cmd_write(z, 0x0B, 0xAA)
    cmd_write(z, 0x0B, 0xBB)
    cmd_write(z, 0x0B, 3)
    cmd_write(z, 0x0B, 0xC7)
    check('descriptor walk stored',
          z.desc[9] == [0xAABB, 3, 0xC7], repr(z.desc[9]))
    cmd_write(z, 0x20, 0)
    check('descriptor walk reads back',
          [cmd_read(z, 0x0B) for _ in range(4)] == [0xAA, 0xBB, 3, 0xC7],
          'walk mismatch')
    # SAR auto-increment [S]
    cmd_write(z, 0x01, 0)
    cmd_write(z, 0x0D, 0x11)               # limit + inc
    cmd_write(z, 0x0D, 0x22)
    check('auto-inc wrote descriptors 0 and 1',
          z.desc[0][1] == 0x11 and z.desc[1][1] == 0x22,
          repr((z.desc[0][1], z.desc[1][1])))
    check('SAR advanced twice', cmd_read(z, 0x01) == 2,
          hex(cmd_read(z, 0x01)))
    # SAR wraps at 64 [C]
    cmd_write(z, 0x01, 63)
    cmd_write(z, 0x0D, 9)
    check('SAR wraps to 0', cmd_read(z, 0x01) == 0, hex(cmd_read(z, 0x01)))
    # block load: whole-descriptor auto-inc (0x0F) fills 4 descriptors,
    # 4 byte accesses each, SAR advancing only at each field end [S]
    z = fresh()
    cmd_write(z, 0x01, 12)
    for base, lim in ((0x0100, 4), (0x0200, 8), (0x0300, 1), (0x0400, 2)):
        cmd_write(z, 0x20, 0)
        cmd_write(z, 0x0F, base >> 8)
        cmd_write(z, 0x0F, base & 0xFF)
        cmd_write(z, 0x0F, lim)
        cmd_write(z, 0x0F, A_REF)
    check('block load via auto-inc',
          [z.desc[12 + i] for i in range(4)] ==
          [[0x0100, 4, A_REF], [0x0200, 8, A_REF],
           [0x0300, 1, A_REF], [0x0400, 2, A_REF]],
          repr([z.desc[12 + i] for i in range(4)]))
    # set-all commands [S]
    z = fresh()
    cmd_write(z, 0x15, 0)
    check('set all CPUI', all(d[2] & A_CPUI for d in z.desc), 'not all')
    cmd_write(z, 0x16, 0)
    check('set all DMAI', all(d[2] & A_DMAI for d in z.desc), 'not all')
    # write-only commands reject reads [C]
    try:
        cmd_read(z, 0x11)
        check('write-only command read rejected', False, 'no error')
    except Z8010CommandError:
        check('write-only command read rejected', True, '')


def test_unknown_command():
    z = fresh()
    try:
        cmd_write(z, 0x99, 0)
        check('unknown command visible error', False, 'no error')
    except Z8010CommandError:
        check('unknown command visible error', True, '')


# ================================================== run

def main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith('test_') and callable(v)]
    for fn in tests:
        try:
            fn()
        except Exception as e:                              # noqa
            global _FAIL
            _FAIL += 1
            print('CRASH in %s:' % fn.__name__, e)
            _FAILS.append(fn.__name__)
    print('z8010 conformance suite  pass: %d   fail: %d'
          % (_PASS, _FAIL))
    if _FAILS:
        print('failed:', ', '.join(_FAILS[:20]))
    sys.exit(1 if _FAIL else 0)


if __name__ == '__main__':
    main()
