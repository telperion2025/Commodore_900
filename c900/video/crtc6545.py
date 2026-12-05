"""MOS 6545-1 CRT controller (milestone 4a, Tier 1).

The C900's server console is a memory-mapped video system driven by
a 6545-1 CRTC ("6845") presenting a Heath H-19 / Zenith Z-19 style
terminal [S docs/01 §2, docs/02 §1.5 — recovered Coherent kernel
video driver]. The chip is the Commodore Semiconductor Group MOS
6545-1; this model follows its data sheet [S: MOS Technology
"6545-1 CRT Controller" data sheet, archive.org stream crtc6545,
Figure 3 "Internal Register Summary"]:

- 5-bit address register (RS low) selects one of 32 registers;
  reads with RS low return the status register;
- R0-R17, the classic 6845 register set (Figure 3): R0 horizontal
  total, R1 horizontal displayed, R2 HSYNC position, R3 sync
  widths (bits 0-3 HSYNC character clocks, bits 4-7 VSYNC scan
  lines, 0 = 16), R4 vertical total (rows-1), R5 vertical total
  adjust (scan lines, 5 bits), R6 vertical displayed, R7 VSYNC
  position, R8 mode control (bits 0-1 interlace, bit 2 refresh
  addressing: 0 = straight binary, 1 = row/column, bit 3 must be
  0, bit 4 display-enable skew, bit 5 cursor skew), R9 scan lines
  per row (5 bits), R10 cursor start (5-bit scan line + blink
  control), R11 cursor end, R12/R13 display start address (14
  bits), R14/R15 cursor position, R16/R17 light pen (read-only,
  latched by the LPEN strobe);
- the status register reports vertical blanking and the LPEN
  strobe; the LPEN bit sets on a strobe and clears when R16/R17
  is read [S: status-register description];
- R0-R11 are write-only (reads do not drive the data bus; unused
  bits of readable registers read 0) [S: Figure 3 notes]; R12-R17
  read back;
- R18-R31: the 6545-1 has registers beyond R17 (the data sheet's
  notes call out R31 as never driving the bus); Tier 1 accepts
  writes and reads 0x00 without modelling them [TBD 4c, refine
  against the recovered kernel driver];
- /RES clears and stops all internal scan counters without
  touching the register file [S: /RES signal description].

Character timing (for 4b's renderer): tick() advances one
character clock through the horizontal counter (0..R0), the scan
line counter (0..R9), the row counter (0..R4 with R5 adjust lines),
and the 14-bit refresh memory-address counter (increments through
the display window, restarts each row, reloads from the start
address each field). The light pen strobe latches the refresh
scan counter [S: LPEN signal description].

Empirical anchor: the boot ROM carries its own CRTC init table at
ROM 0x434A — 16 word entries of (register << 8) | value, R0-R15
[C: PHK hd6845_tab label; values dumped from the boot EPROMs]:
R0=0x61, R1=0x50, R2=0x52, R3=0x0F, R4=0x19, R5=0x06, R6=0x19,
R7=0x19, R8=0x02, R9=0x0D, R10=0x0B, R11=0x0C, R12=R13=0,
R14=R15=0 — an 80-column, 25-row, 14-scan-line-cell H-19-style
frame (ROM_HD6845_PARAMS below).

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

NUM_REGS = 32              # address register selects 0-31 [S]
LAST_MODELLED_REG = 17     # R18-R31 unmodelled Tier 1 [TBD]

# Status register bits (RS low read) [S: status-register description]
ST_VBLANK = 0x40           # vertical blanking in progress
ST_LPEN = 0x20             # light-pen strobe occurred (cleared by
                            # reading R16/R17)

# R8 mode-control bits [S: Figure 3 + mode-control description]
R8_ADDR_RC = 0x04          # 0 = straight binary, 1 = row/column
R8_DE_SKEW = 0x10          # delay display enable one character
R8_CUR_SKEW = 0x20         # delay cursor one character

# R10 cursor-start blink bits [TBD: refine against the recovered
# kernel driver; Motorola 6845 convention]
R10_BLINK_ENABLE = 0x20    # blink the cursor
R10_BLINK_32 = 0x40        # blink at 1/32 field instead of 1/16

# The boot ROM's own CRTC init table, ROM 0x434A [C: dumped from the
# boot EPROMs; 16 entries, (reg << 8) | value]
ROM_HD6845_PARAMS = (
    0x0061, 0x0150, 0x0252, 0x030F, 0x0419, 0x0506, 0x0619, 0x0719,
    0x0802, 0x090D, 0x0A0B, 0x0B0C, 0x0C00, 0x0D00, 0x0E00, 0x0F00,
)


class Crtc6545:
    """MOS 6545-1 register model + character-clock counters."""

    def __init__(self, addr_port=None, data_port=None):
        self.regs = [0x00] * NUM_REGS
        self.addr = 0                       # address register, 5 bits
        self.addr_port = addr_port           # bus ports (wiring [TBD 4b])
        self.data_port = data_port
        self._lp_strobe_seen = False         # status LPEN bit
        # scan counters (cleared by /RES, not by register writes) [S]
        self.h_count = 0        # character counter within the line
        self.row = 0            # character row within the field
        self.ra = 0             # scan line within the row
        self.ma = 0             # 14-bit refresh memory address counter
        self._row_start_ma = 0  # MA value at the start of this row
        self.display_enable = False
        self.hsync = False
        self.vsync = False
        self.in_vblank = False

    # ------------------------------------------------- register helpers

    @property
    def start_address(self):
        """Display start address (R12/R13), 14 bits."""
        return ((self.regs[12] & 0x3F) << 8) | self.regs[13]

    @property
    def cursor_address(self):
        """Cursor position (R14/R15), 14 bits."""
        return ((self.regs[14] & 0x3F) << 8) | self.regs[15]

    @property
    def light_pen(self):
        """Light-pen position (R16/R17), 14 bits."""
        return ((self.regs[16] & 0x3F) << 8) | self.regs[17]

    def load_rom_params(self, table=ROM_HD6845_PARAMS):
        """Load the boot ROM's HD6845 parameter table (R0-R15)."""
        for entry in table:
            self.select_register(entry >> 8)
            self.write_data(entry & 0xFF)

    # ------------------------------------------------ MPU interface

    def select_register(self, value):
        """Address-register write (RS low): 5-bit pointer [S]."""
        self.addr = value & 0x1F

    def write_data(self, value):
        """Register write (RS high) [S: Figure 3]."""
        value &= 0xFF
        n = self.addr
        if n > LAST_MODELLED_REG:
            self.regs[n] = value       # stored, unmodelled [TBD 4c]
            return
        # write-only bit masks per Figure 3 (unused bits read 0)
        masks = (0xFF, 0xFF, 0xFF, 0xFF, 0x7F, 0x1F, 0x7F, 0x7F,
                 0xFF, 0x1F, 0x7F, 0x1F, 0x3F, 0xFF, 0x3F, 0xFF,
                 0x3F, 0xFF)
        self.regs[n] = value & masks[n]
        if n == 12:                    # start address high
            self.regs[12] &= 0x3F
        if n == 14 or n == 16:         # cursor / light pen high
            self.regs[n] &= 0x3F

    def read_data(self):
        """Register read (RS high): R12-R17 read back, R0-R11 do
        not drive the bus (house open-bus convention 0x00) [S].
        Reading R16/R17 clears the status LPEN bit [S: status
        register description]."""
        n = self.addr
        if 12 <= n <= 17:
            if n in (16, 17):
                self._lp_strobe_seen = False
            return self.regs[n]
        return 0x00

    def read_status(self):
        """Status-register read (RS low) [S]."""
        return (ST_VBLANK if self.in_vblank else 0) | \
               (ST_LPEN if self._lp_strobe_seen else 0)

    # ------------------------------------------------- counters

    def reset_counters(self):
        """/RES: stop and clear the scan counters; the register file
        is unaffected [S: /RES signal description]."""
        self.h_count = self.row = self.ra = self.ma = 0
        self._row_start_ma = self.start_address
        self.display_enable = self.hsync = self.vsync = False
        self.in_vblank = False   # counters parked at the field top
        self._lp_strobe_seen = False

    def lp_strobe(self):
        """LPEN low-to-high edge: latch the refresh scan counter
        into R16/R17 and set the status bit [S]."""
        self.regs[16] = (self.ma >> 8) & 0x3F
        self.regs[17] = self.ma & 0xFF
        self._lp_strobe_seen = True

    def clear_lpen_flag(self):
        self._lp_strobe_seen = False

    # ------------------------------------------------ character clock

    def tick(self):
        """Advance one character clock [S: Figure 2 timing]."""
        r = self.regs
        h_total = r[0] + 1
        h_disp = r[1]
        scan_lines = r[9] + 1
        rows_total = r[4] + 1

        # display-enable window (straight-binary refresh addressing
        # only; row/column mode and skews are [TBD 4c])
        self.display_enable = (self.h_count < h_disp
                               and self.row < r[6]
                               and not self.in_vblank)
        self.hsync = (r[2] <= self.h_count < r[2] + (r[3] & 0x0F) + 1)
        self.vsync = (self.row == r[7] and self._vsync_line_window())

        if self.display_enable:
            self.ma = (self.ma + 1) & 0x3FFF   # refresh scan [S]

        self.h_count += 1
        if self.h_count >= h_total:
            self.h_count = 0
            self._end_of_line(scan_lines, rows_total, r)

    def _vsync_line_window(self):
        width = (self.regs[3] >> 4) or 16        # 0 means 16 lines [S]
        return (self.ra < width)

    def _end_of_line(self, scan_lines, rows_total, r):
        self.ra += 1
        if self.row >= rows_total:
            # vertical-adjust phase: R5 scan lines after the last
            # row finish the field [S: R5 description]
            if self.ra >= r[5]:
                self._end_of_field()
            return
        if self.ra < scan_lines:
            self.ma = self._row_start_ma        # restart the row
            return
        self.ra = 0
        self.row += 1
        if self.row >= r[6]:
            self.in_vblank = True
        if self.row < rows_total:
            # next displayed row: MA continues row-by-row through
            # the display, then holds through the blanked rows
            self._row_start_ma = (self._row_start_ma + r[1]) & 0x3FFF
            self.ma = self._row_start_ma
        elif r[5] == 0:
            self._end_of_field()

    def _end_of_field(self):
        self.row = 0
        self.ra = 0
        self.in_vblank = False
        self._row_start_ma = self.start_address
        self.ma = self._row_start_ma

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        if self.addr_port is None:
            return 0x00
        if addr == self.addr_port:
            return self.read_status()
        if addr == self.data_port:
            return self.read_data()
        return 0x00

    def write(self, mode, addr, value):
        if self.addr_port is None:
            return
        if addr == self.addr_port:
            self.select_register(value)
            return
        if addr == self.data_port:
            self.write_data(value)
