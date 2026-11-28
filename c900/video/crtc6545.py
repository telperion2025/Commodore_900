"""6545 CRTC + H-19 terminal emulation (Tier 1 stub)."""


class Crtc6545:
    def __init__(self):
        self.regs = [0] * 32

    def read(self, mode, addr):
        return 0

    def write(self, mode, addr, value):
        pass
