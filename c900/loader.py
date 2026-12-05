"""ROM / image loading."""


def load_rom(cpu, path, offset=0):
    with open(path, "rb") as f:
        data = f.read()
    for i, b in enumerate(data):
        cpu.mem[offset + i] = b
    return len(data)


def interleave_boot_roms(path_lo, path_hi):
    """Build the 16-bit boot image from the C900 EPROM pair.

    The two 16 KB EPROMs are the even/odd byte pair of one 16-bit
    image; per PHK's PyReveng3 `mem.Stackup` mapping (docs/07 §1), the
    mapped image occupies 0x0000-0x67FF (0x6800 bytes).

    Interleave verified empirically against PHK's annotated
    disassembly listing (7/7 anchor words, e.g. 0x0326=0xabf1
    "DEC R15,#2", 0x0d1c=0xca3a "LDB RL2,#0x3a"): EVEN addresses
    take their byte from the boot-H dump, ODD addresses from boot-L.

    Returns the 0x6800-byte image (bytes beyond the mapped window are
    dropped; the physical EPROMs are 16 KB each = 32 KB > the mapped
    window).
    """
    with open(path_hi, "rb") as f:
        hi = f.read()
    with open(path_lo, "rb") as f:
        lo = f.read()
    if len(hi) != len(lo):
        raise ValueError('boot EPROM pair size mismatch: %d vs %d'
                         % (len(hi), len(lo)))
    out = bytearray(len(hi) * 2)
    out[0::2] = hi
    out[1::2] = lo
    return bytes(out[:0x6800])
