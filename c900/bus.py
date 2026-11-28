"""System bus: unified memory + IO dispatch."""


class Bus:
    def __init__(self, cpu, mem_size=8 * 1024 * 1024):
        self.cpu = cpu
        self.mem = cpu.mem
        self.devices = {}  # port range -> device

    def read_io(self, mode, addr):
        for (lo, hi), dev in self.devices.items():
            if lo <= addr <= hi:
                return dev.read(mode, addr)
        return 0

    def write_io(self, mode, addr, value):
        for (lo, hi), dev in self.devices.items():
            if lo <= addr <= hi:
                dev.write(mode, addr, value)
                return
