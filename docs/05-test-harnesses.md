# 05 — Test Harnesses: Edge Suite and Differential Testing

Status: **designed and implemented** (2026-11-29). Two harnesses extend the
milestone-1 conformance suite:

| File | Role |
| --- | --- |
| `tests/_z8001_kit.py` | Shared stdlib-only test kit: opcode-table load, handler-name assembler, core setup helpers |
| `tests/test_z8001_edge.py` | Edge-case suite for the native core: flag boundaries, width/alignment corners, privilege/trap edges |
| `tools/difftest.py` | Differential harness: runs identical programs on the native core and the MAME port and compares state after every step |

## Design rules (house conventions)

1. **Spec before code; stdlib only; never guess hardware.** Any expected value
   in the edge suite must come from (a) the Z8000 CPU Technical Manual facts
   already pinned in milestone 1, (b) the MAME Z8000 core (BSD-3-Clause,
   credited in the source headers), or (c) agreement of the native core and
   the MAME port under the differential harness. Facts from (c) carry a
   `[C]` mark in the test source; facts from (a)/(b) cite their source in a
   comment.
2. **Visible failures.** Every harness prints a per-case FAIL line and a
   final `pass: N fail: M` (edge suite) or a divergence report with the
   exact instruction words, state before, and state after (difftest).
   Exit code is nonzero on any failure.
3. **Unknown behaviour raises `MachineError`**; tests assert that rather
   than a guessed value where a family is deferred.

## Edge suite scope (`tests/test_z8001_edge.py`)

Categories covered, each with hand-computed boundary inputs:

- **Arithmetic flag boundaries** — add/addb/addl/adc at 0x7F/0x7FFF/0x7FFFFFFF
  (+1) signed-overflow; 0xFF/0xFFFF/0xFFFFFFFF (+1) carry+zero; sub/cmp at
  equal operands, 0−1 borrow, 0x8000−1 signed overflow; dec/inc wrap
  (INC/DEC never touch C — pinned from MAME `_dec`/`_inc`).
- **NEG carry rule** — NEG r clears C only when the operand is zero
  (Z8000 manual: C set iff value ≠ 0).
- **Logical flag conventions** — AND/OR/XOR/COM/TSET write Z,S,PV and clear
  C and H (MAME `and`/`or`/`xor` handlers); pinned and edge-tested at
  0x0000/0xFFFF operands.
- **Shift/rotate corners** — count 0, count = width, count > width,
  sign-fill SRA at all-signs operands, static signed immediates (s8/s16
  encodings for negative counts), RLC/RRC with carry-in set and clear.
- **Width and packing** — byte registers share words (rb0/rb8 in rw0),
  longword packing rl/rq endianness, big-endian word/long memory writes
  at even and odd addresses.
- **Addressing edges** — X mode (`addr_add(DA, RW(offset reg))`) at offset
  0x0000 and 0xFFFF; auto-increment/decrement direction bits; segmented
  vs non-segmented addressing of the same register pair.
- **Branch-distance boundaries** — calr at the −2*d / 4096−2*d encoding
  edge, jr disp8 at ±254/±256 wrap, djnz backward-only (bit 7 of disp7
  set), all pinned from the MAME `calr`/`jr`/`djnz` conventions recorded
  in milestone 1.
- **Stack and control frame edges** — push/pop round-trips on both
  stacks, the offset-word (r15) pushw/popw semantics, ldps segmented
  frame (FCW@+2, long PC@+4) vs non-segmented frame.
- **Privilege and reserved-opcode traps** — a privileged instruction
  with SN clear traps and PC rolls back to the instruction start;
  an unmapped opcode sets the reserved trap with PC rolled back;
  a deferred family raises `MachineError` visibly.
- **Interrupt-control bit edges** — di/ei per the MAME Z7C formulas:
  `di i2` clears the enable bits NOT named in i2 (`fcw &= (i2<<11)|0xe7ff`:
  di 0 disables both, di 3 is a no-op), `ei i2` sets the bits not named
  (`fcw |= (~i2<<11)&0x1800`: ei 0 enables both, ei 1 = VIE only); both
  are privileged and trap outside system mode.

## Differential harness (`tools/difftest.py`)

**Reproducible as of 2026-12-06.** The review-debt items are closed:
the MAME decode-table source `c900/cpu/z8000tbl.hxx` is vendored
(BSD-3-Clause, notice retained, see THIRD_PARTY_NOTICES §1), and
`tools/gen_tables.py` regenerates both `c900/cpu/z8000tbl.json`
(the port's 520-entry dispatch input) and `c900/cpu/opmap.json`
from it plus `c900/cpu/opmap-mnemonics.json` (our own
handler→mnemonic annotation layer). `gen_tables.py --check` verifies
the committed tables match regeneration byte-for-byte; CI runs it on
every push, so the committed opmap.json provenance is now machine-
checked rather than asserted. `--bootstrap-mnemonics` rewrites the
mnemonics file if handlers ever change.

The first full post-restoration sweep (71,870 cases) matched the
earlier historical results and found one REAL bug the hand-written
suites had missed: `mset/mres/mbit/mreq` lacked the
privileged-instruction check in `Z8001Native` (they executed in
normal mode instead of trapping; [S: Zilog privileged-instruction
table; MAME S_N check]). Fixed, with regression test
`test_multibus_privileged()` (tests/test_z8001_edge.py) and a
1024/1024 targeted system-mode comparison of all four handlers.
Edge suite: 112 checks. Repo total: 451 (+3 ROM skips on a fresh
clone).

**Accepted divergence class.** All remaining sweep/fuzz divergences
are in one documented class, now machine-classified by
`difftest.py --known-ok` (set `KNOWN_DIVERGENT`): the native core
raises traps immediately via the PSA vector fetch and rewinds pc so
the trap is replayable, while the MAME port latches `irq_req` and
takes the trap at the next instruction boundary (pc advances).
Members: `sc` (Z7F), `bpt` (Z36_0000_0000), the four EPU escapes
(Z0E/Z0F/Z8E/Z8F), and the privileged multibus family executed in
normal mode (Z7B_0000_1000/1001/1010/dddd_1101) — the same trap-
representation difference, not a semantics bug. CI runs
`difftest.py --fuzz 500 --known-ok`, which exits non-zero only on
divergences OUTSIDE this class.

Runs the same program on `Z8001Native` and the MAME `Z8001` port and
compares, after **every single step**: all 16 word registers, FCW, PC,
pc_b15, halt, and a hash of the touched memory window. Any divergence is
reported with words, before-state and after-state of both cores.

Modes:

- `--sweep` — for every implemented non-control-flow base mnemonic, walks
  all register-operand combinations (d,s ∈ 0..15 where the form allows)
  with seeded random data registers and flag pre-states.
- `--fuzz N --seed S` — N seeded random programs, each 1–16 instructions
  drawn from the same candidate set.
- `--family M1,M2,...` — restrict to given base mnemonics.
- `--list` — show the candidate set.

Candidate set = base mnemonics implemented in the native core
(`_IMPL`), minus control flow, FCW/system-state changers, I/O, and
interrupt-block families (both cores must stay lock-stepped in ordinary
register/memory state). Halt and trap side effects are logged, not
compared bit-for-bit, because the two cores represent trap state
differently (`trap_req` vs `irq_req` bits).

### Known, documented divergences (not bugs in the native core)

1. **Reset image layout.** `Z8001Native.reset()` reads FCW from word 0
   and the long PC from words 2–3 (MAME source z8000 convention);
   the Python MAME port's `reset()`/`interrupt()` reads FCW from
   **word 1** (bytes 2–3). The port's C900 boot ROM was arranged around
   its own layout, so the discrepancy is recorded here rather than
   silently normalised. Difftest does not compare reset behaviour; it
   sets registers directly on both cores.
2. **Port-local hack.** The MAME port's `step()` force-redirects
   `pc == 0xdc0` when rb6 ≥ 0x80 (a pragmatic fix for the boot ROM's
   memory-fill loop). Difftest loads programs at 0x1000+ to stay away
   from it, and never generates a branch that lands on 0xdc0.
3. **Trap representation.** Native `trap_req` vs port `irq_req` bit
   encodings differ; difftest compares only whether a trap was raised.

## Findings: bugs the harnesses caught (all fixed, MAME-verified)

The harnesses are the deliverable, and they earned their keep: building
the edge suite and the differential sweep found real bugs in BOTH cores.

### Native core (`c900/cpu/z8001_native.py`)

| # | Bug | Found by | MAME evidence |
| --- | --- | --- | --- |
| 1 | `pushw`/`popw` used the SP register PAIR (`sp & 0xE`) as the store address and skipped the word-alignment adjustment | calr edge test (return address written to the wrong address) | `PUSHW`: `ADD_ALIGNED16(RW(SP),-2)` + `WRIR_W(SP)`, and `addr_from_reg(15) = RW(15)` in non-segmented mode |
| 2 | `di`/`ei` read i2 from bits 4-5 of the opcode word and used inverted keep/set semantics | di/ei edge test | `Z7C_0000_00ii`: `GET_IMM2(OP0,NIB3)` (bits 0-1), `fcw &= (imm2<<11)|0xe7ff`; ei uses the complementary OR mask; both go through `CHANGE_FCW` (SN stack swap) |
| 3 | `mult`/`multl` used the full register value as multiplicand | differential sweep | MAME truncates the multiplicand to `uint16_t`/`uint32_t` before the signed multiply |
| 4 | `_incdec`/`_memdst` ddN0+addr forms did not add the register offset | differential sweep | `Z68-Z6B`: `addr_add(addr, RW(dst))` |
| 5 | `ZC_dddd_imm8` (ldb rbd,imm8) treated as a 2-word instruction | differential sweep | `GET_IMM8(0)`: the imm8 is the low byte of word1; the instruction is 1 word |
| 6 | `cp` family touched H/DA and the addr-form cp handlers mis-dispatched (broke PC) | differential sweep | `CPB/CPW/CPL`: `CLR_CZSV` + ZS + borrow-C + V; H/DA untouched |
| 7 | `dab` decimal-adjust order | edge test | `ZB0`: low fix if H or low nibble > 9; high fix after the low fix, setting C |
| 8 | push/pop register-PAIR kernels missing the ADD_ALIGNED16 alignment | edge tests | `ADD_ALIGNED16` in PUSHW/POPW/PUSHL/POPL |
| 9 | `rr`/`rrb` set C from the rotated-out bit | edge test | `RRW`: `SET_SC` — C mirrors the final result sign |
| 10 | `extsb/exts/extsl` read the wrong source register | edge test | `ZB1`: word low byte / next word / next long |

### MAME port (`c900/cpu/z8001.py`, `c900/cpu/_ops.py`)

| # | Bug | Found by |
| --- | --- | --- |
| 1 | **57 call sites** compared the bound method `self.get_segmented_mode` without calling it (always truthy), so segmented mode was effectively always on | systematic grep + differential sweep |
| 2 | `Z34`/`Z76` double-applied `add_to_addr_reg` | differential sweep |
| 3 | `ZB1_dddd_1000/1010/1111` wrote the operand back unchanged instead of sign-extending | differential sweep |
| 4 | `divw`/`divl` divide-by-zero and overflow flag handling diverged from MAME's 17/33-bit CASE-4 kernels | differential sweep + 0/5000 kernel-level match against a direct MAME transcription |
| 5 | `rrb`/`rrw` C convention (rotated-out bit instead of sign) | differential sweep |

### Harness fixes found while testing the tester

- `tools/difftest.py` `gen_instruction`/`sweep` now validate that the
  assembled word1 actually dispatches to the intended handler (skips
  out-of-range generated encodings).
- `_imm_words` special-cases `ZC_dddd_imm8`: its imm8 is packed in
  word1, so the generator must not append a trailing word (which was
  executing as a phantom second instruction).
- The kit assembler's rotate-count tokens (`00I0`/`01I0`/...) encode
  the count-1 bit at bit 1 of the nibble; an earlier revision put the
  fixed bits at the wrong positions and silently assembled `rl`
  instead of `rr`.
- The edge suite's `fresh()` clears the reset FCW image
  (0xC000 = segmented+system) so tests run in flat non-segmented mode.

### "Obvious" assumptions the tests corrected (MAME facts)

- **cc 0 is ALWAYS FALSE** (`#define CC0 (0)`); cc 8 is always true.
- **dec 0 by 1 does NOT set V** (0-1 = -1 fits); only true signed
  overflow (0x8000-1) sets V.
- **Word sll/srl static count is the FULL signed 16-bit immediate**
  (`GET_IMM16(OP1)` with S16 sign), not an 8-bit count: imm 0x00FF is
  `sll #255`, and `srl #1` is encoded as 0xFFFF.
- **calr targets are computed from the RETURN address** (start+2), and
  the return address is pushed before the jump.
- **djnz with disp 0 jumps to itself** (target = return addr - 0).

## Results (2026-11-29)

- `tests/run_all.py`: conformance **101/101**, edge **106/106** — ALL GREEN.
- `tools/difftest.py --sweep`: **69779 / 69822** cases match; all 43
  divergences are `Z7F_imm8` (`sc`), the accepted trap-representation
  difference (native rolls PC back and records `trap_req`; the port
  does not — after `sc` the two cores disagree only on trap state).
- `--fuzz 300 --seed 42`: 299/300; `--seed 99`: 296/300 — every
  divergence contains `sc`; no register/memory divergence in any
  `sc`-free program.

## Running

```
python3 tests/test_z8001_conformance.py   # milestone-1 suite (101 checks)
python3 tests/test_z8001_edge.py          # edge suite
python3 tests/run_all.py                  # both suites, one exit code
python3 tools/difftest.py --sweep          # full differential sweep
python3 tools/difftest.py --fuzz 5000 --seed 20261129
```

## Credit

Opcode-table facts and instruction semantics cross-checked in this
harness derive from the MAME Z8000 core (BSD-3-Clause), files
`z8000ops.hxx`, `z8000tbl.hxx`, `z8000cpu.h`, `8000dasm.cpp`.
