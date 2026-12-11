#!/usr/bin/env python3
"""Z8036 CIO + SCC suite (milestone 5c, Tier 2/3 rewrite).

Validates the Tier 2 CIO model (c900/cio.py): the register-file and
reset-latch contract that makes the boot ROM's "CIO1 (U78)
register test" pass against a live file (every register except the
MICR reads 0x00 until software writes the MICR with bit 0 clear),
the CIO1 keyboard channel the Coherent kernel's kb driver services
from the Port A interrupt (PACS at port 0x0011, key data PADATA at
0x001B, aux status PCDATA at 0x001F), the CT3 counter-timer's
command/status semantics, and the CIO2 block placement around the
Z8010 MMU SIO port-lows 0xF8/0xFC.

Also validates the Tier 3 SCC (c900/serial.py): RR0 idle status,
the WR0 register-pointer (Point High) semantics, WR2/RR2 vector
readback and the channel-B Rx vector modification, transmit
capture on WR8, and the harness send()/RR8 receive path.

The machine-level gate boots the real EPROMs and asserts the
ROM's own CIO1/CIO2/SCC register tests report OK; it is skipped
when the boot ROM dumps are absent (they are not committed; see
docs/07 §1).

Stdlib only, house conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.cio import (Z8036CIO, CIO2_RANGES, KBD_STATUS, KBD_DATA,
                      KBD_AUX, REG_MICR, REG_PAIV, REG_PACS,
                      REG_CSC, REG_PADATA, REG_TC_MSB, REG_TC_LSB,
                      MICR_MIE, CS_IUS, CS_IE, CS_IP, CS_GCB,
                      CS_TCB, AUX_ACCEPT, AUX_BREAK)
from c900.keyboard import (key_events, text_events, SC_LSHIFT,
                           SC_BACKSPACE, SC_CTRL)
from c900.serial import (SccConsole, SCC_STATUS, SCC_DATA,
                         RR0_IDLE, RX_READY, TX_EMPTY, SCC_BASE)

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = os.path.join(HERE, '..', 'assets', 'roms')
ROM_LO = os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')
ROM_HI = os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')
HAVE_ROMS = os.path.exists(ROM_LO) and os.path.exists(ROM_HI)

PASS = FAIL = SKIPPED = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


def skip(label):
    global SKIPPED
    SKIPPED += 1
    print('SKIP: %s (boot ROMs not in assets/roms/)' % label)


def test_register_file_and_reset_latch():
    """Tier 2: a real register file behind the reset latch."""
    c = Z8036CIO(name='C2', keyboard=False)
    check('fresh chip is in reset', c.in_reset is True)
    check('MICR reads back while in reset',
          c.read(0, 0x0001) == 0x00)     # reg 0: not latched
    c.write(0, 0x0013, 0xA5)             # reg 9: plain register
    check('non-MICR reads 0x00 while in reset',
          c.read(0, 0x0013) == 0x00)
    c.write(0, 0x0001, 0x81)             # MICR: MIE + reset bit set
    check('MICR write with bit0 set holds reset',
          c.in_reset is True)
    c.write(0, 0x0001, 0x80)             # MICR bit0 clear: leave
    check('MICR write with bit0 clear leaves reset',
          c.in_reset is False)
    c.write(0, 0x0013, 0xA5)
    check('register write stores and reads back',
          c.read(0, 0x0013) == 0xA5)
    c.write(0, 0x0005, 0x08)             # reg 2: PAIV
    check('PAIV stores and reads back (vector 8)',
          c.read(0, 0x0005) == 0x08
          and c.regs[REG_PAIV] == 0x08)
    c.write(0, 0x0035, 0x27)             # reg 0x1A: TC msb
    c.write(0, 0x0037, 0x10)             # reg 0x1B: TC lsb
    check('CT3 time constant stores',
          c.regs[REG_TC_MSB] == 0x27 and c.regs[REG_TC_LSB] == 0x10)


def test_keyboard_channel():
    """kb driver protocol: PACS at 0x11, key at 0x1B, aux 0x1F.

    press() latches the key AND raises the PACS interrupt-pending
    bit (the kernel services Port A from the interrupt); reading
    PADATA returns the key and consumes it (clears ready + IP);
    reading PCDATA reports accept status while a key is latched."""
    k = Z8036CIO(name='C1', keyboard=True)
    k.write(0, 0x0001, 0x00)             # leave reset
    check('idle PACS reads 0x00', k.read(0, KBD_STATUS) == 0x00)
    k.press('\r')
    check('press raises the PACS IP bit (0x20)',
          k.read(0, KBD_STATUS) == CS_IP)
    check('aux status reports accept while latched',
          k.read(0, KBD_AUX) == AUX_ACCEPT)
    check('PADATA hands the 7-bit key code',
          k.read(0, KBD_DATA) == 0x0D)
    check('reading PADATA consumes the key and clears IP',
          k.read(0, KBD_STATUS) == 0x00)
    check('empty PADATA falls back to register read-back',
          k.read(0, KBD_DATA) == 0x00)
    k.press('~')                          # 0x7E: ROM masks 0x7F
    check('key code masked to 7 bits',
          k.read(0, KBD_DATA) == 0x7E)
    k.press('A')
    check('first queued key hands out at PADATA',
          k.read(0, KBD_DATA) == ord('A'))
    k.press('B')                          # queued after the consume
    check('second key hands out after the first is consumed',
          k.read(0, KBD_DATA) == ord('B'))
    try:
        k2 = Z8036CIO(name='C2', keyboard=False)
        k2.press('x')
        check('press on a keyboard-less CIO raises', False)
    except ValueError:
        check('press on a keyboard-less CIO raises', True)


def test_keyboard_break_and_keymap():
    """Key release (break) and the host-character keymap.

    release() latches code|0x80 and PCDATA bit 2 reads 1 for it,
    0 for a make [C: the kernel's Port A ISR ANDs PCDATA with 0x04
    for its make/break flag, docs/07 §15.7]. The keymap types
    capitals and shifted symbols as left-Shift make, key, left-Shift
    break, and Backspace as scan code 0x0E [C: kernel ktab]."""
    k = Z8036CIO(name='C1', keyboard=True)
    k.write(0, 0x0001, 0x00)             # leave reset
    k.press(chr(SC_LSHIFT))
    check('make: PCDATA bit 2 clear', k.read(0, KBD_AUX) == AUX_ACCEPT)
    check('make: PADATA hands the code',
          k.read(0, KBD_DATA) == SC_LSHIFT)
    k.release(chr(SC_LSHIFT))
    check('break raises the PACS IP bit', k.read(0, KBD_STATUS) == CS_IP)
    check('break: PCDATA bit 2 set (0x04)',
          k.read(0, KBD_AUX) == AUX_BREAK)
    check('break: PADATA hands code|0x80',
          k.read(0, KBD_DATA) == SC_LSHIFT | 0x80)
    check('break consumed: IP clear', k.read(0, KBD_STATUS) == 0x00)
    k.press('a')
    check('a make after a break reads accept on PCDATA',
          k.read(0, KBD_AUX) == AUX_ACCEPT)
    check("'A' types as LShift make, 'a' key, LShift break",
          key_events('A') == [(0x2A, False), (0x1E, False),
                              (0x2A, True)])
    check("'|' is shifted backslash (0x2B)",
          key_events('|') == [(0x2A, False), (0x2B, False),
                              (0x2A, True)])
    check("'>' and '&' are shifted 0x34 and 0x08",
          key_events('>')[1] == (0x34, False)
          and key_events('&')[1] == (0x08, False))
    check('Backspace and DEL both type scan code 0x0E',
          key_events('\b') == [(SC_BACKSPACE, False)]
          and key_events('\x7f') == [(SC_BACKSPACE, False)])
    check("'*' is its own key 0x37, not right Shift 0x36",
          key_events('*') == [(0x37, False)])
    check('Ctrl-C types as Ctrl make, c key, Ctrl break',
          key_events('\x03') == [(SC_CTRL, False), (0x2E, False),
                                  (SC_CTRL, True)])
    try:
        text_events('\u00a3')
        check('an untypeable character raises', False)
    except ValueError:
        check('an untypeable character raises', True)


def test_pacs_command_nibble():
    """PACS writes apply the Z8036 command nibble to the IP/IUS/IE
    bits rather than storing raw (the kernel's acknowledge strobe
    is a 'clear IP' command 0x20)."""
    k = Z8036CIO(name='C1', keyboard=True)
    k.write(0, 0x0011, 0xC0)             # command 6: set IE
    check('command 6 sets the IE bit',
          k.regs[REG_PACS] == CS_IE)
    k.write(0, 0x0011, 0x80)             # command 4: set IP
    check('command 4 sets the IP bit',
          k.regs[REG_PACS] == (CS_IE | CS_IP))
    k.write(0, 0x0011, 0x20)             # command 1: clear IP+IUS
    check('command 1 clears IP and IUS',
          k.regs[REG_PACS] == CS_IE)
    check('PACS strobes are logged in .writes',
          k.writes.get(0x0011) == 0x20)


def test_ct3_counter_timer():
    """CSC command semantics + the tick accumulator -> IP."""
    k = Z8036CIO(name='C1', keyboard=True)
    k.write(0, 0x0001, MICR_MIE)         # leave reset, MIE on
    k.write(0, 0x003D, 0x80)            # mode: continuous
    k.write(0, 0x0019, 0x80)             # command 4: set IP
    check('CSC command 4 sets the CT3 IP',
          k.regs[REG_CSC] & CS_IP)
    k.write(0, 0x0019, 0x20)             # command 1: clear IP
    check('CSC command 1 clears the CT3 IP',
          not (k.regs[REG_CSC] & CS_IP))
    # software trigger (TCB) starts the counter
    k.write(0, 0x0019, 0x02)
    check('TCB software trigger starts the counter',
          k.ct3_running is True)
    # time constant 0x0004 -> period tc>>1 = 2 -> clamped to min
    k.write(0, 0x0035, 0x00)
    k.write(0, 0x0037, 0x04)
    k.tick(2000)                          # >= _TICK_MIN
    check('tick accumulator raises the CSC IP at expiry',
          k.regs[REG_CSC] & CS_IP)
    k.write(0, 0x0019, 0xC0)             # command 6: set CT3 IE
    check('ct3_interrupt reports vector 0 when CTIV is 0',
          k.ct3_interrupt() == 0)


def test_interrupt_model():
    """pa_interrupt gates on PACS IP & IE & MICR MIE."""
    k = Z8036CIO(name='C1', keyboard=True)
    k.write(0, 0x0001, MICR_MIE)
    k.write(0, 0x0005, 0x08)             # PAIV = 8
    k.press('a')
    check('pa_interrupt None without PACS IE',
          k.pa_interrupt() is None)
    k.write(0, 0x0011, 0xC0)             # set IE
    check('pa_interrupt returns the PAIV vector (8)',
          k.pa_interrupt() == 8)
    k.write(0, 0x0011, 0x20)             # clear IP (command 1)
    check('pa_interrupt None once IP is cleared',
          k.pa_interrupt() is None)


def test_cio2_ranges():
    """CIO2 must not shadow the MMU SIO port-lows 0xF8/0xFC."""
    covered = set()
    for lo, hi in CIO2_RANGES:
        covered.update(range(lo, hi + 1))
    check('CIO2 covers 0x0080-0x00F7 and 0x00FD-0x00FF',
          covered == set(range(0x0080, 0x00F8)) | set(range(0x00FD, 0x0100)))
    check('CIO2 leaves the MMU ports 0x00F8/0x00FC unshadowed',
          0x00F8 not in covered and 0x00FC not in covered)


def test_scc_tier3():
    """RR0 idle status, WR0 pointer semantics, vector, Tx/Rx."""
    s = SccConsole()
    check('RR0 reads the idle status 0x6C',
          s.read(0, SCC_STATUS) == RR0_IDLE, hex(s.read(0, SCC_STATUS)))
    check('idle RR0 has no Rx char', not (s.read(0, SCC_STATUS) & RX_READY))
    # WR0 register pointer: low 3 bits select the next access
    s.write(0, SCC_STATUS, 0x02)         # point at WR2
    s.write(0, SCC_STATUS, 0x14)         # the ROM's WR2 vector [C]
    s.write(0, SCC_STATUS, 0x02)         # re-point (a write consumes it)
    check('WR2 vector reads back via RR2 (pointer consumed)',
          s.read(0, SCC_STATUS) == 0x14)
    check('RR2 via port-addressed reg 2 also reads the vector',
          s.read(0, 0x0105) == 0x14)
    # WR0 Point High (command 1) selects the upper register file
    s.write(0, SCC_STATUS, 0x09)         # 0x08|1: point at WR9
    s.write(0, SCC_STATUS, 0x00)
    check('Point High reaches WR9 (read-back)',
          s.ch[0].wr[9] == 0x00)
    # WR8 channel B transmits to the console transcript
    s.write(0, SCC_DATA, ord('A'))
    s.write(0, SCC_DATA, ord('\n'))
    check('channel B WR8 writes are captured',
          s.text().endswith('A\n'))
    check('RR0 keeps idle status after transmit',
          s.read(0, SCC_STATUS) == RR0_IDLE)
    check('RR8 with no injected char reads 0x00',
          s.read(0, SCC_DATA) == 0x00)
    s.send('Z')
    check('RR0 reports the Rx char waiting',
          s.read(0, SCC_STATUS) == (RR0_IDLE | RX_READY))
    check('harness-injected char arrives once at RR8',
          s.read(0, SCC_DATA) == ord('Z')
          and s.read(0, SCC_DATA) == 0x00)


def test_scc_interrupt_model():
    """rxb_int gates on WR9 MIE + a char + WR1 Rx-int bits; the
    vector is modified for the Ch-B Rx source (status-low)."""
    s = SccConsole()
    s.send('x')
    check('rxb_int off without WR9 MIE', s.rxb_int() is False)
    s.write(0, SCC_STATUS, 0x09)         # WR0 Point High: WR9
    s.write(0, SCC_STATUS, 0x08)         # WR9: MIE
    check('rxb_int off without WR1 Rx int bits',
          s.rxb_int() is False)
    s.write(0, SCC_STATUS, 0x01)         # WR0: point at WR1
    s.write(0, SCC_STATUS, 0x10)         # WR1: Rx int on first char
    check('rxb_int pending once MIE + WR1 + char',
          s.rxb_int() is True)
    s.write(0, SCC_STATUS, 0x02)         # WR0: point at WR2
    s.write(0, SCC_STATUS, 0x40)         # vector base 0x40
    v = s.scc_vector()
    check('status-low vector modified for Ch-B Rx (0x44)',
          v == 0x44, hex(v))


def test_machine_wiring():
    """make_machine exposes the CIOs; the bus routes their ports."""
    from c900.machine import make_machine
    cpu, bus, board = make_machine()
    check('board.keyboard is the CIO1 device',
          isinstance(board.keyboard, Z8036CIO) and board.keyboard.keyboard)
    devs = {id(dev) for (lo, hi), dev in bus.devices.items()
            if isinstance(dev, Z8036CIO)}
    check('two Z8036 CIO devices attached (CIO2 spans two ranges)',
          len(devs) == 2)
    hits = [(lo, hi) for (lo, hi), dev in bus.devices.items()
            if dev is board.keyboard]
    check('CIO1 attached at 0x0000-0x007F',
          hits and hits[0] == (0x0000, 0x007F), str(hits))
    ranges = sorted((lo, hi) for (lo, hi), dev in bus.devices.items()
                    if isinstance(dev, Z8036CIO) and not dev.keyboard)
    check('CIO2 attached around the MMU SIO ports',
          ranges == sorted(CIO2_RANGES), str(ranges))
    scc = [dev for (lo, hi), dev in bus.devices.items()
           if isinstance(dev, SccConsole)]
    check('the SCC console is attached at its port block',
          len(scc) >= 1 and scc[0] is board.scc_console
          and bus.devices.get((0x0100, 0x017F)) is board.scc_console)
    # 7a-2: the same-register-law Aux Z8030s ride along, one per
    # documented Aux block (server config: Aux1 + Aux2; Aux2 spans
    # three bus ranges — its block is attached AROUND the MMU SIO
    # port-lows 0x03F8/0x03FC)
    check('Aux Z8030 chips attached on the server config',
          sorted(set(d.base for d in scc)) == [0x100, 0x300, 0x380]
          and [a.base for a in board.aux_sccs] == [0x0300, 0x0380],
          str([hex(d.base) for d in scc]))


def test_real_rom_gate():
    """Boot the real EPROMs (server config): the ROM's own
    register tests must report OK against the live Tier-2 CIO
    register files and the Tier-3 SCC, and the machine must reach
    the kernel's idle park."""
    if not HAVE_ROMS:
        skip('ROM register-test gate')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(boot_roms=(ROM_LO, ROM_HI),
                                   ram_kb=1024)
    last, same = None, 0
    for _ in range(12_000_000):
        board.step()
        if cpu.halt:
            break
        if cpu.pc == last:
            same += 1
        else:
            last, same = cpu.pc, 0
        if same > 300_000 and cpu.step_count > 3_000_000:
            break
    text = board.scc_console.text()
    check('CIO1 (U78) register test: OK', 'CIO1 (U78) register test: OK'
          in text, repr(text[:200]))
    check('CIO2 (U66) register test: OK', 'CIO2 (U66) register test: OK'
          in text)
    check('SCC  (U74) register test: OK', 'SCC  (U74) register test: OK'
          in text)
    check('machine reaches the kernel idle park (pc 0x300fc2)',
          cpu.pc == 0x300fc2, 'pc=%06x' % cpu.pc)


def main():
    test_register_file_and_reset_latch()
    test_keyboard_channel()
    test_keyboard_break_and_keymap()
    test_pacs_command_nibble()
    test_ct3_counter_timer()
    test_interrupt_model()
    test_cio2_ranges()
    test_scc_tier3()
    test_scc_interrupt_model()
    test_machine_wiring()
    test_real_rom_gate()
    print('CIO keyboard suite (5c)  pass: %d   fail: %d   skip: %d'
          % (PASS, FAIL, SKIPPED))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
