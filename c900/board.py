"""Board wiring: clock domains and device attachment.

Reset memory map per docs/07-memory-map.md §2 [S: PHK PyReveng3
mapping + boot ROM reset path]:

    0x00000000-0x000067FF  boot ROM (interleaved 0x6800-byte image)
    0x00006800-0x00007815  unmapped (open bus; read value [TBD 3e])
    0x00007816-0x0000FFFF  RAM (segment 0 above the ROM)
    0x00800000-0x00800000 + 64KB*ram_kb/64KB  main RAM as segments 8+
                           (one 64 KB segment per segment number; the
                           ROM's RAM_check walks them [C])
    video windows 0x3A/0x3E etc. are MMU-mapped and appear only via
    MMU descriptors + video-card presence (3e), not at reset.

Tier 1: the flat 8 MB core memory models this map by population;
unmapped locations read as 0. An open-bus value (0xFF vs 0) matters
for the ROM's video-detect probes and is decided in 3e.
"""

# segment-0 memory map constants (docs/07 §2)
ROM_TOP = 0x6800          # boot ROM image size / top of ROM window
RAM_LOW = 0x7816          # RAM above the ROM in segment 0
FIRST_RAM_SEG = 8         # main RAM starts at segment 8 [C]


class Board:
    def __init__(self, cpu, bus):
        self.cpu = cpu
        self.bus = bus
        self.ram_kb = 512              # docs/02 §1.2: 512 KB min
        # wire IO callbacks to bus (width-aware since milestone 3b)
        cpu.io_read_b = lambda mode, addr: bus.read_io(mode, addr)
        cpu.io_read_w = lambda mode, addr: bus.read_io_w(mode, addr)
        cpu.io_write_b = lambda mode, addr, val: bus.write_io(mode, addr, val)
        cpu.io_write_w = lambda mode, addr, val: bus.write_io_w(mode, addr, val)

    # -------------------------------------------------------- devices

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

    # --------------------------------------------------------- reset

    def reset(self, rom_image=None, ram_kb=None):
        """Reset the board: clear RAM, place ROM, reset the CPU.

        rom_image: the interleaved boot image (c900.loader.
        interleave_boot_roms); placed at 0x0000, window 0x0-0x67FF.
        ram_kb: main RAM size in KB; must be a multiple of 64.
        """
        if ram_kb is not None:
            if ram_kb % 64:
                raise ValueError('ram_kb must be a multiple of 64')
            if not 64 <= ram_kb <= 2048:
                raise ValueError('ram_kb must be 64..2048 [docs/02]')
            self.ram_kb = ram_kb
        m = self.cpu.mem
        # clear the whole linear space (unmapped areas included: the
        # pre-reset contents of RAM are undefined, Tier 1 zeroes them)
        m[:] = b'\x00' * len(m)
        if rom_image is not None:
            if len(rom_image) > ROM_TOP:
                raise ValueError(
                    'boot image larger than the 0x6800 ROM window '
                    '(%d bytes)' % len(rom_image))
            m[0:len(rom_image)] = rom_image
        # RAM regions exist conceptually; zeros model cleared RAM.
        # Sanity-check the map arithmetic against docs/07 §2:
        assert RAM_LOW < 0x10000 and ROM_TOP <= RAM_LOW
        self.cpu.reset()
        return self
