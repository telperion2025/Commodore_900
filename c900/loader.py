"""ROM / image loading."""


def load_rom(cpu, path, offset=0):
    with open(path, "rb") as f:
        data = f.read()
    for i, b in enumerate(data):
        cpu.mem[offset + i] = b
    return len(data)


# Full physical boot-ROM window: the two 16 KB EPROMs interleave into
# one 32 KB image at 0x0000-0x7FFF [S: Michal Pleban's emulator
# src/bus.c maps the 32 KB boot ROM read-only at 0x0000-0x7FFF; PHK's
# PyReveng3 example_boot.py additionally maps the ROM's data area
# (image offset 0x6800-0x7816) at segment 1:0x0 — that copy is made by
# the ROM itself (copy_dataseg), not by the loader].
ROM_WINDOW = 0x8000


def interleave_boot_roms(path_lo, path_hi):
    """Build the 16-bit boot image from the C900 EPROM pair.

    The two 16 KB EPROMs are the even/odd byte pair of one 16-bit
    image; EVEN addresses take their byte from the boot-H dump, ODD
    addresses from boot-L (verified empirically against PHK's
    annotated disassembly: 7/7 anchor words, e.g. word@0 = 0xE81B
    FCW, reset PC long@4 = 0x80000038, 0x0326 = 0xabf1 at PHK's
    ResetHandler label).

    Returns the full 0x8000-byte image: the ROM's data area
    (0x6800-0x7815) is part of the physical ROM window
    [S: Michal Pleban's emulator src/bus.c] and copy_dataseg reads
    it from there, so truncating at 0x6800 breaks the boot.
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
    if len(out) != ROM_WINDOW:
        raise ValueError('boot EPROM pair must interleave to 0x%x bytes, '
                         'got %d' % (ROM_WINDOW, len(out)))
    return bytes(out)
