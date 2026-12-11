# 08 — Source Acknowledgements and Licensing

This project is a hobbyist emulator of a cancelled 1983–85 machine, with
no commercial intent. It nonetheless stands on other people's work; this
document is the single consolidated record of every external source
used, its licence, and how it is used here. House convention: visible
errors, credit your arbiters, never guess hardware — this doc is the
credit ledger that rule requires. Per-item credits also live where the
material is used (docs/01, 06, 07 and code headers).

## 1. Reverse-engineering and ROM material

### Poul-Henning Kamp — PyReveng3 (github.com/bsdphk/PyReveng3)

- **Licence:** BSD-2-Clause ("ALL RIGHTS RESERVED" header with the
  standard BSD redistribution terms; LICENSE file in the repo root).
- **What we use:**
  - The **C900 EPROM dumps** in `examples/CBM900/` — his dumps of the
    datamuseum.dk machine's boot ROMs (hi/low byte pair), keyboard
    controller, character generator, floppy controller and WDC MCU.
    These are the primary conformance input for milestones 3+. Checksums
    and fetch path in docs/07 §1; the binaries are **not** committed to
    this repo (see §3 below).
  - The **annotated reverse-engineering** in
    `examples/CBM900/example_boot.py` (label tables, MMU SIO port symbol
    maps, the `z8010_mmu()` port encoding) and `pyreveng/cpu/z8000.py`.
    The memory-map facts in docs/07 are credited to this RE [S].
  - The **PyReveng3 toolchain itself** (pyreveng mem/listing/data/cpu
    modules) was run locally to produce the disassembly listing behind
    docs/07. The toolchain code is not vendored into this repo; the
    analysis output is expressed in our own docs. If code derived from
    PyReveng3 ever lands in `tools/`, it must retain PHK's copyright
    notice and BSD-2-Clause terms.
- **Status of the dumps:** the EPROM images themselves are Commodore/MOS
  firmware copyright; PHK's licence covers his RE *code*, not the
  firmware. Firmware handling follows the README's development-only
  policy.

### datamuseum.dk — DDHF / Dansk Datahistorisk Forening

- **Licence:** the CBM900 wiki text is published by DDHF for research;
  no explicit licence stated on the wiki pages. **Cited, not copied** —
  docs/07 §7 states the MOS8716/WD1003/6508+8723 facts in our own
  words with the wiki credited. The physical machine (serial
  OC154-02) is the source of PHK's dumps.
- **What we use:** board-architecture facts, ROM provenance, HDD/floppy
  controller details; the recovered Coherent kernel source (BitArchive
  aa/cbm900, Bits:30001972) as the future driver-source validation
  reference (docs/02 §3).

### zimmers.net, vintagecomputer.ca, floodgap.com, Wikipedia

- Brochures, hardware-spec scans and historical notes consulted during
  the research dossier (docs/01); cited per fact, no bulk copying.

### vintagecomputer.ca — the C900 document archive (credit, added 2026-12-06)

- **https://vintagecomputer.ca/files/Commodore/C900/** hosts the deepest
  single collection of C900 primary documents, preserved by the site's
  owner. The milestone-6 work in this repo stands on it:
  - The **Frank Hughes "C900 System Hardware Specification" Rev 1.5**
    (3/22/85) — the arbiter behind docs/02 v1.13 and docs/07 §16
    (Q2/Q5 resolution, the full normal I/O map, the DMA command-block
    law, sound/TOD/single-step, the Z8010 A8/A9 wiring pin).
  - The **C900 Floppy Specification** (Pruden & Hughes, 15 Mar 1985) —
    the Q3 primary document (docs/07 §17.4).
  - **Coherent driver source scans** — the console/keyboard driver
    ("Z8000-HR Console.pdf", which re-pinned 0x0205 as the keyboard
    enable port), the async SCC line driver, and the WD disk driver
    (docs/07 §17.1-17.3).
  - The Z8000HR/S8000 MMU documents, bootstrap documents, the complete
    **Coherent 0.7.3 manual set** (Manuals/), and two scanned
    schematics (docs/07 §17.5-17.6).
- **Licence status:** Commodore-internal documents preserved by a
  private archive; no explicit licence stated. **Cited, not copied** —
  extracted text is kept outside the repo; only distilled pins and
  [S]-marked facts appear in our docs, under the same research-use,
  no-redistribution doctrine as the ROM dumps. With thanks to the
  vintagecomputer.ca maintainer for preserving this material.

### Michal Pleban — two C900 emulators (prior art, credited 2026-12-10)

- **Repos:** https://github.com/MichalPleban/cbm2-cbm900-emulator
  ("Commodore 900 emulator for the Commodore CBM-II machines",
  **Apache-2.0**) and https://github.com/MichalPleban/commodore-900-emulator
  ("Minimal Commodore 900 emulator", **MIT**) — both verified via the
  GitHub API. Pleban has been publicly reverse-engineering the C900 for
  years (FOSDEM 2024 talk on a Z8000 card that boots the C900 BIOS;
  FOSDEM 2025 "Raiders of the lost hard drive"); his emulators are the
  main prior art for this machine.
- **What we use:** consulted as a reference for the behaviour marked
  [S] in docs/07 — docs/07 names specific functions (`exec_ldm`,
  `exec_block_transfer`, `ClsMultiProc`, `hdc_process`/`hdc_doorbell`,
  `src/emul/scc.asm`, …) alongside the primary documents (Hughes spec,
  Zilog manuals, PyReveng3 annotations). Every behavioural claim in
  this repo is cross-checked against the real ROM dumps (the conformance
  oracle), not against Pleban's code alone. We make no legal claim
  about derivation; where his licence requires notice retention for
  redistribution, that applies to his code, which we do not redistribute.

## 2. Datasheets and code references

| Source | Licence | Use |
|---|---|---|
| **Michal Pleban, cbm2-cbm900-emulator** | Apache-2.0 | Prior-art reference for C900 device behaviour ([S] marks in docs/07); consulted, cross-checked against real ROM dumps — see §1 |
| **Michal Pleban, commodore-900-emulator** | MIT | Same — cited in docs/07 §refs |
| Zilog **Z8010 MMU Product Specification** (Apr 1985), Z8000 Family Data Book (1988), Z8000 CPU Technical Manual (Mar 81) — bitsavers/ archive.org scans | Zilog datasheets; historical documents reproduced by archive sites; quoted within fair research use, credited per fact | Primary arbiter for the Z8001 core and Z8010 MMU semantics (docs/04, 06; [S] marks) |
| **MAME Z8000 core** (Juergen Buchmueller, Ernesto Corvi) | BSD-3-Clause | Instruction-encoding tables (`c900/cpu/opmap.json`, credited in header); the decode-table source `c900/cpu/z8000tbl.hxx` is vendored with its BSD-3 notice retained (THIRD_PARTY_NOTICES.md §1) and regenerated via `tools/gen_tables.py` into `c900/cpu/z8000tbl.json` + `opmap.json` (`--check` in CI); behavioural reference for the differential harness; the `c900/cpu/z8001.py` + `_ops.py` port is a recorded doctrine exception |
| **MAME C900 driver** (`src/mame/commodore/c900.cpp`) | BSD-3-Clause | Config reference only; it does not model the Z8010 |
| **PyReveng3** (PHK) | BSD-2-Clause | See §1 |
| **Coherent 0.7.3** (Mark Williams Company) | BSD-3-Clause since the 2015 open-source release | Disk images in `assets/` for boot testing; provenance of the C900-specific port tracked as an open item (README) |
| **Spleen 5x8** bitmap font 2.3.0 (Frederic Cambus, github.com/fcambus/spleen, commit 64aa9c9) | BSD-2-Clause | The synthetic boot ROM's own hi-res console font (Commodore_900_synthrom: `third_party/spleen/spleen-5x8.bdf` + `LICENSE` vendored with the notice retained; `tools/mkfont.py` doubles each glyph to 2x2 into the ROM image, docs/02 §3.14 there). Replaces any use of the Commodore chargen in the clean-room ROM; the ROM image carries the font's copyright notice in its source comments |
| Frank Hughes **C900 Hardware Spec** (1985) scan | Commodore internal document, scan on vintagecomputer.ca / archive.org | Consulted in docs/01; the Rev 1.5 full text now arbitrated for docs/02 v1.13 + docs/07 §16 — see the vintagecomputer.ca credit above |

## 3. ROM/disk binaries in this repository

- **In the repo:** the three Coherent 0.7.3 disk images
  (`assets/Coherent.*.bin`) under the README development-only policy;
  Coherent's code is BSD-3-Clause, their C900-specific port provenance
  remains an open item.
- **Not in the repo:** the six C900 EPROM dumps (boot, keyboard,
  chargen, floppy, WDC). They were committed once and reverted when
  the upload path was shown to corrupt binaries; docs/07 §1 records
  their MD5s and the PyReveng3 fetch path. If they are committed
  later, they remain Commodore/MOS copyright, development-only, with
  the takedown offer in the README standing.

## 4. This project's own code

Python stdlib only, from-scratch models (Z8001 native core, Z8010 MMU,
future device models). No GPL or copyleft material is incorporated.
The MAME-derived encoding table and the (optional) MAME-port reference
core are BSD-3-Clause-credited and isolated in `c900/cpu/`.

*Compiled 2026-12-05, milestone 3a. This file is updated whenever a new
external source becomes an arbiter.*
*Updated 2026-12-06: vintagecomputer.ca archive credit added (Hughes spec
Rev 1.5 ingestion, docs/07 §16-17).*
