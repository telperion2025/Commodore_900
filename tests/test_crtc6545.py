"""MOS 6545-1 CRTC model tests (milestone 4a).

Register-level gate for docs/02 4a: address-register select,
write-only/read-back split, bit masks, ROM parameter table, status
register, /RES and light-pen behaviour, and the character-clock
counter walk. Pure-Python, no ROMs required.

Run:  python3 tests/test_crtc6545.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from c900.video.crtc6545 import (      # noqa: E402
    Crtc6545, ROM_HD6845_PARAMS, ST_VBLANK, ST_LPEN,
)

PASS = 0
FAIL = 0
SKIPPED = 0
FAILED_CHECKS = []


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        FAILED_CHECKS.append((name, detail))


def skip(name, why=""):
    global SKIPPED
    SKIPPED += 1
    print(f"SKIP  {name}  {why}")


def check_eq(name, got, want):
    check(name, got == want, f"got {got!r} want {want!r}")


# ---------------------------------------------------------------- setup

def new():
    c = Crtc6545()
    c.load_rom_params()               # ROM R0-R15 table [C: ROM 0x434A]
    return c


def poke(c, n, value):
    c.select_register(n)
    c.write_data(value)


def peek(c, n):
    c.select_register(n)
    return c.read_data()


def main():
    # ---------------- address register: 5-bit select [S]
    c = Crtc6545()
    c.select_register(0x25)           # 5-bit field keeps low 5 bits
    check_eq("addr 5-bit select", c.addr, 0x05)
    c.select_register(0x1F)
    check_eq("addr max 0x1F", c.addr, 0x1F)

    # ---------------- write-only / read-back split [S: Figure 3]
    poke(c, 1, 0x50)
    check_eq("R1 write-only reads 0x00", peek(c, 1), 0x00)
    poke(c, 9, 0x0D)
    check_eq("R9 write-only reads 0x00", peek(c, 9), 0x00)
    poke(c, 12, 0x3F)
    poke(c, 13, 0xA5)
    check_eq("R12/R13 read back", (peek(c, 12), peek(c, 13)),
             (0x3F, 0xA5))
    eq_start = c.start_address
    check_eq("start address 14 bits", eq_start, 0x3FA5 & 0x3FFF)
    poke(c, 12, 0x40)                  # 6-bit field drops bit 6
    check_eq("R12 6-bit mask", peek(c, 12), 0x00)
    poke(c, 14, 0x11)
    poke(c, 15, 0x22)
    check_eq("cursor address", c.cursor_address, 0x1122)
    poke(c, 14, 0x80)                  # bit 7 dropped
    check_eq("R14 6-bit mask", peek(c, 14), 0x00)
    poke(c, 16, 0x15)
    poke(c, 17, 0x27)
    check_eq("light pen read back", c.light_pen, 0x1527)

    # ---------------- R5 / R9 five-bit masks [S]
    poke(c, 5, 0x3F)
    check_eq("R5 5-bit mask", c.regs[5], 0x1F)
    poke(c, 9, 0xFF)
    check_eq("R9 5-bit mask", c.regs[9], 0x1F)

    # ---------------- ROM parameter table [C: ROM 0x434A]
    c2 = new()
    values = [c2.regs[n] for n in range(16)]
    check_eq("ROM params R0-R15",
             values,
             [0x61, 0x50, 0x52, 0x0F, 0x19, 0x06, 0x19, 0x19,
              0x02, 0x0D, 0x0B, 0x0C, 0x00, 0x00, 0x00, 0x00])
    check_eq("ROM table has 16 entries", len(ROM_HD6845_PARAMS), 16)
    check_eq("ROM frame 80 cols", c2.regs[1], 80)
    check_eq("ROM frame 25 rows", c2.regs[6], 25)

    # ---------------- status register [S]
    c3 = Crtc6545()
    check_eq("status idle 0x00", c3.read_status(), 0x00)
    c3.in_vblank = True
    check_eq("status VBLANK bit", c3.read_status(), ST_VBLANK)
    c3.in_vblank = False
    c3.lp_strobe()
    check_eq("status LPEN bit", c3.read_status(), ST_LPEN)
    peek(c3, 16)                       # R16/R17 read clears LPEN [S]
    check_eq("LPEN bit clears on R16 read", c3.read_status(), 0x00)

    # ---------------- light pen latches MA [S]
    c4 = new()
    c4.ma = 0x1234
    c4.lp_strobe()
    check_eq("LPEN latches refresh counter", c4.light_pen, 0x1234)

    # ---------------- /RES clears counters, not registers [S]
    c5 = new()
    c5.tick()
    c5.in_vblank = False
    c5.reset_counters()
    check_eq("RES clears h_count", c5.h_count, 0)
    check_eq("RES clears row/ra/ma", (c5.row, c5.ra, c5.ma),
             (0, 0, 0))
    check_eq("RES keeps registers", c5.regs[1], 0x50)

    # ---------------- character-clock model [S: Figure 2]
    c6 = new()                          # R0=0x61: 98 chars per line
    c6.reset_counters()
    h_total = c6.regs[0] + 1
    for _ in range(h_total):
        c6.tick()
    check_eq("h_count wraps at R0+1", c6.h_count, 0)
    check_eq("scan line advances", c6.ra, 1)

    # MA walks 0..R1-1 within the row, restarts each line
    c7 = new()
    c7.reset_counters()
    c7.tick()
    check_eq("MA increments in display window", c7.ma, 1)
    for _ in range(97):
        c7.tick()
    check_eq("MA restarts each line", c7.ma, 0)
    check_eq("scan line 1", c7.ra, 1)

    # field length = (R4+1) rows * (R9+1) lines + R5 adjust lines
    c8 = new()
    c8.reset_counters()
    field = (c8.regs[4] + 1) * (c8.regs[9] + 1) + c8.regs[5]
    ticks = 0
    saw_vblank = False
    for _ in range(field * (c8.regs[0] + 1) + 99):
        c8.tick()
        ticks += 1
        if c8.in_vblank:
            saw_vblank = True
        if c8.row == 0 and c8.ra == 0 and c8.h_count == 0 \
                and ticks > (c8.regs[0] + 1):
            break
    check("field completes and reloads", c8.ma == c8.start_address
          and c8.row == 0 and c8.ra == 0,
          f"ticks={ticks} ma={c8.ma:#x} row={c8.row} ra={c8.ra}")
    check("vblank observed", saw_vblank)
    check_eq("field length in lines", ticks // (c8.regs[0] + 1),
             field)

    # display-enable only inside the display window
    c9 = new()
    c9.reset_counters()
    de_seen_inside = False
    de_seen_outside = False
    for i in range(98):
        c9.tick()
        if i < 80:
            de_seen_inside |= c9.display_enable
        else:
            de_seen_outside |= c9.display_enable
    check("display enable inside R1 window", de_seen_inside)
    check("no display enable past R1", not de_seen_outside)

    # cursor address compare (renderer hook, 4b)
    c10 = new()
    c10.reset_counters()
    poke(c10, 14, 0x00)
    poke(c10, 15, 0x05)
    c10.tick()
    c10.tick()
    check_eq("cursor address property", c10.cursor_address, 5)

    # ---------------- R18-R31 accepted, unmodelled [TBD 4c]
    c11 = Crtc6545()
    c11.select_register(20)
    c11.write_data(0xAA)
    check_eq("R20 write accepted, reads 0x00", c11.read_data(), 0x00)

    # ---------------- report
    print(f"\ntest_crtc6545: {PASS} pass, {FAIL} fail, "
          f"{SKIPPED} skipped")
    if FAILED_CHECKS:
        for name, detail in FAILED_CHECKS:
            print(f"  FAIL {name}: {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
