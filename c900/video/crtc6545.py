"""Motorola 6845 / MOS 6545 CRTC (Tier 1 text console)."""

class Crtc6545:
    def __init__(self):
        self.regs = [0] * 18
        self.addr_reg = 0
        self.cursor_pos = 0
        self.start_addr = 0
        self.char_count = 0
        # Character output is captured here (like SccConsole.text)
        # so tests can assert on it; the terminal echo below is a
        # convenience for interactive runs only.
        self.buffer = []

    def read(self, mode, addr):
        if addr in (0x00FC, 0x01FC):
            # Status register: bit 7 = VBL, bit 6 = HBL, bit 5 = LP
            return 0
        if addr in (0x0FF8, 0x0FFC, 0x08FC, 0x0CFC):
            # Data register: return selected register value
            if self.addr_reg < 18:
                return self.regs[self.addr_reg]
        return 0

    def write(self, mode, addr, value):
        v = value & 0xFF
        # Address register select
        if addr in (0x00FC, 0x01FC):
            self.addr_reg = v & 0x1F
            return
        # Data register
        if addr in (0x0FF8, 0x0FFC, 0x08FC, 0x0CFC):
            if self.addr_reg < 18:
                self.regs[self.addr_reg] = v
                if self.addr_reg == 12:
                    self.start_addr = (self.start_addr & 0x00FF) | (v << 8)
                elif self.addr_reg == 13:
                    self.start_addr = (self.start_addr & 0xFF00) | v
                elif self.addr_reg == 14:
                    self.cursor_pos = (self.cursor_pos & 0x00FF) | (v << 8)
                elif self.addr_reg == 15:
                    self.cursor_pos = (self.cursor_pos & 0xFF00) | v
            # Character output: treat data writes as characters
            if 0x20 <= v < 0x7F:
                self.buffer.append(chr(v))
                print(chr(v), end="", flush=True)
                self.char_count += 1
            elif v in (0x0A, 0x0D):
                self.buffer.append("\n")
                print()
            return
        # Other ports: accept silently
