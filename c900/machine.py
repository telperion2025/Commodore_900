"""Machine configuration presets."""

def make_machine(config="server", ram_kb=512, boot_roms=None):
    """Build a machine. boot_roms: (path_lo, path_hi) boot EPROM pair;
    when given, the board is reset with the interleaved ROM image."""
    from c900.cpu.z8001_native import Z8001Native
    from c900.bus import Bus
    from c900.board import Board
    from c900.video.crtc6545 import Crtc6545
    from c900.serial import SerialMux
    from c900.storage.hdc import HardDiskController
    from c900.storage.fdc import FloppyController
    from c900.mmu.z8010 import Z8010

    cpu = Z8001Native()   # primary core; the MAME port needs z8000tbl.json, absent from the repo (differential reference only)
    bus = Bus(cpu)
    crtc = Crtc6545()
    serial = SerialMux()
    hdc = HardDiskController("assets/Coherent.0.7.3.Vol1.Hi.Res.bin")
    hdc._cpu = cpu
    fdc = FloppyController()
    # specific standard-I/O devices first (registration order = dispatch
    # precedence in the Bus)
    bus.devices[(0x0101, 0x0101)] = serial   # SCC status [S docs/07]
    bus.devices[(0x0111, 0x0111)] = serial   # SCC data
    bus.devices[(0x0100, 0x010F)] = hdc
    bus.devices[(0x05A0, 0x05A0)] = serial
    board = Board(cpu, bus)
    # Z8010 MMUs at Special I/O port-low 0xFC and 0xF8 [S docs/07 §4]
    board.attach_mmu(Z8010(), 0xFC, name='MMU_U2')
    board.attach_mmu(Z8010(), 0xF8, name='MMU_2')
    if boot_roms:
        from c900.loader import interleave_boot_roms
        image = interleave_boot_roms(*boot_roms)
        board.reset(rom_image=image, ram_kb=ram_kb)
    return cpu, bus, board
