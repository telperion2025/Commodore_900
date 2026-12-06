#!/usr/bin/env python3
"""PDMAC disk card suite (milestone 5a).

Validates the Tier 1 disk-card model (c900/storage/hdc.py): the
shared PDMAC doorbell (any write 0x0500-0x05FF), the armed-block
convention (error byte 0x0C == 0xFF), the SASI-style command block
(opcode / LUN+LBA / block count / 24-bit DMA address), the
completion statuses (0x00 ok, 0x80 read/write done, 0x81 bad
opcode, 0x92 not ready), the completion echo (+0x0D/+0x0E), the
floppy block at cb+0x10, ChangeCmdBlockAddr, the LBA-flat image
container, and the 7b geometry sidecar (<image>.geom).

The machine-level gate boots the real EPROMs with a synthetic hard
disk image attached, injects the two keystrokes of the manual-boot
gate and asserts the ROM's own boot code READS THE BOOT BLOCK:
floppy READ lba 2 first (completes 0x92, no floppy), then a
hard-disk 0x0C command, then the hard-disk READ lba 2 -> DMA
0x080400 whose completion status is 0x80 and whose 512 bytes land
in RAM verbatim [C — doorbell trace]. Skipped when the boot ROM
dumps are absent (not committed; see docs/07 §1).

Stdlib only, house conventions.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..'))

from c900.storage.hdc import (
    HardDiskController, _Drive, PDMAC_PORT, PDMAC_PORT_HI, CB_DEFAULT,
    FLOPPY_OFFSET, ARMED, ST_OK, ST_DONE, ST_BAD_OPCODE, ST_NOT_READY,
    GEOMETRY)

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


def skip(name):
    global SKIPPED
    SKIPPED += 1
    print('SKIP: %s (boot ROMs not in assets/roms/)' % name)


class FakeCpu:
    """Minimal memory-bearing stand-in for the Z8001 in unit tests."""

    def __init__(self, size=0x100000):
        self.mem = bytearray(size)


def make_card(hd_bytes=None, fd_bytes=None):
    """A card + fake cpu with optional synthetic images."""
    card = HardDiskController()
    cpu = FakeCpu()
    card._cpu = cpu
    if hd_bytes is not None:
        card.hd.image = bytearray(hd_bytes)
        card.hd.sectors = len(hd_bytes) // 512
    if fd_bytes is not None:
        card.floppy.image = bytearray(fd_bytes)
        card.floppy.sectors = len(fd_bytes) // 512
    return card, cpu


def arm(cpu, base, opcode, lba, bcnt=1, dma=0x080400, err=ARMED):
    """Write a SASI-style command block at physical ``base``."""
    for i in range(16):
        cpu.mem[base + i] = 0
    cpu.mem[base + 0x00] = opcode
    cpu.mem[base + 0x01] = (lba >> 16) & 0x1F
    cpu.mem[base + 0x02] = (lba >> 8) & 0xFF
    cpu.mem[base + 0x03] = lba & 0xFF
    cpu.mem[base + 0x04] = bcnt
    cpu.mem[base + 0x06] = (dma >> 16) & 0xFF
    cpu.mem[base + 0x07] = (dma >> 8) & 0xFF
    cpu.mem[base + 0x08] = dma & 0xFF
    cpu.mem[base + 0x0C] = err


def test_geometry_pin():
    """Nominal geometry per Pleban's attach_disk + hdd.bin size."""
    cyl, hd, spt, bps = GEOMETRY
    check('geometry 612 cylinders', cyl == 612)
    check('geometry 4 heads', hd == 4)
    check('geometry 17 sectors/track', spt == 17)
    check('geometry 512-byte sectors', bps == 512)
    # Pleban's shipped hdd.bin is exactly 612*4*17*512 bytes
    check('geometry products to his hdd.bin size',
          cyl * hd * spt * bps == 21307392, str(cyl * hd * spt * bps))


def test_armed_convention():
    """Unarmed blocks (error byte != 0xFF) are skipped; armed blocks
    complete with a status written back at +0x0C."""
    card, cpu = make_card(hd_bytes=bytes(2048))
    # unarmed hd block + armed floppy block: only floppy serviced
    arm(cpu, CB_DEFAULT, 0x00, 0)
    cpu.mem[CB_DEFAULT + 0x0C] = 0x00          # not armed
    arm(cpu, CB_DEFAULT + FLOPPY_OFFSET, 0x00, 0)
    card.write(0, PDMAC_PORT, 1)
    check('unarmed hd block left alone',
          cpu.mem[CB_DEFAULT + 0x0C] == 0x00)
    check('armed floppy block completed',
          cpu.mem[CB_DEFAULT + FLOPPY_OFFSET + 0x0C] == ST_NOT_READY)
    check('doorbell logged the floppy command only',
          len(card.command_log) == 1 and
          card.command_log[0][0] == 'fd', str(card.command_log))
    # zero doorbell writes do not ring [S]
    n = len(card.command_log)
    card.write(0, PDMAC_PORT, 0)
    check('doorbell write 0 does not ring',
          len(card.command_log) == n)


def test_statuses():
    """Completion statuses per opcode and drive state [S: Pleban]."""
    data = bytes((i * 11 + 5) & 0xFF for i in range(2048))
    card, cpu = make_card(hd_bytes=data)
    # TestDriveReady: present -> 0x00
    arm(cpu, CB_DEFAULT, 0x00, 0)
    card.write(0, PDMAC_PORT, 1)
    check('TestDriveReady present -> 0x00',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_OK)
    # Read: success -> 0x80, data lands at the DMA address
    arm(cpu, CB_DEFAULT, 0x08, 2, bcnt=2, dma=0x090000)
    card.write(0, PDMAC_PORT, 1)
    check('Read completes 0x80',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_DONE,
          hex(cpu.mem[CB_DEFAULT + 0x0C]))
    got = bytes(cpu.mem[0x090000 + i] for i in range(1024))
    check('Read data lands verbatim (lba 2, 2 blocks)',
          got == data[1024:2048], got[:8].hex())
    # Read past the image -> 0x92
    arm(cpu, CB_DEFAULT, 0x08, 4, bcnt=1, dma=0x090000)
    card.write(0, PDMAC_PORT, 1)
    check('Read out of range -> 0x92',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_NOT_READY)
    # Write round-trip
    for i in range(512):
        cpu.mem[0x090000 + i] = (0xAA ^ i) & 0xFF
    arm(cpu, CB_DEFAULT, 0x0A, 1, bcnt=1, dma=0x090000)
    card.write(0, PDMAC_PORT, 1)
    check('Write completes 0x80',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_DONE)
    check('Write round-trips to the image',
          card.hd.image[512:1024] ==
          bytes((0xAA ^ i) & 0xFF for i in range(512)))
    # Bad opcode -> 0x81
    arm(cpu, CB_DEFAULT, 0x77, 0)
    card.write(0, PDMAC_PORT, 1)
    check('bad opcode -> 0x81',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_BAD_OPCODE)
    # No image: everything drive-dependent -> 0x92
    card2, cpu2 = make_card()
    arm(cpu2, CB_DEFAULT, 0x00, 0)
    card2.write(0, PDMAC_PORT, 1)
    check('no image TestDriveReady -> 0x92',
          cpu2.mem[CB_DEFAULT + 0x0C] == ST_NOT_READY)
    arm(cpu2, CB_DEFAULT, 0x08, 0)
    card2.write(0, PDMAC_PORT, 1)
    check('no image Read -> 0x92',
          cpu2.mem[CB_DEFAULT + 0x0C] == ST_NOT_READY)
    # completion echoes block[1] -> +0x0D and block[2] -> +0x0E
    arm(cpu, CB_DEFAULT, 0x00, 0x020304)
    cpu.mem[CB_DEFAULT + 0x01] = 0x12
    cpu.mem[CB_DEFAULT + 0x02] = 0x34
    card.write(0, PDMAC_PORT, 1)
    check('completion echoes lunhi at +0x0D',
          cpu.mem[CB_DEFAULT + 0x0D] == 0x12)
    check('completion echoes mid at +0x0E',
          cpu.mem[CB_DEFAULT + 0x0E] == 0x34)


def test_port_range():
    """The whole 0x0500-0x05FF range is the doorbell [S]."""
    card, cpu = make_card(hd_bytes=bytes(512))
    arm(cpu, CB_DEFAULT, 0x00, 0)
    card.write(0, 0x0577, 1)
    check('write to 0x0577 rings the doorbell',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_OK)
    check('PDMAC port reads return 0', card.read(0, 0x0500) == 0)


def test_floppy_block():
    """The floppy block at cb+0x10 owns its own image."""
    fdata = bytes((i * 3 + 1) & 0xFF for i in range(512))
    card, cpu = make_card(fd_bytes=fdata)
    arm(cpu, CB_DEFAULT + FLOPPY_OFFSET, 0x08, 0, bcnt=1, dma=0x090000)
    card.write(0, PDMAC_PORT, 1)
    check('floppy Read completes 0x80',
          cpu.mem[CB_DEFAULT + FLOPPY_OFFSET + 0x0C] == ST_DONE)
    got = bytes(cpu.mem[0x090000 + i] for i in range(512))
    check('floppy data lands verbatim', got == fdata)
    # FormatDisk (floppy only): accepted with media
    arm(cpu, CB_DEFAULT + FLOPPY_OFFSET, 0x04, 0)
    card.write(0, PDMAC_PORT, 1)
    check('floppy FormatDisk -> 0x80',
          cpu.mem[CB_DEFAULT + FLOPPY_OFFSET + 0x0C] == ST_DONE)


def test_change_cmdblk():
    """Opcode 0x0F moves the hard-disk command block (DMA fields
    carry the new base); the floppy block follows at +0x10."""
    card, cpu = make_card(hd_bytes=bytes(512))
    arm(cpu, CB_DEFAULT, 0x0F, 0, bcnt=0, dma=0x0A0000)
    card.write(0, PDMAC_PORT, 1)
    check('ChangeCmdBlockAddr completes 0x00',
          cpu.mem[CB_DEFAULT + 0x0C] == ST_OK)
    check('command block moved', card.cb_addr == 0x0A0000)
    arm(cpu, 0x0A0000, 0x00, 0)
    card.write(0, PDMAC_PORT, 1)
    check('new block is serviced',
          cpu.mem[0x0A0000 + 0x0C] == ST_OK)


def test_vi_flag():
    """Completion raises the disk VI flag (delivery is [TBD 5b])."""
    card, cpu = make_card(hd_bytes=bytes(512))
    check('vi_pending starts clear', card.vi_pending is False)
    arm(cpu, CB_DEFAULT, 0x00, 0)
    card.write(0, PDMAC_PORT, 1)
    check('completion sets vi_pending', card.vi_pending is True)


def test_drive_container():
    """_Drive: LBA-flat container, short images zero-fill."""
    d = _Drive(None)
    check('absent image not present', d.present is False)
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(bytes(1024))
        path = f.name
    try:
        d2 = _Drive(path)
        check('image loads', d2.present and d2.sectors == 2)
        check('read past image zero-fills',
              d2.read_blocks(1, 2) == bytes(1024)[512:] + bytes(512))
    finally:
        os.unlink(path)


def test_boot_block_gate():
    """Real-ROM gate (milestone 5a): the ROM's manual-boot path
    reads the boot block through the PDMAC card [C — doorbell
    trace: floppy READ lba 2 first, then hd 0x0C, then the hd boot
    READ lba 2 -> DMA 0x080400]."""
    if not HAVE_ROMS:
        skip('boot-block gate')
        return
    from c900.machine import make_machine
    pattern = bytes((i * 7 + 3) & 0xFF for i in range(512))
    image = bytearray(16 * 512)
    image[2 * 512:2 * 512 + 512] = pattern
    fd, path = tempfile.mkstemp(suffix='.bin')
    with os.fdopen(fd, 'wb') as f:
        f.write(image)
    try:
        cpu, bus, board = make_machine(
            config='server', hd_image=path,
            boot_roms=(ROM_LO, ROM_HI))
        check('card carries the synthetic image',
              board is not None)
        hdc = [d for d in bus.devices.values()
               if isinstance(d, HardDiskController)][0]
        check('hard disk present', hdc.hd.present)
        check('no floppy attached (as shipped)',
              hdc.floppy.present is False)
        steps = 0
        injected = 0
        hd_read = None
        while steps < 22_000_000:
            board.step()
            steps += 1
            if cpu.pc in (0x107a, 0x107c, 0x107e) and \
                    steps > 5_000_000 and injected < 2:
                board.keyboard.press(chr(0x1C))
                injected += 1
            for entry in hdc.command_log:
                if entry[0] == 'hd' and entry[1] == 0x08:
                    hd_read = entry
            if hd_read is not None and \
                    cpu.mem[CB_DEFAULT + 0x0C] == ST_DONE:
                break
        log = hdc.command_log
        check('floppy READ lba 2 attempted first',
              len(log) >= 1 and log[0] == ('fd', 0x08, 2, 1, 0x080400),
              str(log[:1]))
        check('hard-disk 0x0C command issued',
              any(e[0] == 'hd' and e[1] == 0x0C for e in log),
              str(log))
        check('hard-disk boot READ lba 2 issued',
              hd_read == ('hd', 0x08, 2, 1, 0x080400), str(hd_read))
        check('boot READ completes 0x80',
              cpu.mem[CB_DEFAULT + 0x0C] == ST_DONE,
              hex(cpu.mem[CB_DEFAULT + 0x0C]))
        got = bytes(cpu.mem[0x080400 + i] for i in range(512))
        check('boot block lands at 0x080400 verbatim',
              got == pattern, got[:8].hex())
    finally:
        os.unlink(path)


def test_container_sidecar():
    """7b image container: geometry sidecar <image>.geom overrides
    the nominal drive geometry (multiple HDD options coexist);
    malformed sidecars fall back; addressing stays LBA-flat."""
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(bytes(1024))
        path = f.name
    try:
        d = _Drive(path)
        check('default geometry is Pleban\'s 612x4x17x512',
              d.geometry == GEOMETRY, str(d.geometry))
        check('floppy default has no nominal geometry',
              _Drive(path, geometry=None).geometry is None)
        with open(path + '.geom', 'w') as g:
            g.write('80 5 17 512\n')     # a 40/67MB-class option
        d.load(path)
        check('sidecar geometry loads', d.geometry == (80, 5, 17, 512),
              str(d.geometry))
        with open(path + '.geom', 'w') as g:
            g.write('garbage')
        d.load(path)
        check('malformed sidecar falls back to default',
              d.geometry == GEOMETRY, str(d.geometry))
        with open(path + '.geom', 'w') as g:
            g.write('80 5 17')           # partial
        d.load(path)
        check('partial sidecar falls back to default',
              d.geometry == GEOMETRY, str(d.geometry))
        os.unlink(path + '.geom')
        d.load(path)
        check('geometry sidecar removed -> default again',
              d.geometry == GEOMETRY, str(d.geometry))
        check('addressing stays LBA-flat with any geometry',
              d.read_blocks(1, 1) == bytes(512))
    finally:
        if os.path.exists(path + '.geom'):
            os.unlink(path + '.geom')
        os.unlink(path)


def test_full_machine_gate():
    """Real-ROM gate (milestone 7b): the FULL MACHINE on the bare
    server config — multi-user boot from the Low.Res disk, serial
    login on tty50, then a REAL hard-disk filesystem mounted and
    read from the shell (mkdir /hd; mount /dev/hd0 /hd; ls /hd),
    every block serviced by the WD1003 polling path [C — session
    census, docs/07 §22]. Skipped when the boot ROM dumps are
    absent."""
    if not HAVE_ROMS:
        skip('full-machine 7b gate')
        return
    image = os.path.join(HERE, '..', 'assets',
                         'Coherent.0.7.3.Vol1.Low.Res.bin')
    if not os.path.exists(image):
        skip('full-machine 7b gate (Low.Res image absent)')
        return
    from c900.machine import make_machine
    cpu, bus, board = make_machine(
        config='server', boot_roms=(ROM_LO, ROM_HI),
        hd_image=image, floppy_image=image)
    hdc = [d for d in bus.devices.values()
           if isinstance(d, HardDiskController)][0]
    scc = board.scc_console

    def run_until(pred, cap, report=100_000):
        n = 0
        while n < cap:
            board.step()
            n += 1
            if n % report == 0 and pred():
                return True
        return pred()

    def settle(n):
        run_until(lambda: False, n)

    def send_line(line, cap=1_500_000):
        for ch in line:
            scc.send(ch)
            n = 0
            while scc.ch[1].rx_avail and n < cap:
                board.step()
                n += 1
            if scc.ch[1].rx_avail:
                return False
            settle(200_000)
        return True

    # boot to the multi-user getty banner on the tty50 line
    check('server config reaches the multi-user login banner',
          run_until(lambda: b'Coherent login:' in bytes(scc.output),
                    24_000_000))
    hd_boot = [e for e in hdc.command_log if e[0] == 'hd']
    check('boot-phase hd commands flowed through the card',
          len(hd_boot) >= 1, str(len(hdc.command_log)))

    # serial login (let init settle first: early respawns race the
    # banner window; a stable banner count makes login deterministic)
    ok = False
    for _ in range(3):
        banners = bytes(scc.output).count(b'Coherent login:')
        settle(2_000_000)
        if bytes(scc.output).count(b'Coherent login:') != banners:
            continue
        if not send_line('root\n'):
            continue
        if run_until(lambda: bytes(scc.output).rstrip().endswith(b'#'),
                     8_000_000):
            ok = True
            break
    check('serial login on tty50 reaches the shell',
          ok, bytes(scc.output[-120:]).decode('latin-1'))

    # mount the real hard disk and read its filesystem
    mark = len(hdc.command_log)
    ok = send_line('mkdir /hd\n')
    ok = ok and send_line('mount /dev/hd0 /hd\n')
    settle(1_500_000)
    mount_hd = [e for e in hdc.command_log[mark:] if e[0] == 'hd']
    check('mount /dev/hd0 reads the superblock via the hd path',
          ok and any(e[1] == 0x08 and e[2] == 1 for e in mount_hd),
          str(mount_hd))

    before = len(scc.output)
    mark = len(hdc.command_log)
    check('ls /hd sends a command', send_line('ls /hd\n'))
    settle(1_500_000)
    tail = bytes(scc.output[before:])
    ls_hd = [e for e in hdc.command_log[mark:]
             if e[0] == 'hd' and e[1] == 0x08]
    check('ls /hd reads the hd filesystem (lba 2 + more)',
          len(ls_hd) >= 2 and any(e[2] == 2 for e in ls_hd),
          str(ls_hd))
    check('hd root listing appears on the serial terminal',
          b'coherent' in tail and b'bin' in tail,
          tail[:120].decode('latin-1'))
    check('shell prompt returns', tail.rstrip().endswith(b'#'))


def main():
    test_geometry_pin()

    test_armed_convention()
    test_statuses()
    test_port_range()
    test_floppy_block()
    test_change_cmdblk()
    test_vi_flag()
    test_drive_container()
    test_container_sidecar()
    test_boot_block_gate()
    test_full_machine_gate()
    print('\ntest_storage_pdmac: %d pass, %d fail, %d skipped'
          % (PASS, FAIL, SKIPPED))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
