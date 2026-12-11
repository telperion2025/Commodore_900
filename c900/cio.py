"""Z8036 CIO parallel/counter-timer ports (Tier 2, milestone 5c).

The C900 carries two Z8036 CIOs on the standard-I/O bus [S: Michal
Pleban's commodore-900-emulator src/bus.c io_read/io_write port
router]:

- CIO1 (U78), ports 0x0000-0x007F: the keyboard interface and the
  CT3 counter-timer the Coherent kernel uses as its 100 Hz system
  tick. The CIO register file is mapped directly: register n lives
  at port 0x0001 + 2*n (reg = (port >> 1) & 0x3F) [S: bus.c
  "(port >> 1) & 0x3F"]. Register 0x00 is the MICR (port 0x0001),
  0x02 the Port A interrupt vector PAIV (port 0x0005), 0x04 the
  CT3 interrupt vector CTIV (port 0x0009), 0x08 the Port A command
  and status PACS (port 0x0011 — the keyboard status the boot
  ROM's getchar polls), 0x0C the CT3 command and status CSC (port
  0x0019), 0x0D/0x0F the Port A/Port C data registers PADATA/
  PCDATA (ports 0x001B/0x001F — key data and auxiliary status in
  the getchar protocol [C: getchar at 0x104a]), 0x1A/0x1B the CT3
  time constant (ports 0x0035/0x0037), 0x1E the CT3 mode
  specification (port 0x003D) [S: bus.c CT3 tick + the Coherent
  kernel's clock setup writes].
- CIO2 (U66), ports 0x0080-0x00FF: a plain register file. Its
  block includes the Z8010 MMU's Special I/O port-lows 0xF8/0xFC,
  so the machine attaches CIO2 around them (CIO2_RANGES) rather
  than shadowing MMU cycles [S: bus.c; docs/06 §10].

Tier 2 behaviour [S: Pleban bus.c, replacing the Tier-1 zero-read
contract of milestone 3f — the Coherent kernel programs the real
register semantics and reads them back]:
- 64-byte register file: writes store, reads read back;
- reset latch: after power-on the chip is in reset and every
  register except the MICR reads 0x00 until software writes the
  MICR with bit 0 clear [S: bus.c cio1_reset / "In reset all regs
  read 0 except MICR"] — this is what makes the ROM's "CIO1 (U78)
  register test" pass against a live file;
- CT3 counter-timer: the CSC command nibble (bits 7:5) applies
  commands to the IP/IUS/IE bits rather than storing raw
  (1=clear IP+IUS, 2=set IUS, 3=clear IUS, 4=set IP, 5=clear IP,
  6=set IE, 7=clear IE); GCB (bit 2) is read/write; TCB (bit 1)
  is the software trigger, honoured when the counter is stopped
  or the REB retrigger-enable (mode register bit 2) is set;
  tick() accumulates steps while the counter runs in continuous
  mode (mode bit 7) and sets the CSC IP (bit 5) at a period
  scaled from the programmed time constant [S: bus.c machine_run
  CT3 accumulator, clamped 2000..60000 steps];
- keyboard channel (CIO1 only): press() latches a key immediately
  — the key drives PA7 and sets the PACS IP (bit 5) without
  needing a read [S: the Coherent kernel's kb.c services the
  keyboard from the Port A interrupt]; reading PADATA returns the
  latched key (the ROM masks 0x7F) and clears ready+IP, reading
  PCDATA returns the accept status (bit 2 clear) while a key is
  latched; both data-register reads fall back to plain read-back
  so the ROM register test passes at port 0x001B [C: boot traces].
- key release (break): release() queues a break event for a scan
  code. The keyboard MCU reports releases with bit 7 of the scan
  code set [S: PyReveng3 examples/CBM900/example_kbd.py, "key
  release marked by bit 7"], so PADATA hands code|0x80; the host
  sees the release through PCDATA bit 2 (AUX_BREAK), which reads
  1 while a break is latched and 0 for a make [C: the Coherent
  kernel's Port A ISR reads port 0x001F, ANDs 0x0004 into its
  make/break flag (kernel 0x3e252e) and strips PADATA bit 7 with
  RES 7 (0x3e2540); the ROM getchar accepts a key only with bit 2
  clear]. How the MCU's serial byte reaches PA7/PC2 on the board
  is [TBD]; both readers agree on the observable contract above.

Interrupt model (machine layer, milestone 5c):
- pa_interrupt(): Port A interrupt pending = PACS IP & IE and the
  MICR master enable, vector from PAIV (register 2) [S: Pleban
  kb.c-style — NO mode-control gate; the Coherent kb driver
  enables Rx interrupts through PACS IE];
- ct3_interrupt(): CT3 pending = CSC IP & IE and MICR MIE, vector
  from CTIV (register 4) with the low three bits cleared when the
  MICR's CTVIS bit (bit 2) asks for a status-modified vector
  [S: bus.c machine_run interrupt aggregation].

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

CIO1_LO = 0x0000            # CIO1 (U78) block base [S: bus.c]
CIO1_HI = 0x007F            # CIO1 block end [S: bus.c]
CIO2_LO = 0x0080            # CIO2 (U66) block base [S: bus.c]
CIO2_HI = 0x00FF            # CIO2 block end [S: bus.c]
# CIO2 must not shadow the Z8010 MMU SIO port-lows [S: docs/06 §10]
CIO2_RANGES = ((0x0080, 0x00F7), (0x00FD, 0x00FF))

# register file indices (reg = (port >> 1) & 0x3F) [S: bus.c]
REG_MICR = 0x00            # master interrupt control: MIE=bit7, reset=bit0
REG_PAIV = 0x02            # Port A interrupt vector [S: kb driver setup]
REG_CTIV = 0x04            # CT3 interrupt vector [S: bus.c "CTIV"]
REG_PACS = 0x08            # Port A command & status (port 0x0011) [C]
REG_CSC = 0x0C             # CT3 command & status (port 0x0019) [S: bus.c]
REG_PADATA = 0x0D          # Port A data (port 0x001B) [C]
REG_PCDATA = 0x0F          # Port C data / aux status (port 0x001F) [C]
REG_TC_MSB = 0x1A          # CT3 time constant, high (port 0x0035) [S: bus.c]
REG_TC_LSB = 0x1B          # CT3 time constant, low (port 0x0037) [S: bus.c]
REG_CT3MODE = 0x1E         # CT3 mode spec (port 0x003D) [S: bus.c]

MICR_MIE = 0x80            # master interrupt enable [S: bus.c]
MICR_CTVIS = 0x04          # CT vector includes status [S: bus.c]
CS_IUS = 0x80              # command/status bit 7: interrupt under service
CS_IE = 0x40              # bit 6: interrupt enable
CS_IP = 0x20              # bit 5: interrupt pending
CS_GCB = 0x04             # CSC bit 2: gate command bit (R/W) [S: bus.c]
CS_TCB = 0x02             # CSC bit 1: trigger command bit [S: bus.c]
MODE_CONT = 0x80           # CT3 mode bit 7: continuous [S: bus.c]
MODE_REB = 0x04            # CT3 mode bit 2: retrigger enable [S: bus.c]

KEY_READY = 0x02           # PACS bit 1 as the ROM's getchar reads it [C]
AUX_ACCEPT = 0x00          # PCDATA bit 2 clear: accept the key [C]
AUX_BREAK = 0x04           # PCDATA bit 2 set: latched key is a release
                           # [C: kernel ISR "and r1,#4", docs/07 §15.7]
KEY_BREAK = 0x80           # break code = make code | 0x80 [S: PyReveng3
                           # CBM900 keyboard MCU notes]

# legacy port aliases (getchar protocol, milestone 3f) [C]
KBD_STATUS = 0x0011
KBD_DATA = 0x001B
KBD_AUX = 0x001F

# CT3 tick period clamp, in machine steps [S: bus.c machine_run]
_TICK_MIN = 2000
_TICK_MAX = 60000


def _apply_command(cs, v):
    """Apply a Z8036 command/status register write: the command
    nibble (bits 7:5 of the written byte) drives the IP/IUS/IE bits
    [S: bus.c CIO1 reg 0x0C handler]."""
    cmd = (v >> 5) & 0x07
    if cmd == 1:
        cs &= ~(CS_IP | CS_IUS)      # clear IP + IUS
    elif cmd == 2:
        cs |= CS_IUS                 # set IUS
    elif cmd == 3:
        cs &= ~CS_IUS                # clear IUS
    elif cmd == 4:
        cs |= CS_IP                  # set IP
    elif cmd == 5:
        cs &= ~CS_IP                 # clear IP
    elif cmd == 6:
        cs |= CS_IE                  # set IE
    elif cmd == 7:
        cs &= ~CS_IE                 # clear IE
    return cs


class Z8036CIO:
    """Z8036 CIO, Tier 2: register file + reset latch + CT3 timer
    (+ the CIO1 keyboard channel).

    keyboard=True selects the CIO1 keyboard channel; CIO2 is built
    with keyboard=False.
    """

    def __init__(self, name="CIO", keyboard=False):
        self.name = name
        self.keyboard = keyboard
        self.regs = [0] * 64         # the register file [S: bus.c]
        self.writes = {}             # port -> last byte written (log)
        self.in_reset = True         # reset latch [S: bus.c cio1_reset]
        # CT3 counter state [S: bus.c ct3_running / ct3_accum]
        self.ct3_running = False
        self.ct3_accum = 0
        # keyboard channel state
        self._queue = []              # pending (code, is_break) events
        self._latched = None         # key handed to the data register
        self._ready = False          # a key is latched [C: getchar]
        self._break = False          # the latched key is a release

    # ------------------------------------------------ keyboard input

    def press(self, key):
        """Latch a single character (ASCII; the ROM masks 0x7F).

        The key drives PA7 immediately: it is promoted out of the
        queue and sets the PACS interrupt-pending bit without a
        read having to happen first [S: the kernel's kb.c services
        Port A from the interrupt, not from a poll]."""
        self._enqueue(ord(key[:1]) & 0x7F, False)

    def release(self, key):
        """Queue the release (break) of a scan code: PADATA hands
        code|0x80 and PCDATA bit 2 reads 1 while it is latched
        [S: PyReveng3 MCU notes; C: kernel ISR, docs/07 §15.7]."""
        self._enqueue(ord(key[:1]) & 0x7F, True)

    def _enqueue(self, code, is_break):
        if not self.keyboard:
            raise ValueError("%s has no keyboard channel" % self.name)
        self._queue.append((code, is_break))
        self._poll()

    def type(self, text):
        """Queue a string of characters."""
        for ch in text:
            self.press(ch)

    def _poll(self):
        if self._queue and not self._ready:
            code, is_break = self._queue.pop(0)
            self._latched = code | (KEY_BREAK if is_break else 0)
            self._break = is_break
            self._ready = True
            # key available: raise the Port A interrupt [S: kb.c]
            self.regs[REG_PACS] |= CS_IP

    # ------------------------------------------------- CT3 counter

    def tick(self, steps=1):
        """Advance the CT3 down-counter (machine steps)."""
        if not (self.ct3_running and (self.regs[REG_CT3MODE] & MODE_CONT)):
            return
        tc = ((self.regs[REG_TC_MSB] << 8) | self.regs[REG_TC_LSB])
        period = tc >> 1                       # [S: bus.c "tc>>1"]
        if period < _TICK_MIN:
            period = _TICK_MIN
        elif period > _TICK_MAX:
            period = _TICK_MAX
        self.ct3_accum += steps
        if self.ct3_accum >= period:
            self.ct3_accum = 0
            self.regs[REG_CSC] |= CS_IP        # expiry: set IP [S: bus.c]

    # ------------------------------------------------ interrupt model

    def pa_interrupt(self):
        """Port A (keyboard) interrupt pending, with its vector
        (None when not pending) [S: kb.c — no mode-control gate]."""
        cs = self.regs[REG_PACS]
        if ((cs & CS_IP) and (cs & CS_IE)
                and (self.regs[REG_MICR] & MICR_MIE)):
            return self.regs[REG_PAIV] & 0xFF
        return None

    def ct3_interrupt(self):
        """CT3 (system tick) interrupt pending, with its vector
        (None when not pending) [S: bus.c machine_run]."""
        cs = self.regs[REG_CSC]
        if ((cs & CS_IP) and (cs & CS_IE)
                and (self.regs[REG_MICR] & MICR_MIE)):
            vec = self.regs[REG_CTIV] & 0xFF
            if self.regs[REG_MICR] & MICR_CTVIS:
                vec &= ~0x07                 # status-modified vector
            return vec
        return None

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        reg = (addr >> 1) & 0x3F
        if reg == REG_PADATA and self.keyboard:
            if self._ready:
                key = self._latched          # reading the data register
                self._ready = False          # consumes the key [C]
                self._latched = None
                self._break = False
                self.regs[REG_PACS] &= ~CS_IP
                return key
            return self.regs[reg]            # read-back (bypasses the
                                             # reset latch so the ROM
                                             # register test passes at
                                             # port 0x001B) [C]
        if reg == REG_PCDATA and self.keyboard:
            if self._ready:
                # bit 2: 0 = make (accept), 1 = break [C: kernel ISR]
                return AUX_BREAK if self._break else AUX_ACCEPT
            return self.regs[reg]
        if self.in_reset and reg != REG_MICR:
            return 0x00                      # reset latch [S: bus.c]
        return self.regs[reg]

    def write(self, mode, addr, value):
        value &= 0xFF
        reg = (addr >> 1) & 0x3F
        self.writes[addr] = value
        if reg == REG_MICR:
            # MICR: bit 0 is the reset state — writing it CLEAR
            # leaves reset [S: bus.c]
            if not (value & 0x01):
                self.in_reset = False
            self.regs[REG_MICR] = value
            return
        if reg == REG_PACS and self.keyboard:
            # Port A command & status: the command nibble drives the
            # IP/IUS/IE bits (the ROM getchar's acknowledge strobe is
            # exactly a "clear IP" command 1) [S: Z8036; C: 0x20 strobe]
            cs = _apply_command(self.regs[REG_PACS], value)
            self.regs[REG_PACS] = cs
            return
        if reg == REG_CSC:
            # CT3 command & status [S: bus.c reg 0x0C handler]
            cs = _apply_command(self.regs[REG_CSC], value)
            cs = (cs & ~CS_GCB) | (value & CS_GCB)     # GCB R/W
            if value & CS_TCB:                          # software trigger
                if (not self.ct3_running
                        or (self.regs[REG_CT3MODE] & MODE_REB)):
                    self.ct3_running = True
                    self.ct3_accum = 0
            self.regs[REG_CSC] = cs
            return
        self.regs[reg] = value
