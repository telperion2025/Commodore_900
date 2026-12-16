#!/usr/bin/env python3
"""mkcoherent — build a working Coherent floppy image with the emulator.

Runs the C900 emulator headlessly, boots the real Coherent 0.7.3 with
the boot EPROMs, logs in as root, then — following the procedure in
the C900 Release Notes §4 ("Using floppy disks"), but on the hard-disk
channel, because the running root filesystem is the boot floppy (see
HD_DEVICE) — swaps that medium for a fresh blank one, formats it with
the authentic ``/etc/mkfs``, mounts it at ``/f0``, copies a file onto it,
unmounts it, and finally FLUSHES the in-memory medium back to the
image file (the one thing the emulator never did: hdc writes lived
only in RAM; this tool is that missing save path).

Result: a real Coherent filesystem image, built BY Coherent itself,
mountable by any later boot (the emulator, the FPC port, or a real
C900 with a floppy writer).

Usage:
    python3 tools/mkcoherent.py out.img
    python3 tools/mkcoherent.py out.img --verify
    python3 tools/mkcoherent.py out.img --blocks 2300 --src /etc/passwd

Requirements: the boot EPROM dumps (assets/roms/, not committed —
see docs/07 §1) and a Coherent Vol 1 image (committed in assets/).

House conventions: stdlib only; empirically pinned constants carry
[C] tags and point at their evidence; the typing protocol and the
park constants come from the proven 5c login suite
(tests/test_login_shell.py) — if that suite passes, this tool boots.

Slow: one full machine boot (~9M steps) per phase; --verify adds a
second boot that mounts and lists the new image read-verified.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.machine import make_machine
from c900.storage.hdc import HardDiskController

# ---- empirically pinned constants (all [C]; tests/test_login_shell) ----
KERNEL_PARK_PC = 0x300fc2     # kernel idle HALT (logical)
PARK_STABLE = 300_000         # pc-samples unchanged -> parked
BOOT_STEPS = 17_000_000       # generous cap (parks ~8.7M)
SETTLE_STEPS = 100_000        # after key consumption, before next key
CONSUME_STEPS = 600_000       # cap waiting for one key to be read
PHASE_STEPS = 6_000_000       # settle after a typed line
PROMPT_TIMEOUT = 8_000_000    # cap waiting for a prompt/echo
SCREEN_POLL = 100_000         # steps between screen decodes

# C900 keyboard scan codes (kernel ktab, docs/07 §15.7): 0x02-0x0d
# '1234567890-=', 0x10-0x1b 'qwertyuiop[]', 0x1c Enter, 0x1e-0x28
# "asdfghjkl;'", 0x29 backtick, 0x2b backslash, 0x2c-0x35
# 'zxcvbnm,./', 0x37 '*' (0x36 is right Shift; docs/07 §15.7). SPACE: 0x39 [S - PC set-1 position; the
# wide spacebar key; NOT yet live-pinned — the ktab lives in the
# boot ROM, which is not committed, so build_image live-verifies the
# echo of a spaced line on every run before trusting it].
SCAN = {}
for _i, _ch in enumerate('1234567890-='):
    SCAN[_ch] = 0x02 + _i
for _i, _ch in enumerate('qwertyuiop[]'):
    SCAN[_ch] = 0x10 + _i
SCAN['\r'] = 0x1c
for _i, _ch in enumerate("asdfghjkl;'"):
    SCAN[_ch] = 0x1e + _i
SCAN['`'] = 0x29
SCAN['\\'] = 0x2b
for _i, _ch in enumerate('zxcvbnm,./'):
    SCAN[_ch] = 0x2c + _i
SCAN['*'] = 0x37
SCAN[' '] = 0x39

# C900 Release Notes §4: floppy drive 1 is /dev/fd1, filesystem is
# 2300 blocks, mount point /f0. mkfs/mount/umount live in /etc.
FD_DEVICE = '/dev/fd1'
MOUNT_POINT = '/f0'
# The image is built on the HARD-DISK channel, not fd1: the kernel roots
# on the boot floppy (rootdev doctrine), so blanking fd1 mid-session
# feeds zero pages to the shell, which dies in 'Argument too long'
# errors [C: reproduced here; the V3 port's tools/mkcoherent.pas made
# the same move]. The hd channel only carries the boot image as a
# convenience and the kernel never mounts it, so it is safe to blank.
HD_DEVICE = '/dev/hd0'
SEED_NAME = 'success'           # /etc/motd does not exist in 0.7.3


def scan_codes(line):
    """Shell line -> C900 scan codes; newline is the Enter key."""
    codes = []
    for ch in line:
        if ch not in SCAN:
            raise SystemExit('cannot type %r (no ktab entry; the '
                             'typed alphabet is lowercase letters, '
                             'digits and  - = [ ] ; \' ` \\ , . / * '
                             'space)' % ch)
        codes.append(SCAN[ch])
    codes.append(SCAN['\r'])
    return codes


class Session:
    """One headless machine: console tap + keyboard typing."""

    def __init__(self, rom_lo, rom_hi, hd_image, floppy_image,
                 verbose=False):
        cpu, bus, board = make_machine(
            config='hires', boot_roms=(rom_lo, rom_hi),
            hd_image=hd_image, floppy_image=floppy_image)
        self.cpu, self.board = cpu, board
        self.console = bytearray()
        self.verbose = verbose
        self._font = False

        # tap user-mode write(4): console chars sit in regs[12]
        # [C: 5c suite; wrapper accepts *args]
        orig_dt = type(cpu)._deliver_trap

        def dt(self, *args, **kwargs):
            try:
                if (self.trap_req == 3 and not self.sys_mode()
                        and ((self.trap_op_word or 0) & 0xFF) == 4):
                    self_m = session_ref[0]
                    self_m.console.append(self.regs[12] & 0xFF)
            except Exception:                       # noqa: BLE001
                pass
            return orig_dt(self, *args, **kwargs)

        type(cpu)._deliver_trap = dt
        session_ref = [self]

        # the PDMAC card (floppy medium lives on board.bus)
        self.hdc = None
        for dev in board.bus.devices.values():
            if isinstance(dev, HardDiskController):
                self.hdc = dev
        assert self.hdc is not None, 'PDMAC card not attached'

    # -- stepping ---------------------------------------------------
    def _steps(self, n):
        board, cpu = self.board, self.cpu
        for _ in range(n):
            board.step()

    def boot_to_shell(self):
        """Run until the kernel parks in its idle HALT."""
        cpu = self.cpu
        last, same = None, 0
        for _ in range(BOOT_STEPS):
            self.board.step()
            if cpu.pc == last:
                same += 1
            else:
                last, same = cpu.pc, 0
            if same > PARK_STABLE and cpu.step_count > 3_000_000:
                break
        if cpu.pc != KERNEL_PARK_PC:
            raise SystemExit('boot did not reach the kernel idle park '
                             '(pc=%06x) — see the console tail:\n%r'
                             % (cpu.pc, bytes(self.console[-120:])))

    def type_line(self, line):
        """Type one shell line the way the kernel kb driver takes it."""
        kb = self.board.keyboard
        for code in scan_codes(line):
            kb._latched = code
            kb._ready = True
            kb.regs[8] |= 0x20           # REG_PACS IP
            for _ in range(CONSUME_STEPS):
                self.board.step()
                if not kb._ready:
                    break
            for _ in range(SETTLE_STEPS):
                self.board.step()
        if self.verbose:
            print('  typed: %s' % line)

    def wait_for(self, needle, cap=PROMPT_TIMEOUT, what=None):
        """Step until the console ends with `needle` (bytes)."""
        n0 = len(self.console)
        for _ in range(cap):
            self.board.step()
            if bytes(self.console[n0:]).endswith(needle):
                return bytes(self.console[n0:])
        tail = bytes(self.console[n0:])[-160:]
        raise SystemExit('timeout waiting for %s; console tail:\n%r'
                         % (what or needle, tail))

    # -- the decoded kernel screen -----------------------------------
    # getty, ls and the tty echo reach the console as block writes or
    # from the kernel, which the write(4) tap above cannot see (docs/07
    # s15.7; tests/test_login_shell.py checks the login prompt the same
    # way): text that is not a single-char user write is read back from
    # the hires screen in the kernel's own font.
    def screen_text(self):
        """The kernel console's 85x32 text grid, joined by newlines."""
        video = self.board.video
        if not self._font:
            self._font = video.load_kernel_font(
                bytes(self.cpu.mem)) is not None
        return '\n'.join(video.kernel_text())

    def wait_screen(self, needle, cap=PROMPT_TIMEOUT, what=None,
                    every=SCREEN_POLL):
        """Step until `needle` (str) shows on the decoded screen."""
        done = 0
        while done < cap:
            self._steps(every)
            done += every
            if needle in self.screen_text():
                return
        lines = [l.rstrip() for l in self.screen_text().split('\n')
                 if l.strip()]
        raise SystemExit('timeout waiting for %s on the screen; last '
                         'rows:\n%r' % (what or needle, lines[-4:]))

    # -- the diskette swap ------------------------------------------
    def insert_hard_disk(self, image_bytes):
        """Swap the hard-disk medium mid-session (see HD_DEVICE)."""
        self.hdc.hd.image = bytearray(image_bytes)
        self.hdc.hd.sectors = len(image_bytes) // 512
        if self.verbose:
            print('  hard-disk medium swapped: %d blocks'
                  % self.hdc.hd.sectors)

    def insert_diskette(self, image_bytes):
        """Swap the floppy medium in drive 1 — the emulator-age
        equivalent of popping the diskette out mid-session; the
        kernel only touches the drive through the PDMAC command
        blocks, so the swap is invisible until the next command."""
        self.hdc.floppy.image = bytearray(image_bytes)
        self.hdc.floppy.sectors = len(image_bytes) // 512
        if self.verbose:
            print('  diskette swapped: %d blocks'
                  % self.hdc.floppy.sectors)


def find_hdc_images(root):
    rom_dir = os.path.join(root, 'assets', 'roms')
    lo = os.path.join(rom_dir, 'EPROM_C_900_boot-L_V_1.0.bin')
    hi = os.path.join(rom_dir, 'EPROM_C_900_boot-H_V_1.0.bin')
    if not (os.path.exists(lo) and os.path.exists(hi)):
        raise SystemExit(
            'boot EPROMs not found in assets/roms/ (they are not '
            'committed; see docs/07 §1 and the README build recipe).\n'
            'Expected: %s\n             %s' % (lo, hi))
    boot = os.path.join(root, 'assets', 'Coherent.0.7.3.Vol1.Hi.Res.bin')
    if not os.path.exists(boot):
        raise SystemExit('Coherent Vol 1 image not found: %s' % boot)
    return lo, hi, boot


def login_root(s, verbose=False):
    """getty -> root login -> '# ' prompt (the proven 5c chain),
    then a live space-code check: the typed 'ls /etc/mkfs' must list
    the file, which it only does if the space was typed."""
    s.type_line('/etc/getty')
    s.wait_screen('Coherent login: ', what='the login prompt')
    s.type_line('root')
    s.wait_for(b'# ', what='the root shell prompt')
    s.type_line('ls /etc/mkfs')
    s.wait_for(b'# ', what='space-check prompt')
    # ls prints the bare path on its own row only if the space parsed
    # as an argument separator ('ls/etc/mkfs' is a missing command)
    rows = [l.strip() for l in s.screen_text().split('\n')]
    if '/etc/mkfs' not in rows:
        raise SystemExit(
            'SPACE SCAN CODE NOT VERIFIED: "ls /etc/mkfs" did not list '
            'the file (screen: %r). The ktab space entry '
            'lives in the uncommitted boot ROM; adjust SCAN[" "] in '
            'tools/mkcoherent.py and re-run.'
            % [r for r in rows if r][-3:])
    if verbose:
        print('  logged in as root; space scan code 0x%02x verified '
              'live' % SCAN[' '])


def build_image(out_path, blocks, src, rom_lo, rom_hi, boot, verify,
                verbose):
    blank = bytes(blocks * 512)
    with open(boot, 'rb') as f:
        boot_bytes = f.read()

    print('[1/3] booting Coherent (root fs on the boot floppy, '
          'rootdev doctrine) ...')
    s = Session(rom_lo, rom_hi, boot, boot)   # hd AND floppy = Vol1
    s.boot_to_shell()
    login_root(s, verbose)

    print('[2/3] swapping in the blank hard-disk medium and building '
          'the filesystem with Coherent mkfs ...')
    s.insert_hard_disk(blank)
    s.type_line('/etc/mkfs %s %d' % (HD_DEVICE, blocks))
    s.wait_for(b'# ', what='mkfs completion prompt')
    if b"Can't find" in bytes(s.console[-400:]):
        raise SystemExit('mkfs was not found — aborting')
    s.type_line('/etc/mount %s %s' % (HD_DEVICE, MOUNT_POINT))
    s.wait_for(b'# ', what='mount completion prompt')
    # seed the filesystem: one real file copied on by Coherent itself
    s.type_line('cp %s %s/%s' % (src, MOUNT_POINT, SEED_NAME))
    s.wait_for(b'# ', what='cp completion prompt')
    s.type_line('/etc/umount %s' % HD_DEVICE)
    s.wait_for(b'# ', what='umount completion prompt')
    s.type_line('sync')
    s.wait_for(b'# ', what='sync completion prompt')

    print('[3/3] flushing the medium to %s ...' % out_path)
    with open(out_path, 'wb') as f:
        f.write(bytes(s.hdc.hd.image))
    size = os.path.getsize(out_path)
    print('  wrote %d bytes (%d blocks) — a Coherent-built filesystem'
          % (size, size // 512))
    if size < blocks * 512 // 2:
        raise SystemExit('suspiciously small image — the filesystem '
                         'superblock write may have failed')

    if verify:
        print('[verify] rebooting and mounting the new image ...')
        with open(out_path, 'rb') as f:
            fresh = f.read()
        v = Session(rom_lo, rom_hi, boot, boot)
        v.boot_to_shell()
        login_root(v, verbose)
        v.insert_hard_disk(fresh)
        v.type_line('/etc/mount %s %s' % (HD_DEVICE, MOUNT_POINT))
        v.wait_for(b'# ', what='verify mount prompt')
        v.type_line('ls %s' % MOUNT_POINT)
        v.wait_for(b'# ', what='ls completion')
        if SEED_NAME not in v.screen_text():
            raise SystemExit('VERIFY FAILED: the seeded file is not '
                             'visible on the mounted image')
        v.type_line('/etc/umount %s' % HD_DEVICE)
        v.wait_for(b'# ', what='verify umount prompt')
        print('  verified: %s/%s is present on the mounted image'
              % (MOUNT_POINT, SEED_NAME))
    return out_path


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.join(here, '..')
    ap = argparse.ArgumentParser(
        description='Build a working Coherent floppy image with the '
                    'C900 emulator (headless).')
    ap.add_argument('out', help='output image path (created/truncated)')
    ap.add_argument('--blocks', type=int, default=2300,
                    help='filesystem size in blocks '
                         '(C900 720K floppy = 2300, the default)')
    ap.add_argument('--src', default='/etc/passwd',
                    help='file copied onto the new filesystem as seed '
                         'content (must be typable-free: it is copied '
                         'by Coherent itself)')
    ap.add_argument('--verify', action='store_true',
                    help='reboot a second time and mount the new '
                         'image to prove it works')
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args(argv)

    rom_lo, rom_hi, boot = find_hdc_images(root)
    t0 = time.time()
    out = build_image(args.out, args.blocks, args.src, rom_lo, rom_hi,
                      boot, args.verify, args.verbose)
    print('done: %s (%.0f s)' % (out, time.time() - t0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
