"""Machine configuration presets."""


def make_machine(config="server"):
    from c900.cpu.z8001 import Z8001
    from c900.bus import Bus
    from c900.board import Board
    cpu = Z8001()
    bus = Bus(cpu)
    board = Board(cpu, bus)
    return cpu, bus, board
