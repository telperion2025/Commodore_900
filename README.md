# Commodore_900

From-scratch emulator of the **Commodore 900** (C900 / Z-8000 / Z-Machine) — Commodore's cancelled Z8000-based Unix business workstation (1983–85, ~50 prototypes), intended successor to the PET/CBM business line, cancelled after the Amiga acquisition.

Part of the [Pre1990_computer_history](https://github.com/telperion2025/Pre1990_computer_history) emulation campaign. Follows the campaign house conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first (Go fallback ladder if the hot core demands it), own emulators not wrappers.

## Status

📋 Source + spec phase — no code yet.

- [x] Research dossier ([docs/01-research-dossier.md](docs/01-research-dossier.md))
- [x] Emulation specification ([docs/02-emulation-spec.md](docs/02-emulation-spec.md))
- [ ] Asset collection: ROMs, Coherent 0.7.3 boot disks, recovered kernel source inventory
- [ ] Z8001 core

## Project success gate

Coherent 0.7.3 (Z8000 port) boots from a disk image to a multi-user shell prompt, on an emulator whose every core is written from scratch.
