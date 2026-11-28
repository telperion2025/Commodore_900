"""Board wiring: clock domains and device attachment."""


class Board:
    def __init__(self, cpu, bus):
        self.cpu = cpu
        self.bus = bus
        # wire IO callbacks to bus
        cpu.io_read_b = lambda mode, addr: bus.read_io(mode, addr)
        cpu.io_read_w = lambda mode, addr: bus.read_io(mode, addr)
        cpu.io_write_b = lambda mode, addr, val: bus.write_io(mode, addr, val)
        cpu.io_write_w = lambda mode, addr, val: bus.write_io(mode, addr, val)
