"""Machine configuration presets."""


def make_machine(config="server"):
    from c900.cpu.z8001 import Z8001
    from c900.bus import Bus
    from c900.board import Board
    from c900.video.console import TextConsole
    from c900.serial import SerialMux
    from c900.storage.hdc import HardDiskController
    from c900.storage.fdc import FloppyController

    cpu = Z8001()
    bus = Bus(cpu)
    console = TextConsole()
    serial = SerialMux()
    hdc = HardDiskController()
    hdc._cpu = cpu
    fdc = FloppyController()
    for port in (0x00FC, 0x01FC, 0x0FF8, 0x0FFC, 0x08FC, 0x0CFC,
                 0x11F8, 0x13F8, 0x14F8, 0x20F8, 0x01F8):
        bus.devices[(port, port)] = console
    bus.devices[(0x0101, 0x0101)] = serial
    bus.devices[(0x0111, 0x0111)] = serial
    bus.devices[(0x0100, 0x010F)] = hdc
    bus.devices[(0x05A0, 0x05A0)] = serial
    board = Board(cpu, bus)
    return cpu, bus, board
