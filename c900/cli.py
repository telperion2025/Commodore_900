"""Command-line entry point.

The ROM image given with --rom must be the INTERLEAVED 32 KB boot
image (c900.loader.interleave_boot_roms output: even bytes from the
boot-H EPROM, odd from boot-L), not a raw EPROM dump. It is placed
through Board.reset(rom_image=...) so the presence-aware physical
memory marks the ROM window read-only [S: c900/board.py PhysicalMemory].

Stepping goes through Board.run() so the segment-trap acknowledge
cycle runs on every instruction boundary [S: c900/board.py step].
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROM_WINDOW = 0x8000


def main():
    ap = argparse.ArgumentParser(description="Commodore 900 emulator")
    ap.add_argument("--rom", help="ROM image (interleaved 32KB boot image)")
    ap.add_argument("--ram-kb", type=int, default=1024,
                    help="main RAM size in KB, multiple of 64 (default 1024)")
    ap.add_argument("--steps", type=int, default=100000, help="max steps")
    ap.add_argument("--trace", action="store_true",
                    help="enable loop detection trace")
    ap.add_argument("--console", action="store_true",
                    help="print SCC console output when the run ends")
    ap.add_argument("--cpu-clock", type=float, default=6.0, metavar="MHZ",
                    help="CPU clock in MHz (default 6.0, the prototype "
                         "rate per the Hughes hardware spec; 10.0 was "
                         "the announce-era rate)")
    args = ap.parse_args()

    from c900.machine import make_machine
    from c900.loader import ROM_WINDOW

    cpu, bus, board = make_machine(
        ram_kb=args.ram_kb, cpu_clock_hz=int(args.cpu_clock * 1_000_000))
    if args.rom:
        with open(args.rom, "rb") as f:
            image = f.read()
        if len(image) != ROM_WINDOW:
            raise SystemExit(
                "error: --rom must be the interleaved 0x%x-byte boot "
                "image (boot-H even / boot-L odd; see c900.loader."
                "interleave_boot_roms), got %d bytes"
                % (ROM_WINDOW, len(image)))
        board.reset(rom_image=image, ram_kb=args.ram_kb)
    else:
        board.reset(ram_kb=args.ram_kb)
    cpu.trace = args.trace
    board.run(args.steps)
    if args.console:
        from c900.serial import SccConsole
        for dev in bus.devices.values():
            if isinstance(dev, SccConsole):
                sys.stdout.write(dev.text() + "\n")
                break
    print("final PC", hex(cpu.pc))


if __name__ == "__main__":
    main()
