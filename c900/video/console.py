"""Minimal text console capturing OUTB to video data ports."""


class TextConsole:
    def __init__(self):
        self.buffer = []

    def read(self, mode, addr):
        return 0

    def write(self, mode, addr, value):
        # Treat writes to data ports as character output.
        v = value & 0xFF
        if v == 0:
            return
        if v == 0x0A or v == 0x0D:
            print()
        elif 0x20 <= v < 0x7F:
            print(chr(v), end="", flush=True)
        else:
            # non-printable: show as hex
            print(f"[0x{v:02x}]", end="", flush=True)
