"""Command-line entry point."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    ap = argparse.ArgumentParser(description="Commodore 900 emulator")
    ap.add_argument("--rom", help="ROM image (interleaved 32KB)")
    ap.add_argument("--steps", type=int, default=100000, help="max steps")
    ap.add_argument("--trace", action="store_true", help="enable loop detection trace")
    args = ap.parse_args()

    from c900.machine import make_machine
    from c900.loader import load_rom
    cpu, bus, board = make_machine()
    if args.rom:
        load_rom(cpu, args.rom)
    cpu.reset()
    cpu.trace = args.trace
    for _ in range(args.steps):
        cpu.step()
    print("final PC", hex(cpu.pc))


if __name__ == "__main__":
    main()