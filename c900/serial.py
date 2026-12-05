"""Z8030 SCC serial console (Tier 2, milestone 3f).

The C900's console is the Z8030 SCC at port block 0x0100-0x017F
[S: Michal Pleban's commodore-900-emulator src/bus.c, src/emul/
scc.asm]. The hardware decodes the SCC's write/read registers
directly onto the odd ports: register n lives at port 0x0101 +
2*n, so channel A's status RR0 is port 0x0101, the interrupt-
vector WR2/RR2 is port 0x0105, channel A's data WR8/RR8 is port
0x0111, and channel B's registers follow at n = 0x10-0x1F
(ports 0x0121-0x013F) [S: scc.asm register table — Register 00
line A status, Register 02 interrupt vector, Register 08 channel
A buffer, Register 10 line B status, Register 18 channel B
buffer; C: the boot ROM's SCC init writes exactly WR2=0x14 at
port 0x0105, WR9 reset commands at 0x0113, WR11 clock mode at
0x0117, WR12 baud at 0x0119, WR14 at 0x011d].

Tier 2 behaviour (scc.asm semantics):
- RR0 (both channels) reads 0x04: transmitter buffer empty, OK
  to send the next character [S: scc_in_00 "We return 04 to
  indicate that it's OK to send the next character"];
- received characters are absent: the keyboard reaches the ROM
  through CIO1, not the SCC's channel A (the boot ROM's getchar
  polls CIO1 ports 0x0011/0x001B), so RR8 channel A returns
  0x00 [C: getchar trace]; channel B (RS-232, later milestone)
  also returns 0x00 [TBD];
- writes to WR8 (port 0x0111) append the byte to ``self.output``
  (the console transcript) [S: scc_out_08];
- WR2 (port 0x0105) stores the interrupt vector and RR2 reads it
  back [S: scc_out_02 / scc_in_02];
- other register writes are stored in a WR file (state for
  later interrupt/Tier-3 work), other reads return 0x00.

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

SCC_BASE = 0x0100           # device block base [S: bus.c]
SCC_REG_LO = 0x0101         # channel A RR0/WR0 [S: scc.asm]
SCC_REG_HI = 0x013F         # channel B register 0xF [C]
SCC_STATUS = 0x0101         # RR0: channel A status [S]
SCC_VECTOR = 0x0105         # WR2/RR2: interrupt vector [S]
SCC_DATA = 0x0111           # WR8/RR8: channel A data [S]
TX_EMPTY = 0x04             # RR0 bit 2: Tx buffer empty [S]
RX_READY = 0x01             # RR0 bit 0: character available [S]

# register numbers (port = SCC_REG_LO + 2*n)
REG_RR0_A = 0x00            # channel A status [S]
REG_VEC = 0x02              # WR2/RR2 interrupt vector [S]
REG_DATA_A = 0x08            # channel A buffer [S]
REG_RR0_B = 0x10            # channel B status ("Register 10") [S]
REG_DATA_B = 0x18            # channel B buffer ("Register 18") [S]


class SccConsole:
    """Z8030 SCC, Tier 2: channel-A console + vector readback."""

    def __init__(self):
        self.output = bytearray()     # transmitted bytes (the banner)
        self.wr = {}                  # register number -> last written byte
        self.vector = 0x00            # WR2 interrupt vector [S]
        self.rx_inject = None         # harness: pending received char

    def text(self):
        """Transmitted bytes decoded as Latin-1 text."""
        return self.output.decode('latin-1')

    # ---------------------------------------------------- harness input

    def send(self, ch):
        """Queue a received character for the next RR8 read.

        Tier 2 stub: the boot ROM reads keys through CIO1, so the
        SCC receive path is exercised only by tests [TBD 3g].
        """
        self.rx_inject = ord(ch) & 0xFF

    # ------------------------------------------------------- internals

    def _reg(self, addr):
        if not (SCC_REG_LO <= addr <= SCC_REG_HI) or not (addr & 1):
            return None
        return (addr - SCC_REG_LO) >> 1

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        n = self._reg(addr)
        if n is None:
            return 0x00
        if n in (REG_RR0_A, REG_RR0_B):
            return TX_EMPTY | (RX_READY if self.rx_inject is not None
                              and n == REG_RR0_A else 0x00)
        if n == REG_VEC:
            return self.vector       # RR2 readback [S]
        if n == REG_DATA_A:
            ch, self.rx_inject = self.rx_inject, None
            return ch if ch is not None else 0x00
        return 0x00

    def write(self, mode, addr, value):
        value &= 0xFF
        n = self._reg(addr)
        if n is None:
            return
        self.wr[n] = value            # register file (Tier 3 state)
        if n == REG_VEC:
            self.vector = value       # [S: scc_out_02]
        elif n == REG_DATA_A:
            self.output.append(value)  # console transmit [S: scc_out_08]
        elif n == REG_DATA_B:
            self.output.append(value)  # channel B echoes to the
            # transcript until the RS-232 model lands [TBD 3g]
