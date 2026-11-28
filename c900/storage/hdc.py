"""WD1003-class HDD controller (Tier 1 stub returning success)."""

class HardDiskController:
    def __init__(self, image_path=None):
        self.regs = [0] * 16
        self.image = None
        self.geometry = (616, 4, 17, 512)  # cyl, heads, sectors, bytes
        if image_path:
            try:
                with open(image_path, "rb") as f:
                    self.image = f.read()
            except FileNotFoundError:
                self.image = None

    def read(self, mode, addr):
        # Return 0 (success / no error / no key)
        return 0

    def write(self, mode, addr, value):
        self.regs[addr & 0x0F] = value & 0xFF
