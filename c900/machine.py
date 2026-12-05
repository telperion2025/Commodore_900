"""Machine configuration presets."""

import os

from c900.board import FIRST_RAM_SEG

# Repo root (parent of this package): asset paths are resolved
# against it so make_machine works from any CWD.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_machine(config="server", ram_kb=1024, boot_roms=None):
    """Build a machine. boot_roms: (path_lo, path_hi) boot EPROM pair;
    when given, the board is reset with the interleaved ROM image.

    config "server": the bare C900 (no video card) — the boot ROM's
    video probes find no responder and diagnostics use the serial
    console for their boot messages [S docs/07 §2]; the interactive
    monitor menu, however, is drawn on the video console via the
    ROM's putchar (docs/07 §11), so on this config the menu text is
    not observable [C 3f]. Keyboard input is live: the returned
    board exposes ``board.keyboard`` (the CIO1 device, ``press``/
    ``type``) and ``board.scc_console`` (the SCC transcript).

    ram_kb defaults to 1024: real machines have 1 MB [S: Michal
    Pleban's emulator src/bus.c RAM1M], and the boot ROM's chktop
    complement check requires more than 8 populated segments, so a
    512 KB machine takes the RAM-error path [S: Kevin Dedon's
    ramtest.s chktop].
    """
    from c900.cpu.z8001_native import Z8001Native
    from c900.bus import Bus
    from c900.board import Board
    from c900.serial import SccConsole
    from c900.storage.hdc import HardDiskController
    from c900.mmu.z8010 import Z8010
    from c900.cio import (Z8036CIO, CIO1_LO, CIO1_HI, CIO2_RANGES)

    cpu = Z8001Native()   # primary core; the MAME port is a differential reference only (z8000tbl.json now committed)
    bus = Bus(cpu)
    serial = SccConsole()
    hdc = HardDiskController(
        os.path.join(_ROOT, "assets/Coherent.0.7.3.Vol1.Hi.Res.bin"))
    hdc._cpu = cpu
    board = Board(cpu, bus)   # installs the presence-aware physical memory
    # specific standard-I/O devices first (registration order = dispatch
    # precedence in the Bus). Port blocks [S: Michal Pleban's emulator
    # src/bus.c io_write decode; docs/07 §5]:
    #   0x0100-0x017F  Z8030 SCC (console channel: status 0x0101,
    #                  data 0x0111 per the ROM's putchar)
    #   0x0500-0x05FF  PDMAC disk doorbell
    board.attach(0x0100, 0x017F, serial)
    board.attach(0x0500, 0x05FF, hdc)
    # Z8036 CIOs (milestone 3f): CIO1 (U78) keyboard channel and
    # CIO2 (U66) plain zero-read register file, attached around the
    # MMU SIO port-lows [S: Michal Pleban's emulator src/emul.asm
    # router, src/cio.asm; docs/07 §5]
    cio_u78 = Z8036CIO(name='CIO_U78', keyboard=True)
    cio_u66 = Z8036CIO(name='CIO_U66', keyboard=False)
    board.attach(CIO1_LO, CIO1_HI, cio_u78)
    for lo, hi in CIO2_RANGES:
        board.attach(lo, hi, cio_u66)
    board.keyboard = cio_u78         # harness key injection point
    board.scc_console = serial
    # floppy ports are not yet source-pinned [TBD disk milestone]: not attached
    # ONE Z8010 MMU selected by BOTH Special I/O port-lows 0xFC and
    # 0xF8 [S: Michal Pleban's emulator src/bus.c — docs/06 §10]
    mmu = Z8010()
    board.attach_mmu(mmu, 0xFC, name='MMU_U2')
    board.attach_mmu(mmu, 0xF8, name='MMU_U2')
    if boot_roms:
        from c900.loader import interleave_boot_roms
        image = interleave_boot_roms(*boot_roms)
        board.reset(rom_image=image, ram_kb=ram_kb)
    return cpu, bus, board
