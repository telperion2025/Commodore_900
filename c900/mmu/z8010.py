"""Z8010 MMU model (Tier 1 pass-through)."""


class Z8010:
    def __init__(self):
        self.regs = [0] * 16

    def translate(self, seg, ofs, system_mode):
        # Tier 1: identity (segment already in linear address)
        return (seg << 16) | (ofs & 0xFFFF)
