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
LOW_IMAGE = os.path.join(HERE, '..', 'assets',
                         'Coherent.0.7.3.Vol1.Low.Res.bin')
HAVE_LOW = HAVE_ASSETS and os.path.exists(LOW_IMAGE)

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


def test_vi_chain():
    """7a-3: the board VI chain polls EVERY SCC in attach order —
    the main console SCC first, then the Aux chips. The 7a-2 code
    kept only one (the last found), which silently dropped the
    console Rx interrupt once the Aux blocks were attached [C —
    7a-3 lores boot census, docs/07 §21]."""
    cpu, bus, board = make_machine(config='hires')
    main_scc = board.scc_console
    aux1 = board.aux_sccs[0]
    seen = []
    orig_rvi = type(cpu).request_vi

    def rvi(self, vec, *args, **kwargs):
        seen.append(vec)
        return orig_rvi(self, vec, *args, **kwargs)
    type(cpu).request_vi = rvi
    try:
        # both chips claim an Rx interrupt: main must win
        for chip, vec in ((main_scc, 0x08), (aux1, 0x30)):
            chip.ch[CH_B].wr[1] = 0x08      # Rx int enable
            chip.ch[CH_B].wr[2] = vec      # WR2 vector
            chip.ch[CH_B].wr[9] = 0x08     # WR9 MIE
            chip.ch[CH_B].rx_avail = True
            chip.ch[CH_B].rx_data = 0x41
        board.step()
        check('main console SCC wins the VI (attach order)',
              seen and seen[-1] == 0x04, repr(seen))
        # main pending cleared -> the Aux chip delivers its vector
        main_scc.ch[CH_B].rx_avail = False
        board.step()
        check('aux chip delivers its VI vector when main is idle',
              seen and seen[-1] == 0x34, repr(seen))
        # MIE clear -> no SCC VI at all
        aux1.ch[CH_B].wr[9] = 0x00
        n = len(seen)
        board.step()
        check('no SCC VI with WR9 MIE clear', len(seen) == n,
              repr(seen))
    finally:
        type(cpu).request_vi = orig_rvi


def test_terminal_login_gate():
    """THE 7a-3 GATE: boot the lores config with the Low.Res image
    (the only disk that reaches MULTI-USER: its /drv/kv driver file
    is real, so init's load succeeds and gettys spawn per /etc/ttys
    on tty50 (serial) and tty80 (video) [C — docs/07 §21]). The gate
    — 'a login from a second emulated terminal' — injects root over
    the SCC serial line through the kernel's line driver and asserts
    the getty -> login -> shell chain completes on that terminal."""
    if not HAVE_LOW:
        skip('terminal login gate (lores multi-user boot)')
        return
    cpu, bus, board = make_machine(
        config='lores', boot_roms=(ROM_LO, ROM_HI),
        hd_image=LOW_IMAGE, floppy_image=LOW_IMAGE)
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

    main_scc = board.scc_console
    prompt = False
    last, same = None, 0
    for _ in range(13_000_000):
        board.step()
        if cpu.pc == last:
            same += 1
        else:
            last, same = cpu.pc, 0
        if same > 300_000 and cpu.step_count > 4_000_000:
            break
        if not prompt and cpu.step_count > 6_000_000:
            prompt = b'Coherent login' in bytes(main_scc.output)
    check('multi-user boot: getty prompt on the serial line',
          prompt, repr(bytes(main_scc.output)[-60:]))
    check('kernel banner precedes the prompt on the serial line',
          bytes(main_scc.output).startswith(
              b'\rCoherent (914K, 10754) Version 0.7.3'),
          repr(bytes(main_scc.output)[:60]))
    w = main_scc.ch[CH_B].wr
    check('getty line Rx interrupts armed (WR1=0x13)', w[1] == 0x13,
          'wr1=%02x' % w[1])
    check('getty line WR9 MIE set', w[9] == 0x09, 'wr9=%02x' % w[9])
    check('getty line WR5=0xea / WR3=0xc1',
          w[5] == 0xEA and w[3] == 0xC1,
          'wr5=%02x wr3=%02x' % (w[5], w[3]))
    screen = board.video.console_text_joined()
    check("the video terminal (tty80) shows its own getty prompt",
          'Coherent login: ' in screen, repr(screen[:120]))
    for chip in board.aux_sccs:
        if chip.base in (0x0300, 0x0380):
            check('aux chip untouched by the multi-user boot '
                  '(WR9=0xc1, no output)',
                  chip.ch[CH_B].wr[9] == 0xC1 and
                  not chip.output, 'wr9=%02x out=%r'
                  % (chip.ch[CH_B].wr[9], bytes(chip.output)))
            break

    # ---- the gate: log in on the second terminal ----
    consumed = True
    for ch in 'root\n':
        main_scc.send(ch)
        for _ in range(2_000_000):
            board.step()
            if not main_scc.ch[CH_B].rx_avail:
                break
        else:
            consumed = False
    check('injected serial chars consumed via the Rx interrupt',
          consumed)
    logged = False
    for _ in range(10_000_000):
        board.step()
        if bytes(main_scc.output).rstrip().endswith(b'#'):
            logged = True
            break
    tx = bytes(main_scc.output)
    check("'Coherent login: root' echoed on the serial line",
          b'Coherent login: root' in tx, repr(tx[-60:]))
    check('login -> shell chain: shell prompt on the serial line',
          logged and tx.rstrip().endswith(b'#'), repr(tx[-40:]))

    # ---- logging out ----
    # Coherent 0.7.3's interactive sh ignores the exit builtin: the
    # manual says exit "does not terminate" an interactive shell [S:
    # Coherent 3.1 manual, exit], and the 0.7.3 /bin/sh code for longjmp
    # code 8 (RUEXITS) only leaves its command loop when not interactive
    # [C: decoded from the Vol1 binary; later MWC sh source adds
    # 'rcode == RUEXITS' to that test]. End-of-file (Ctrl-D, the tty
    # EOF character) is how a user logs out: getty prints a fresh login
    # prompt.
    def send_line(s):
        for ch in s:
            main_scc.send(ch)
            for _ in range(2_000_000):
                board.step()
                if not main_scc.ch[CH_B].rx_avail:
                    break

    logins = bytes(main_scc.output).count(b'Coherent login: ')
    mark = len(main_scc.output)
    send_line('exit\n')
    back = False
    for i in range(6_000_000):
        board.step()
        if i % 1000:
            continue
        tail = bytes(main_scc.output)[mark:]
        if tail.endswith(b'# ') and len(tail) >= 2:
            back = True
            break
    tx = bytes(main_scc.output)
    check('0.7.3 interactive sh: exit leaves the shell running '
          '(prompt back)',
          back and tx.count(b'Coherent login: ') == logins,
          repr(tx[mark:mark + 60]))
    mark = len(main_scc.output)
    send_line('\x04')
    out_ok = False
    for i in range(15_000_000):
        board.step()
        if i % 1000 == 0 and (bytes(main_scc.output)
                              .count(b'Coherent login: ') > logins):
            out_ok = True
            break
    check('Ctrl-D (EOF) logs out: getty prints a fresh login prompt',
          out_ok, repr(bytes(main_scc.output)[mark:mark + 60]))


def main():
    test_register_law()
    test_machine_wiring()
    test_vi_chain()
    test_aux_boot_gate()
    test_terminal_login_gate()
    print('\ntest_aux_scc: %d pass, %d fail, %d skipped'
          % (PASS, FAIL, SKIPPED))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
