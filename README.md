# Commodore_900

From-scratch emulator of the **Commodore 900** (C900 / Z-8000 / Z-Machine) — Commodore's cancelled Z8000-based Unix business workstation (1983–85, ~50 prototypes), intended successor to the PET/CBM business line, cancelled after the Amiga acquisition.

Part of the [Pre1990_computer_history](https://github.com/telperion2025/Pre1990_computer_history) emulation campaign. Follows the campaign house conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first (Go fallback ladder if the hot core demands it), own emulators not wrappers.

## Status

🚧 Tier 1 in progress — Z8001 core implemented (ported from MAME's BSD-3-Clause Z8000 core, 411 instruction handlers), boot ROM runs.

- [x] Research dossier ([docs/01-research-dossier.md](docs/01-research-dossier.md))
- [x] Emulation specification ([docs/02-emulation-spec.md](docs/02-emulation-spec.md))
- [x] Z8001 core (Python, ~411 ops)
- [ ] MMU (Z8010) full translation
- [ ] Device models (6545 console, WD1003 HDD, FDC, serial)
- [ ] Coherent 0.7.3 boot

## Project success gate

Coherent 0.7.3 (Z8000 port) boots from a disk image to a multi-user shell prompt, on an emulator whose every core is written from scratch.

## ROM and disk-image policy

The previous rule prohibiting storage of ROM and disk images (including
`.rom`, `.dsk` and similar) in this repository is **deprecated**. ROM and
disk images may now be committed and stored here. They are used **purely for
the purposes of development** of this emulator. Unless informed otherwise, all
ROM and disk images in this repository are **presumed to be abandonware**. If
you hold rights to an image and object to its presence, please open an issue
and it will be removed promptly.
