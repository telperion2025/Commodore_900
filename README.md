# Commodore_900

Emulator of the **Commodore 900** (C900 / Z-8000 / Z-Machine) — Commodore's cancelled Z8000-based Unix business workstation (1983–85, ~50 prototypes), intended successor to the PET/CBM business line, cancelled after the Amiga acquisition.

Part of the [Pre1990_computer_history](https://github.com/telperion2025/Pre1990_computer_history) emulation campaign. Follows the campaign house conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first (Go fallback ladder if the hot core demands it).

## Doctrine exceptions (recorded 2026-11-29)

The C900 is a **recorded exception** to two campaign rules (see campaign `docs/03-methodology.md` §3.10):

1. **Z8001 core provenance.** The campaign default is from-scratch, clean-room cores. An initial **Python port of MAME's Z8000 core (BSD-3-Clause, credited in `c900/cpu/_ops.py`, notices in `THIRD_PARTY_NOTICES.md`)** was used as a behavioural bootstrap. As of milestone 1 the **primary core is from scratch** (`c900/cpu/z8001_native.py`): its instruction encodings are derived from the MAME decode table (credited, `c900/cpu/opmap.json`), and its conformance suite passes 129/129. The MAME port is retained as a differential reference only. Footnote for precision: "from scratch" means our own dispatch/decoding code — the opcode *encoding* facts still originate in MAME's decode table, and the differential core carries one ROM-specific pragmatic patch (`c900/cpu/z8001.py:1427`, a hand-forced jump out of the boot ROM's 0xdc0 memory-fill loop) that makes it a weak oracle for exactly that path; the native core and the real-dump gates are the arbiters there.
2. **Disk images in-repo (ROMs excepted).** The campaign default (`§3.6`) is that copyrighted ROMs are never committed. As a scoped exception, the C900 repo commits the **Coherent 0.7.3 disk images** for development only. The **boot EPROM dumps are NOT committed** (the upload path was shown to corrupt binaries); their MD5s and fetch path are in docs/07 §1, and the three real-ROM test checks skip on a fresh clone.

## Status — what works, how to run

**The project success gate is met:** the real C900 boot ROM boots on the
reconstructed board and chain-loads Coherent 0.7.3 to a multi-user login
(`root` over the emulated serial line), with a real hard-disk filesystem
mounted and read in-session. 767 checks across 16 suites pass
(`python3 tests/run_all.py`; 655 on a fresh clone, the real-ROM-gated 96
skip until the EPROMs are fetched per docs/07 §1). From-scratch Z8001 core,
full Z8010 MMU, CIO keyboard, SCC serial, 6545 CRTC, PDMAC disk card — all
modelled and exercised end to end. The 767-check figure is the **full local
run with the EPROMs fetched**; on a fresh clone, CI enforces 655 passing
checks plus exactly 15 ROM-gated skip sites (no real-ROM access). Status
lines cite only CI-gated runs.

Run it:

```sh
python3 c900/cli.py --rom <interleaved 32KB boot image> --console --steps 20000000
python3 tests/run_all.py          # full conformance suite
python3 tools/mkcoherent.py out.img --verify   # headless disk factory
```

Sibling repos: [Commodore_900_V3](https://github.com/telperion2025/Commodore_900_V3)
(the canonical Free Pascal emulator — ~7.0M steps/s with strict MMU
translation by default, ~9.5M opt-in fast mode, interactive CLI),
[Commodore_900_P](https://github.com/telperion2025/Commodore_900_P) (archived
2026-12-10; was the strict-semantics port),
[Commodore_900_synthrom](https://github.com/telperion2025/Commodore_900_synthrom)
(clean-room synthetic boot ROM), [Commodore_900_software](https://github.com/telperion2025/Commodore_900_software)
(the software catalogue). The full milestone-by-milestone history moved to
[CHANGELOG.md](CHANGELOG.md).

## Project success gate

Coherent 0.7.3 (Z8000 port) boots from a disk image to a multi-user shell prompt, on an emulator whose device models (MMU, video, storage, serial) are all written from scratch in this campaign, on a CPU core of recorded provenance that passes the conformance suite.

## Tools

- `tools/gen_tables.py` / `tools/difftest.py` — dispatch-table regeneration and the differential fuzz oracle (CI).
- `tools/mkcoherent.py` — **headless disk-image factory**: boots the real Coherent 0.7.3 (boot EPROMs + Vol 1 image), logs in as root over the emulated console, swaps in a blank diskette and builds a working filesystem with Coherent's own `/etc/mkfs` (Release Notes §4 recipe: `/dev/fd1`, 2300 blocks, mount at `/f0`), then **flushes the medium back to the image file** — the save path the PDMAC card never had (its writes lived only in RAM). Usage: `python3 tools/mkcoherent.py out.img --verify`. ROM-gated end-to-end test: `tests/test_mkcoherent_tool.py`.

## ROM and disk-image policy

ROM and disk images are stored in this repository **purely for development** of this emulator. This policy exists because **actual ROMs are necessary to develop quickly and to test fidelity** — only the real dumps can answer "is the emulator right". (Prior art exists and is credited: Michal Pleban's C900 emulators — github.com/MichalPleban/cbm2-cbm900-emulator (Apache-2.0) and github.com/MichalPleban/commodore-900-emulator (MIT) — are cited as the reference for several [S] hardware marks in docs/07, cross-checked against the real dumps; see docs/08 §1.)

- The **Coherent 0.7.3 disk images** derive from Mark Williams Coherent, open-sourced in 2015 under BSD-3-Clause; the provenance of the C900-specific 0.7.3 port against that release is tracked as an open item.
- The **Commodore/MOS boot ROM dumps are third-party copyright** (Commodore/MOS). They are **not committed** and **not redistributed** by this project: users who want the real-ROM gates fetch them themselves via the pinned-MD5 path in docs/07 §1 (PHK's PyReveng3 dumps). Development-only use on the user's own machine; the synthetic-ROM repo (telperion2025/Commodore_900_synthrom) is the long-term copyright-clean replacement.
- **All external sources, their licences and how they are used are recorded in [docs/08-source-licensing.md](docs/08-source-licensing.md)** — including PHK's PyReveng3 RE (BSD-2-Clause) and the datamuseum.dk/DDHF material behind the milestone-3a memory map. Third-party notice texts are reproduced in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Synthetic-alternative mandate:** wherever possible, synthetic (reverse-engineered, clean-room) ROM and disk images are to be created as alternatives, validated against the real dumps. The real dumps remain the conformance oracle; the synthetic versions make routine development and testing independent of the copyrighted material.

If you hold rights to an image and object to its presence, please open an issue and it will be removed promptly.

## Licence

Copyright (c) 2026 Andrew Christison. Copyright (c) 2026 Dead Silicon.
Released under the MIT licence (`LICENSE`); third-party material is
listed in `THIRD_PARTY_NOTICES.md`.
