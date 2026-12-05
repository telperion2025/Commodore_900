"""System bus: unified memory + IO dispatch."""


class Bus:
    def __init__(self, cpu, mem_size=8 * 1024 * 1024):
        self.cpu = cpu
        self.mem = cpu.mem
        self.devices = {}  # port range -> device (dict order matters:
        # the FIRST registered device whose range matches handles the
        # cycle, so register specific devices before bus-wide devices)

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

    # Width-aware variants (milestone 3b): a device may declare itself
    # byte-wide (e.g. the Z8010 SIO window) by providing read_w/write_w
    # that raise; devices without them keep the legacy behaviour of
    # treating the word cycle as an oversized byte cycle.
    def read_io_w(self, mode, addr):
        for (lo, hi), dev in self.devices.items():
            if lo <= addr <= hi:
                if hasattr(dev, 'read_w'):
                    return dev.read_w(mode, addr)
                return dev.read(mode, addr)
        return 0

    def write_io_w(self, mode, addr, value):
        for (lo, hi), dev in self.devices.items():
            if lo <= addr <= hi:
                if hasattr(dev, 'write_w'):
                    dev.write_w(mode, addr, value)
                else:
                    dev.write(mode, addr, value)
                return
