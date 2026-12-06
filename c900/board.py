"""Board wiring: clock domains and device attachment.

Physical memory map per docs/07-memory-map.md §2 [S: Michal Pleban's
emulator src/bus.c]:

    0x000000-0x007FFF  boot ROM, read-only (two 16 KB EPROMs,
                        interleaved; includes the ROM's data area
                        0x6800-0x7815)
    0x080000-0x17FFFF  motherboard DRAM (1 MB on real machines,
                        modelled as ram_kb): physical segments
                        0x08-0x08+ram_kb/64-1, 64 KB per segment
    everything else    open bus: reads return 0xFF, writes are
                        ignored (no responder)

The open-bus value matters: the boot ROM's two-step video probes
(segment 0x3E, then 0x37) write and read back a pattern; with no
video card the read returns 0xFF, the probe fails and diagnostics
fall back to the serial console [S: observed boot-ROM flow; PHK's
disassembly Detect_HiRes/Detect_LoRes/No_Video labels].

Tier 1: memory is a flat 8 MB bytearray with a presence model
(class PhysicalMemory). The pre-3e "falsely detects hi-res" bug was
the flat model answering the video probe.
"""

# physical map constants (docs/07 §2)
ROM_WINDOW = 0x8000       # boot ROM window: 0x0000-0x7FFF [S: bus.c]
OPEN_BUS = 0xFF           # no responder: reads return 0xFF [S]
ROM_DATA_END = 0x7816     # end of the ROM's data area (copy_dataseg)
FIRST_RAM_SEG = 8         # main RAM starts at physical segment 8 [S]

# clock domains [S: Hughes System Hardware Specification Rev 1.5
# (3/22/85): 6 MHz CPU; 24 MHz APU option "available early 86"].
# Tier 1 note: the emulator runs on instruction budgets, not cycles;
# these constants are the board's clock-domain metadata (exposed for
# reporting and the future Tier 2 cycle scheduler), with the 6 MHz
# prototype default and the announce-era 10 MHz available as a flag
# (cli --cpu-clock, machine.make_machine(cpu_clock_hz=...)).
CPU_CLOCK_HZ = 6_000_000  # prototype default [S: Hughes spec]
CPU_CLOCK_ANNOUNCED_HZ = 10_000_000  # announce-era rate [C: docs/02 §1.1]
APU_CLOCK_HZ = 24_000_000  # Z8070 APU option, absent in minimum config


class PhysicalMemory(bytearray):
    """Flat 8 MB memory with a presence model.

    Integer indexing enforces the map: ROM reads through, populated
    RAM segments read/write, everything else reads OPEN_BUS and
    ignores writes. ROM writes are ignored (read-only) [S: bus.c].
    Slice access is raw (debug/harness use).
    """

    def __init__(self, *args):
        super().__init__(*args)
        self.rom_size = 0
        self.ram_seg_lo = FIRST_RAM_SEG
        self.ram_seg_hi = FIRST_RAM_SEG - 1     # no RAM until reset
        # device-backed memory regions (video cards): (lo, hi, buffer)
        # added by Board.attach_memory; presence + read/write delegate
        # to the owning device's buffer [C: video VRAM windows 4b]
        self.regions = []

    def _region(self, addr):
        for lo, hi, buf in self.regions:
            if lo <= addr < hi:
                return lo, buf
        return None

    def _populated(self, addr):
        seg = addr >> 16
        if self._region(addr) is not None:
            return True
        return self.ram_seg_lo <= seg <= self.ram_seg_hi

    def __getitem__(self, key):
        if isinstance(key, int):
            a = key & 0x7FFFFF
            if a < self.rom_size:
                return super().__getitem__(a)
            r = self._region(a)
            if r is not None:
                lo, buf = r
                return buf[a - lo]
            if self._populated(a):
                return super().__getitem__(a)
            return OPEN_BUS                # no responder [S]
        return super().__getitem__(key)      # raw slice (debug)

    def __setitem__(self, key, value):
        if isinstance(key, int):
            a = key & 0x7FFFFF
            if a < self.rom_size:
                return                      # ROM is read-only [S]
            r = self._region(a)
            if r is not None:
                lo, buf = r
                buf[a - lo] = value
                return
            if self._populated(a):
                super().__setitem__(a, value)
                return
            return                          # open bus: write ignored
        super().__setitem__(key, value)      # raw slice (debug)


class Board:
    def __init__(self, cpu, bus, cpu_clock_hz=CPU_CLOCK_HZ):
        self.cpu = cpu
        self.bus = bus
        self.cpu_clock_hz = (CPU_CLOCK_HZ if cpu_clock_hz is None
                            else cpu_clock_hz)  # clock metadata (Tier 1)
        self.ram_kb = 1024             # real machines: 1 MB [S: bus.c]
        self.mmus = []                 # (mmu, port_low, name), attach order
        self.segtrap_log = []           # (mmu_name, ack_word) per delivery
        self._int_cache = None         # lazy (cio, scc, hdc) resolution [5c]
        self._last_vi_disk = False     # last asserted VI was the disk one [5c]
        # presence-aware physical memory replaces the flat core memory
        mem = PhysicalMemory(len(cpu.mem))
        mem[:] = cpu.mem                 # preserve any pre-existing content
        cpu.mem = mem
        bus.mem = mem
        self.mem = mem
        # wire IO callbacks to bus (width-aware since milestone 3b)
        cpu.io_read_b = lambda mode, addr: bus.read_io(mode, addr)
        cpu.io_read_w = lambda mode, addr: bus.read_io_w(mode, addr)
        cpu.io_write_b = lambda mode, addr, val: bus.write_io(mode, addr, val)
        cpu.io_write_w = lambda mode, addr, val: bus.write_io_w(mode, addr, val)
        # Z8010 in the CPU memory path (docs/02 §2 key decision):
        # every memory cycle translates through the MMU
        cpu.mem_xlate = self._xlate

    # ------------------------------------------------- translation path

    def _xlate(self, addr, is_fetch, is_write):
        """One CPU memory cycle through the single Z8010.

        ONE Z8010 serves both Special I/O port-lows 0xFC and 0xF8
        [S: Michal Pleban's emulator src/bus.c io_write decode — the
        old two-MMU wiring routed descriptors to a secondary MMU and
        left the translating one unprogrammed, causing the 3d-era
        SLV trap at the first translated fetch]. Suppressed cycles
        never reach memory (docs/06).
        """
        if not self.mmus:
            return addr, False
        mmu = self.mmus[0][0]
        seg, off = (addr >> 16) & 0x7F, addr & 0xFFFF
        phys, vtr, suppress = mmu.translate(
            seg, off, ns_normal=not self.cpu.sys_mode(),
            is_write=is_write, is_fetch_or_rel=is_fetch, is_dma=False)
        if is_fetch:
            mmu.note_instruction(seg, off)
        return phys, suppress

    # -------------------------------------------------- trap-ack (3d)

    def _interruptables(self):
        """Resolve the interrupt-capable devices lazily (attach order
        varies by machine config) [5c]. 7a-3: EVERY SccConsole is
        polled, in attach order — the main console SCC first, then the
        Aux chips. The 7a-2 code kept only ONE SCC (the last found,
        an aux chip once the aux blocks were attached), which silently
        dropped the console Rx VI: multi-user getty on tty50 enables
        WR9 MIE + WR1 Rx-int on the MAIN SCC and waits for its
        interrupt, so the login gate needs the chain to ask each chip
        [C — 7a-3 lores boot census]."""
        if self._int_cache is None:
            from .cio import Z8036CIO
            from .serial import SccConsole
            from .storage.hdc import HardDiskController
            cios, sccs, hdc = [], [], None
            for (lo, hi), dev in self.bus.devices.items():
                if isinstance(dev, Z8036CIO):
                    cios.append(dev)
                elif isinstance(dev, SccConsole):
                    sccs.append(dev)
                elif isinstance(dev, HardDiskController):
                    hdc = dev
            self._int_cache = (cios, sccs, hdc)
        return self._int_cache

    def step(self):
        """One machine step: poll the Z8010 for segment-trap requests,
        tick the CIO counter-timers, sample the VI daisy chain into the
        CPU's interrupt line, then execute one CPU instruction.

        Segment trap: the MMU drives its mode register (identity M_ID
        in bits 0-2) during the acknowledge cycle [S docs/06 §3].

        VI priority (level-sensitive, re-sampled every step) [S:
        Pleban bus.c machine_run — with the keyboard Port A interrupt
        promoted above the CT3 timer per the kernel's kb.c KBIRQ]:
            CIO1 Port A (keyboard) > CIO1 CT3 (system tick)
            > SCC channel-B Rx (per chip: main console SCC first,
            then the Aux chips [C — 7a-3]) > PDMAC disk completion
            (one-shot,
            vector 0x80). The disk VI flag is cleared once serviced."""
        if not self.cpu.trap_req:
            for mmu, port_low, name in self.mmus:
                if mmu.segment_trap:
                    # segment trap acknowledge: the MMU drives its mode
                    # register (identity M_ID in bits 0-2) on the bus
                    # [S docs/06 §3; delivery cycle in the core] and
                    # the request re-arms (VTR keeps the details for
                    # the handler to read via SIO commands)
                    ack = mmu.mode & 0xFF
                    self.cpu.request_segment_trap(ack)
                    mmu.segment_trap = False
                    self.segtrap_log.append((name, ack))
                    break
        cios, sccs, hdc = self._interruptables()
        for cio in cios:
            cio.tick()                          # CT3 counters advance [5c]
        self._last_vi_disk = False
        vec = None
        for cio in cios:
            vec = cio.pa_interrupt()            # keyboard Port A [S: kb.c]
            if vec is not None:
                break
        if vec is None:
            for cio in cios:
                vec = cio.ct3_interrupt()      # 100 Hz system tick [S]
                if vec is not None:
                    break
        if vec is None:
            for scc in sccs:                   # every SCC, attach order
                if scc.rxb_int():              # console Rx first [S: bus.c]
                    vec = scc.scc_vector()
                    break
        if vec is None and hdc is not None and hdc.vi_pending:
            vec = 0x80                         # disk completion [S: bus.c]
            self._last_vi_disk = True
        self.cpu.vi_line = False               # re-sample the line [S]
        if vec is not None:
            self.cpu.request_vi(vec)
        r = self.cpu.step()
        # the disk VI is a one-shot (cleared when serviced); CT3 IP is
        # level and is cleared by the clock ISR's CS write [S: bus.c]
        if self.cpu.vi_taken and self._last_vi_disk and hdc is not None:
            hdc.vi_pending = False
        return r

    def run(self, steps):
        """Run n machine steps (trap-ack aware)."""
        for _ in range(steps):
            if not self.step():
                break

    # -------------------------------------------------------- devices

    def attach(self, lo, hi, device):
        """Register a device on an I/O port range."""
        self.bus.devices[(lo, hi)] = device
        return device

    def attach_memory(self, lo, hi, buffer):
        """Back a physical memory range with a device's buffer
        (video-card VRAM): the range becomes present and CPU cycles
        in it read/write the device's own storage [C: lo-res console
        VRAM at 0x370000, hi-res bitmap at 0x3E0000 — boot-ROM
        write traces]. The buffer must support len() and indexing;
        hi - lo must equal len(buffer). Device VRAM is NOT cleared
        by reset() (a card keeps its memory across CPU reset)."""
        if hi - lo != len(buffer):
            raise ValueError('memory region size mismatch')
        self.mem.regions.append((lo, hi, buffer))
        return buffer

    def attach_mmu(self, mmu, port_low, name=None):
        """Attach a Z8010 at its Special I/O port-low (0xFC / 0xF8).

        Wiring per docs/07-memory-map.md §4: port = (cmd << 8) | low.
        The SAME Z8010 instance may be attached at both port-lows
        [S: bus.c — one MMU, selected by either low byte]; one
        Z8010SioBank registered over the Z8010 command space routes
        on the port's low byte.
        """
        self.mmus.append((mmu, port_low, name))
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
        interleave_boot_roms), 0x8000 bytes, placed read-only at
        0x000000. ram_kb: main RAM size in KB; must be a multiple
        of 64. The boot ROM's RAM_check requires more than 8
        populated segments (chktop: top segment > 0x0f), so 512 KB
        fails the complement check and 1024 KB (the real machine's
        size) is the default [S: Kevin Dedon's ramtest.s chktop].
        """
        if ram_kb is not None:
            if ram_kb % 64:
                raise ValueError('ram_kb must be a multiple of 64')
            if not 64 <= ram_kb <= 2048:
                raise ValueError('ram_kb must be 64..2048 [docs/02]')
            self.ram_kb = ram_kb
        m = self.mem
        m[:] = b'\x00' * len(m)
        m.rom_size = 0
        if rom_image is not None:
            if len(rom_image) != ROM_WINDOW:
                raise ValueError(
                    'boot image must be the 0x%x-byte ROM window '
                    '(%d bytes given)' % (ROM_WINDOW, len(rom_image)))
            m[0:ROM_WINDOW] = rom_image     # raw slice: place the image
            m.rom_size = ROM_WINDOW
        # population window for the presence model
        m.ram_seg_lo = FIRST_RAM_SEG
        m.ram_seg_hi = FIRST_RAM_SEG + self.ram_kb // 64 - 1
        # sanity-check the map arithmetic against docs/07 §2:
        assert m.ram_seg_lo == 8 and m.ram_seg_hi >= m.ram_seg_lo
        self.cpu.reset()
        return self
