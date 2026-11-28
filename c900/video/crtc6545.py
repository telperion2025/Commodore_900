"""Motorola 6845 / MOS 6545 CRTC model (Tier 1 text console)."""

class Crtc6545:
    """Minimal 6845 CRTC: register file + character output to console."""

    # Register names
    R0 = 0   # Horizontal total
    R1 = 1   # Horizontal displayed
    R2 = 2   # Horizontal sync position
    R3 = 3   # Horizontal sync width
    R4 = 4   # Vertical total
    R5 = 5   # Vertical total adjust
    R6 = 6   # Vertical displayed
    R7 = 7   # Vertical sync position
    R8 = 8   # Interlace mode
    R9 = 9   # Max scan line
    R10 = 10 # Cursor start
    R11 = 11 # Cursor end
    R12 = 12 # Start address high
    R13 = 13 # Start address low
    R14 = 14 # Cursor high
    R15 = 15 # Cursor low
    R16 = 16 # Light pen high
    R17 = 17 # Light pen low

    def __init__(self):
        self.regs = [0] * 18
        self.addr_reg = 0  # selected register
        self.cursor_pos = 0
        self.start_addr = 0

    def read(self, mode, addr):
        # Status register (port 0x00fc or similar)
        return 0

    def write(self, mode, addr, value):
        v = value & 0xFF
        # If addr is the address register port, select register
        if addr in (0x00FC, 0x01FC):
            self.addr_reg = v & 0x1F
            return
        # If addr is the data register port, write to selected register
        if addr in (0x0FF8, 0x0FFC, 0x08FC, 0x0CFC):
            if self.addr_reg < 18:
                self.regs[self.addr_reg] = v
            # R14/R15 = cursor position
            if self.addr_reg == 14:
                self.cursor_pos = (self.cursor_pos & 0x00FF) | (v << 8)
            elif self.addr_reg == 15:
                self.cursor_pos = (self.cursor_pos & 0xFF00) | v
            elif self.addr_reg == 12:
                self.start_addr = (self.start_addr & 0x00FF) | (v << 8)
            elif self.addr_reg == 13:
                self.start_addr = (self.start_addr & 0xFF00) | v
            # Treat writes to data port as character output for console
            if 0x20 <= v < 0x7F or v in (0x0A, 0x0D):
                if v == 0x0A or v == 0x0D:
                    print()
                else:
                    print(chr(v), end="", flush=True)
            return
        # Other ports: accept silently
