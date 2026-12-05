# Commodore_900

Emulator of the **Commodore 900** (C900 / Z-8000 / Z-Machine) — Commodore's cancelled Z8000-based Unix business workstation (1983–85, ~50 prototypes), intended successor to the PET/CBM business line, cancelled after the Amiga acquisition.

Part of the [Pre1990_computer_history](https://github.com/telperion2025/Pre1990_computer_history) emulation campaign. Follows the campaign house conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first (Go fallback ladder if the hot core demands it).

## Doctrine exceptions (recorded 2026-11-29)

The C900 is a **recorded exception** to two campaign rules (see campaign `docs/03-methodology.md` §3.10):

1. **Z8001 core provenance.** The campaign default is from-scratch, clean-room cores. An initial **Python port of MAME's Z8000 core (BSD-3-Clause, credited in `c900/cpu/_ops.py`)** was used as a behavioural bootstrap. As of milestone 1 the **primary core is from scratch** (`c900/cpu/z8001_native.py`): its instruction encodings are derived from the MAME decode table (credited, `c900/cpu/opmap.json`), and its conformance suite passes 101/101. The MAME port is retained as a differential reference only.
2. **ROM and disk images in-repo.** The campaign default (`§3.6`) is that copyrighted ROMs are never committed. The C900 repo stores ROM and disk images **for development only**, as an exception scoped to this machine.

## Status

🚧 Tier 1 — **milestones 1-3a..3e complete (2026-12-05)**: the from-scratch Z8001 native core (`c900/cpu/z8001_native.py`, Python stdlib only) has **100% instruction coverage** and passes 442 checks across 7 suites (see [docs/04-conformance-suite.md](docs/04-conformance-suite.md)). The **real boot ROM boots on the reconstructed board**: it prints its banner, `Memory test: 1024K OK` and the CIO1 register-test line on the SCC console, and halts in the getchar keyboard-wait. The earlier MAME BSD-3 port (`c900/cpu/z8001.py` + `_ops.py`) is retained as a differential reference only. **Next: milestone 3f** — keyboard input (SCC Rx-ready), real Z80C30 SCC + Z8036 CIO models, monitor menu, then Coherent boot (see [docs/02-emulation-spec.md](docs/02-emulation-spec.md) §4).

- [x] Research dossier ([docs/01-research-dossier.md](docs/01-research-dossier.md))
- [x] Emulation specification ([docs/02-emulation-spec.md](docs/02-emulation-spec.md))
- [x] Z8001 core — from-scratch native core (primary), MAME port demoted to differential reference
- [x] Z8000 instruction conformance suite ([tests/test_z8001_conformance.py](tests/test_z8001_conformance.py), 101 checks green)
- [ ] Boot ROM on the native core
- [ ] MMU (Z8010) full translation
- [ ] Device models (6545 console, WD1003 HDD, FDC, serial)
- [ ] Coherent 0.7.3 boot

## Project success gate

Coherent 0.7.3 (Z8000 port) boots from a disk image to a multi-user shell prompt, on an emulator whose device models (MMU, video, storage, serial) are all written from scratch in this campaign, on a CPU core of recorded provenance that passes the conformance suite.

## ROM and disk-image policy

ROM and disk images are stored in this repository **purely for development** of this emulator. This policy exists because **actual ROMs are necessary to develop quickly and to test fidelity** — against a machine with no other reference implementation, only the real dumps can answer "is the emulator right".

- The **Coherent 0.7.3 disk images** derive from Mark Williams Coherent, open-sourced in 2015 under BSD-3-Clause; the provenance of the C900-specific 0.7.3 port against that release is tracked as an open item.
- The **Commodore/MOS boot ROM dumps** remain Commodore copyright; they are committed here as a development-only exception scoped to this repo, not a claim of abandonware status.
- **All external sources, their licences and how they are used are recorded in [docs/08-source-licensing.md](docs/08-source-licensing.md)** — including PHK's PyReveng3 RE (BSD-2-Clause) and the datamuseum.dk/DDHF material behind the milestone-3a memory map. The EPROM dumps themselves are not currently committed (upload-path corruption; checksums and fetch path in docs/07 §1).

**Synthetic-alternative mandate:** wherever possible, synthetic (reverse-engineered, clean-room) ROM and disk images are to be created as alternatives, validated against the real dumps. The real dumps remain the conformance oracle; the synthetic versions make routine development and testing independent of the copyrighted material.

If you hold rights to an image and object to its presence, please open an issue and it will be removed promptly.
