# 04 — Z8001 Native Core: Conformance Suite

Status: **milestone 1 complete** (2026-11-29). From-scratch Z8001 CPU core
with a 101-check conformance suite, all passing.

## Components

| File | Role |
| --- | --- |
| `c900/cpu/z8001_native.py` | From-scratch Z8001 core (Python stdlib only) |
| `c900/cpu/opmap.json` | Opcode map in compact run-length form (403 handler names + mnemonics, 2,645 opcode runs), built from the MAME Z8000 decode table; reserved opcodes are absent from the map and raise the reserved-instruction trap |
| `tests/test_z8001_conformance.py` | Conformance suite; assembles every test's encoding by handler-name lookup in the opcode map |

Run: `python3 tests/test_z8001_conformance.py` → `pass: 101 fail: 0`.

## Design rules honoured

- **Never guess hardware.** Unknown/unimplemented opcodes raise
  `MachineError` naming the family and handler; nothing silently
  mis-executes. A coverage test asserts every base mnemonic in the opcode
  map is either implemented or on the explicit DEFERRED list.
- **Test encodings are looked up, not hand-typed.** The suite's `asm()`
  builds word 1 from the MAME handler name, so a test cannot encode an
  instruction the table does not know about.
- **Encoding facts are credited to MAME** (BSD-3-Clause, src/mame
  `z8000ops.hxx` / `z8000tbl.hxx` / `z8000cpu.h`), per the ROM-exception
  record in 03-methodology. Behavioural expectations are hand-computed
  from the Zilog Z8000 CPU Technical Manual.

## Coverage

Implemented and tested families:

- ALU: `add/adc/sub/sbc/cp/or/and/xor` (byte/word forms, register,
  immediate, IR, DA, X addressing), flag kernels (C/Z/S/PV, H for bytes)
- `inc/dec` (register + count forms, C untouched), `neg/com/clr/test/tset`
  (register and memory forms)
- Data: `ld/ldb/ldl/ldk/ldm/ldar/ldr/ldrb/ldrl/lda/ex/exb` across imm,
  IR, DA, X, idx16 and rx addressing; segmented and non-segmented modes
- Stack: `push/pushl/pop/popl` (segmented SP=r14 offset-word semantics)
- `mult/div` (32x16 → 32, quotient/remainder split)
- Bits: `bit/set/res` (LSB numbering, register + memory forms)
- Shifts: static `sll/srl/sla/sra/slab/srab/slal/sral` (SIGNED immediate
  selects direction — one opcode per pair), dynamic `sda/sdl` family,
  rotates `rl/rr/rlc/rrc` (imm1or2), `rldb/rrdb` (BCD digit rotates)
- Block: `ldi/ldir/ldd/lddr`, `cpi/cpir/cpd/cpdr` (MAME repeat rules)
- Control: `jr` (signed word-scaled disp8), `djnz/dbjnz` (backward-only
  disp7, no flags), `calr`, `jp/call/ret` (DA + register forms), `iret`,
  `halt/nop/bpt/sc`
- Flags: `setflg/resflg/comflg` (mask nibble at bits 4-7: bit0=S, 1=PV,
  2=Z, 3=C)
- System (privileged): `ldctl/ldctlb` (FCW/refresh/PSA/NSP), `ldps`
  (segmented frame: FCW at +2, long PC at +4), `di/ei`, `tcc/tccb`
  (OR-with-1 semantics), `in/inb/out/outb/sin/sinb/sout/soutb`,
  `exts/extsb/extsl`, `dab` [C]

Deferred (raise `MachineError`, listed in the suite's `DEFERRED`):

- `cps*` compare-and-skip block family (all sizes/variants)
- `tr*` translate family (`trdb/trib/trirb/trtdb/trtib/trtirb` etc.)
- Block I/O: `ini/ind/outi/outd` + repeat + special + byte variants
- Multibus: `mreq/mrd/mwr/mbit/mres/mset`
- EPU extended instructions (`ext0e/ext0f/ext8e/ext8f`), reserved opcodes

## Conventions pinned against MAME source this milestone

- Nibble layout: handler-name tokens map MSB→LSB after the prefix
  (`NIB0` = bits 12-15 … `NIB3` = bits 0-3; word2/3 continue at bits
  12-15 … 0-3 of their words). One-nibble prefixes (`ZC/ZE/ZD/ZF`)
  start their tokens one nibble higher.
- FCW bits: C=0x80, Z=0x40, S=0x20, PV=0x10, DA=0x08, H=0x04,
  SEG=0x8000, SN=0x4000.
- X addressing adds the OFFSET register named in the nibble:
  `eff = addr_add(DA, RW(offset_reg))`.
- PUSHW/POPW pre-decrement/post-increment the pair's OFFSET word (r15
  when segmented SP=r14).
- TCC sets `dst |= 1` only when the condition is true; false leaves the
  register untouched.
- TSET sets S from the old MSB and stores all-ones.
- Static shift immediates are SIGNED (16-bit for word/long, 8-bit for
  byte): negative count shifts right. SLL/SRL share an opcode, as do
  SLA/SRA etc.
- Block repeats: LDI family repeats while count remains and the word2 cc
  nibble is 0; CPI family re-derives Z from the cc condition each
  iteration and repeats while count remains and Z is clear.

## [C] Items — verify against real hardware before ROM work

1. `dab` (decimal-adjust) follows the textbook algorithm; MAME's DAB
   was not cross-checked line-by-line.
2. `calr` displacement: MAME (executor AND disassembler, consistently)
   treats bit11-clear as backward `-2*d` and bit11-set as forward
   `4096 - 2*(d & 2047)`. This is NOT plain two's complement; if real
   hardware disagrees, the fix is one formula in `i_calr`.
3. `cpir/cpdr` repeat rule taken from MAME bodies; cross-check with the
   Technical Manual's flag diagram.

## Next

- Milestone 2: Z8010 MMU (segment translation, descriptor caches) — or
  first boot-ROM run on the native core, whichever the campaign tracker
  prioritises.
