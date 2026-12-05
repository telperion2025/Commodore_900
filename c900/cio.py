"""Z8036 CIO parallel/counter-timer ports (Tier 1, milestone 3f).

The C900 carries two Z8036 CIOs on the standard-I/O bus [S: Michal
Pleban's commodore-900-emulator src/emul.asm port router and
src/cio.asm / src/cio2.asm]:

- CIO1 (U78), ports 0x0000-0x007F: the keyboard interface. The CIO
  register file is mapped directly: register n lives at port
  0x0001 + 2*n, so port 0x0011 is register 8 (keyboard status),
  port 0x001B is register 0xD (key data) and port 0x001F is
  register 0xF (auxiliary status) [C: inferred from the boot ROM's
  getchar at 0x104a, which polls port 0x0011 for bit 1 (key ready),
  reads the key from port 0x001B masking 0x7F, checks port 0x001F
  bit 2 (0 = accept), and finally writes port 0x0011 as the
  acknowledge strobe; PHK's CBM900 boot disassembly labels getchar
  at 0x104a].
- CIO2 (U66), ports 0x0080-0x00FF: a plain register file. Its block
  includes the Z8010 MMU's Special I/O port-lows 0xF8/0xFC, so the
  machine attaches CIO2 around them (CIO2_RANGES) rather than
  shadowing MMU cycles [S: emul.asm router; docs/06 §10].

Tier 1 behaviour (the zero-read contract): the boot ROM reads CIO
ports before any device model exists and expects 0x00 — the
"CIO1 (U78) register test" even walks writes over ports 0x0041-
0x004F and passes against all-zero reads [C: observed empirically;
a full write/read-back register file breaks the boot]. So every
CIO read returns 0x00 except the keyboard channel of CIO1, and
writes are logged but not read back. Real Z8036 semantics (command
register state machine, handshake strobes, timers) are later-tier
work [TBD].

Keyboard channel: press() queues one key; register 8 reports bit 1
(key ready) until the ROM's getchar reads the key from register 0xD,
and getchar first strobes register 8 (write 0x20) before the data
read [C: observed in the getchar call chain 0x1074 -> 0x3f1e ->
0x3f2c/0x3f3c/0x3f40]. Reading the data register consumes the key.

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

CIO1_LO = 0x0000            # CIO1 (U78) block base [S: emul.asm]
CIO1_HI = 0x007F            # CIO1 block end [S: emul.asm]
CIO2_LO = 0x0080            # CIO2 (U66) block base [S: emul.asm]
CIO2_HI = 0x00FF            # CIO2 block end [S: emul.asm]
# CIO2 must not shadow the Z8010 MMU SIO port-lows [S: docs/06 §10]
CIO2_RANGES = ((0x0080, 0x00F7), (0x00FD, 0x00FF))

KBD_STATUS = 0x0011          # CIO1 register 8: keyboard status [C]
KBD_DATA = 0x001B           # CIO1 register 0xD: key data [C]
KBD_AUX = 0x001F            # CIO1 register 0xF: auxiliary status [C]
KEY_READY = 0x02            # register 8 bit 1: a key is available [C]
AUX_ACCEPT = 0x00           # register 0xF bit 2 clear: accept key [C]


class Z8036CIO:
    """Z8036 CIO, Tier 1: zero-read register file + keyboard queue.

    keyboard=True selects the CIO1 keyboard channel; CIO2 is built
    with keyboard=False (plain zero-read file).
    """

    def __init__(self, name="CIO", keyboard=False):
        self.name = name
        self.keyboard = keyboard
        self.writes = {}          # port -> last byte written (log only)
        self._queue = []          # pending keys (ASCII strings)
        self._latched = None      # key handed to the data register
        self._ready = False       # register 8 bit 1 state

    # ------------------------------------------------ keyboard input

    def press(self, key):
        """Queue a single character (ASCII; the ROM masks 0x7F)."""
        if not self.keyboard:
            raise ValueError("%s has no keyboard channel" % self.name)
        self._queue.append(key[:1])

    def type(self, text):
        """Queue a string of characters."""
        for ch in text:
            self.press(ch)

    def _poll(self):
        if self._queue and not self._ready:
            self._latched = ord(self._queue.pop(0)) & 0x7F
            self._ready = True

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        if not self.keyboard:
            return 0x00            # zero-read contract [C Tier 1]
        self._poll()
        if addr == KBD_STATUS:
            return KEY_READY if self._ready else 0x00
        if addr == KBD_DATA:
            if not self._ready:
                return 0x00
            key = self._latched     # reading the data register consumes
            self._ready = False     # the key [C: getchar protocol]
            self._latched = None
            return key
        if addr == KBD_AUX:
            return AUX_ACCEPT      # bit 2 clear: accept the key [C]
        return 0x00                # zero-read contract [C Tier 1]

    def write(self, mode, addr, value):
        value &= 0xFF
        self.writes[addr] = value  # log; no read-back [C Tier 1]
