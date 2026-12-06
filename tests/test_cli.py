#!/usr/bin/env python3
"""CLI smoke suite (review pass 2026-12-06).

Exercises the command-line entry point end to end with a synthetic
ROM: the --rom image must be placed through Board.reset (the
presence-aware memory marks the ROM window read-only), the reset
must load FCW/PC from the PSA (not open-bus 0xFF), execution must
step through Board.run (trap-ack cycle), and a non-0x8000 image
must be rejected visibly instead of silently mis-executing.

These checks exist because an earlier CLI wrote the image directly
into cpu.mem before Board.reset, so the CPU reset from open bus and
executed garbage (review finding; fixed same day).
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')

PASS = FAIL = 0


def check(label, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL: %s  %s' % (label, detail))


def run_cli(*argv):
    return subprocess.run(
        [sys.executable, '-m', 'c900.cli'] + list(argv),
        cwd=ROOT, capture_output=True, text=True, timeout=120)


def synthetic_rom():
    rom = bytearray(0x8000)
    rom[0:2] = (0xE81B).to_bytes(2, 'big')     # reserved word
    rom[2:4] = (0xC000).to_bytes(2, 'big')     # FCW: segmented + system
    rom[4:6] = (0x0000).to_bytes(2, 'big')     # reset PC long: segment 0
    rom[6:8] = (0x0020).to_bytes(2, 'big')     # ... offset 0x20
    rom[0x20:0x24] = bytes([0x21, 0x00, 0x12, 0x34])   # LD R0,#0x1234
    rom[0x24:0x28] = bytes([0x21, 0x01, 0xBE, 0xEF])   # LD R1,#0xBEEF
    rom[0x28:0x2A] = bytes([0xE8, 0x00])       # JR AL,0 (segmented
    # mode: falls through; execution then walks the zero words)
    return bytes(rom)


def main():
    import os
    import tempfile
    fd, path = tempfile.mkstemp(suffix='.bin')
    os.write(fd, synthetic_rom())
    os.close(fd)
    try:
        # good image: resets from the PSA (PC 0x20 from the ROM's
        # longword, not the open-bus 0x7fxxxx runaway), executes the
        # LD pair, and after 10 steps sits inside the ROM window
        r = run_cli('--rom', path, '--steps', '10')
        check('cli exits 0', r.returncode == 0, r.stderr[-300:])
        pc = None
        for tok in r.stdout.split():
            if tok.startswith('0x'):
                pc = int(tok, 16)
                break
        check('reset from ROM, PC inside window',
              pc is not None and 0x20 <= pc < 0x8000, r.stdout.strip())
        # short image: must be rejected, not silently mis-executed
        fd2, path2 = tempfile.mkstemp(suffix='.bin')
        os.write(fd2, b'\x00' * 1024)
        os.close(fd2)
        try:
            r2 = run_cli('--rom', path2)
            check('short ROM image rejected',
                  r2.returncode != 0 and '0x8000' in (r2.stderr + r2.stdout),
                  'rc=%d' % r2.returncode)
        finally:
            os.unlink(path2)
    finally:
        os.unlink(path)

    # ---- 6 MHz default clock bite (Hughes spec Rev 1.5) ----------
    sys.path.insert(0, ROOT)
    from c900.machine import make_machine
    from c900.board import (CPU_CLOCK_HZ, CPU_CLOCK_ANNOUNCED_HZ,
                            APU_CLOCK_HZ)
    check('board default clock is the 6 MHz prototype rate',
          CPU_CLOCK_HZ == 6_000_000 and APU_CLOCK_HZ == 24_000_000
          and make_machine()[2].cpu_clock_hz == 6_000_000,
          'CPU_CLOCK_HZ=%d' % CPU_CLOCK_HZ)
    check('cpu_clock_hz override reaches the board (announce-era 10 MHz)',
          make_machine(cpu_clock_hz=CPU_CLOCK_ANNOUNCED_HZ)[2]
          .cpu_clock_hz == 10_000_000)
    fd3, path3 = tempfile.mkstemp(suffix='.bin')
    os.write(fd3, synthetic_rom())
    os.close(fd3)
    try:
        r3 = run_cli('--rom', path3, '--steps', '10', '--cpu-clock', '10')
        check('cli --cpu-clock accepted (announce-era rate as a flag)',
              r3.returncode == 0, r3.stderr[-300:])
    finally:
        os.unlink(path3)

    print('cli suite           pass: %d   fail: %d' % (PASS, FAIL))
    if FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
