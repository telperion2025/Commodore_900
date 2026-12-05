"""Z8030 SCC serial console (Tier 1, milestone 3e).

The C900's diagnostic console is the Z8030 SCC. The device occupies
the port block 0x0100-0x017F [S: Michal Pleban's commodore-900-
emulator src/bus.c], and the boot ROM's diagnostics access it as a
direct register file: SCC register n lives at port 0x0101 + 2*n, so
port 0x0101 is WR0/RR0 (channel status) and port 0x0111 is WR8/RR8
(the data register) [C: inferred empirically from the boot ROM's
outib register-test loop, which walks the odd ports 0x0101..0x011f,
and from the console paths that poll status at 0x0101 bit 2 and
write data to 0x0111 (Kevin Dedon's decompiled ramtest.s putchar;
PHK's CBM900 boot disassembly puts putchar at 0x0fc2)].

Tier 1 behaviour:
- The transmitter is always ready (RR0 status 0x04: Tx buffer empty);
- received characters are always absent (no keyboard yet, 3f);
- bytes written to the data port (0x0111) are appended to
  ``self.output`` for the harness to inspect;
- other register-port writes are stored, and reads return the last
  written byte, so the boot ROM's register self-test (write pattern,
  read back, compare) sees a plain register file. Real SCC read-back
  semantics (which write registers read back, RR vs WR views) are
  3f work with the Z80C30 datasheet [TBD 3f].

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

SCC_BASE = 0x0100           # device block base [S: bus.c]
SCC_REG_LO = 0x0101         # first register port (RR0/WR0) [C]
SCC_REG_HI = 0x011F         # last register port [C]
SCC_STATUS = 0x0101         # RR0: channel status [S]
SCC_DATA = 0x0111           # WR8/RR8: data [S]
TX_EMPTY = 0x04             # RR0 bit 2: Tx buffer empty [S]
RX_READY = 0x01             # RR0 bit 0: character available [S]


class SccConsole:
    """Z8030 SCC console channel (transmit side, Tier 1)."""

    def __init__(self):
        self.output = bytearray()     # transmitted bytes (the banner)
        self.regs = {}                # register-port file: port -> last byte
        self.ctrl_writes = 0          # control-register writes seen

    def text(self):
        """Transmitted bytes decoded as Latin-1 text."""
        return self.output.decode('latin-1')

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        if addr == SCC_STATUS:
            return TX_EMPTY           # Tx empty; Rx has no data (3f)
        if addr == SCC_DATA:
            return 0x00               # no received character [Tier 1]
        if SCC_REG_LO <= addr <= SCC_REG_HI and (addr & 1):
            return self.regs.get(addr, 0x00)   # plain file [C Tier 1]
        return 0x00

    def write(self, mode, addr, value):
        value &= 0xFF
        if addr == SCC_DATA:
            self.output.append(value)  # console transmit [S]
            self.regs[addr] = value
            return
        if SCC_REG_LO <= addr <= SCC_REG_HI and (addr & 1):
            self.regs[addr] = value    # store for read-back [C Tier 1]
            self.ctrl_writes += 1
            return
        self.ctrl_writes += 1          # other writes: count only
