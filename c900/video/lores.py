"""Low-resolution console card (milestone 4b, Tier 1).

The C900's console card is a 6845-family CRTC (MOS 8563 VDC class:
the ROM's own HD6845_PARAMS table at 0x434A, R0-R15, is written to
it verbatim [C — boot-ROM port trace]) driving an 80x25 text screen
of 16-bit cells (character byte + attribute byte, 160 bytes per
row) [C — VRAM write trace: cursor addresses advance in 80-word
rows, R14/R15 = row*80+col word units].

Pinned empirically from the boot ROM's port traffic on the lo-res
path (probe segment 0x37 answers, NSPOFF=2) [C]:

- I/O ports: 0x0410 CRTC register select, 0x0412 CRTC register
  data, 0x0418 card strobe (ROM writes 0x00 before the register
  init, 0x28 after it; role beyond latching not modelled [TBD 4c]).
  The setup sequence (ROM 0x4232-0x4276): strobe 0x00, then
  (select, data) pairs R0-R15 straight from the ROM table, then
  strobe 0x28. Per output character the ROM updates the CRTC
  cursor R14/R15 (ROM 0x430e-0x431c).
- Video RAM: 4 KB used (80x25x2 = 4000 bytes) at physical
  0x370000-0x370FFF, the same segment the boot ROM's video probe
  writes first (logical 0x37:0x0000 with the MMU pass-through/own
  descriptor mapping it to physical 0x370000) [C]. Cell word layout:
  even byte = character code, odd byte = attribute (boot text uses
  attr 0x20; lores_setup's blank fill is char 0x07, attr 0x20 —
  rendered as blank below).

The CRTC register file is the 4a model (crtc6545.Crtc6545): the
8563's R0-R15 are 6845-encodable and the table matches, so the
console wires the ports straight into it. MA/cursor addresses count
16-bit CELLS (2 bytes), so the renderer converts cell numbers to
byte offsets [C — cursor 0xA0 = start of screen row 2].

6a-2 attribute work [C — Vol1.Low.Res boot census on the lores
config, docs/07 §19]: the surviving software writes only TWO
attribute values, both rendered as normal text — the boot ROM uses
attr 0x20 (4b pin) and the Coherent lo-res kernel uses attr 0x07
exclusively. The Coherent kernel also writes its cell words
BYTE-SWAPPED vs the ROM console: char in the HIGH byte, attr 0x07
in the low byte (char at odd VRAM offsets). The renderer therefore
auto-detects the cell byte order per screen (console_text/cells/
render) while text() keeps the historical ROM-order decode.

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

LORES_REG_PORT = 0x0410     # CRTC register select [C: ROM 0x4264]
LORES_DATA_PORT = 0x0412     # CRTC register data [C: ROM 0x426c]
LORES_STROBE_PORT = 0x0418   # card strobe [C: ROM 0x4232/0x4276]

VRAM_BASE = 0x370000         # physical [C: lo-res VRAM write trace]
VRAM_SIZE = 0x4000           # 16 KB card VRAM window [S: 8563-class]


class LoresConsole:
    """Console card: CRTC ports + character VRAM + text renderer."""

    def __init__(self, name='LORES_CONSOLE'):
        self.name = name
        from c900.video.crtc6545 import Crtc6545
        self.crtc = Crtc6545()
        self.crtc.addr_port = LORES_REG_PORT
        self.crtc.data_port = LORES_DATA_PORT
        self.vram = bytearray(VRAM_SIZE)
        self.strobe = None       # last 0x0418 value [TBD 4c: role]
        self.strobe_log = []

    # ---------------------------------------------------- I/O ports

    def read(self, mode, addr):
        if addr == LORES_REG_PORT:
            # select-port read: status register on 6845-family parts
            return self.crtc.read_status()
        if addr == LORES_DATA_PORT:
            return self.crtc.read_data()
        return 0x00

    def write(self, mode, addr, value):
        v = value & 0xFF
        if addr == LORES_REG_PORT:
            self.crtc.select_register(v)
        elif addr == LORES_DATA_PORT:
            self.crtc.write_data(v)
        elif addr == LORES_STROBE_PORT:
            self.strobe = v
            self.strobe_log.append(v)

    def read_w(self, mode, addr):
        return self.read(mode, addr)

    def write_w(self, mode, addr, value):
        self.write(mode, addr, value)

    # ---------------------------------------------------- rendering

    def screen_geometry(self):
        """(columns, rows, start cell) from the CRTC register file
        (R1 horizontal displayed, R6 vertical displayed, R12/R13
        display start) — the boot ROM programs 80/25/0 [C]."""
        return self.crtc.regs[1], self.crtc.regs[6], \
            self.crtc.start_address

    def cell(self, row, col):
        """(char, attr) at a screen cell."""
        cols, rows, start = self.screen_geometry()
        idx = (start + row * cols + col) * 2
        return self.vram[idx], self.vram[idx + 1]

    def text(self, blank_char=' '):
        """Render the visible screen from VRAM (static refresh).

        Cells are (char, attr) words; control codes render as the
        blank fill (the ROM's cleared cells hold char 0x07 [C]).
        Tier 1 ignores the attribute byte [TBD 4c: attributes,
        reverse video, H-19 escape handling]."""
        cols, rows, start = self.screen_geometry()
        lines = []
        for r in range(rows):
            out = []
            for c in range(cols):
                ch = self.vram[(start + r * cols + c) * 2]
                out.append(chr(ch) if 0x20 <= ch < 0x7F else blank_char)
            lines.append("".join(out))
        return lines

    def text_joined(self):
        """Screen as one string with newlines (gate assertions)."""
        return "\n".join(self.text())

    # ------------------------------------------- 6a-2 attribute decode

    def cell_order(self):
        """Auto-detect the cell byte order of the visible screen.

        The boot ROM's console writes (char, attr) as char at the
        even offset, attr odd [C — 4b]. The Coherent lo-res kernel
        writes its cells byte-swapped: char in the high (odd) byte,
        attr 0x07 in the low byte [C — Vol1.Low.Res boot census,
        docs/07 §19]. Heuristic: count printable-ASCII bytes at the
        even vs odd offsets of the visible cells; the side with more
        printables is the character side. Tie → ROM order.
        """
        cols, rows, start = self.screen_geometry()
        even = odd = 0
        for r in range(rows):
            for c in range(cols):
                idx = (start + r * cols + c) * 2
                if 0x20 <= self.vram[idx] < 0x7F:
                    even += 1
                if 0x20 <= self.vram[idx + 1] < 0x7F:
                    odd += 1
        return 'coherent' if odd > even else 'rom'

    def cells(self):
        """Visible screen as rows of (char, attr) cells, with the
        cell byte order auto-detected (see cell_order)."""
        cols, rows, start = self.screen_geometry()
        order = self.cell_order()
        grid = []
        for r in range(rows):
            row = []
            for c in range(cols):
                idx = (start + r * cols + c) * 2
                if order == 'coherent':
                    row.append((self.vram[idx + 1], self.vram[idx]))
                else:
                    row.append((self.vram[idx], self.vram[idx + 1]))
            grid.append(row)
        return grid

    def console_text(self, blank_char=' '):
        """Character decode under the auto-detected byte order (the
        Coherent lo-res console swaps char/attr vs the ROM console
        [C]). Non-printables render as blank_char."""
        return ["".join(
            chr(ch) if 0x20 <= ch < 0x7F else blank_char
            for (ch, _a) in row) for row in self.cells()]

    def console_text_joined(self):
        """console_text() as one string with newlines (gates)."""
        return "\n".join(self.console_text())

    @staticmethod
    def attr_flags(attr):
        """Decode an attribute byte into display effects.

        Surviving software writes only attr 0x20 (ROM console) and
        attr 0x07 (Coherent), both normal text [C — docs/07 §19],
        so every effect bit below is [S — Hughes spec §2.1.4 option
        B: "reverse video, flash, underline, half-brightness"; exact
        bit meanings TBD: no observed write sets any of them]:

        - bit 7 (0x80): flash
        - bit 6 (0x40): reverse video
        - bit 4 (0x10): underline
        - bit 3 (0x08): half-brightness
        - remaining bits (0-2, 5): foreground shade field, no
          effect modelled [TBD]
        """
        return {
            'flash': bool(attr & 0x80),
            'reverse': bool(attr & 0x40),
            'underline': bool(attr & 0x10),
            'half_bright': bool(attr & 0x08),
        }

    def render(self):
        """Rendered screen rows as (char, flags) per cell: attribute
        effects applied to rendered output (6a-2 gate). flags is
        the attr_flags() dict for the cell's attribute byte."""
        return [[(chr(ch) if 0x20 <= ch < 0x7F else ' ',
                  self.attr_flags(a)) for (ch, a) in row]
                for row in self.cells()]
