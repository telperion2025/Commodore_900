"""ROM / image loading."""


def load_rom(cpu, path, offset=0):
    with open(path, "rb") as f:
        data = f.read()
    for i, b in enumerate(data):
        cpu.mem[offset + i] = b
    return len(data)
