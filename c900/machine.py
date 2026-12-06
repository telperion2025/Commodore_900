"""Machine configuration presets."""

import os

from c900.board import FIRST_RAM_SEG

# Repo root (parent of this package): asset paths are resolved
# against it so make_machine works from any CWD.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_machine(config="server", ram_kb=1024, boot_roms=None,
                 hd_image=None, floppy_image=None, cpu_clock_hz=None):
    """Build a machine. boot_roms: (path_lo, path_hi) boot EPROM pair;
    when given, the board is reset with the interleaved ROM image.
    hd_image / floppy_image: disk image paths for the PDMAC card's
    hard-disk / floppy drives (milestone 5a); None keeps the shipped
    default (assets/Coherent.0.7.3.Vol1.Hi.Res.bin for the hard disk
    when present on disk, no floppy).

    config "server": the bare C900 (no video card) — the boot ROM's
    video probes find no responder and diagnostics use the serial
    console for their boot messages [S docs/07 §2]; the interactive
    monitor menu, however, is drawn on the video console via the
    ROM's putchar (docs/07 §11), so on this config the menu text is
    not observable [C 3f]. Keyboard input is live: the returned
    board exposes ``board.keyboard`` (the CIO1 device, ``press``/
    ``type``) and ``board.scc_console`` (the SCC transcript).

    config "lores" (milestone 4b): the console video card is
    present — 16 KB of character VRAM at physical 0x370000 (80x25
    cells, char+attribute words) and a 6845-family CRTC at I/O
    ports 0x0410/0x0412/0x0418 [C — boot-ROM port + VRAM write
    traces; the ROM's HD6845_PARAMS table programs the CRTC and
    the diagnostics console switches to the video screen]. The
    returned board exposes ``board.video`` (the LoresConsole:
    ``board.video.text()`` renders the screen from VRAM, geometry
    from the CRTC register file).

    config "hires" (milestone 4c): the hi-resolution video card is
    present — 0x19000 bytes (1024x800 1bpp) of bitmap VRAM at
    physical 0x3E0000 [C — attaching the window makes the boot
    ROM's FIRST video probe (segment 0x3E) succeed, NSPOFF=1, and
    the ROM programs MMU descriptors 0x3A/0x3B to bases 0x3E00/
    0x3F00; the monitor's glyph console ("HiResPutChar", ROM
    0x20cc) renders 66-byte chargen records from ROM 0x45FE into
    the bitmap, 64 columns x 24 rows]. The returned board exposes
    ``board.video`` (the HiResConsole: ``board.video.text()``
    decodes the screen by chargen-template match — the 4c gate:
    typed keys echo visibly on screen).

    cpu_clock_hz defaults to the 6 MHz prototype rate [S: Hughes
    System Hardware Specification Rev 1.5 (3/22/85)]; pass
    CPU_CLOCK_ANNOUNCED_HZ (10 MHz) for the announce-era rate. Tier 1
    runs on instruction budgets, so the value is clock-domain metadata
    for reporting and the future Tier 2 scheduler.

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
        hd_image if hd_image is not None else
        os.path.join(_ROOT, "assets/Coherent.0.7.3.Vol1.Hi.Res.bin"),
        floppy_image)
    hdc._cpu = cpu
    # 6 MHz prototype default [S: Hughes spec Rev 1.5]; the
    # announce-era 10 MHz is available via cpu_clock_hz
    board = Board(cpu, bus,
                  cpu_clock_hz=cpu_clock_hz)   # presence-aware memory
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
    # Aux Z8030 SCC chips (milestone 7a-2): the terminal-mux serial
    # ports. Port law [C — 7a-1 boot census, docs/07 §21]: the kernel
    # programs Aux1 (0x0300-0x037F) and Aux2 (0x0380-0x03FF) with the
    # SAME register decode as the main SCC (chan = AD5, reg =
    # AD4:AD1), one-shot at boot, vectors 0x20/0x30, and never reads
    # them afterwards. Aux3/Aux4 (0x0600-0x067F / 0x0680-0x06FF)
    # exist in character-mode systems [S — Hughes spec §3.12].
    # Chips whose block contains the MMU SIO port-lows (base & 0x80:
    # 0x03F8/0x03FC, 0x06F8/0x06FC = (cmd<<8)|F8/FC with cmd 03/06)
    # are attached AROUND those two ports so Special I/O still wins
    # (on real hardware Special I/O is a separate bus cycle).
    if config in ("hires", "server"):
        aux_bases = (0x0300, 0x0380)
    elif config == "lores":
        aux_bases = (0x0300, 0x0380, 0x0600, 0x0680)
    else:
        aux_bases = ()
    board.aux_sccs = []
    for _base in aux_bases:
        aux = SccConsole(base=_base)
        if _base & 0x80:
            board.attach(_base, _base + 0x77, aux)
            board.attach(_base + 0x79, _base + 0x7B, aux)
            board.attach(_base + 0x7D, _base + 0x7F, aux)
        else:
            board.attach(_base, _base + 0x7F, aux)
        board.aux_sccs.append(aux)
    board.scc_console = serial
    # console video card (milestone 4b): CRTC ports 0x0410-0x0418 and
    # 16 KB character VRAM at physical 0x370000 [C — boot-ROM traces].
    # ONLY on the "lores" config: the VRAM presence is what makes the
    # boot ROM's 0x37 probe succeed (NSPOFF=2) — attaching it on the
    # bare server config would falsely answer the video probe (the
    # pre-3e lesson in reverse).
    boot_roms = tuple(boot_roms) if boot_roms else ()
    rom_image = None
    if boot_roms:
        from c900.loader import interleave_boot_roms
        rom_image = interleave_boot_roms(*boot_roms)
    board.video = None
    if config == "lores":
        from c900.video.lores import LoresConsole, LORES_REG_PORT, \
            LORES_STROBE_PORT, VRAM_BASE, VRAM_SIZE
        video = LoresConsole()
        board.attach(LORES_REG_PORT, LORES_STROBE_PORT, video)
        board.attach_memory(VRAM_BASE, VRAM_BASE + VRAM_SIZE, video.vram)
        board.video = video
    elif config == "hires":
        # hi-res card (milestone 4c): 1024x800 1bpp bitmap VRAM at
        # physical 0x3E0000 [C — probe segment 0x3E answers FIRST,
        # NSPOFF=1; the ROM programs MMU 0x3A/0x3B over the window].
        # As with lo-res, the VRAM presence is what makes the probe
        # succeed — never attach it on the bare server config.
        from c900.video.hires import HiResConsole, VRAM_BASE, VRAM_SIZE
        video = HiResConsole(rom_image=rom_image)
        board.attach_memory(VRAM_BASE, VRAM_BASE + VRAM_SIZE, video.vram)
        board.video = video
    # floppy ports are not yet source-pinned [TBD disk milestone]: not attached
    # ONE Z8010 MMU selected by BOTH Special I/O port-lows 0xFC and
    # 0xF8 [S: Michal Pleban's emulator src/bus.c — docs/06 §10]
    mmu = Z8010()
    board.attach_mmu(mmu, 0xFC, name='MMU_U2')
    board.attach_mmu(mmu, 0xF8, name='MMU_U2')
    if rom_image is not None:
        board.reset(rom_image=rom_image, ram_kb=ram_kb)
    return cpu, bus, board
