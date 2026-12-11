#!/usr/bin/env python3
"""Login/shell suite (milestone 5c) — THE 5c GATE.

Gate (docs/02 §5c): "login: prompt, shell session". Boots the real
Coherent Vol 1 system with the boot EPROMs and the PDMAC disk
images attached (hd AND floppy both = Vol1.Hi.Res per the rootdev
fix, docs/07 §15.6), then drives the whole interactive flow with
authentic binaries and authentic keyboard hardware:

1. Boot: ROM diagnostics pass (Tier-2 CIO passes the U78 register
   test), the ROM chain-loads Coherent, init runs /etc/rc, its
   /etc/load kv step fails EBUSY and init drops into a SINGLE-USER
   ROOT SHELL on the console — 'load: kv: device busy' + '# '
   [C: docs/07 §15.7; write(4) syscalls, char in regs[12]].
2. Start getty: typing '/etc/getty' + Enter (CIO1 Port-A VI,
   scan codes from the kernel's ktab, docs/07 §15.7) fork/execs
   getty, which prints 'Coherent login: ' — asserted positively by
   the literal becoming resident in physical RAM when getty's
   first write(2) pages it in [C: RAM search at the login wait].
3. Login: typing 'root' + Enter runs the getty → login → shell
   chain (/etc/passwd root has an empty password [C: image, inode
   94]) and the post-login shell prompt '# ' arrives as
   single-char write(4) syscalls [C: regs[12] = '#', ' '].
4. Shift, key release and Backspace (handover item 8): typing
   'echo Ab<BS>Cd | cat' (capitals and '|' as left-Shift make/key/
   break, Backspace = scan code 0x0E, the Shift release through CIO
   PCDATA bit 2 [C: kernel ktab + Port A ISR, docs/07 §15.7]) must
   print 'ACd' through the pipe, and 'echo Hi>/tmp/kb && cat /tmp/kb'
   must read 'Hi' back through '>' and '&&'.

Console observation (6-prep-b): the kernel console renders to video
in its own font, which the hires renderer now decodes — a second
chargen (c900/video/hires.py load_kernel_font/kernel_text, the
85x32/12-px geometry and word>>4 font law of docs/07 §18) reads the
kernel's screen directly, so the assertions below check the decoded
BITMAP as well as the syscall taps. The suite still taps user-mode
SC traps by wrapping the CPU's _deliver_trap (called with no args at
the step boundary; the wrapper accepts *args). write(4) chars sit
in regs[12] for the tty drivers' single-char writes; block writes
are NOT captured that way (ABI still unresolved, docs/07 §15.7) —
which is why the login prompt is asserted BOTH from the decoded
screen and via the RAM literal. The trap wrapper must not call MMU
translate()/_xlate speculatively: it has side effects (REF/CHG bits,
sticky segment traps) and silently diverges the boot [C: docs/07
§15.7].

Slow: one full machine boot (~9M steps) plus the typed lines.
Skipped when the boot ROM dumps or the disk image are absent
(ROMs are not committed; see docs/07 §1). Stdlib only, house
conventions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.machine import make_machine
from c900.keyboard import text_events

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = os.path.join(HERE, '..', 'assets', 'roms')
ROM_LO = os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')
ROM_HI = os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')
IMAGE = os.path.join(HERE, '..', 'assets',
                     'Coherent.0.7.3.Vol1.Hi.Res.bin')
HAVE_ASSETS = (os.path.exists(ROM_LO) and os.path.exists(ROM_HI)
               and os.path.exists(IMAGE))

# Empirically pinned facts [C: docs/07 §15.7 and this session]
KERNEL_PARK_PC = 0x300fc2     # kernel idle HALT (logical)
PARK_STABLE = 300_000         # pc-samples unchanged → parked
BOOT_STEPS = 17_000_000       # generous cap (parks ~8.7M)
SETTLE_STEPS = 100_000        # after key consumption, before the
                              # next key: the kernel's keyboard ISR
                              # clears PACS IP again AFTER consuming
                              # the key; injecting into that window
                              # gets the new IP wiped [C: observed]
CONSUME_STEPS = 600_000       # cap waiting for one key to be read
PHASE_STEPS = 6_000_000       # settle after a typed line

# typed lines as keyboard scan codes (kernel ktab, docs/07 §15.7)
# [C: live echo — '/'=0x35, 'e'=0x12, 't'=0x14, 'c'=0x2e,
#  'g'=0x22, 'y'=0x15, 'r'=0x13, 'o'=0x18, Enter=0x1c]
GETTY_LINE = [0x35, 0x12, 0x14, 0x2e, 0x35, 0x22, 0x12, 0x14,
              0x14, 0x15, 0x1c]           # "/etc/getty" + Enter
ROOT_LINE = [0x13, 0x18, 0x18, 0x14, 0x1c]  # "root" + Enter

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


def boot_to_shell(cpu, board):
    """Run until the kernel parks in its idle HALT."""
    last, same = None, 0
    for _ in range(BOOT_STEPS):
        board.step()
        if cpu.pc == last:
            same += 1
        else:
            last, same = cpu.pc, 0
        if same > PARK_STABLE and cpu.step_count > 3_000_000:
            break


def type_scan_codes(cpu, board, codes):
    """Inject raw scan codes the way the kernel's kb driver takes
    them: latch the key, mark it ready and raise the PACS IP; wait
    for the ISR to consume it (the PADATA read clears ready+IP),
    then settle so the ISR's PACS acknowledge cannot wipe the NEXT
    key's interrupt-pending bit [C: observed key loss without the
    settle]."""
    kb = board.keyboard
    for code in codes:
        kb._latched = code
        kb._ready = True
        kb.regs[8] |= 0x20           # REG_PACS IP
        for _ in range(CONSUME_STEPS):
            board.step()
            if not kb._ready:
                break
        for _ in range(SETTLE_STEPS):
            board.step()


def type_events(cpu, board, events):
    """Inject key events (make = press, break = release) with the
    same consume + settle pacing as type_scan_codes."""
    kb = board.keyboard
    for code, is_break in events:
        (kb.release if is_break else kb.press)(chr(code))
        for _ in range(CONSUME_STEPS):
            board.step()
            if not kb._ready:
                break
        for _ in range(SETTLE_STEPS):
            board.step()


def test_login_shell():
    """The 5c gate: login prompt and a shell session."""
    if not HAVE_ASSETS:
        skip('login/shell gate')
        return
    cpu, bus, board = make_machine(
        config='hires', boot_roms=(ROM_LO, ROM_HI),
        hd_image=IMAGE, floppy_image=IMAGE)

    # ---- tap user-mode write(4) syscalls (the console text) ----
    console = bytearray()
    orig_dt = type(cpu)._deliver_trap

    def dt(self, *args, **kwargs):
        try:
            if (self.trap_req == 3 and not self.sys_mode()
                    and ((self.trap_op_word or 0) & 0xFF) == 4):
                console.append(self.regs[12] & 0xFF)
        except Exception:                       # noqa: BLE001
            pass
        return orig_dt(self, *args, **kwargs)
    type(cpu)._deliver_trap = dt

    # ---------------- phase 1: boot to the single-user shell ----
    boot_to_shell(cpu, board)
    check('kernel parks in the idle HALT (pc 0x300fc2)',
          cpu.pc == KERNEL_PARK_PC, 'pc=%06x' % cpu.pc)
    text = bytes(console)
    check("init's kv load failure prints 'load: kv: device busy'",
          b'load: kv: device busy' in text, repr(text[-80:]))
    check('single-user root shell prompt "# "',
          text.endswith(b'# '), repr(text[-80:]))

    # ---- 6-prep-b: the kernel font and the decoded screen ------
    font_base = board.video.load_kernel_font(bytes(cpu.mem))
    check('kernel font table located in RAM by signature scan',
          font_base is not None, 'font table not found in RAM')
    screen = board.video.kernel_text()
    nonblank = [i for i, l in enumerate(screen) if l.strip()]
    check("the decoded SCREEN shows the '# ' shell prompt (only the"
          ' last console row non-blank)',
          nonblank == [31] and screen[31].lstrip().startswith('#'),
          repr([screen[i] for i in nonblank]))

    # ---------------- phase 2: start getty on the console -------
    n0 = len(console)
    type_scan_codes(cpu, board, GETTY_LINE)
    for _ in range(PHASE_STEPS):
        board.step()
    mem = bytes(cpu.mem)
    found = mem.find(b'Coherent login: ')
    check("getty prints the login prompt ('Coherent login: ' "
          'literal resident in RAM)',
          found >= 0, 'literal not found in physical RAM')
    check('shell found and ran /etc/getty (no "Can\'t find")',
          b"Can't find" not in bytes(console)[n0:],
          repr(bytes(console)[n0:]))
    screen = board.video.kernel_text()
    joined = '\n'.join(screen)
    check("'Coherent login: ' decoded from the SCREEN bitmap "
          '(kernel font, docs/07 §18)',
          'Coherent login: ' in joined,
          repr([l.rstrip() for l in screen if l.strip()]))
    check("typed line '/etc/getty' echoed on the SCREEN",
          '/etc/getty' in joined,
          repr([l.rstrip() for l in screen if l.strip()]))

    # ---------------- phase 3: log in as root --------------------
    n0 = len(console)
    type_scan_codes(cpu, board, ROOT_LINE)
    for _ in range(PHASE_STEPS):
        board.step()
    text2 = bytes(console)[n0:]
    check("post-login shell prompt '# ' via write(4) syscalls",
          text2.endswith(b'# '), repr(text2))
    check('login/shell chain ran (no "Can\'t find" error)',
          b"Can't find" not in text2, repr(text2))
    screen = board.video.kernel_text()
    joined = '\n'.join(screen)
    check("'Coherent login: root' decoded from the SCREEN bitmap",
          'Coherent login: root' in joined,
          repr([l.rstrip() for l in screen if l.strip()]))
    check("post-login shell prompt '#' on the last SCREEN row",
          screen[31].lstrip().startswith('#'),
          repr(screen[31].rstrip()))

    # ---------------- phase 4: Shift, release, Backspace, | > & ---
    type_events(cpu, board, text_events('echo Ab\bCd | cat\r'))
    for _ in range(PHASE_STEPS):
        board.step()
    rows = [l.strip() for l in board.video.kernel_text()]
    check("shifted line typed: '# echo ACd | cat' on the SCREEN "
          '(capitals, Shift release, Backspace, |)',
          '# echo ACd | cat' in rows,
          repr([r for r in rows if r]))
    check("pipe output 'ACd' on its own SCREEN row",
          'ACd' in rows, repr([r for r in rows if r]))
    type_events(cpu, board, text_events('echo Hi>/tmp/kb && cat /tmp/kb\r'))
    for _ in range(PHASE_STEPS):
        board.step()
    rows = [l.strip() for l in board.video.kernel_text()]
    check("'# echo Hi>/tmp/kb && cat /tmp/kb' typed on the SCREEN",
          '# echo Hi>/tmp/kb && cat /tmp/kb' in rows,
          repr([r for r in rows if r]))
    check("redirected file read back: 'Hi' on its own SCREEN row",
          'Hi' in rows, repr([r for r in rows if r]))


def main():
    test_login_shell()
    print('login-shell (5c):  pass: %d   fail: %d   skip: %d'
          % (PASS, FAIL, SKIPPED))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
