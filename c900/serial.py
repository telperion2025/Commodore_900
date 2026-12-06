"""Z8030 SCC serial console (Tier 3, milestone 5c).

The C900's console is the Z8030 SCC at port block 0x0100-0x017F
[S: MichalPleban/commodore-900-emulator src/bus.c scc_read/
scc_write]. Register addressing is a hybrid: the effective register
is AD4:AD1 (reg = (port >> 1) & 0x0F) UNLESS the channel's
register pointer (set through a WR0 write) is non-zero, in which
case the pointer overrides for this one access and then
auto-resets. bit AD5 selects the channel: chan = (port >> 5) & 1
with 1 = channel A and 0 = channel B — the CONSOLE is channel B
(the ROM's putchar/getchar ports 0x0101/0x0111 are channel B
register 0 / register 8) [S: bus.c "chan=1 -> Channel A, chan=0
-> Channel B (the console)"].

Tier 3 behaviour [S: bus.c, replacing the Tier-2 stub of
milestone 3f — the Coherent kernel drives the real register
semantics and services the console through the Rx interrupt]:
- WR0 write: ptr = v & 0x07, command nibble 1 (Point High) sets
  ptr |= 0x08; every register access consumes the pointer;
- RR0 = 0x6C (Tx empty, all sent, DCD, CTS) | 0x01 if a received
  character is waiting;
- RR1 = 0x01 (all sent, no errors);
- RR8 read returns the receive data and clears rx_avail;
- RR2 on the console channel returns the interrupt vector
  MODIFIED for the Ch-B Rx-available source (status code 010
  replaces V3:V1, or V6:V4 under WR9 bit 4 Status-High) [S: SCC
  Tech manual table 4-7 via bus.c scc_vector]; channel A reads
  WR2 back plain;
- RR3 on channel A reports the interrupt-pending bits (D2 = Ch B
  Rx IP); channel B reads 0;
- WR8 channel B transmits a console character (appended to the
  transcript);
- WR2 (vector) and WR9 (master interrupt control) are single
  physical registers shared by both channels — writes mirror to
  both [S: bus.c];
- other writes store per-channel WR state, other reads read the
  WR file back.

Interrupt model (machine layer): rxb_int() is the channel-B
receive interrupt pending — WR9 bit 3 MIE, a character waiting,
and WR1 bits 4:3 (Rx int enable) != 0 — and scc_vector() returns
the modified vector for it [S: bus.c scc_rxb_int/scc_vector].

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

SCC_BASE = 0x0100           # device block base [S: bus.c]
SCC_REG_LO = 0x0101         # channel B RR0/WR0 (the console) [S: bus.c]
SCC_REG_HI = 0x013F         # channel A register 0xF [C]
RR0_IDLE = 0x6C             # Tx empty | all sent | DCD | CTS [S: bus.c]
RX_READY = 0x01             # RR0 bit 0: character available [S: bus.c]
RR1_IDLE = 0x01             # all sent, no errors [S: bus.c]
TX_EMPTY = 0x04             # RR0 bit 2 (subset of RR0_IDLE) [S]
RX_SRC = 0x02               # Ch B Rx-available vector source code [S]

CH_A = 1                    # (port >> 5) & 1 == 1: channel A [S: bus.c]
CH_B = 0                    # channel B: the console [S: bus.c]

# legacy port aliases [C: the ROM's putchar/getchar ports]
SCC_STATUS = SCC_REG_LO     # channel B RR0/WR0
SCC_DATA = 0x0111           # channel B WR8/RR8


class _SCCChan:
    """One SCC channel: WR file, register pointer, Rx state."""

    def __init__(self):
        self.wr = [0] * 16       # write-register file [S: bus.c wr[]]
        self.ptr = 0             # register pointer (WR0 Point High) [S]
        self.rx_avail = False    # a received character is waiting
        self.rx_data = 0x00


class SccConsole:
    """Z8030 SCC, Tier 3: channel-B console with the real register
    semantics and the Rx-interrupt model.

    7a-2: the SAME Z8030 register law serves the Aux SCC chips —
    the Coherent kernel programs the Aux blocks (0x0300-0x037F
    Aux1, 0x0380-0x03FF Aux2; 0x0600/0x0680 Aux3/4 per the Hughes
    spec) with the identical AD4:AD1 register / AD5 channel decode
    and a one-shot init sequence [C — 7a-1 boot census, docs/07
    §21], so the model takes a configurable port-block base and
    instantiates per chip."""

    def __init__(self, base=SCC_BASE):
        if (base & 0x7F) or base > 0xFF80:
            raise ValueError('bad SCC base 0x%04x' % base)
        self.base = base
        self.ch = [_SCCChan(), _SCCChan()]   # [0]=B console, [1]=A
        self.output = bytearray()             # transmitted bytes (the
                                              # console transcript)
        # legacy attribute: the shared WR2 vector [S: bus.c mirrors]
        # (kept as a property-like accessor for the harness/tests)

    # ---------------------------------------------------- transcript

    def text(self):
        """Transmitted bytes decoded as Latin-1 text."""
        return self.output.decode('latin-1')

    # ------------------------------------------------ harness input

    def send(self, ch):
        """Deliver a received character to the console channel (the
        harness's scc_rx_console) [S: bus.c scc_rx_console]."""
        if isinstance(ch, str):
            ch = ord(ch[:1])
        self.ch[CH_B].rx_data = ch & 0xFF
        self.ch[CH_B].rx_avail = True

    @property
    def vector(self):
        """The WR2 interrupt vector (shared register) [S: bus.c]."""
        return self.ch[CH_B].wr[2]

    # ------------------------------------------------ internals

    def _reg(self, addr):
        """(chan, addrReg) for a port in this SCC's block, else
        None. Block = base .. base+0x7F [C — the Aux init writes
        land in the same-shaped blocks at 0x0300/0x0380,
        docs/07 §21]."""
        if (addr & ~0x7F) != self.base:
            return None
        return ((addr >> 5) & 1, (addr >> 1) & 0x0F)

    def rxb_int(self):
        """Channel-B receive interrupt pending [S: bus.c scc_rxb_int]."""
        b = self.ch[CH_B]
        if not (b.wr[9] & 0x08):        # WR9 D3 MIE
            return False
        if not b.rx_avail:
            return False
        return (b.wr[1] & 0x18) != 0   # WR1 D4:D3 Rx int mode

    def scc_vector(self):
        """Interrupt vector modified for the Ch-B Rx source [S: bus.c
        scc_vector — status-low (WR9 D4=0) or status-high]."""
        base = self.ch[CH_B].wr[2]
        if not self.rxb_int():
            return base
        if self.ch[CH_B].wr[9] & 0x10:         # Status High
            return (base & ~0x70) | (RX_SRC << 4)
        return (base & ~0x0E) | (RX_SRC << 1)

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        r = self._reg(addr)
        if r is None:
            return 0x00
        chan, addrReg = r
        ch = self.ch[chan]
        reg = ch.ptr if ch.ptr else (addrReg & 0x0F)
        ch.ptr = 0                             # pointer auto-resets [S]
        if reg == 0:                            # RR0 [S: bus.c]
            return RR0_IDLE | (RX_READY if ch.rx_avail else 0x00)
        if reg == 1:                            # RR1 [S: bus.c]
            return RR1_IDLE
        if reg == 2:                            # RR2 [S: bus.c]
            return self.scc_vector() if chan == CH_B else ch.wr[2]
        if reg == 3:                            # RR3 (channel A) [S: bus.c]
            return 0x04 if (chan == CH_A and self.rxb_int()) else 0x00
        if reg == 8:                            # RR8: Rx data [S: bus.c]
            if ch.rx_avail:                     # only a waiting char
                ch.rx_avail = False             # reads out [C: 5c
                return ch.rx_data               # bite E — a re-read
            return 0x00                         # must not repeat it]
        return ch.wr[reg & 0x0F]                # WR read-back

    def write(self, mode, addr, value):
        value &= 0xFF
        r = self._reg(addr)
        if r is None:
            return
        chan, addrReg = r
        ch = self.ch[chan]
        reg = ch.ptr if ch.ptr else (addrReg & 0x0F)
        ch.ptr = 0                             # pointer auto-resets [S]
        if reg == 0:
            # WR0: command + register pointer [S: bus.c]
            ptr = value & 0x07
            cmd = (value >> 3) & 0x07
            ch.ptr = (ptr | 0x08) if cmd == 1 else ptr
            # commands 2-7: no state we model [S: bus.c]
            return
        if reg == 8:
            # WR8: Tx data [S: bus.c]
            if chan == CH_B:
                self.output.append(value)      # console transmit
            return
        ch.wr[reg & 0x0F] = value
        # WR2 (vector) and WR9 (master int control) are shared
        # physical registers — keep both channels coherent [S: bus.c]
        if reg == 2 or reg == 9:
            self.ch[CH_A].wr[reg] = value
            self.ch[CH_B].wr[reg] = value
