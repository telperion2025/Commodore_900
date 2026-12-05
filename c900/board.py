"""Board wiring: clock domains and device attachment."""


class Board:
    def __init__(self, cpu, bus):
        self.cpu = cpu
        self.bus = bus
        # wire IO callbacks to bus (width-aware since milestone 3b)
        cpu.io_read_b = lambda mode, addr: bus.read_io(mode, addr)
        cpu.io_read_w = lambda mode, addr: bus.read_io_w(mode, addr)
        cpu.io_write_b = lambda mode, addr, val: bus.write_io(mode, addr, val)
        cpu.io_write_w = lambda mode, addr, val: bus.write_io_w(mode, addr, val)

    def attach(self, lo, hi, device):
        """Register a device on an I/O port range."""
        self.bus.devices[(lo, hi)] = device
        return device

    def attach_mmu(self, mmu, port_low, name=None):
        """Attach a Z8010 at its Special I/O port-low (0xFC / 0xF8).

        Wiring per docs/07-memory-map.md §4: port = (cmd << 8) | low.
        Both MMUs share one Z8010SioBank registered over the Z8010
        command space; the bank routes on the port's low byte.
        """
        from .mmu.sio import Z8010SioBank
        bank = None
        for (lo, hi), dev in self.bus.devices.items():
            if isinstance(dev, Z8010SioBank):
                bank = dev
                break
        if bank is None:
            bank = Z8010SioBank()
            # registered after any pre-attached devices: bank claims
            # the whole port space and only sees otherwise-claimed cycles
            self.attach(*bank.port_range(), bank)
        bank.attach(mmu, port_low, name)
        return bank
