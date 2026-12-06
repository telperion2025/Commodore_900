#!/usr/bin/env python3
"""Aux Z8030 SCC suite (milestone 7a-2).

Validates the terminal-mux serial chips: the SccConsole model with a
configurable port-block base (the same AD4:AD1 register / AD5
channel decode as the main console SCC), the machine wiring (Aux1
0x0300 + Aux2 0x0380 on the hires/server configs, + Aux3 0x0600 +
Aux4 0x0680 on lores per the Hughes spec; blocks containing the MMU
SIO port-lows attached AROUND them), and — real-ROM-gated — the
kernel's one-shot Aux init sequence landing verbatim in our
register files [C: 7a-1 boot census, docs/07 §21].

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.serial import SccConsole, CH_A, CH_B
from c900.mmu.z8010 import Z8010CommandError
from c900.machine import make_machine

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = os.path.join(HERE, '..', 'assets', 'roms')
ROM_LO = os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')
ROM_HI = os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')
IMAGE = os.path.join(HERE, '..', 'assets',
                     'Coherent.0.7.3.Vol1.Hi.Res.bin')
HAVE_ASSETS = (os.path.exists(ROM_LO) and os.path.exists(ROM_HI)
               and os.path.exists(IMAGE))

PASS = FAIL = SKIPPED = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


def skip(name):
    global SKIPPED
    SKIPPED += 1
    print('SKIP: %s (boot ROMs or Coherent image not in assets/)'
          % name)


def test_register_law():
    """The Aux decode law: chan = AD5, reg = AD4:AD1, per block
    base [C — kernel Aux init writes, docs/07 §21]."""
    try:
        SccConsole(base=0x0301)
        check('misaligned base rejected', False)
    except ValueError:
        check('misaligned base rejected', True)
    aux = SccConsole(base=0x0300)
    aux.write(2, 0x0309, 0x4C)            # chB WR4
    check('chB WR4 write lands (port 0x0309)',
          aux.ch[CH_B].wr[4] == 0x4C)
    aux.write(2, 0x0329, 0x5A)            # chA WR4
    check('chA WR4 write lands (port 0x0329)',
          aux.ch[CH_A].wr[4] == 0x5A)
    check('channels are independent',
          aux.ch[CH_B].wr[4] == 0x4C and aux.ch[CH_A].wr[4] == 0x5A)
    check('WR4 reads back through the port',
          aux.read(2, 0x0309) == 0x4C)
    check('outside the block reads 0 (Aux2 block)',
          aux.read(2, 0x0389) == 0x00)
    aux.write(2, 0x0305, 0x20)            # WR2 vector, chB port
    check('WR2 mirrors to channel A', aux.ch[CH_A].wr[2] == 0x20)
    aux.write(2, 0x0313, 0xC1)            # WR9, chB port
    check('WR9 mirrors to channel A', aux.ch[CH_A].wr[9] == 0xC1)
    # Rx injection: RR0 bit 0, RR8 data-out clears
    aux.send('x')
    check('RR0 shows a waiting char (0x0301)',
          aux.read(2, 0x0301) & 0x01 != 0)
    check('RR8 returns the char (0x0311)',
          aux.read(2, 0x0311) == ord('x'))
    check('RR8 read consumed the char',
          aux.read(2, 0x0301) & 0x01 == 0)
    # interrupt model: the kernel's init leaves WR9 MIE clear
    aux.send('y')
    check('no ChB Rx interrupt with WR9 MIE clear',
          aux.rxb_int() is False)


def test_machine_wiring():
    """Attach law per config [S — Hughes §3.12 for Aux3/4;
    C — the kernel programs Aux1/Aux2 on every boot]."""
    for config, expect in (('server', (0x0300, 0x0380)),
                           ('hires', (0x0300, 0x0380)),
                           ('lores', (0x0300, 0x0380,
                                      0x0600, 0x0680))):
        cpu, bus, board = make_machine(config=config)
        got = tuple(a.base for a in board.aux_sccs)
        check('%s config attaches the expected Aux chips'
              % config, got == expect, repr(got))
    # bus routing: an Aux write through the bus lands in the chip
    cpu, bus, board = make_machine(config='server')
    bus.write_io(2, 0x0309, 0x4C)
    check('bus write at 0x0309 lands in Aux1 WR4',
          board.aux_sccs[0].ch[CH_B].wr[4] == 0x4C)
    bus.write_io(2, 0x0109, 0x77)
    check('main SCC block unchanged by the Aux write',
          board.scc_console.ch[CH_B].wr[4] == 0x77
          and board.aux_sccs[0].ch[CH_B].wr[4] == 0x4C)
    # the MMU SIO port-lows inside an Aux block still reach the MMU
    # (0x03FC = (cmd 03)<<8 | 0xFC; cmd 03 is read-only, so a
    # SPECIAL-I/O write (mode 1) must raise the MMU's own error —
    # not be swallowed by Aux2)
    try:
        bus.write_io(1, 0x03FC, 0x00)
        check('0x03FC routes to the MMU (raises)', False)
    except Z8010CommandError:
        check('0x03FC routes to the MMU (raises)', True)
    # and a standard-I/O cycle to it must never reach Aux2 either
    try:
        bus.write_io(2, 0x03FC, 0x00)
        check('standard I/O to 0x03FC raises (MMU claim)', False)
    except Exception as e:                       # noqa: BLE001
        check('standard I/O to 0x03FC raises (MMU claim)',
              'Special I/O' in str(e), str(e))
    check('Aux2 untouched by the 0x03FC write',
          board.aux_sccs[1].ch[CH_B].wr[4] == 0x00)


def test_aux_boot_gate():
    """Real-ROM gate (7a): boot the SERVER config — the milestone-7
    target: no video card at all — and assert Coherent boots to the
    single-user shell AND programs the Aux chips with the census
    init sequence [C: docs/07 §21]."""
    if not HAVE_ASSETS:
        skip('Aux boot gate (server config)')
        return
    cpu, bus, board = make_machine(
        config='server', boot_roms=(ROM_LO, ROM_HI),
        hd_image=IMAGE, floppy_image=IMAGE)
    console = bytearray()
    orig_dt = type(cpu)._deliver_trap

    def dt(self, *args, **kwargs):
        try:
            if (self.trap_req == 3 and not self.sys_mode()
                    and ((self.trap_op_word or 0) & 0xFF) == 4):
                console.append(self.regs[12] & 0xFF)
        except Exception:                          # noqa: BLE001
            pass
        return orig_dt(self, *args, **kwargs)
    type(cpu)._deliver_trap = dt

    last, same = None, 0
    for _ in range(17_000_000):
        board.step()
        if cpu.pc == last:
            same += 1
        else:
            last, same = cpu.pc, 0
        if same > 300_000 and cpu.step_count > 3_000_000:
            break
    check('server config boots Coherent to the idle park',
          cpu.pc == 0x300fc2, 'pc=%06x' % cpu.pc)
    text = bytes(console)
    check("init's kv failure prints on the server console too",
          b'load: kv: device busy' in text, repr(text[-80:]))
    check('server single-user shell prompt "# "',
          text.endswith(b'# '), repr(text[-80:]))

    aux1, aux2 = board.aux_sccs
    body = {3: 0xC1, 4: 0x4C, 5: 0x68, 10: 0x00, 11: 0x56,
            12: 0x11, 13: 0x00, 14: 0x03, 15: 0x00}
    for chip, vec in ((aux1, 0x20), (aux2, 0x30)):
        for chan in (CH_B, CH_A):
            ok = all(chip.ch[chan].wr[r] == v
                     for r, v in body.items())
            check('census init body lands verbatim (%s ch%s)'
                  % ('Aux1' if chip is aux1 else 'Aux2',
                     'B' if chan == CH_B else 'A'), ok,
                  repr([hex(chip.ch[chan].wr[r])
                        for r in sorted(body)]))
        check('vector WR2 = 0x%02x (%s)' % (vec, 'Aux1'
              if chip is aux1 else 'Aux2'),
              chip.ch[CH_B].wr[2] == vec and
              chip.ch[CH_A].wr[2] == vec)
        check('WR9 = 0xc1 reset (%s)' % ('Aux1' if chip is aux1
              else 'Aux2'), chip.ch[CH_B].wr[9] == 0xC1)
    check('no Rx character ever arrives (census: zero reads)',
          all(not c.ch[ch].rx_avail for c in (aux1, aux2)
              for ch in (CH_B, CH_A)))


def main():
    test_register_law()
    test_machine_wiring()
    test_aux_boot_gate()
    print('\ntest_aux_scc: %d pass, %d fail, %d skipped'
          % (PASS, FAIL, SKIPPED))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
