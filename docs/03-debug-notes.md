# 03 — Debug Notes: Boot ROM Investigation

> **Historical log (milestone 2-era).** This file preserves the
> original MAME-port-era boot investigation as it happened. Its
> "Current Status" below was true then and is NOT current: the
> native core now boots the real ROM to `Memory test: 1024K OK`
> and the CIO1 register-test line (milestone 3e; README Status).
> Read it as a record of the debugging path, not as status.

## Current Status

The Z8001 CPU core is fully implemented (411 instruction handlers, ported from MAME's BSD-3-Clause Z8000 core). The boot ROM (`boot-H/L_V_1.0.bin`, interleaved to 32KB) loads and executes but does not reach "K OK" (the diagnostic output that marks Tier 1 success). The boot ROM is stuck in initialization routines.

## Boot ROM Execution Trace

### Early Boot (0x0038–0x0082) — WORKS
- `RESET: LD R0, #0x0080` → SOUTB to ports 0x00fc, 0x11f8, 0x13f8, 0x14f8
- `LD R0, #0x9e00` → LDCTL REFRESH, R0
- `LDAR R0, 0x0000` → LDCTL PSAPSEG/PSAOFF
- RAM test: writes 0xaaaa and 0x5555 to seg 2 (0x08000000), reads back, verifies
- `LDIR @RR4, @RR2, R1` (block copy)
- `INCB RH0, #1; DJNZ R3, 0x006e` (64-iteration loop)
- `LDB RL0, 0xc0; SOUTB 0x00fc, RL0`
- `LDK R0, 0x1; JP T, 0x00:0x0bfe`

### Keyboard Poll (0x0bfe–0x0c1c) — WORKS
- Polls port 0x0101 (keyboard status) for 10 iterations
- If key available (bit 0 set), reads port 0x0111 (keyboard data)
- `DBJNZ R1, 0x0c0a` decrements R1 (high byte), loops
- After 10 iterations, falls through to 0x0c1c
- SOUTB 0x0001, RL2 (boot status to port 0x0001)

### Memory Fill Loop (0xdc0–0xdcc) — INFINITE (patched)
- `WRIR_W(6, R9)` — writes 0xaaaa to mem[R6] (R6 high byte = segment, offset 0)
- `LD R4, @R6` — reads back
- `CP R4, R9` — compare
- `JR NZ` — if mismatch, skip increment
- `ADDB R6, #1` — R6 high byte += 1 (addr += 0x100)
- `JR T` — always loops
- **Exit condition**: none in-loop. Pragmatic patch: when R6 high byte >= 0x80, break to 0x0bf4
- Fills 64KB blocks (R6 high byte 0x00–0x7f, addr 0x00000–0x7f0000)

### Block Move (0x2102) — WORKS
- `LDIR`-style block move: copies words from src to dst, auto-incrementing
- Counter in R8 (0x8000 = 32768 words)
- Completes in ~32768 iterations

### String Comparison (0xdc4) — STUCK
- After memory fill, code reaches 0xdc4
- `CP R4, R9` where R4 = 0xaaaa, R9 = 0xaaaa (should be equal)
- But R4 became 0xaaaa from `LD R4, @R6` where R6 pointed to addr 0x80000 (just written with 0xaaaa)
- The comparison should succeed (Z set) but the loop continues
- **Root cause**: `JR T` at 0xdcc always loops; no exit condition within the loop

### JP @R10 Investigation (0x0bfa)
- `LDA RR10, 0x00:0x01c0` sets R10 = 0x000101c0
- `JP T, @R10` loads PC from R10 → addr_from_reg(10) = 0x01c0
- mem[0x01c0] = 0x8c94 (the LDA instruction itself)
- This creates an infinite loop: JP @R10 → 0x01c0 → LDA RR10 → JP @R10 → ...
- **Possible bug**: LDA should set R10 to point past the LDA, or segment addressing is wrong

## Issues Found

### 1. Method Indentation (FIXED)
Translated ops had privileged-check guards as multi-line `if` blocks, causing subsequent code to be indented inside the `if` (unreachable after `return`). Fixed by making guards one-liners.

### 2. `--self.rw(cnt)` Not a Decrement (FIXED)
Python doesn't have `--`. The translated code had `if --self.rw(cnt)` which evaluated as double-negation (no decrement). Fixed to `self.set_rw(cnt, self.rw(cnt) - 1)`.

### 3. `self.self.` Double Prefix (FIXED)
Macro replacement produced `self.self.addr_add(...)`. Fixed globally.

### 4. DSP8 Sign Extension (FIXED)
`dsp8 = self.get_operand(0)` didn't mask to 8 bits. Fixed to `self.get_operand(0) & 0xFF`.

### 5. Type Declarations in Translated Code (FIXED)
C type keywords (`uint16_t`, `const`, `bool`) left in Python code. Removed.

### 6. Orphan `else:` Statements (FIXED)
C `else {` converted to `else:` with empty body. Removed.

### 7. Compound Assignments (FIXED)
`self.rb(dst) &= ~bit` invalid Python. Converted to `self.set_rb(dst, self.rb(dst) & ~bit)`.

### 8. CC Macros (FIXED)
Bare `CC0`..`CCF` tokens not converted. Fixed to `self.cc(N)`.

### 9. Memory-Fill Infinite Loop (WORKAROUND)
The 0xdc0-0xdcc loop has no exit condition. Pragmatic patch: break when R6 high byte >= 0x80.

### 10. `--trace` Loop Detection (IMPLEMENTED)
Ring buffer of last 200 `(step, PC, R4, FCW)` tuples. Dumps trace when same PC seen 50+ times. Behind `--trace` CLI flag.

## Key Files

| File | Purpose |
|------|---------|
| `c900/cpu/z8001.py` | CPU core, helpers, reset/step |
| `c900/cpu/_ops.py` | 411 translated instruction handlers |
| `c900/machine.py` | Machine config, device wiring |
| `c900/video/crtc6545.py` | MOS 6545-1 CRTC (register file + character-clock counters, 4a) |
| `c900/video/lores.py` | Console card: CRTC ports + character VRAM at physical 0x370000 + screen renderer (4b) |
| `c900/video/hires.py` | Hi-res card: 1024x800 1bpp bitmap VRAM at physical 0x3E0000, chargen extraction + template-match renderer (4c) |
| `c900/storage/hdc.py` | PDMAC disk card: WD2010 hard disk + floppy, SASI command blocks behind the 0x0500 doorbell (5a) |
| `c900/serial.py` | Keyboard/serial (returns '1'/'9' sequence) |
| `c900/cli.py` | CLI with `--trace` flag |
| `docs/01-research-dossier.md` | Hardware research |
| `docs/02-emulation-spec.md` | Emulation spec |

## Coherent Kernel Source Findings (from datamuseum.dk Bits:30001972)

### Memory-Mapped Video (mm.c)
- **Segment**: 0x3A (MMSEG), **Base address**: 0x370000 (MMADDR)
- **Screen memory**: 80x25 = 2000 chars, 2 bytes each (char + attribute) = 4000 bytes
- **Bit 0 of address**: 0 = character, 1 = attribute
- **14 bits** given to CRTC; upper 3 bits replicated as 0 for mono (2048 positions)
- **CRTC port**: 0x3B4 (mono) or 0x3D4 (color) — but boot ROM uses 0x00FC/0x0FF8
- **Mono 80x25 register settings**: 0x61, 0x50, 0x52, 0x0F, 0x19, 0x06, 0x19, 0x19, 0x02, 0x0D
- **Attributes**: ATT=0x0700, INTENSE=0x0800, BLINK=0x8000, REVERSE=0x7000, UNDERL=0x0100
- **Cursor**: normal (underline) = (0xB<<8)|0xC, block = (0x1<<8)|0xC

### HDD Controller (wd.c)
- **Port**: WDIO = 0x0500 (word mode)
- **Commands**: WDTDR=0x00, WDREST=0x01, WDRSS=0x03, WDCTF=0x05, WDFMTT=0x06, WDREAD=0x08, WDWRITE=0x0A, WDSDP=0x0C, WDCCBA=0x0F
- **NSEC**: 17 sectors per track
- **Command block**: 16 bytes at physical 0x80000 (WDCMDBLKPADDR)
- **DMA buffer**: 0x80400 (WDBUFPADDR)
- **Wake controller**: out(WDIO, 1); reset IEO: out(WDIO, 0)
- **Interrupt vector**: WDVEC = 0x80
- **Geometry**: 612 cyl, 4 heads, 17 sectors, 512 bytes (from datamuseum.dk)
- **Partition table**: 16 entries, 20765 blocks each (first 4 partitions)

### Key Insight: Memory-Mapped Video
Screen memory is at segment 0x3A, physical address 0x370000. The CRTC is accessed via port 0x3B4 (mono). But the boot ROM uses 0x00FC/0x0FF8. The boot ROM's video output goes to port 0x0FF8 (captured by console). Coherent's video driver uses memory-mapped access at 0x370000.

## Next Steps

1. **Debug LDA/segment addressing** — The `JP T, @R10` at 0x0bfa jumps to 0x01c0 (the LDA itself), creating an infinite loop. Investigate `addr_to_reg`, `make_segmented_pc`, and `segmented_addr`.

2. **Implement memory-mapped video** — Screen memory at 0x370000 (segment 0x3A). Store writes, render on demand.

3. **WD1003 HDD** — Test command block protocol with Coherent disk image. The `wd.c` driver gives the exact protocol.

4. **Coherent boot** — Once "K OK" prints, work toward multi-user shell.

## References

- MAME Z8000 core: `src/devices/cpu/z8000/z8000.cpp`, `z8000ops.hxx`, `z8000tbl.hxx` (BSD-3-Clause)
- Xemu C900: `targets/c900/z8k1.c` (GPL-2)
- Coherent wd.c: datamuseum.dk Bits:30001972
- Z8000 CPU Technical Manual (Mar81, Jan83) — bitsavers
- C900 boot ROMs: zimmers.net `/pub/cbm/firmware/computers/c900/`
PY