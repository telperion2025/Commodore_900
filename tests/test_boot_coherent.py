#!/usr/bin/env python3
"""Coherent kernel boot suite (milestone 5b).

Gate: kernel messages on console. With the real Coherent Vol 1
disk image attached (the PDMAC default), the boot ROM validates the
image's boot block (LBA 2 = 00 80 00 00, an IBM-PC-style signature),
chain-loads the Coherent kernel through the PDMAC card, and the
kernel prints its banner on the SCC console:

    Commodore C900 diagnostics V1.0 (6/14/85)
    Memory test: 1024K OK
    CIO1 (U78) register test:
    Coherent (914K, 10752) Version 0.7.2

The suite pins the committed image (size, MD5, boot-block bytes),
then boots the real EPROMs on the bare server config (5c: the
Tier-2 CIO now PASSES the register tests, so the ROM's diagnostics
run to "Automatic boot in progress" and chain-load Coherent
unattended — no keystroke gate anymore [C: 5c boot traces]), and
checks:

- the kernel banner (and the ROM diagnostics that precede it) in
  the SCC's transmitted text [C: observed];
- the kernel issuing its OWN doorbell commands — an hd
  SetDriveParams (opcode 0x0C) and an fd READ of LBA 1 with DMA
  0x99600 — after the ROM's chain-load reads [C: observed];
- execution reaching the kernel's idle park: HALT with pc
  0x300fc2 (logical 0x300fc2, physical 0x80fc2 through MMU
  segment 0x30, FCW 0xd000). The Coherent kernel idles in a Z8001
  HALT with interrupts enabled, waiting for the CIO1 CT3 100 Hz
  timer tick, a disk one-shot or a keyboard Port-A VI — all
  modelled in 5c; a keystroke wakes it (the login-shell suite
  drives a full shell session through that park) [C: 5c].

Skipped when the boot ROM dumps are absent (not committed; see
docs/07 §1). Stdlib only, house conventions.
"""

import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.machine import make_machine
from c900.storage.hdc import HardDiskController
from c900.serial import SccConsole

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = os.path.join(HERE, '..', 'assets', 'roms')
ROM_LO = os.path.join(ROM_DIR, 'EPROM_C_900_boot-L_V_1.0.bin')
ROM_HI = os.path.join(ROM_DIR, 'EPROM_C_900_boot-H_V_1.0.bin')
IMAGE = os.path.join(HERE, '..', 'assets',
                     'Coherent.0.7.3.Vol1.Hi.Res.bin')
HAVE_ROMS = os.path.exists(ROM_LO) and os.path.exists(ROM_HI)

IMAGE_SIZE = 1184768
IMAGE_MD5 = "6448f98cfca90b6043cfa1181e668b97"

# Empirically pinned boot facts [C: boot traces, docs/07 §13]
KERNEL_PARK_PC = 0x300fc2
KERNEL_FD_DMA = 628224          # 0x00099600 [C: command log]
KERNEL_HD_DMA = 525312           # 0x00080520 [C: command log]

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
    print('SKIP: %s (boot ROMs not in assets/roms/)' % name)


def test_image():
    """The committed Coherent Vol 1 image, pinned."""
    check('Coherent Vol 1 image present', os.path.exists(IMAGE))
    if not os.path.exists(IMAGE):
        return
    with open(IMAGE, 'rb') as fh:
        data = fh.read()
    check('image size 1184768', len(data) == IMAGE_SIZE,
          str(len(data)))
    check('image MD5 6448f98c...',
          hashlib.md5(data).hexdigest() == IMAGE_MD5)
    # The boot ROM probes LBA 2 for a bootable partition signature
    # [C: the ROM's read of lba 2 precedes the chain-load].
    check('boot signature 00 80 at LBA 2',
          data[1024:1028] == b'\x00\x80\x00\x00',
          data[1024:1028].hex())


def test_kernel_boot():
    """5b/5c gate: the Coherent kernel boots and speaks on the
    console (unattended — the Tier-2 CIO passes the ROM's
    register tests, so the ROM auto-boots)."""
    if not (HAVE_ROMS and os.path.exists(IMAGE)):
        skip('kernel boot gate')
        return
    cpu, bus, board = make_machine(config='server', boot_roms=(
        ROM_LO, ROM_HI))
    for _ in range(12_000_000):
        board.step()
        if cpu.halt:
            break
    scc = [d for d in bus.devices.values()
           if isinstance(d, SccConsole)][0]
    text = scc.text()
    check('ROM diagnostics banner on console',
          'Commodore C900 diagnostics V1.0 (6/14/85)' in text)
    check('memory test line on console',
          'Memory test: 1024K OK' in text)
    check('CIO register tests pass (Tier-2 register files)',
          'CIO1 (U78) register test: OK' in text
          and 'CIO2 (U66) register test: OK' in text)
    check('Coherent kernel banner on console',
          'Coherent (914K, 10752) Version 0.7.2' in text, repr(text))

    hdc = [d for d in bus.devices.values()
          if isinstance(d, HardDiskController)][0]
    log = hdc.command_log
    check('ROM chain-loaded via hd READs',
          any(e[0] == 'hd' and e[1] == 0x08 and e[2] == 25
              for e in log),
          str(log[:6]))
    check('kernel hd SetDriveParams (opcode 0x0C)',
          log[-2] == ('hd', 0x0C, 0, 1, KERNEL_HD_DMA),
          str(log[-2:]))
    check('kernel fd READ lba 1 to DMA 0x99600',
          log[-1] == ('fd', 0x08, 1, 1, KERNEL_FD_DMA),
          str(log[-2:]))

    # The kernel parks in a HALT awaiting the (5c: modelled) CIO1
    # CT3 timer / disk / keyboard vectored interrupts.
    check('kernel idle park: HALT at pc 0x300fc2',
          cpu.halt and cpu.pc == KERNEL_PARK_PC,
          'halt=%s pc=%06x' % (cpu.halt, cpu.pc))


def main():
    test_image()
    test_kernel_boot()
    print('boot-coherent: PASS=%d FAIL=%d SKIP=%d'
          % (PASS, FAIL, SKIPPED))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
