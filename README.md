# Commodore_900

Emulator of the **Commodore 900** (C900 / Z-8000 / Z-Machine) — Commodore's cancelled Z8000-based Unix business workstation (1983–85, ~50 prototypes), intended successor to the PET/CBM business line, cancelled after the Amiga acquisition.

Part of the [Pre1990_computer_history](https://github.com/telperion2025/Pre1990_computer_history) emulation campaign. Follows the campaign house conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first (Go fallback ladder if the hot core demands it).

## Doctrine exceptions (recorded 2026-11-29)

The C900 is a **recorded exception** to two campaign rules (see campaign `docs/03-methodology.md` §3.10):

1. **Z8001 core provenance.** The campaign default is from-scratch, clean-room cores. An initial **Python port of MAME's Z8000 core (BSD-3-Clause, credited in `c900/cpu/_ops.py`, notices in `THIRD_PARTY_NOTICES.md`)** was used as a behavioural bootstrap. As of milestone 1 the **primary core is from scratch** (`c900/cpu/z8001_native.py`): its instruction encodings are derived from the MAME decode table (credited, `c900/cpu/opmap.json`), and its conformance suite passes 129/129. The MAME port is retained as a differential reference only.
2. **Disk images in-repo (ROMs excepted).** The campaign default (`§3.6`) is that copyrighted ROMs are never committed. As a scoped exception, the C900 repo commits the **Coherent 0.7.3 disk images** for development only. The **boot EPROM dumps are NOT committed** (the upload path was shown to corrupt binaries); their MD5s and fetch path are in docs/07 §1, and the three real-ROM test checks skip on a fresh clone.

## Status

🚧 Tier 1 — **milestones 1-3f + 4a + 4b + 4c + 5a (disk card, boot blocks read) complete (2026-12-06)**: the from-scratch Z8001 native core (`c900/cpu/z8001_native.py`, Python stdlib only) has **100% dispatched-opcode coverage** and passes **639 checks across 13 suites** (conformance 129, edge 112, mmu 75, mmu-wiring 27, block-io 19, board 26, cio 38, crtc 36, video 29, hires 44, pdmac 41, trap-ack 60, cli 3) via `python3 tests/run_all.py` — 612 of those on a fresh clone, where the 27 real-ROM-gated checks (7 skip sites) skip until the EPROMs are fetched per docs/07 §1 (see [docs/04-conformance-suite.md](docs/04-conformance-suite.md)). The **real boot ROM boots on the reconstructed board**: it prints its banner, `Memory test: 1024K OK` and the CIO1 register-test line on the SCC console, halts in the getchar keyboard-wait — and since 3f **that wait is live input**: `board.keyboard.press()` injects keys through the Z8036 CIO1 keyboard channel (ports 0x0011/0x001B/0x001F) and the ROM's getchar consumes them. The Z80C30 SCC is modelled at Tier 2 (direct register decode, RR0 Tx-empty, WR2/RR2 vector readback), the MOS 6545-1 console CRTC has a full register model (data-sheet-accurate write-only/read-back split, status bits, light pen, character-clock counters, boot-ROM HD6845 params) and since 4b **it is wired into the machine**: `make_machine(config='lores')` attaches the console card — CRTC at ports 0x0410/0x0412/0x0418 and 16 KB of character VRAM at physical 0x370000 (80×25 char+attribute cells) — and `board.video.text()` renders the screen from video RAM: the real boot ROM's banner, `Memory test: 1024K OK` and the CIO1 register-test line all come up on the emulated console. The earlier MAME BSD-3 port (`c900/cpu/z8001.py` + `_ops.py`) is retained as a differential reference, and the differential oracle is **reproducible from a fresh clone**: the MAME decode-table source is vendored (`c900/cpu/z8000tbl.hxx`) and `tools/gen_tables.py` regenerates both cores' dispatch tables (verified by `--check` in CI); `python3 tools/difftest.py --fuzz 500 --known-ok` runs in CI and exits non-zero on any divergence outside the documented accepted class (docs/05). Since 4c **the interactive console is live**: `make_machine(config='hires')` attaches the hi-resolution video card — 1024×800 1bpp bitmap VRAM at physical 0x3E0000, answering the boot ROM's FIRST video probe (NSPOFF=1) — and the monitor's glyph console (putchar → HiResPutChar, ROM 0x20cc) renders 66-byte chargen records from ROM 0x45FE into the bitmap (64×24 text grid), so `board.video.text()` decodes the screen by chargen-template match and `board.keyboard.press(chr(0x1E))` (raw scan code 'a') **echoes visibly on the emulated screen**: the 4c gate. Since 5a **the disk card is live**: `make_machine(hd_image=...)` attaches the PDMAC card (hard disk + floppy behind the one doorbell at I/O 0x0500, SASI-style command blocks at physical 0x080000/+0x10, Pleban-pinned completion statuses) — and the real boot ROM's manual-boot path READS THE BOOT BLOCK: after the two-keystroke gate it rings the doorbell from pc 0x232 (floppy READ lba 2 first, then the hard-disk boot READ lba 2 → DMA 0x080400, completion 0x80, the 512 bytes landing verbatim). **Next: milestone 5b** — the Coherent kernel boot from a real disk image (the shipped Coherent 0.7.3 images are in assets/; the ROM validates the boot block before executing it), then `login:` (see [docs/02-emulation-spec.md](docs/02-emulation-spec.md) §4).

- [x] Research dossier ([docs/01-research-dossier.md](docs/01-research-dossier.md))
- [x] Emulation specification ([docs/02-emulation-spec.md](docs/02-emulation-spec.md))
- [x] Z8001 core — from-scratch native core (primary), MAME port demoted to differential reference
- [x] Z8000 instruction conformance suite ([tests/test_z8001_conformance.py](tests/test_z8001_conformance.py), 129 checks green; coverage check enforces every dispatched base)
- [x] Boot ROM on the native core (3e: real EPROMs boot to diagnostic output)
- [x] MMU (Z8010) full translation (3b/3d: SIO wiring + segment-trap acknowledge cycle)
- [ ] Device models (6545 console, WD1003 HDD, FDC) — 3f landed the Z8036 CIO (U78 keyboard channel + U66) and the Z80C30 SCC Tier 2; 4a landed the 6545-1 CRTC register model; 4b wired the console card (CRTC ports + character VRAM + renderer, `config='lores'`)
- [ ] Coherent 0.7.3 boot

## Project success gate

Coherent 0.7.3 (Z8000 port) boots from a disk image to a multi-user shell prompt, on an emulator whose device models (MMU, video, storage, serial) are all written from scratch in this campaign, on a CPU core of recorded provenance that passes the conformance suite.

## ROM and disk-image policy

ROM and disk images are stored in this repository **purely for development** of this emulator. This policy exists because **actual ROMs are necessary to develop quickly and to test fidelity** — against a machine with no other reference implementation, only the real dumps can answer "is the emulator right".

- The **Coherent 0.7.3 disk images** derive from Mark Williams Coherent, open-sourced in 2015 under BSD-3-Clause; the provenance of the C900-specific 0.7.3 port against that release is tracked as an open item.
- The **Commodore/MOS boot ROM dumps** remain Commodore copyright. They are **not committed** (the GitHub upload path corrupted binaries; MD5s and the PyReveng3 fetch path are in docs/07 §1) — fetching them locally for development is a development-only use scoped to this repo, not a claim of abandonware status.
- **All external sources, their licences and how they are used are recorded in [docs/08-source-licensing.md](docs/08-source-licensing.md)** — including PHK's PyReveng3 RE (BSD-2-Clause) and the datamuseum.dk/DDHF material behind the milestone-3a memory map. Third-party notice texts are reproduced in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Synthetic-alternative mandate:** wherever possible, synthetic (reverse-engineered, clean-room) ROM and disk images are to be created as alternatives, validated against the real dumps. The real dumps remain the conformance oracle; the synthetic versions make routine development and testing independent of the copyrighted material.

If you hold rights to an image and object to its presence, please open an issue and it will be removed promptly.
