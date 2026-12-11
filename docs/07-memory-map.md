# 07 — C900 Memory Map and I/O Ports (Milestone 3a)

**Scope:** memory map and I/O port assignments reconstructed from the C900
boot ROMs, per milestone 3a of docs/02.

**Arbiters, in precedence order (all facts below are [S] against these
unless marked [C]):**

1. **PHK's PyReveng3 reverse-engineering of the actual boot EPROMs**
   (github.com/bsdphk/PyReveng3, `examples/CBM900/`, BSD-2-Clause; the
   annotated `example_boot.py` label table and MMU port symbol maps).
   PHK's labels are a disassembly of the real ROMs, so they outrank any
   datasheet inference. Credited per line below.
2. **The boot ROM disassembly itself** (generated in this project by
   running PHK's `example_boot.py` against the ROM binaries in
   `assets/roms/`; instruction listing in refs, not committed).
3. **datamuseum.dk CBM900 wiki** (Poul-Henning Kamp / DDHF) — board
   architecture facts: Z8001/Z8010 plain architecture, MOS8716 DMA
   bridge chip, MOS6508+MOS8723 floppy controller, WD1003+8049 HDD
   controller.

## 1. ROM images (asset register)

Checksums of the dumps used for this analysis (fetched from
github.com/bsdphk/PyReveng3 `examples/CBM900/`, BSD-2-Clause — his
dumps of the datamuseum.dk machine's EPROMs). **Not committed to this
repo** (the project's GitHub push path mangles binaries; fetch them
from PyReveng3 or datamuseum.dk when needed):

| File | Size | MD5 | Role |
|---|---|---|---|
| EPROM_C_900_boot-L_V_1.0.bin | 16384 | 3b012295da0f72be7b6eb4c2a28c80e4 | boot ROM, low byte, v1.0 |
| EPROM_C_900_boot-H_V_1.0.bin | 16384 | 372820dbc2e5dca437599febae482807 | boot ROM, high byte, v1.0 |
| EPROM_C900KBD_R2_3_29_05_84.bin | 2048 | a0d2553bd8173a4c4f88f79e496e6574 | keyboard controller (6500-class) |
| EPROM_380217-01_R.B_PC_CHAR._U2.bin | 4096 | 700d19c669c505a6bd65c6189f8656c5 | character generator ROM (U2) |
| EPROM_Z8000_Fl.Cont._S41_6-20-85.bin | 8192 | e54e6569be1df6adca4cde9d574a98c0 | floppy controller (MOS6508 + 8723) |
| MCU_WDC_U10.bin | 2048 | c4ce1a0cd0dfb0eec249d973c3d77311 | HDD controller MCU (Intel 8049) |

The two boot EPROMs are the even/odd byte pair of one 16-bit image;
PHK's `mem.Stackup` interleaves them [S]. The port-test table at ROM
0x01000C26 and the 6845/chargen tables below refer to addresses in
that interleaved image.

## 2. Physical/segmented memory map at reset

From PHK's `example_boot.py` memory mapping and the reset path [S]:

| Linear address | Contents | Evidence |
|---|---|---|
| 0x00000000–0x000067FF | Boot ROM (26 KB interleaved image) | PHK `cx.m.map(m0, 0x00000000, 0x00006800)` |
| 0x00007816–0x0000FFFF | RAM (rest of segment 0 above ROM) | PHK `cx.m.map(m0, 0x00007816, 0x00010000, 0x00007816)` |
| 0x01000000+ (seg 1) | RAM: config flags, buffers, stacks; mapped by MMU descriptor table | PHK: `0x6800–0x7816 mapped to segment 0x1:0x0`; ROM `TESTB 0x1:0x4/5/6` flags |

Known segment-1 variables pinned by PHK's comments [S]:

| Address | Symbol |
|---|---|
| 0x01000614 | screen_ptr |
| 0x01001562 | input_buffer |
| 0x010017FF | is_hires |
| 0x01001800 | is_lores |

Segment-1 flag byte at 0x1:0x4–0x6 (TESTB in ResetHandler): video type
result, boot flag, etc. — exact bit assignment [TBD until 3e traces it].

**3e presence model (c900/board.py::PhysicalMemory, 2026-12-05)**:
the physical map the emulator enforces is the boot ROM window
0x000000-0x007FFF read-only (the full interleaved 32 KB EPROM pair:
code 0x0000-0x67FF, data area to 0x7815), motherboard DRAM at
physical segments 8..8+ram_kb/64-1 (1 MB on real machines
[S: Michal Pleban's emulator src/bus.c RAM1M]), and open bus
everywhere else: reads return **0xFF**, writes are ignored [S: no
responder; this is what makes the ROM's 0x3E/0x37 video probes fail
correctly and fall back to the serial console]. Suppressed MMU cycles
are a distinct case: they never reach the bus and read as 0 in the
core [C pinned, docs/06 §9].

RAM sizing: `RAM_check` walks segments from 0x8:0x0000 upward
(0x5555/0xAAAA pattern + LDIR copy) until memory fails; NSPSEG is then
set to the top segment, so main RAM is addressed by segment number
from 8 up, one segment per 64 KB [C, from disassembly 0x0db8–0x0f70].
Minimum 512 KB = segments 8–15, consistent with docs/02.

## 3. Video memory windows (MMU-mapped)

The boot ROM detects the video configuration by probing unmapped
segment addresses for RAM presence [C, disassembly 0x0ccc–0x0d16]:

| Probe | Result |
|---|---|
| 0x03E:0x0000 writable+readable | hi-res card present → NSPOFF=1 |
| 0x037:0x0000 writable | lo-res card present → NSPOFF=2 |
| neither | serial console only → NSPOFF=0 |

MMU descriptor values written by `MMU_Video_Setup` (0x0d1c) [C]:

- hi-res: `LDL RR0,#0x3E00FF00` → segment window descriptor with base
  0x3E00, then descriptors for segment 0x3A are also loaded.
- lo-res: `LDL RR0,#0x3A000000` → VRAM window at 0x3A:0x0000;
  `lores_setup` fills 0x720 words at 0x3A:0x0000 then LDIR-copies
  0x7D0 words (clearing VRAM through the window).

> **Empirical correction (4b, boot-ROM write traces on the emulated
> board):** with the lo-res probe answered, all lo-res console
> traffic lands at PHYSICAL 0x370000-0x370FFF — the probe's own
> segment — not in the 0x3A window (which stays zeroed through
> boot). The console screen is 80x25 cells of 16-bit words (char
> byte at even offset, attribute byte at odd; boot text uses attr
> 0x20, blank fill char 0x07), exactly 4000 bytes. CRTC cursor
> addresses (R14/R15) count 16-bit CELLS: 0xA0 = start of screen
> row 2. The hi-res card's bitmap VRAM is at physical 0x3E0000:
> scanlines are 128 bytes (1024 px), text rows are stamped by
> HiResPutChar into 14-line boxes at VRAM +0x1200 + n*0x1000.
>
> **4c refinement (boot traces on the hires config):** on the
> hi-res card the 0x3A/0x3B windows ARE used — the ROM programs
> MMU descriptors 0x3A → base 0x3E00 (phys 0x3E0000) and 0x3B →
> base 0x3F00; the glyph console scrolls the 0x3A00:0x0000+0x8000
> and 0x3B00:0x0000+0x4800 windows, which sum to exactly 0x19000
> bytes = 1024x800 1bpp. Text rows are 22-scanline glyph boxes at
> window offset 0x1200 + n*0x1000 (32-scanline pitch — "14-line
> boxes" above was the lo-res observation), 64 columns of 2-byte
> cells, 24 rows. Full layout and chargen format in §12.

Hi-res VRAM is also probed by the RAM check with separate error paths
(hires_ram_error, serial_ram_error), implying 128 KB dedicated VRAM
in a segment window beyond the main RAM segments [C].

## 4. Z8010 MMU board wiring (milestone 3b input — RESOLVED)

> **Correction (3e, superseded by §11 below):** the "two instances"
> wiring decision recorded in this section was wrong. There is ONE
> Z8010, selected by BOTH port-lows 0xFC and 0xF8 (Michal Pleban's
> emulator src/bus.c; docs/06 §10). The text below is kept as the
> historical 3a/3b reconstruction.

**The C900 selects its Z8010 MMU via Special I/O (SIN/SOUT) port
addresses whose low byte is 0xFC (primary MMU) or 0xF8 (second MMU);
the high byte of the 16-bit SIO port is the Z8010 command.** [S: PHK's
`z8010_mmu()` symbol map in pyreveng cpu/z8000.py, confirmed by ROM
usage]

Encoding: SIO port = (command << 8) | 0xFC. Commands match the Z8010
Product Specification numbering used in c900/mmu/z8010.py [S]:

| SIO port (high|low) | MMU command | Our model's cmd |
|---|---|---|
| 0x00FC | MODE register | 0x00 |
| 0x01FC | Segment Address Register | 0x01 |
| 0x08FC | Base (BAH/BAL by DSC) | 0x08 |
| 0x0BFC | Descriptor | 0x0B |
| 0x0FFC | Descriptor auto-increment | 0x0F |
| 0x20FC | Descriptor Select Counter | 0x20 |

The ROM's `SetMMU(seg, base1, base2)` helper (0x023a) writes: SAR
(0x01FC), then six descriptor bytes through 0x0FFC — two 3-byte
descriptor field groups (base/limit/attr pairs for descriptors seg
and seg+1) [C, disassembly 0x023a–0x0272].

A second MMU at port low byte 0xF8 exists: the ROM writes
`DESCRIPTOR++` (0x0FF8) four times in the "MMU (U2) test" diagnostic
routine [S]. Role of the second MMU [TBD — candidate: the ROM tests
both MMUs found on the board; count of Z8010 chips in the C900:
TBD against schematic package]. The board diagnostic strings name it
**"MMU (U2)"** [S].

**Emulator wiring decision (3b):** plumb `c900/mmu/z8010.py` into the
native core's existing Special I/O hooks (`io_read_b/io_write_b`,
mode=1) as two instances, `mmu_fc` (primary) and `mmu_f8` (second),
each selected when the SIO port low byte matches. Mode 0 SIO ports
(N/S flag) must select... [TBD: whether 0xF8 vs 0xFC correspond to
system vs normal mode, or to two physical chips — resolve in 3e by
tracing which one the kernel path uses].

## 5. Standard I/O ports (IN/OUT, 16-bit port space)

All from the boot ROM disassembly, [C] = observed in ROM code:

| Port | Direction | Role | Evidence |
|---|---|---|---|
| 0x0101 | R | serial status (bit 1 = TX ready) | `INB RL0,0x0101; BITB RL0,#2` poll loops 0x0da8, 0x0f16+ [C] |
| 0x0111 | W | serial data | `OUTB 0x0111,RLx` [C] |
| 0x0011 | R/W | CIO1 (U78) register 8: keyboard status, bit 1 = key ready; getchar strobes it (write 0x20) before reading the key | getchar poll 0x3f2c, strobe 0x3f3c [C]; keyboard EPROM is separate MCU [S datamuseum] |
| 0x001B | R | CIO1 register 0xD: key data, 7-bit code; reading it consumes the key | 0x3f40 [C] |
| 0x001F | R/W | CIO1 register 0xF: auxiliary status, bit 2 clear = accept key | 0x3f44/0x3f48/0x3f58 [C] |
| 0x001D | W | diagnostic hex display / front panel | ram_error writes failing addr nibbles [C] |
| 0x0051, 0x0057 | W | boot-time init strobes | 0x0c26–0x0c2e [C], role [TBD] |
| 0x0205 | W | keyboard enable port (KBDEN bit 0x02) — RE-PINNED 2026-12-06 [S — Coherent console driver source, vintagecomputer.ca "Z8000-HR Console.pdf": `PKBD 0x0205 / KBDEN 0x02`]; the ROM's observed write at 0x3f0c [C] enables the keyboard, it is NOT a floppy strobe |
| 0x0410 | R/W | console CRTC register select (read = status) | lores_setup/cursor: reg# to 0x0410 [C]; 4b: wired to the Crtc6545 model |
| 0x0412 | R/W | console CRTC register data (R12-R17 read back) | data to 0x0412 [C]; ROM writes HD6845_PARAMS R0-R15 verbatim |
| 0x0418 | W | console card strobe (0=setup, 0x28=post-init) | 0x422e/0x4272 [C], role beyond latching [TBD 4c] |
| 0x0404 | W | hi-res video register | 0x2120 [C], role [TBD] |
| 0x0500-0x05FF | W | PDMAC disk doorbell: any nonzero write rings it; hard-disk command block at 0x080000, floppy at +0x10 | ROM disk boot pc 0x232 [C]; [S: Pleban src/bus.c] |

SCC console port block (3e/3f): the hardware decodes the Z80C30
SCC's registers directly onto the odd ports — register n at
0x0101+2n, channel A status at 0x0101, interrupt vector WR2/RR2 at
0x0105, channel A data WR8/RR8 at 0x0111, channel B at n=0x10-0x1F
(ports 0x0121-0x013F) [S: Michal Pleban's emulator src/emul/scc.asm
register table; C: the boot ROM's SCC init writes exactly match the
decode]. The Tier 2 model (c900/serial.py::SccConsole) returns
RR0 = 0x04 (Tx buffer empty), reads the WR2 vector back at 0x0105,
captures channel A data at 0x0111; interrupt-driven receive and
the channel-B RS-232 path remain [TBD 3g].

Chip designators from the ROM's own register-test strings [S]:
**CIO1 (U78)**, **CIO2 (U66)** — Z8036 CIOs; **SCC (U74)** — Z8030;
**MMU (U2)**. The serial console (0x0101/0x0111) is the SCC channel
per docs/02 §1.5 [C]. The port-test table at ROM 0x01000C26
(Pstructs >HHH, e.g. (768,307,33280)) is the diagnostic's expected
read/write/mask triples per tested port — full decode [TBD 3e].

6845-1 CRTC parameter table at ROM 0x434A (HD6845_PARAMS, **16**
word entries of (register << 8) | value, R0-R15) [C — PHK
`hd6845_tab`; values dumped from the boot EPROMs]: R0=0x61, R1=0x50
(80 columns), R2=0x52, R3=0x0F, R4=0x19, R5=0x06, R6=0x19 (25 rows),
R7=0x19, R8=0x02, R9=0x0D (14 scan lines per cell), R10=0x0B,
R11=0x0C, R12-R15=0 — an H-19-style 80×25 frame. The chip is the
Commodore Semiconductor Group **MOS 6545-1** [S — MOS 6545-1 data
sheet: 5-bit address register; R0-R11 write-only, R12-R17 read back
(6/8-bit masks); status register with VBLANK (0x40) and LPEN (0x20)
bits, LPEN clears on R16/R17 read; R3 VSYNC width 0 = 16 lines;
/RES clears the scan counters, not the register file; R31 never
drives the bus]. Model: `c900/video/crtc6545.py` (4a). The hi-res
char generator table at 0x45FE
(CHARGEN, 8x26 cells, 14 px wide) [C — PHK `chargendata`].

## 6. Interrupt/vector area

Segmented vectors EPU/NVI/VI at 0x0008–0x0030 (VEC0–VEC5) [S — PHK
`cx.vector()` calls]; the ROM is fetched from 0x0000 at reset
(reserved-trap and reset handlers at the head of segment 0) [C].

## 7. Bus architecture facts (datamuseum.dk) [S]

- Storage hangs off a **MOS8716** custom DMA bridge chip attached to
  the Z8000 bus on one side and a 40-pin I/O-bus on the other.
- Disk operations: CPU lays an 8-byte command block in memory, the
  controller DMAs the request via the 8716.
- The HDD controller never raises its completion interrupt; the ROM
  polls the command block done flag (already modelled as the WD1003
  polling doctrine in docs/02 §1.4).

## 8. Impact on emulator design

1. `board.py`: ROM 0x0–0x6800, RAM 0x7816–0x10000 in segment 0, RAM
   segments 8+ per RAM size, MMU-mapped video windows 0x3A/0x3E.
   *(Corrected in 3e: the ROM window is the full 0x0–0x7FFF — code
   to 0x67FF, ROM data area 0x6800–0x7815 included in the window;
   see c900/loader.py.)*
2. Two Z8010 instances at SIO port-low 0xFC and 0xF8. *(Superseded
   by §11: ONE Z8010 selected by both port-lows.)*
3. VDC 8563 at 0x0410/0x0412/0x0418; SCC serial at 0x0101/0x0111;
   keyboard path at 0x0011/0x001F; diagnostic port 0x001D.
4. Video autodetect: probe 0x3E (hi-res), then 0x37 (lo-res), else
   serial-only — implement as presence callbacks on those segments.

Open items carried to 3b–3e: [TBD] second MMU role, 0x0051/0x0057
strobes, 0x0404 hi-res register, segment-1 flag-byte bit assignment,
port-test table decode.

## 9. Milestone 3c — board skeleton (DONE 2026-12-05)

Implemented per §8 item 1: `c900/loader.py::interleave_boot_roms`
(even addresses from the boot-H EPROM dump, odd from boot-L —
verified against 7 anchors in PHK's annotated disassembly),
`Board.reset(rom_image, ram_kb)` (ROM window 0x0–0x6800, RAM from
0x7816, RAM segments 8+, `ram_kb` validated as a 64 multiple in
64–2048), and `machine.make_machine(boot_roms=(lo,hi))`.

The real boot ROM now resets (PC 0x38; FCW per the 3d fix is the PSA
word at 2, 0xC000) and executes
cleanly on the native core: 400k steps reach the `RAM_check` loop
(0x0dc0–0x0dcc) with zero core errors. Enabling that run required
implementing the full 16-instruction block-I/O family (ini/inib/
outi/outib, sin/sout variants, ind/indb/outd/outdb + repeats) in the
native core, semantics per MAME BSD-3 (credited in source).

Open item RESOLVED at 3e (2026-12-05): the presence-aware
PhysicalMemory (§2) leaves the 0x3A/0x3E/0x37 windows without a
responder, so the ROM's video probes correctly fail and diagnostics
fall back to the serial console; the open-bus value is pinned 0xFF.

## 10. Milestone 3d — trap vectoring + segment trap acknowledge
(DONE 2026-12-05)

The ROM head is the Z8001 Program Status Area: 8-byte entries
(reserved word, FCW, PC long) — RST@0, EPU@8, TRAP@0x10,
SYSCALL@0x18, SEGTRAP@0x20, NMI@0x28, NVI@0x30 (VI@0x38 is code
in this ROM). Full details in docs/06 §9. Consequences for the map:

- The true reset FCW is **0xC000** (PSA word 2); 0xE81B at word 0 is
  the RST entry's reserved word.
- The trap handlers are the diagnostic pushes at 0x029e (EPU,
  code 0x000C), 0x02a4 (TRAP, 0x000D), 0x02aa (SYSCALL, 0x0007),
  0x02b0 (SEGTRAP — begins by resetting the SECOND MMU's VTR via
  SIO port 0x11F8, then code 0x000B), 0x02ba (NMI), 0x02c0 (NVI).
- The "second MMU" (port-low 0xF8) is the SAME single Z8010, also
  selected by that port-low [S — resolved 3e, Michal Pleban's
  emulator src/bus.c; docs/06 §8].

## 11. Milestone 3e — first diagnostic output (DONE 2026-12-05)

The real boot ROM now prints on the SCC console:

    Commodore C900 diagnostics V1.0 (6/14/85)
    Memory test: 1024K OK
    CIO1 (U78) register test:

and halts polling keyboard input in getchar (PC 0x107a) — the
milestone-3 gate. The march (0x5555/0xAAAA + LDIR copies over the
1 MB) completes in ~6.3M native-core steps; the printed size follows
`ram_kb` (1024 KB default).

Since 3f the getchar wait is live input: `board.keyboard.press()`
injects keys through the CIO1 keyboard channel and the ROM consumes
them (getchar returns; the diagnostics proceeds down its
interactive path).

Root causes found and fixed on the way (all in the native core,
credited per house conventions):

1. **LDM store form unimplemented** (THE core bug): `ldm @rd,rs,n`
   fell into the load branch and wiped r0-r15 at every register-frame
   save. The ROM's entire frame discipline is
   `sub r15,#0x20; ldm @r14,r0` / `ldm r0,@r14; add r15,#0x20; ret`
   [S: Michal Pleban's emulator src/cpu.c exec_ldm — no
   auto-increment forms; the nib2 low bit selects the even register].
2. **mbit/mreq/mset/mres family added** (C900 MI pin tied: MBIT sets
   S; MREQ granted path sets S+Z) [S: Pleban ClsMultiProc].
3. **Block family re-pinned** [S: Pleban exec_block_transfer/
   compare/string/io + PHK's encoding table]: LDI/CPI/CPSI/IO set PV
   only at count exhaustion (Z untouched where MAME had set both);
   the word2 trailing nibble's bit 3 is the repeat marker (8 =
   single, 0 = repeat); block-I/O register roles swap between input
   (port = opcode nib2) and output (memory = opcode nib2); CPSI
   compares two MEMORY strings and advances both.
4. **Presence model + single Z8010** (§2, docs/06 §8): open-bus 0xFF
   answers the video probes "no card"; one MMU at port-lows
   0xFC/0xF8; Z8010 descriptor byte protocol corrected (docs/06 §5).

Conformance: `tests/test_z8001_conformance.py` (incl. the LDM frame
round-trip regression), `tests/test_z8001_block_io.py` (19),
`tests/test_board_reset.py` (26), `tests/test_trap_ack.py` (47),
`tests/test_cio_keyboard.py` (38, 3f: CIO zero-read contract,
keyboard channel, SCC Tier 2, real-ROM inject gate) —
run_all ALL GREEN.

Landed in 3f (2026-12-06): Z8036 CIO Tier 1 (U78 keyboard channel
with the getchar protocol above, U66 zero-read file attached around
the MMU SIO port-lows), Z80C30 SCC Tier 2 (§5), getchar round-trip
against the real EPROMs (two injected CRs consumed at the ROM's
0x04be/0x04c8 call sites).

Deferred beyond 3f: monitor-menu **visibility** — the ROM draws its
interactive menu on the video console (putchar 0x0fc2 dispatches on
the console-mode byte at 1:0x17ff, set during boot, to HiResPutChar
0x20cc writing MMU-mapped video RAM; boot messages go to the SCC
serial console via puts 0x0900 → 0x0db4) [C: dispatch trace], so
making the menu observable needs the milestone-4 video model;
interrupt-driven SCC receive, channel-B RS-232, disk boot.
Monitor-menu visibility landed in 4c (§12).

## 12. Milestone 4c — the hi-res glyph console (DONE 2026-12-05)

The 3f dispatch trace above is completed by the 4c root-cause
hunt [C — instruction traces on the emulated board]:

- **Console-mode dispatch.** Monitor entry (ROM 0x3c3e area)
  writes the console-mode byte at 1:0x17ff and flag 1:0x1800 with
  the probe result. putchar (0x0fc2) dispatches on the mode byte
  to one of three drivers: **0x20cc** glyph console
  ("HiResPutChar", the hi-res bitmap path), **0x420c** lo-res
  text, **0x0bc8** serial.
- **The glyph console is the HI-RES bitmap console.** It renders
  every character as pixels from the chargen at ROM 0x45FE
  through MMU logical segments 0x3A/0x3B, CPLs its cursor long
  against home 0x3A000000, and scrolls the 0x3A00:0x0000+0x8000 +
  0x3B00:0x0000+0x4800 windows — exactly the 0x19000-byte
  1024x800 1bpp bitmap (§3).
- **The 1:0x614 cursor long is genuine ROM behaviour, not a CPU
  bug.** The ONLY store before putchars is LDL 1:0x614, RR2 at
  ROM 0x158, where RR2 is built at 0x148-0x14e from LDCTL r3,
  ctl6 (NSPSEG): CLRB rb2; LDB rb10,rb3; CLRB rb3 — a byte
  shuffle that can never produce the 0x3A00 home form. With the
  parked normal-mode stack segment 0x020d (NSPSEG at that point;
  the memtest loop writes NSPSEG ← r13 at 0x0fb2 and FCW mode
  switches park r14/r15), the cursor lands at (0x0002, 0x000d)
  and glyph writes go to invisible RAM. On the lo-res config the
  monitor menu is therefore invisible by construction; on the
  hi-res config NSPSEG is likewise non-0x3A00, but the bitmap
  VRAM attachment makes the glyph driver's own writes visible.
- **Chargen format [C: byte-level correlation of the echoed 'a'
  with its record]:** 66-byte records (33 words); word 4 =
  (char code << 8) | 0x0010; pixel words 9..30 (22 rows) are what
  a glyph render copies to the cell's scanlines 0..21 verbatim.
- **Bitmap layout [C — strict template matching decodes real
  boot screens exactly]:** 128-byte scanlines; text rows at
  window offset 0x1200 + n*0x1000; 64 columns x 2-byte cells;
  24 rows in the window. Screen after boot on the hires config:
  banner / "Memory test: 1024K OK" / "CIO1 (U78) register test:" /
  "Bad register detected in CIO1 (U78)" / port report /
  "Manual boot required - hit any key twice when ready." — the
  Tier-1 CIO zero-read model fails the register write/read-back
  test, so the boot waits in the failure handler [TBD 3f-4
  revisit].
- **Keyboard:** getchar (0x3f1e) polls CIO1 port 0x11 bit 1 and
  reads data port 0x1B (mask 0x7F) as RAW SCAN CODES, translated
  via ROM tables 0x76a8/0x770c/0x77d4 (0x1E → 'a', 0x1C → CR);
  the emulator's `board.keyboard.press(chr(0x1E))` therefore
  feeds the scan code, not ASCII.

Implementation: `c900/video/hires.py` (HiResConsole: VRAM window,
chargen extraction, template-match text() renderer);
`make_machine(config='hires')`. Gate met: a pressed 'a' echoes at
row 6 next to the prompt cursor glyph (tests/test_video_hires.py,
44 checks).

## 13. Milestone 5a — the PDMAC disk card (DONE 2026-12-06)

The disk-controller card carries BOTH the WD2010 hard-disk MCU and
the Commodore floppy controller behind one PDMAC doorbell [S:
Michal Pleban's emulator src/bus.c hdc_process/hdc_doorbell, MIT]:

- **Doorbell:** any nonzero write to ports 0x0500-0x05FF. Both
  command blocks are always examined (an unarmed one is skipped).
- **Command blocks:** 16 bytes, SASI-style: [0] opcode, [1]
  LUN<<5 | LBA bits 16-20, [2] LBA 8-15, [3] LBA 0-7, [4] block
  count, [5] control, [6..8] 24-bit DMA address, [0x0C] error
  byte. Armed = 0x0C == 0xFF; completion overwrites it.
  Hard disk at physical 0x080000 (default), floppy at +0x10.
- **Statuses:** 0x00 success (non-transfer), 0x80 read/write
  completed, 0x81 bad opcode, 0x92 drive not ready / out of
  range. Completion echoes block[1] → +0x0D, block[2] → +0x0E.
  Opcode 0x0F (hard disk) moves the command block to the DMA
  address.
- **Boot-ROM disk-boot trace [C — doorbell dumps on the emulated
  board]:** after the two-keystroke manual-boot gate (and the
  ~10M-step delay loop at 0x114e-0x116a), the ROM rings from pc
  0x232 (pulse: writes 1 then 0): FIRST the floppy READ lba 2 →
  DMA 0x080400 (completes 0x92 with no floppy), then a hard-disk
  0x0C command (dma 0x080400), then the hard-disk BOOT BLOCK READ
  (opcode 0x08, lba 2, 1 sector → DMA 0x080400, completion 0x80).
  The ROM POLLS the completion byte (consistent with the "no
  controller interrupts" doctrine, §7) and validates the block:
  a synthetic pattern is read but not executed.
- **Geometry:** flat LBA addressing; nominal 612 cyl × 4 heads ×
  17 sect × 512 B = 21307392 bytes (exactly Pleban's hdd.bin; the
  616 figure belongs to the raw MFM capture format).
- **Interrupt:** completion latches a disk VI (vector 0x80) on
  the card [S] — board delivery is [TBD 5b]; the ROM's polling
  boot works without it.

Implementation: c900/storage/hdc.py (HardDiskController with
_Drive containers); make_machine(hd_image=..., floppy_image=...).
Gate met: the real ROM reads the boot block (lba 2) into
0x080400 verbatim (tests/test_storage_pdmac.py, 41 checks).

## 14. Milestone 5b — Coherent kernel boot (DONE 2026-12-06)

With the real Coherent Vol 1 image attached
(assets/Coherent.0.7.3.Vol1.Hi.Res.bin, 1184768 bytes, MD5
6448f98cfca90b6043cfa1181e668b97, boot block LBA 2 = 00 80 00 00):

- **Chain-load [C — command log]:** after the manual-boot gate the
  ROM reads hd lba 25 and lba 16, then 112 single-sector hd reads
  lba 1232-1353, all DMA 0x80520, then transfers control. The SCC
  console carries the full banner: the ROM diagnostics ("Commodore
  C900 diagnostics V1.0 (6/14/85)", "Memory test: 1024K OK",
  "CIO1 (U78) register test: ") followed by the kernel's own
  "Coherent (914K, 10752) Version 0.7.2".
- **Kernel start [C]:** the kernel executes at logical pc
  0x300c8c-0x300fc2 (FCW 0xd000, physical 0x80fc2 via MMU segment
  0x30) — Coherent is a segmented-mode Z8001 program mapped high
  through descriptor 0x30.
- **Kernel doorbell commands [C]:** hd SetDriveParams (opcode
  0x0C) and fd READ lba 1 → DMA 0x99600 (completes 0x92, no
  floppy) — the kernel drives the PDMAC card itself.
- **Kernel idle [C]:** after its own disk setup the kernel parks
  in a Z8001 HALT at pc 0x300fc2 with NO further I/O — the
  wait-for-interrupt idle. The wakeup is the CIO1 CT3 100 Hz
  timer (continuous mode, IP bit 0x20 + IE 0x40 + MICR MIE,
  vector CTIV with CTVIS) and the disk VI (one-shot, vector
  0x80), CT3 outranking the disk in daisy-chain priority [S:
  Pleban src/bus.c ~lines 467-499]. Z8001 PSA vectors: NVI at
  psap+0x30, VI at +0x38 (already pinned in the trap suite, §6).
  Interrupt delivery (CT3 timer model, NVI/VI request path on the
  native CPU, vector acknowledge) is milestone 5c work [TBD].

Implementation: no new hardware model — the 5a card already
carries the boot. Gate met: kernel banner on the SCC console
(tests/test_boot_coherent.py, 12 checks; the kernel-boot gate
skips on a fresh clone alongside the other ROM-gated suites).

*Compiled 2026-12-05; updated milestones 3c, 3d, 3e, 3f, 4c, 5a, 5b. Sources: bsdphk/PyReveng3
examples/CBM900 (PHK RE, BSD-2-Clause); MichalPleban/commodore-900-emulator
(MIT, behavioural reference); datamuseum.dk wiki Commodore/
CBM900 (DDHF); boot ROM disassembly run locally. Confidence marks per
house conventions.*


## 15. Milestone 5c — interrupts, user mode and the PSA decode (IN PROGRESS 2026-12-06)

5c is "login: prompt, shell session" (docs/02 §5c). The first
half of the milestone — the interrupt machinery and the kernel's
transition to user mode — is landed and boot-verified; the work
in progress is the post-syscall kernel path. This section records
the findings as they were pinned (all pushed as work-in-progress
commits; the milestone stays open until the login gate).

### 15.1 The VI machinery on the native CPU [S: Pleban src/cpu.c]

- The CPU exposes a level-sensitive VI line to the machine layer:
  `request_vi(vector)` latches `vi_line`/`vi_vector`; the board
  re-samples it every `step()` before `cpu.step()`. The accept
  cycle (`_deliver_vi`) pushes the interrupted PC, the old FCW
  and the device vector word (the kernel's IRET pops exactly this
  order), loads the handler FCW from the fixed PSA VI entry
  (psap+0x38, FCW at +2) and the handler PC from the per-vector
  slot `psap + 0x3C + 2*vector`; **vector 0 (the clock) uses the
  fixed VI entry's PC instead** [S: cpu.c V_BASE = 0x001E words].
- `step()` delivers a pending VI at the instruction boundary,
  below any pending internal/MMU trap (EPU > TRAP > SYSCALL >
  SEGTRAP > NMI > NVI > VI), and the accept wakes a HALTed CPU
  [S: cpu.c handle_interrupts].
- FCW gating: the line is only taken while FCW VIE (0x1000) is
  set — the kernel's idle HALT enables VIE and the CT3 tick
  (vector 0, ~15000-step period in our step domain) wakes it.

### 15.2 The PSA decode — the syscall-trap blocker, resolved

The kernel reached user mode (ldps at 0x3008f8, descriptor at
0x3008FE: FCW 0x9000, PC (USEG 3, offset 0) → user pc 0x030000,
the eve icode; SC at 0x030016 executing exec("/etc/init"), the
string at 0x03002a) and then the syscall trap looped forever:
every step re-delivered TRAP_SYSCALL at pc 0x030018 with the PC
never advancing. Root causes, both pinned against Pleban's cpu.c:

1. **PSAPOFF carries the FULL 16-bit offset.** Our LDCTL masked
   PSAPOFF to bits 15:8, so the kernel's PSA base decoded as
   0x300600 while the kernel's actual PSA table lives at
   0x300608 (physical 0x80608) — every entry read was off by 8
   bytes. Pleban's `psap` is a plain internal-form address and
   LDCTL case 5 stores the value raw: the PSA need not be
   256-byte aligned [S: cpu.c exec_ldctl].
2. **PSA entries store the PC as TWO WORDS, not a packed long.**
   Each 8-byte entry is [reserved, FCW, PC-seg, PC-off] with the
   7-bit segment number packed in bits 14:8 of the PC-seg word —
   the same packing as the reset vector — and *not* the
   register-packed form (segment in bits 31:24) used for pushed
   PCs on the stack. Our delivery read `rd_l(entry+4)` and
   pushed it through `set_pc_long`, which reads bits 31:24: the
   kernel's syscall entry (PC-seg word 0x3000, PC-off 0x0a8e)
   decoded to pc 0x0a8e — the segment was silently lost, the
   handler never ran, and the SC re-trapped forever [S: cpu.c
   handle_interrupts `c->pc = ((pcseg & 0x7F00) << 8) | (pcoff &
   0xFFFF)`, cpu_reset]. Reset, `_deliver_trap`, `_deliver_vi`
   and the VI per-vector slots all read the two-word form now.

With both fixes the SC trap enters the kernel's syscall handler
at 0x300a8e with the segment intact, and the kernel continues
issuing fd reads (lba 1, 2, 15) past the trap.

### 15.3 IRET and LDPS fixes (both were live blockers)

- **IRET** follows the MAME Z7B order: pop the tag word, pop the
  FCW (value only), pop the PC as long/word per the CURRENT
  (handler) seg_mode, set the PC, and only THEN install the
  popped FCW [S: MAME; C: the kernel's clock VI handler and the
  syscall return both depend on the exact order].
- **LDPS** (a) the immediate form (opmap handler
  Z79_0000_0000_addr) takes its address from the instruction
  stream (2-word segmented immediate) via fetch_addr, not from a
  register pair — the kernel's user-mode switch at 0x3008f8 is
  exactly this form; and (b) both the new FCW and the new PC are
  read BEFORE change_fcw — the old order installed the user FCW
  first, so the PC read was MMU-suppressed (A_SYS violation in
  normal mode) and the PC loaded as 0.

### 15.4 CIO Tier 2, SCC Tier 3, board VI priority

Recorded with the commits: the Z8036 CIO grew its real register
file, reset latch, CT3 counter-timer and keyboard Port A
interrupt (the Coherent kb driver services keys from Port A —
press() latches immediately and raises PACS IP, no poll needed);
the Z8030 SCC grew the real hybrid register addressing with the
per-channel WR0 pointer and the Ch-B Rx interrupt model; the
board samples the VI daisy chain every step, keyboard Port A
above the CT3 tick above SCC Rx above the disk one-shot
(vector 0x80) [S: Pleban bus.c; kb.c priority]. Two 5b-era
observations are now explained: the ROM's "CIO1 register test"
passes against the LIVE register file because of the reset
latch (non-MICR regs read 0 until the MICR write clears bit 0),
and the boot needs no keystroke injection — the ROM takes the
"Automatic boot in progress" path when the keyboard IP is never
asserted. The old getchar two-keystroke gate test is obsolete.

### 15.5 Work in progress / next

- The post-syscall kernel path: after entering the handler the
  kernel runs fd reads but the icode's exec("/etc/init") has not
  yet completed to getty; the current frontier is diagnosing
  the exec/mount path (rootdev=floppy, the Vol 2 image).
- Keyboard VI (vector 8) never fires during boot because the ROM
  leaves PACS IE cleared (the 0xE0 write) and the 0.7.2 kernel's
  kbinit has not yet run; revisit once init/getty is reached.
- Test debt: the cio/video/boot suites still encode Tier-1
  semantics and the old keystroke gate and must be rewritten
  (zero-read contract replaced, CT3/SCC Tier-2/3 coverage, the
  auto-boot gate), plus a new ROM-gated login/shell suite.

### 15.6 2026-12-06 (second session): root mount, getty exec, console-on-video, keyboard VI verified

Boot traced with the SC-immediate syscall logger (the SC opcode's
imm8 IS the syscall number; trap_op_word must be read before
_deliver_trap clears it) and bus-IO tracing. Coherent numbering is
V7-style where observed: 1 exit, 2 fork, 3 read, 4 write, 5 open,
6 close, 7 wait, 8 creat, 11 exec, 12 chdir, 17 brk, 19 lseek,
20 getpid, 41 pipe, 48 signal, 54 ioctl [C: 138-trace].

- **Rootdev fix (the exec blocker).** The kernel's rootdev is the
  FLOPPY, and Vol 2 is not a root filesystem (its block-15 root
  directory has no "etc"). Attaching Vol1.Hi.Res as BOTH hd_image
  and floppy_image makes icode exec("/etc/init") succeed: 138
  user syscalls, 296 fd reads (root dir block 25, /etc/inittab,
  /etc/init text/data), then init exits the icode process
  (sc 1), pipes (41 x2), forks getty (sc 2 at step ~8.17M) and
  execs it (sc 11) [C: syscall trace].
- **Getty runs and blocks in a tty read.** getty installs signal
  handlers (sc 48 x39), ioctls the tty (54), reads /etc files
  (19/3), chdirs (12), writes two one-byte buffers (sc 4 at steps
  8562679/8566118), ioctls again and then blocks in read (sc 3)
  with the machine parked in the kernel idle HALT (pc 0x300fc2).
  No further syscalls and zero I/O port traffic afterwards: the
  kernel sleeps waiting for an interrupt.
- **The user console is the VIDEO, not the SCC.** The kernel
  clears VRAM to 0xFF during boot; getty's writes render into the
  bitmap: glyph cells at the last screen row (VRAM offset ~99200,
  scanlines 775-799 of 800, 128-byte scanlines), 16-pixel cells at
  bytes 0-1 with a constant cursor cell at bytes 3-4. One glyph +
  cursor visible so far. The SCC transcript carries only the boot
  banner (the kernel's panic text "Life is cruel !!!" /
  "Panic: System trap type 11" DOES reach the SCC when debug
  instrumentation perturbs trap state, so the serial path still
  works). The 22 earlier fd-2 writes (steps 8.04M-8.06M) are RESOLVED
  (6-prep-c, 2026-12-06): fd 2 IS the console tty — the 22
  single-char write(4)s carry exactly `load: kv: device busy\n`
  (one char each, regs[12]), rendering through the kernel console
  driver into the bitmap at the then-current row (scrolled away
  before the park; the §18 font decode reads what remains). The two
  later fd-2 writes (steps 8.56M) are the `# ` prompt. No font data
  crosses the write path: the font arrives on disk reads during
  kernel init (§18.3 provenance). Item closed.
- **Keyboard VI verified end-to-end.** The kernel's kbinit arms
  CIO1 Port A: PACS 0x40 (IE), MICR 0x94 (MIE), PAIV vector 8.
  Injecting a keypress sets PACS IP (0x60) and the board chain
  delivers VI vector 8 through _deliver_vi; the idle HALT wakes.
  But no new syscalls follow the ISR: prime suspect is that the
  injected ASCII value is not a C900 keyboard scan code (the
  kernel translates keys via its ktab), so the ISR drops the key.
  Next: trace the keyboard ISR's PADATA read (port 0x001B), locate
  ktab in kernel RAM and invert ASCII -> C900 scan code.
- Debug caveat: reading guest memory through cpu.rd_b inside a
  _deliver_trap hook perturbs trap state (a segment-limit read
  sets trap_req and diverges the boot into the panic above);
  instrument via _xlate/physical copies or save/restore all trap
  state around the probe.

### 15.7 Login flow traced end to end (5c WIP, bite B/C/D)

All findings below verified by live boots this session (config 'hires',
boot ROMs L+H, **hd AND floppy both = Vol1.Hi.Res** per the rootdev fix).

**Console text capture (new instrument).** User-mode SC traps
(trap_req==3, !sys_mode(), number = trap_op_word & 0xFF) can be tapped by
wrapping _deliver_trap (it is called with no args at the step boundary;
the wrapper must accept *args). For write(4) syscalls: fd = regs[1], and
for the Coherent tty drivers' single-char writes the character being
written sits in **regs[12]** (true for every char-at-a-time write
observed; block writes need the buffer-pointer ABI, still unresolved).
Never call the MMU's translate()/_xlate speculatively from such a hook:
it has side effects (REF/CHG descriptor bits, sticky segment traps) and
silently diverges the boot. Captured boot console text: 'load: kv:
device busy' + newline + '# '. The kernel console text ('#' prompts,
error messages) renders to video; the SCC carries only the boot banner.

**Why init stops before /etc/ttys.** /etc/init flow (strings + trace):
run /bin/sh with /etc/rc, then /etc/load kv (keyboard/video console
driver), then read /etc/ttys and spawn /etc/getty per enabled line. On
our boot the load step fails: load prints 'load: kv: device busy'
(EBUSY from its second SC 64 syscall; the SC 64 handler programs MMU
descriptor port-lows 0x08FC/0x0CFC, with port 0x1FC as select) and init
drops into a single-user root shell on the console (PS1='# ' comes from
init's own environment). /etc/ttys is never read (no tty50/Pconsole
bytes ever appear in the block cache). Root-causing that EBUSY is the
remaining 5c investigation item. Note the disk image also ships ttys
with '0Pconsole' (console getty disabled); patching a floppy copy to
'1Pconsole' changes nothing until init survives the load step.

**The single-user shell is fully interactive.** Keyboard scan codes
(CIO1 port-A VI, vector 8) type into it: 'Can't find <cmd>' + newline +
'# ' for a missing command, and /bin/ls runs end to end (exec(11),
open(5), reads, one buffered write(4), exit(1), prompt reprints). The
ls output write is a block write the r12 capture misses; the syscall
trace confirms the round trip.

**Full login flow proven by hand-driving getty.** From the shell,
typing '/etc/getty' + Enter (fork(2)+exec(11)) starts getty on the
console; getty's first write(2) syscall page-ins its literal
newline-cr-bel-'Coherent login: ' (a RAM diff across the syscall shows
the literal's page loading during the copy: the login prompt is on
screen). Typing 'root' + Enter then runs the getty to login to shell
chain (/etc/passwd root has an empty password; login execs the shell)
and the console shows the post-login '# ' prompt via write(4) syscalls
(r12 = '#', ' '). So login prompt, name entry and shell session all
work with the authentic binaries; only the unattended multi-user init
path is blocked by the kv load failure above.

**Keyboard scan codes (ktab at RAM 0x17f2a7 live copy; ROM copy
0x76a9).** Layout confirmed by live echo: 0x02-0x0d '1234567890-=',
0x10-0x1b 'qwertyuiop[]', 0x1c Enter, 0x1e-0x28 "asdfghjkl;'" (backtick
at 0x29), 0x2b backslash, 0x2c-0x35 'zxcvbnm,./', 0x36 '*'. Verified
live: '/'=0x35, 'c'=0x2e, 'y'=0x15 (the previous session's row-3
guesses were shifted and typed '.etx.gettp' instead of '/etc/getty').

**Keyboard break codes and the kernel ktab (2026-12-11, handover item
8).** Traced live on the hires config (Vol1.Hi.Res, single-user shell)
and repeated on lores (Vol1.Low.Res, root login on the video getty):

- The kernel's Port A ISR (vector 8) reads **PCDATA (port 0x001F)
  first, ANDs it with 0x0004** (kernel 0x3E:252E, `and r1,#0x0004`)
  into its make/break flag, then reads PADATA (0x001B) and **clears
  bit 7** (0x3E:2540, `res r1,#7`) [C]. So a key RELEASE is signalled
  by PCDATA bit 2 = 1; the ROM getchar's "accept only with bit 2
  clear" is the same rule [C]. The keyboard MCU itself reports
  releases as code|0x80 [S: PyReveng3 example_kbd.py, "key release
  marked by bit 7"]; the emulator latches code|0x80 and sets PC2 for a
  break (c900/cio.py `release()`). How the MCU byte reaches PA7/PC2 on
  the board is [TBD]. Before this the model always read PC2 = 0, so a
  Shift make was never released: `0x2A 'a' 0xAA 'b'` typed `AB`.
- **The kernel's own ktab** lives at logical 3E:4E9C, 4 bytes per scan
  code: flags, normal, shift, ctrl [C: RAM dump at the park + the ISR's
  `addl rr0,#0x3e004e9c` index of code*4]. Flags 0x40 = modifier
  (0x1D Ctrl, 0x2A left Shift, 0x36 right Shift, 0x38 Alt), 0x08 =
  lock (0x3A Caps Lock, 0x45 Num Lock), 0x22 = letter (Caps applies).
  The layout is IBM PC/XT set 1: **0x0E = Backspace** (normal 0x08,
  ctrl 0x7F), 0x0F Tab, 0x01 Esc, **0x37 = '*'**, 0x29 '`'/'~', shift
  row '!@#$%^&*()_+', '|' = shift 0x2B, '<' '>' '?' = shift 0x33-0x35.
  **Correction:** the earlier "0x36 '*'" pin above was never typed;
  0x36 is the right Shift key (ktab flags 0x40). The boot ROM getchar
  tables (normal from ROM 0x76a7, shift from 0x770b, indexed by scan
  code) agree for every printable code.
- Verified end to end on BOTH configs: `echo Ab<BS>Cd | cat` prints
  `ACd`, and `echo X>/tmp/k; cat /tmp/k && echo Y&` prints `X`, `Y`
  and a background pid. `c900/keyboard.py` maps host characters to
  these key events (capitals and symbols as left-Shift make, key,
  left-Shift break). Asserted in tests/test_cio_keyboard.py,
  tests/test_login_shell.py (phase 4) and tests/test_video_lores.py.
- Vol1 has no `wc` in /bin (`Can't find wc`), so the gates pipe into
  `cat`.

**Coherent filesystem reader (offline, for inspecting Vol1).** Dir
entries: 16 bytes (u16 inode LE + 14-byte name). Inode table starts at
block 2, **64-byte inodes, 1-based**; mode u16 LE at 0, nlink at 2, uid
at 4, gid at 6, size **u16 LE at 10**; block numbers 16-bit LE in
3-byte-stride slots starting at byte 13 (slots 0-9 direct, **slot 10 =
indirect block pointer**); indirect entries are **u32 LE at offset 2,
stride 4**. 512-byte blocks. /etc/rc (inode 92) and /etc/ttys (99)
extracted with this reader; /etc/getty (83) contains the string
'Coherent login: '; /etc/passwd (94) has root with an empty password.

**Sandbox resets:** this session lost /home/user/c900work twice; the
rebuild recipe (extract the code and assets tars from
/home/user/tool-results, copy and rename the two boot ROMs, overlay the
5c module files from the run_typescript JSON map) was re-executed
successfully both times.

## 16. Frank Hughes System Hardware Specification Rev 1.5 (3/22/85) — new pins (2026-12-06)

Source: "Commodore 900 Computer System — System Hardware Specification",
compiled by Frank Hughes, March 1 1985, Rev 1.5 (3/22/85). Full text
(vintagecomputer.ca PDF, text-extracted via the archive.org DjVu
derivative of the same document — 27 pages, ~32 KB extractable text;
figures 3-2 and 3-3 are diagrams and do not extract). All marks below
are [S — Hughes spec Rev 1.5] unless noted. These pins corroborate most
existing empirical [C] pins; conflicts are called out.

### 16.1 CPU / MMU

- **CPU: Z8001 at 6 MHz** (Q2 largely resolved; the 10 MHz figure was
  announce-era). APU: 24 MHz, optional, "available early 86", on a 60-pin
  header to an add-in board. ROM 32 KB; RAM 512 KB standard + 512 KB
  expansion sockets (the 1 MB memory test matches).
- **MMU wiring:** all non-DMA accesses pass through the Z8010; **A8 & A9
  are always passed UNTRANSLATED — translation granularity is 1024
  bytes, not the usual 256**; control registers in special I/O at
  port-low 0xFC (matches our 3b pin). At power-up the MMU passes
  addresses untranslated (MSEN set, TRANS clear — matches our boot
  traces). Tier-2 review item: check our Z8010 model's granularity
  against this pin.

### 16.2 Display (resolves Q5 at the document level)

Three display options, on a SEPARATE PCB from the CPU board:

- **A — hi-res bitmap:** 1024x800 mono, pixels = bits in segments 0x3E
  and 0x3F; **bit 1 = illuminated; upper-left pixel = bit 15 (MSB) of
  the word at 0x3E:0000**; lower-right = bit 0 of 0x3F:0x8FFE. 53 kHz
  horizontal, 60 Hz vertical, custom monitor. "Timing derived through
  custom logic" — no blitter mention anywhere in the spec (Q4 unchanged).
- **B — monochrome character:** "IBM PC compatible" 80x25, attributes =
  reverse video, flash, underline, half-brightness (IBM-MDA-style);
  **VRAM in physical segment 0x37** (matches our 4b empirical pin);
  IBM PC mono monitor signal. This is our 0x0410/12/18 console card;
  the 6a-2 attribute work now has spec semantics.
- **C — low-cost color:** the 8563, four ICs (8563 + 2 RAMs + 1 TTL),
  80x25 programmable-font color text + graphics to 640x400, RGBI;
  **display RAM is isolated from the system bus by the 8563** (~50k baud
  effective update). **I/O block 0x0180-0x01FF** (§16.4 map).
- The ROM probes only 0x3E (A) / 0x37 (B) / serial — option C is not in
  the ROM's probe loop [S + our C pins].

### 16.3 Storage / DMA (corroborates the 5a PDMAC model)

- Custom DMA controller for floppy, hard disk AND a **tape drive**;
  commands through separate 16-byte blocks at pre-defined PHYSICAL
  addresses (DMA does not pass through the MMU): **hd at segment 8
  offset 0x0000, floppy 0x0010, TAPE 0x0020** — our 0x080000/+0x10 pins
  confirmed, and a third (tape) block exists at 0x080020, unmodelled.
- **Controllers check byte 12 for 0xFF to recognize a valid command**
  (our "armed = error byte 0x0C == 0xFF" pin); the first controller with
  a valid command BLOCKS the interrupt from later ones; errors are
  reported in the respective command block. Command blocks are
  "similar in structure to the SASI command block" (matches).
- "Up to two 1.1 MB double-sided floppy drives"; hard disk 20 MB
  standard, up to two 67 MB drives.

### 16.4 Normal I/O map (§3.12) — full block table

| Block | Device |
|---|---|
| 0x0000-0x007F | keyboard / TOD / Centronics (chip designated Z8038, see 16.6) |
| 0x0080-0x00FF | IEEE-488 / Centronics / Sound |
| 0x0100-0x017F | Z8030 SCC — Serial Line1/Line2 (our pin) |
| 0x0180-0x01FF | **8563 color character display (option C)** |
| 0x0200-0x02FF | single step / IEEE REN |
| 0x0300-0x037F | Z8030 — Aux1 |
| 0x0380-0x03FF | Z8030 — Aux2 |
| 0x0400-0x04FF | **House/Video Configuration Registers** (our CRTC 0x0410/12/18 and hi-res 0x0404 pins sit inside this block) |
| 0x0500-0x05FF | DMA device for disk/tape (our PDMAC doorbell pin) |
| 0x0600-0x067F | Z8030 — Aux3 |
| 0x0680-0x06FF | Z8030 — Aux4 |
| 0x0700-0x07FF | LAN controller |
| 0x0800-0x0FFF | RESERVED |
| 0x1000-0xFFFF | UNUSED |

(The Z8010 SIO ports are NOT in this table — special I/O space, as we
pinned in 3b. Note our observed 0x0205 write is the KEYBOARD ENABLE
port per the console driver source — re-pinned, §17.1 — not a floppy
strobe; a spec-vs-prototype divergence to keep in mind.)

### 16.5 Other devices (not yet modelled; candidates for later bites)

- **Sound:** tone generator = CIO counter/timer #2 (block 0x0080-0x00FF),
  external output PB0, chip clocked at 750 kHz (min tone ~5 Hz), can
  link to counter #1 for duration/modulation.
- **TOD:** battery-backed MSM52831 real-time clock on a 4-bit
  multiplexed bus behind the CIO; software-simulated transactions
  (TODSEL / STOP / ADWRITE / READ / WRITE on D0-D3; STOP freezes counting
  during access). Protocol fully specified in the doc.
- **Single step:** bit 0 of the latch at **0x201**; an access asserts NVI
  during the SECOND instruction following — for Coherent's DB debugger.
- **IEEE-488 + Centronics printer port** via the 0x0080-0x00FF CIO.
- **Software I/O doctrine (§3.9):** shared CIO ports must be
  read-modify-write (read, AND/OR the bits, write back); some ports need
  interrupts disabled around the RMW.
- **Interrupt daisy chain (§3.13):** APU (highest) > keyboard CIO (also
  TOD) > RS-232 SCC > IEEE CIO > DMA disk/tape (lowest) — corroborates
  our board priority chain (keyboard > CT3 > SCC Rx > disk).
- **Serial ports:** two in the HiRes system, FOUR in the character-mode
  system (Aux1-4) — this is the milestone-7 server-config shape.

### 16.6 Chip-designation discrepancy (recorded)

The Hughes spec designates the keyboard/TOD/Centronics and
IEEE/Centronics/sound chips "Z8038"; empirically the keyboard channel is
a **Z8036 CIO register file** (boot-ROM register usage; Pleban's emulator
[src/bus.c/scc.asm] agrees; our Tier-2 CIO model passes the ROM's own
register test). Either a spec typo or a planned-but-not-built FIFO
interface. The ROM behaviour wins: CIO, as modelled.

## 17. vintagecomputer.ca C900 archive — document inventory and pins (2026-12-06)

The directory https://vintagecomputer.ca/files/Commodore/C900/ holds the
richest single C900 document collection found so far. Extracted-text
surveys of the key items (read-only; texts are NOT committed —
Commodore-internal documents, same development-use doctrine as the
ROM dumps; pins only are recorded here).

### 17.1 "Z8000-HR Console.pdf" — Coherent console/keyboard driver SOURCE

Actual C source of the Coherent HR console driver (the kv-driver
family). Pins, all corroborating our Tier-2 CIO model:
- **ZCIO1 base 0x0000**; CIO register map: MICR 0x01, MCCR 0x03, PACAS
  0x11, PAMS 0x41, PAHS 0x43, PADPP 0x45, PADD 0x47, PASIOC 0x49,
  PAPP 0x4b, PAPT 0x4d, PAPM 0x4f, PAIV 0x51 (OCR-garbled; stride
  implies 0x51), PADATA 0x1b, PCDD 0x0d, PCSIOC 0x0f, PCDPP 0x0b,
  PCDATA 0x1f (odd-port stride 2 — matches our decode).
- **PKBD 0x0205, KBDEN 0x02 — the keyboard enable port** (0x0205
  RE-PINNED above; the ROM's 0x3f0c write enables the keyboard).
- hrload() init sequence: PAMS 0x1a, PAHS 0x00, PADPP 0x00, PADD 0xff,
  PASIOC 0x00, PAPP 0x50, PAPT 0x00, PAPM 0x50, PAIV = HRVECTOR,
  PACAS 0xc0, then MICR |= MIE (0x80), MCCR |= PAE (0x04),
  outb(PKBD, KBDEN), PC3 toggle via PCDATA.
- hrkey() ISR: PACAS = CLEAR_IUS (0x20) to clear the interrupt,
  **key = inb(PADATA) & 0x7f; if (inb(PCDATA) & PC2) key += 0x80** —
  the BREAK flag comes in on CIO Port C bit 2; PC3 is toggled
  (keyboard scan-clear strobe candidate).
- **HRVECTOR 8** — the Port A interrupt vector 8, matching our live
  keyboard VI vector pin (docs/07 §15.6).
- Relevance: direct reference source for the 6b-1 kv/EBUSY
  investigation and for keyboard-ISR fidelity Tier-2 review.

### 17.2 "Async Line Driver.pdf" — Coherent SCC serial driver SOURCE

C source: async line driver for the Z8030 SCC "using interrupts and
modem control", multi-line (NSCC / altty[] per-line base addresses),
Z8030 register offsets relative to the per-line base, BRG baud
formula `BAUD(x,y) = (x)/((y)*32)-2`, DEFBAUD 16 — the milestone-7a
serial-mux reference driver.

### 17.3 "Z8000HR WD controller driver.pdf" — Coherent hard disk driver SOURCE

C source of the WD hard disk driver for the Z8000HR development
system: SASI-like command block at HR physical 0x02000000 (+1K data
buffer), WD100x registers at 0x0500+ (WDIO word-mode data register,
task file, SDP/CCBA commands). NOTE: these are the HR dev-system
addresses; the C900 hides the WD2010 behind the PDMAC doorbell with
the block at 0x080000 (empirical pins stand). Use as the hd.c cousin
reference for the /etc/load kv class of driver and any 7b fidelity
work.

### 17.4 "C900 Floppy Specification.pdf" (Pruden & Hughes, 15 Mar 1985)

The Q3 primary document: one or two 1.2 MB high-density drives, all
digital/analog circuitry on-card (CBM LSI custom ICs), GCR the primary
on-disk format (GCR 512 format, ID/data fields, GAP2, code conversion
table) with MFM encode/decode also specified, command protocol via
the DMA device. Scanned; OCR partial (~16 KB). Full mining = a 6x/7x
bite when the floppy controller is modelled (Q3 resolution path).

### 17.5 MMU documents — Z8000HR/S8000 lineage, NOT the C900 wiring

"Zilog S8000 MMU Configuration" (Inder M. Singh) and "Custom MMU
Proposal" describe the Zilog S8000 development-system MMU plan: THREE
MMUs (M1-M3) with System/Normal Break Registers separating code, data
and stack, 128 segments, SS/SU configuration I/O bits. This is the
Z8000HR lineage, NOT the C900 (one Z8010, empirically pinned in 3b/3e
and confirmed by the Hughes spec). Useful context for docs/06, but do
not import its wiring pins.

### 17.6 Other items

- "ROM Bootstrap.pdf", "Boot ROM.pdf", "Run-Time Startup.pdf" —
  bootstrap/startup documentation (surveys pending; likely confirm
  our ROM RE pins).
- "MWC Coherent Report.pdf" — Mark Williams Company's report comparing
  Coherent with System V (European portability context); historical.
- "Commodore Z8000 System Family.pdf" — family overview brochure.
- "Async Line Driver.pdf" covered in 17.2.
- **Schematics:** `Z8000_HR_Display_Card_Schematic.pdf` (5.5 MB) and
  `Z8000_Schematics.pdf` (22 MB) — scanned; text extraction yields
  nothing. The display-card schematic is the Q4 candidate (video
  chipset / 0x0404 register); needs image reading in a future session.
  **First read 2026-12-06 (partial, scan degraded):** the display-data
  path is visible — a shift-register section ("Shift R" partly legible)
  feeding a bundle of parallel signal lines, with nearby nets
  resembling VIDEO, VOVR and VDIN/VDOUT, i.e. serialization/buffering
  logic before the display interface. Adjacent timing circuitry
  includes an oscillator labelled approximately "ECL Osc" with
  surrounding digital logic, consistent with the Hughes spec's
  "custom logic" video timing (53 kHz H / 72 MHz monitor bandwidth).
  A connector resembling J2 sits near the lower video wiring with
  partly legible references (10102, 8330.J2). **Not verifiable from
  this scan:** any label for port 0x0404, a named video-memory block,
  or the address-decode section — the port's local connections, and
  whether it is memory-mapped or an I/O port, remain [TBD]; a clearer
  scan of the address-decode/memory pages is needed for Q4.
- **Manuals/**: the complete Coherent 0.7.3 manual set as PDFs
  (Release Notes, Introduction, Administrator's Guide, as, awk, bc,
  MicroEMACS, ed, learn, lex, m4, nroff, sh, yacc, Command Manual,
  System Manual) — the Administrator's Guide and System Manual are the
  software-side references for console/tty/driver behaviour
  (milestones 6b/7).
- **MyC900/**: the site owner's machine (CONTENTS.TXT inventory;
  GessweinMFM flux captures; C900_final_tar_files.zip 3 MB) — possible
  future image sources.
- **pics/**: prototype photographs (board photos, keyboard zips) —
  board-level RE reference for a future session with image reading.

## 18. Kernel console font and text geometry — the Coherent bitmap console decoded (2026-12-06, bite 6-prep-a)

Method: full-boot state capture (hires config, hd=floppy=Vol1.Hi.Res,
park at pc 0x300fc2, 8,662,813 steps), a probe string typed through the
proven keyboard-injection machinery (`qwertyuiop asdfghjkl`, 19 keys),
VRAM snapshots before/after, and the write(4) console tap (24 bytes:
`load: kv: device busy\n# `). All analysis below is from the saved
snapshots; every item is [C] (verified against the real kernel's own
pixels on this emulator).

### 18.1 Console geometry [C]

- The kernel console uses the OPPOSITE polarity from the ROM console:
  the active text band is cleared to 0xFF (all bits set = background)
  and glyph ink is 0-bits. Renderers must invert for the kernel band.
- Grid: **85 columns x 32 rows**. Column n starts at pixel 12n
  (85*12 = 1020 <= 1024). Row r occupies scanlines 25r..25r+24
  (32*25 = 800).
- Cell: 12 px wide x 25 scanlines. The glyph bitmap occupies the LAST 20
  scanlines of the cell (scanlines 25r+5 .. 25r+24); the first 5
  scanlines of a cell are blank padding above cap height.
- Cursor: a solid 16x25 block filling the current cell (observed
  spanning the full 25-scanline cell height at the prompt position).
- The boot parks with the prompt on row 31 (scanlines 775-799):
  at the single-user shell the line reads `# ` + cursor; typed keys echo
  at 12-px pitch after it. The `load: kv: device busy` line scrolls
  away before the park (bands above row 31 are cleared, not scrolled
  content: rows 30 and up hold 0x00, not 0xFF).

### 18.2 Font table format [C]

- Runtime location: physical RAM **0x000A3AE6** in this boot
  (kernel-load dependent; decode should locate the table by signature
  scan, not hardcode the address).
- Layout: **128 entries indexed by ASCII code, 50 bytes each**
  (6400 bytes total). Entry = 25 big-endian 16-bit words, one word per
  cell scanline, top to bottom.
- Pattern law: the glyph is the TOP 12 BITS of each word. Screen pixel
  (cell row r, column i, 0<=i<12) = bit (15-i) of word r. The low
  nibble is NOT rendered (some glyphs carry ink in bits 3-0, e.g. 'A'
  bottom row 0xE0F0, 'y' top row 0xF0F0 — the console driver emits only
  bits 15-4). Equivalently: screen cell = font word >> 4, rows 0-19.
- Metrics: caps 15 rows (cell rows 0-14), lowercase x-height 10 rows
  (rows 5-14), descenders reach row 19. Rows 20-24 of every entry are
  zero for printable glyphs.
- Entries for ASCII 0-31 hold unrelated kernel bytes (Z8001 code
  fragments: `a1fd`, `de9`, `a9f1` sequences) — template-matching must
  skip code points below 32 (slots 32-45 hold real glyphs).

### 18.3 Disk provenance [C]

- Byte-identical copies of the printable glyphs (verified for ASCII
  46-127: q, a, A, l, w, e, i, o, p, t, y, u, s, d, f, g, h, j, k)
  exist in `Coherent.0.7.3.Vol1.Hi.Res.bin` at **image file offset
  0x000C2916**, same 50-byte ASCII-indexed layout. The image slots for
  ASCII < 46 contain other kernel data, while the runtime table has
  real glyphs there (`#`, `!`, ` `, punctuation all render correctly)
  — the runtime table is the authoritative decoder source; the on-disk
  table is the provenance record.
- Additional byte-identical copies exist in RAM (~0x000A60xx region)
  and in the image (~0x000C4EA0+, ~0x00093A18) — secondary copies,
  not needed for decoding.

### 18.4 Verification: full screen-text decode [C]

Template-matching each 12-px cell (rows 0-19, inverted bits, code
points 32-127 only) against the runtime table decodes the prompt line
EXACTLY:

- At the single-user shell: `# ` + cursor cell (the solid cursor block
  matches no glyph — decodes as unknown).
- After typing the probe: `# qwertyuiop asdfghjkl` + cursor cell.

This closes the 5c "all '?'" finding: the kernel console is readable
with the second chargen.

**Landed (6-prep-b, 2026-12-06)**: `c900/video/hires.py` carries the
second chargen — `load_kernel_font(mem)` finds the table in a
physical-RAM snapshot by structural signature scan (the observed
0xA3AE6 is only a hint: space entry blank, printable entries zero in
rows 20-24, control slots holding kernel code bytes) and
`kernel_text()` decodes the 85x32 grid by strict template match
(the ROM-console `text()` grid is unchanged).
`tests/test_login_shell.py` now asserts from the decoded bitmap:
the `# ` shell prompt at boot park (row 31 the only non-blank row),
the `/etc/getty` echo, `Coherent login: `, `Coherent login: root`
and the post-login `# ` prompt (13 checks).

## 19. Milestone 6a — lo-res color-option census and attribute decode (2026-12-06, bites 6a-1 + 6a-2)

### 19.1 Boot pin: Coherent Low.Res boots on the lores config [C]

`Coherent.0.7.3.Vol1.Low.Res.bin` (hd AND floppy, per the rootdev
lesson) boots fully on the lores config: the ROM diagnostics run on
the 0x0410/12/18 console card, Coherent is chain-loaded, and the
kernel reaches a multi-user `Coherent login:` prompt (row 1 of the
screen, cursor at cell 0x60 = row 1 col 16, one cell past the
16-char prompt) and then parks at the familiar idle HALT
(pc 0x300fc2, ~9.0M steps). Unlike the hi-res boot there is no
`load: kv: device busy` on screen — the lo-res kernel reaches
multi-user init cleanly.

### 19.2 8563 color-option census (bite 6a-1) [C]

Session trace of ALL I/O traffic in the 8563 block 0x0180-0x01FF
during the full boot (~9M steps):

- 6,431 events fall numerically inside the block, but EVERY one of
  them is an MMU Special-I/O cycle at port-low 0xF8/0xFC (address
  0x01F8 x1, 0x01FC x6,430). The Z8010 MMU's SIO registers decode
  at (cmd << 8) | portlow, and cmd-0x01 cycles land inside the 8563
  range in our flat port decode; on real hardware Special I/O is a
  separate bus cycle. **Census filter: port-low 0xF8/0xFC = MMU
  SIO; anything else in 0x0180-0x01FF would be a genuine 8563
  access.**
- Genuine 8563-block events: **ZERO**.

**Verdict [C]: the surviving Coherent software never touches the
color option. 6a-3 (full MOS 8563 VDC model) is retired; Q5 is
fully closed** (document-level resolution in §16.2 + this empirical
census).

### 19.3 CRTC register-usage table (0x0410/0x0412/0x0418) [C]

977 CRTC events over the boot, in two phases:

| Phase | Traffic | Detail |
| --- | --- | --- |
| ROM (step < 6M) | full setup, repeated | strobe 0x00; R0-R15 from the ROM's HD6845_PARAMS table (R0=0x61 R1=0x50 R2=0x52 R3=0x0F R4=0x19 R5=0x06 R6=0x19 R7=0x19 R8=0x02 R9=0x0D R10=0x0B R11=0x0C R12-R15=0); strobe 0x28 |
| Coherent (step >= 6M) | select+data writes only | predominantly R14/R15 cursor updates (R15 walking 0x00-0xFF, cell-indexed, as the kernel prints); **zero CRTC reads** |

The ROM and Coherent phases program IDENTICAL geometry (80x25,
start 0) — the kernel never reprograms the CRTC, it only moves the
cursor.

### 19.4 Cell byte order and attribute census (bite 6a-2) [C]

After the Coherent boot the visible 2,000 cells hold:

- even offsets: 0x07 x2,000 (the attribute),
- odd offsets: the text (`Coherent login:` + spaces).

**The Coherent lo-res kernel writes cell words byte-swapped vs the
ROM console: char in the HIGH byte, attr 0x07 in the low byte**
(the ROM console: char even, attr 0x20 odd — §4b). A word write of
(char << 8) | 0x07; the clear fill is (0x20 << 8) | 0x07.

Attribute census across the whole boot: exactly TWO attribute
values are ever written, both rendering as normal text —

- 0x20 — the boot ROM's console (4b pin),
- 0x07 — the Coherent kernel console, used exclusively.

**So the exact attribute bit meanings cannot be decoded from
surviving software** — no observed write sets any effect bit. The
renderer (c900/video/lores.py, 6a-2) therefore:

- auto-detects the cell byte order per screen (printable-ASCII
  heuristic: ROM boot -> chars at even offsets, Coherent boot ->
  chars at odd offsets); `text()` keeps the historical ROM-order
  decode, `console_text()`/`cells()`/`render()` use the detected
  order;
- decodes effect bits as [S — Hughes spec option B: "reverse
  video, flash, underline, half-brightness", exact bit meanings
  TBD]: bit 7 (0x80) flash, bit 6 (0x40) reverse, bit 4 (0x10)
  underline, bit 3 (0x08) half-brightness; bits 0-2, 5 form a
  foreground shade field with no modelled effect [TBD]. The two
  observed attrs 0x20 and 0x07 decode as normal (no effects) [C].

## 20. Milestone 6b — hi-res blitter census (2026-12-06, bites 6b-1 + 6b-2 + 6b-4)

Method [C]: session script tools/blitter_census.py (session-only,
house convention) boots the hi-res Vol 1 system with the real
EPROMs, taps user-mode write(4) chars for the console transcript,
loads the kernel font (§18) and decodes the screen after each
typed command, and wraps EVERY bus I/O cycle logging
(step, pc, rw, port, value). "Known device" = CIO1/CIO2
(0x0000-0x00FF), SCC (0x0100-0x017F), lo-res CRTC (0x0410-0x0418),
PDMAC (0x0500-0x05FF) and the MMU SIO pattern (port-low 0xF8/0xFC);
everything else is census material.

### 20.1 Bite 6b-1: the kv dependency verdict [C]

`cat /etc/rc` at the single-user shell (decoded from the screen):

    # cat /etc/rc
    umask 022
    rm -f /tmp/*
    >/etc/mnttab
    >/etc/utmp
    /etc/swap&
    rm -f /tmp/*
    chmod 777 /tmp
    /etc/update&
    /etc/cron&
    date >/dev/consolle

(/etc/rc does NOT load kv — the `/etc/load kv` EBUSY is init's own
startup step; note the disk's own typo `consolle`.) The kv failure
only drops the system to the SINGLE-USER root shell; interactive
console use does NOT need kv: the built-in kernel console driver
renders the shell, ls, cat and getty output to the hi-res screen
through the whole census session, with keyboard input live.
**Verdict: kv is NOT a 6b blocker; the SC 64 EBUSY root-cause hunt
is demoted to an optional curiosity.**

### 20.2 Bite 6b-2: port census under real interactive software [C]

Sessions: full boot (~8.66M steps, parks at the idle HALT) plus the
interactive commands `cat /etc/rc`, `ls /bin`, `ls /`, `ls /usr`,
`ls /usr/bin`, `ls /drv`, `ls /kit`, `ls /coherent`, `ls /dev`,
`ls /etc` — tens of thousands of I/O cycles logged. Vol 2 was also
boot-attempted (not bootable as root: ROM boot-failure park at pc
0x00043a; and mixing hd=Vol1/floppy=Vol2 breaks the boot per the
rootdev lesson), then byte-scanned directly.

Directory findings [C]:
- `/bin`: 40 utilities (arithmetic set: `[ bad build cat check
  chgrp chmod chown cmp dcheck dd df diff du echo ed egrep file
  find grep icheck kill lc ln llogin ls me mkdir mv od ps pwd rm
  rmdir scat sh sync tty`) — NO graphics binaries.
- `/usr/bin` EMPTY; `/usr` = bin include lib spool; `/drv` = hrtty
  only; `/kit` = Hdproto cpsys etc hdproto rc; `/coherent` is a
  file; `/` also has .profile dev etc f0 hdcoherent kit lib mnt tmp.
- Byte-scan of BOTH disks (Vol1.Hi.Res and Vol2): zero occurrences
  of `csoup`, `chicken`, `blit` — **the "csoup"/"chicken" starfield
  demos do NOT exist on the surviving disks.**

Port census table [C] — every unknown-port cycle over boot +
interactive session (totals ~35k I/O cycles, 64 unknown):

| Port(s) | Count | When / pc | Classification |
| --- | --- | --- | --- |
| 0x0205 | 6 w | step 577, pc 0x003f10 (ROM reset init), val 0x02 | keyboard enable [C — hrkey driver source, v1.14 re-pin] |
| 0x0300-0x037F | ~30 w | step ~7.14M, pc 0x300c98, one-shot | Z8030 Aux1 SCC block, kernel aux-serial init [S — Hughes §3.12 Q7; unmodelled] |
| 0x0380-0x03FF | ~30 w | same | Z8030 Aux2 SCC block [S — Hughes §3.12; unmodelled] |
| 0x0404 | 2 w | step 51836, pc 0x002124, val 0xFF | house/video config register, written during the glyph console's first outputs [TBD role — NO blitter pattern] |
| 0x0600-0x06FF (Aux3/4), 0x0700-0x07FF (LAN) | 0 | — | untouched |
| unknown-port READS | 0 | — | — |

The Aux writes are plain SCC register programming (WR4 x16-clock,
sync chars 0x56/0x11, baud etc.) at kernel init — no reads, no
traffic afterwards. **No blitter-shaped pattern (source/dest/
extent + trigger) exists anywhere in the census.** All hi-res
screen updates are CPU-driven RAM writes into the 0x3E0000 window
(ROM glyph console §12, kernel console §18).

### 20.3 Bite 6b-4: verdict — Q4 closed [C]

No surviving software exercises a blitter: the surviving disks
carry no graphics binaries at all, and neither the boot, the
kernel, nor any interactive session touches a port beyond the
documented set. **Q4 (hi-res blitter chipset and register
interface) is closed as NOT EXERCISED by surviving software; the
hi-res card needs only its RAM window (plus the 0x0404 strobe,
role TBD). 6b-3 (blitter model) is retired.** Milestone 6 gate
re-scope: the graphics path that DOES exist — the kernel console —
is decoded and asserted since 6-prep (§18).

## 21. Milestone 7a — the Aux Z8030 terminal-mux chips pinned and modelled (2026-12-06, bites 7a-1 + 7a-2)

### 21.1 Bite 7a-1: the Aux census [C]

Method: session script tools/aux_census.py (session-only, house
convention) boots the real Vol 1 system and logs EVERY bus I/O
cycle in 0x0200-0x07FF (writes AND reads) with
(step, pc, rw, port, value), on the hires AND the server config.

**New pin — the SERVER config boots Coherent fully**: same
chain-load, same idle park at pc 0x300fc2 (~8.5M steps), init's
`load: kv: device busy` and the single-user `# ` shell prompt all
arrive on the write(4) console tap — with NO video card attached.
The milestone-7 target machine (serial console + terminal mux) is
alive.

**The Aux port law [C]**: the kernel programs Aux1 (block
0x0300-0x037F) and Aux2 (0x0380-0x03FF) with the SAME Z8030
register decode as the main SCC — chan = AD5 ((port>>5)&1),
reg = AD4:AD1 ((port>>1)&0x0F) — one-shot at step ~7.14M, all at
pc 0x300c98 (the kernel's serial driver init), IDENTICALLY on the
hires and server configs, and NEVER reads them afterwards (zero
aux reads in the entire boot; zero traffic after the init).

Per-chip sequence (both channels of both chips, byte-for-byte [C]):

| Write | Register | Value | Reading [S: Z8030, decode TBD-verified] |
| --- | --- | --- | --- |
| WR9 (chip, chB port) | 9 | 0xC1 | reset + vector-includes-status |
| WR2 (chip) | 2 | 0x20 (Aux1) / 0x30 (Aux2) | interrupt vector base |
| WR4 | 4 | 0x4C | x16 clock, 2 stop bits, no parity |
| WR3 | 3 | 0xC0 | Rx 8 bits (enable comes later) |
| WR5 | 5 | 0x60 | Tx 8 bits |
| WR10 | 10 | 0x00 | NRZ |
| WR11 | 11 | 0x56 | Tx/Rx clocked from the baud generator |
| WR12/13 | 12/13 | 0x11 / 0x00 | BRG time constant 17 (baud [TBD]) |
| WR14 | 14 | 0x03 | BRG enable |
| WR3 (again) | 3 | 0xC1 | Rx ENABLE + 8 bits |
| WR5 (again) | 5 | 0x68 | Tx 8 bits + RTS |
| WR15 | 15 | 0x00 | external/status ints off |
| WR0 (x2) | 0 | 0x10 | command 2: enable interrupt on next Rx |

So the kernel ARMS all four terminal lines (both channels of both
chips) and waits: interrupt vectors 0x20/0x30, int-on-next-Rx
command, but WR9's master-interrupt bit is left clear in the
init pass [C] — the aux lines presumably get their interrupt
enables when a getty/line-discipline opens them (7a-3 empirical
step).

0x0600-0x06FF (Aux3/4) and 0x0700-0x07FF (LAN): ZERO traffic in
every boot [C].

### 21.2 Bite 7a-2: the model [C]

c900/serial.py: SccConsole now takes a port-block BASE (default
0x0100) — one Z8030 register law, many chips. c900/machine.py
attaches the Aux chips: Aux1+Aux2 on the hires AND server configs
(the kernel programs them on both [C]), plus Aux3+Aux4
(0x0600-0x0680/0x0680-0x06FF) on lores [S — Hughes spec §3.12:
four Aux SCCs in character-mode systems]. Blocks that contain the
MMU SIO port-lows (0x03F8/0x03FC inside Aux2's, 0x06F8/0x06FC
inside Aux4's — the (cmd<<8)|F8/FC overlap of §19.2) are attached
AROUND those two ports so Special I/O still wins.

board.aux_sccs is the harness injection point (aux.send() delivers
a received character to a terminal line).

Gated test (tests/test_aux_scc.py): the server-config boot parks
at the idle HALT with the single-user shell, and the census init
body lands VERBATIM in our aux register files (WR3/4/5/10/11/12/
13/14/15 per channel, WR2 = 0x20/0x30, WR9 = 0xC1) — plus the
synthetic register-law, wiring, MMU-shadow and Rx-injection checks.

### 21.3 Bite 7a-3: the terminal login gate [C]

**The gate is MET: a login from a second emulated terminal.** Boot
the lores config with the Low.Res image; the machine reaches
MULTI-USER (the only disk that does — see below), init reads
/etc/ttys and spawns gettys on tty50 (the main SCC serial line) and
tty80 (the lo-res video line); injecting `root` + Enter over the
serial line through the kernel's line driver completes the getty ->
login -> shell chain on that terminal. The serial transcript ends:

    \rCoherent (914K, 10754) Version 0.7.3\r\n(c) 1982 - 1985 Mark
    Williams Company, Chicago\r\n\n\r\x07Coherent login: root\n#

and the video screen shows the tty80 getty's own `Coherent login: `
on row 1 (cursor at cell 0x60, the 6a-1 pin). Every injected char
is consumed through the SCC Rx interrupt (WR1 Rx-int armed by the
kernel's line open, WR9 MIE set), never by polling.

**Why the Low.Res image (and only it) reaches multi-user.** /etc/rc
and init's flow are identical on both Vol 1 disks; the difference is
/drv/kv: the Hi.Res image's /drv has a DEAD `kv` entry (inode 0 —
the driver file is missing) while the Low.Res image has the real
l.out driver (inode 118, 9108 bytes, mode 0100755). init (strings:
`HOME=/etc`, `/etc/load`, `/etc/ttys`, `/dev/`+name, `/etc/getty`,
`/usr/adm/wtmp`, `/etc/utmp`) runs the load, and on Hi.Res the
chain dies (`load: kv: device busy` from init's context — /etc/load
printed `Cannot open kv` when re-run from the shell, its driver
lookup failing differently) and init drops to single-user FOREVER:
typing `exit` at the single-user shell just respawns another one
(pinned this bite; the Hi.Res disk can never go multi-user).
/etc/getty itself takes NO tty argument (its only strings are
`Coherent login: ` and `/bin/login`) — it works on whatever
stdin/stdout it inherits; `/etc/getty tty50` from the shell just
prints the prompt on the console. Line selection is init's job via
/etc/ttys.

**Device facts (offline fs pins, both disks).** /etc/ttys:
`0Pconsole`, `1Ptty50`, `1Ptty80`, `0Ptty51`..`0Ptty55` (enabled:
tty50 + tty80; the file even contains a `tyy54` typo). /dev:
console, tty (major 1 minor 0), tty50-tty55 (major 5, minors 0-5),
tty80 (major 8 minor 0), modem (rdev 0x0501 = an alias of tty51),
fd1, hd0-hd3 + rhd* raw variants, lp, mem/kmem/null/ram/swap. Six
serial lines (tty50-55) match the hardware's SCC channels: main
chB/chA + Aux1 chB/chA + Aux2 chB/chA; tty80 is the video line.
The single-user shell's `tty` prints `/dev/tty80` (Hi.Res).

**Keyboard shift, pinned live.** The kernel kb driver DOES apply
shift (scan 0x2A): `echo A>B` echoes correctly. But the shift state
is STICKY: neither a repeat 0x2A nor the XT break 0xAA clears it
(typed `exit` came out `EXIT`), so mid-line shifted punctuation is
untypable in practice — one reason the manual-redirect route to a
getty on an Aux line (`</dev/tty52`) was abandoned in favour of the
multi-user boot.

**Where the aux Rx interrupt enables get set: nowhere, in surviving
software.** Across the multi-user lores boot AND the login session,
the Aux chips keep the 7a-2 one-shot init state (WR9 = 0xC1, MIE
clear, zero reads, zero output): no getty is spawned on an Aux line
(only tty50/tty80 are enabled in ttys), so the Aux VI wiring
(vectors 0x20/0x30 + status rules) remains unexercised by real
software. The chip that carries the second terminal is the MAIN
SCC: the getty line open arms chB WR1 = 0x13 (Rx int on all chars),
WR9 = 0x09 (MIE + chB reset), WR5 = 0xEA, WR3 = 0xC1.

**Where server-config console output physically goes (Q closed).**
The kernel writes its boot banner to the main SCC channel B as
well: each char polled via RR0 at 0x0101 then WR8 at 0x0111 (the
same Tx-poll pattern the 7a-1 census saw; on hires the banner goes
to BOTH the video and the serial line, on server it is the serial
line). This is also the tty50 getty's output path in multi-user.

**Board fix (the 7a-3 code change).** board.py's VI chain kept a
single `scc` — with the Aux chips attached, `_interruptables` held
the LAST SccConsole (an Aux chip), so the console Rx VI was silently
dropped and the getty never consumed injected chars. The chain now
polls EVERY SCC in attach order (main console first, then the Aux
chips), each with its own modified vector (WR2 base + the Ch-B Rx
status bits). tests/test_aux_scc.py: a synthetic multi-chip VI test
(main wins with both pending; the Aux chip delivers 0x34 when main
is idle; no VI with MIE clear) plus the gated multi-user login
test — the serial prompt, the armed register body, the untouched
Aux chips, the consumed chars and the final `Coherent login: root`
+ `#` transcript.

## 22. Milestone 7b — the full machine on the server config + the image container (2026-12-06)

### 22.1 The full-machine census [C]

Bite 7b's two deliverables, delivered and gated:

**1. The image container (code).** The 5a container was LBA-flat
and size-agnostic but carried no geometry; docs/02 §1.4's
"sector image + sidecar header carrying the geometry, so multiple
HDD options coexist" is now implemented: a geometry sidecar named
`<image>.geom` (one line: `cylinders heads sectors_per_track
bytes_per_sector`) may sit next to any image and overrides the
nominal drive geometry (default: Pleban's 612x4x17x512, the §7 pin;
the floppy carries no nominal geometry). The sidecar is NOMINAL
METADATA only — the card always addresses media LBA-flat in
512-byte blocks, and a malformed or partial sidecar falls back to
the default (checked; the first implementation fell back to the
previously LOADED geometry on reload — a real bug, fixed by
keeping the constructor default separate). `hdc.hd.geometry`
exposes it; `make_machine` needs no new parameters.

**2. The full-machine gate [C].** The milestone-7 row is "Server
config: serial terminals + HDD image | Full machine" — proven
live: boot the bare SERVER config (no video card) with the Low.Res
Vol 1 image on hd AND floppy (the rootdev doctrine: the kernel
roots on the floppy; a mixed pair breaks the boot):

- ~8.91M steps: the multi-user `Coherent login:` banner on the
  tty50 serial line (main SCC chB). The tty80 (video) getty of a
  video-equipped boot is absent here — with no console card,
  only the tty50 getty comes up on the serial console. NEW PIN:
  the SERVER config reaches MULTI-USER (the 7a-1 census ended at
  the single-user shell because it used the Hi.Res disk, whose
  /drv/kv is dead — §21.3's doctrine applies per-disk, not
  per-config). A startup race exists: the first census run saw
  TWO `Coherent login:` banners (an init respawn window) and the
  injected login was eaten; letting init settle (~2M steps, banner
  count stable) before typing makes the login deterministic
  (retried up to 3x in the gate).
- Serial login `root` + Enter on tty50 -> `# ` shell prompt
  (~9.55M steps), every char consumed via the SCC Rx interrupt.
- From that shell, real disk I/O through the WD1003 polling path:
  `ls /` and `cat /etc/rc` are serviced by ~408 boot-phase and
  33/21 session-phase FLOPPY commands (the root fs lives on the
  floppy — fd READs, LBA-flat, DMA 0x080400-class buffers), all
  completing via the polled status byte at cb+0x0C.
- The HARD-DISK path in-session: `mkdir /hd; mount /dev/hd0 /hd`
  issues the superblock READ (hd, opcode 0x08, lba 1), then
  `ls /hd` issues hd READs lba 2 + lba 25 and lists the HD's own
  root filesystem (.profile bin coherent dev drv etc f0 hdcoherent
  kit lib mnt tmp usr) on the serial terminal. A REAL hard-disk
  filesystem, mounted and read inside a multi-user serial session
  on the bare server machine — the "Full machine" row, met.

**Why the mount route.** The Coherent root has mount points /f0
(empty) and /hdcoherent — the latter is a FILE, not a directory
(`mount: /hdcoherent: not a directory`), so the session creates
/hd and mounts /dev/hd0 there. /dev carries the full block/raw
pair (hd0-hd3, rhd0-rhd3, rhdall0/rhdall1, fd1, rfd1).

**Gate:** tests/test_storage_pdmac.py `test_full_machine_gate`
(real-ROM-gated): server-config boot to the banner, boot-phase hd
command presence, serial login to `# `, mount superblock READ lba
1, `ls /hd` READs (lba 2 + more), the hd root listing on the
serial terminal, and the returning shell prompt. Plus
`test_container_sidecar` (7 checks): default geometry, sidecar
load, malformed/partial fallback, removal, LBA-flat addressing
unaffected. Suite 41 -> 56 checks.

Verdict: the WD1003 polling model itself was already delivered at
5a (docs/07 §7: the controller never raises its completion
interrupt, the Z8000 polls the done flag — modelled from the
first doorbell); 7b adds the container sidecar and the full-machine
proof, and milestone 7 is COMPLETE.
