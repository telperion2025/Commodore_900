"""Hi-resolution console video card (milestone 4c, Tier 1).

The C900's hi-resolution video card answers the boot ROM's FIRST
video probe (physical segment 0x3E, ahead of the lo-res probe at
0x37) and carries a 1024x800 monochrome bitmap: 102400 bytes
(0x19000) of VRAM at physical 0x3E0000 [C — probe trace: attaching
the window makes the ROM take the hi-res path, NSPOFF=1, and the
ROM's MMU descriptor writes program logical segments 0x3A/0x3B to
bases 0x3E00/0x3F00, i.e. phys 0x3E0000/0x3F0000; the glyph
console's two clear windows 0x3A00:0x0000+0x8000 words and
0x3B00:0x0000+0x4800 words sum to exactly 0x19000 bytes].

Console output on this card is drawn by the ROM's glyph console
("HiResPutChar", ROM 0x20cc; putchar 0x0fc2 dispatches on the
console-mode byte at 1:0x17ff being non-zero, which the monitor's
console-setup routine sets to the probe result).  Every character
is rendered as pixel data from the ROM's chargen at 0x45FE:
66-byte records (33 words; word 4 = (code << 8) | 0x0010, pixel
words 9..30) copied word-per-scanline [C — byte-level correlation
of the echoed 'a' with its chargen record].

Pinned empirically from real-ROM boots on the hires config [C]:

- Bitmap layout: 128-byte scanlines (1024 px at 1 bpp); text rows
  in 22-scanline boxes at window offset 0x1200 + n*0x1000 (row
  pitch 0x1000 = 32 scanlines); 64 columns of 2-byte cells (16 px
  per character), 24 rows fit the 0x19000-byte window.
- A glyph render writes the chargen record's words 9..30 to the
  cell's scanlines 0..21 exactly, so a rendered cell EQUALS the
  chargen template and text() decodes by strict template match
  (no fuzzy scoring needed).

Tier 1 scope: static refresh from VRAM only.  The 8563-class VDC
register ports of the real card are not yet pinned [TBD later
milestone]; the card is modelled as pure memory presence plus the
renderer, which is all the boot ROM's monitor path exercises.

House conventions: Python stdlib only; [C]/[S]/[TBD] per docs/07.
"""

VRAM_BASE = 0x3E0000         # physical [C: probe segment 0x3E]
VRAM_SIZE = 0x19000          # 1024x800 / 8 [C: clear-window sum]

SCANLINE = 0x80              # bytes per scanline (1024 px, 1 bpp) [C]
ROW_BASE = 0x1200            # window offset of text row 0 [C]
ROW_PITCH = 0x1000           # bytes between text rows (32 scanlines) [C]
ROW_SCANLINES = 22           # glyph box height [C]
COLS = 64                    # 2-byte cells x 64 = one scanline [C]

CHARGEN = 0x45FE             # chargen base in the boot ROM image [C]
GLYPH_BYTES = 66             # bytes per chargen record [C: ROM 0x2186]
TPL_FIRST = 9                # first pixel word of a record [C]
TPL_ROWS = 22                # pixel words 9..30 = the rendered window [C]


class HiResConsole:
    """Hi-res bitmap card: VRAM window + chargen template renderer.

    rom_image: the 0x8000-byte interleaved boot ROM image
    (c900.loader.interleave_boot_roms); when given, the chargen
    templates are extracted from it and text() can decode the
    screen.  Without it the card still answers the probe and holds
    VRAM; text() renders only blank/unknown cells [TBD: not needed
    before the disk-boot milestone].
    """

    def __init__(self, rom_image=None):
        self.vram = bytearray(VRAM_SIZE)
        self.templates = {}       # char code -> tuple of 22 pixel words
        self._rev = {}            # pixel words -> lowest char code
        if rom_image is not None:
            self.load_chargen(rom_image)

    # ---------------------------------------------------- chargen

    def load_chargen(self, rom_image):
        """Extract the 66-byte chargen records for the printable
        ASCII range [C: record word 4 = (code << 8) | 0x0010]."""
        if len(rom_image) < CHARGEN + GLYPH_BYTES * 0x7F:
            raise ValueError('boot image too small for the chargen')
        self.templates = {}
        self._rev = {}
        for code in range(0x20, 0x7F):
            base = CHARGEN + code * GLYPH_BYTES
            words = tuple(
                (rom_image[base + 2 * i] << 8) |
                rom_image[base + 2 * i + 1]
                for i in range(TPL_FIRST, TPL_FIRST + TPL_ROWS))
            self.templates[code] = words
            # a header sanity check: word 4 identifies the record
            # [C: word 4 = (code << 8) | 0x0010]
            head = (rom_image[base + 8] << 8) | rom_image[base + 9]
            if head != ((code << 8) | 0x0010):
                raise ValueError(
                    'chargen record %d has unexpected header %#06x'
                    % (code, head))
            if words not in self._rev:
                self._rev[words] = code
        return self.templates

    # ---------------------------------------------------- geometry

    def screen_geometry(self):
        """(cols, rows) of the decoded text grid [C]."""
        rows = 0
        while (ROW_BASE + rows * ROW_PITCH + ROW_SCANLINES * SCANLINE
               <= VRAM_SIZE):
            rows += 1
        return COLS, rows

    def cell_words(self, row, col):
        """The 22 pixel words of one text cell (test/debug aid)."""
        base = ROW_BASE + row * ROW_PITCH + col * 2
        return tuple(
            (self.vram[base + s * SCANLINE] << 8) |
            self.vram[base + s * SCANLINE + 1]
            for s in range(ROW_SCANLINES))

    def stamp(self, row, col, code):
        """Write a chargen glyph into the bitmap (test helper):
        what the ROM's glyph console does for one character."""
        words = self.templates[code]
        base = ROW_BASE + row * ROW_PITCH + col * 2
        for s in range(ROW_SCANLINES):
            self.vram[base + s * SCANLINE] = words[s] >> 8
            self.vram[base + s * SCANLINE + 1] = words[s] & 0xFF
        return self

    # ---------------------------------------------------- renderer

    def text(self, blank_char=' '):
        """Static refresh: decode the 64x24 text grid from the
        bitmap by strict chargen-template match [C: a glyph render
        writes the record's pixel words verbatim, so equality is
        exact; cells matching several codes decode to the lowest
        code, unmatched non-empty cells to '?' (none observed in
        practice)]."""
        cols, rows = self.screen_geometry()
        lines = []
        for r in range(rows):
            out = []
            for c in range(cols):
                cell = self.cell_words(r, c)
                if not any(cell):
                    out.append(blank_char)
                elif cell in self._rev:
                    out.append(chr(self._rev[cell]))
                else:
                    out.append('?')
            lines.append(''.join(out))
        return lines

    def text_joined(self):
        """Screen as one string with newlines (gate assertions)."""
        return '\n'.join(self.text())

    # ------------------------------------------- bus device (Tier 1)

    def read(self, mode, addr):
        return 0x00               # no register ports pinned yet [TBD]

    def write(self, mode, addr, value):
        pass                      # writes logged nowhere: no ports [TBD]
