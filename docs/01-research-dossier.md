# 01 — Research Dossier: Commodore 900 (C900 / Z-8000 / Z-Machine)

Commodore's cancelled Z8000-based Unix business workstation, intended successor to the PET/CBM business line. Initiated 1983 (Frank W. Hughes, Robert Russell, Shiraz Shivji); ~50 prototypes built and sold as development systems; cancelled after the Amiga acquisition. Introduced at CeBIT 1985. Case styling later echoed in the Amiga 2000.

Confidence marks per house convention: [C] confirmed, [S] secondary/anecdotal, [TBD] open.

## 1. Hardware

### CPU and memory management
- **Zilog Z8001** (segmented Z8000 variant), 16-bit, 23-bit address bus, 8 MB segmented address space. [C]
  - Announced 10 MHz; earlier internal documentation suggested 6 MHz. Actual prototype clock unresolved. [TBD]
  - Z8000 architecture: 16 general-purpose 16-bit registers (combinable for 32/64-bit ops), non-microcoded, system/normal (protected) CPU modes with privileged instructions and traps — an early protected-mode design. Zilog said Z8001/Z8002 differed only by a bonding option. [C]
  - Z8001 segmentation: 7-bit segment + 16-bit offset; R15 = stack pointer, R14 = system-stack segment on Z8001. [C]
- **Zilog Z8010 MMU** — the C900 System Hardware Specification states "the large memory space is controlled by a Zilog Z8010 MMU". Required for system/normal mode translation. [C]
- **Z8070 APU** (arithmetic processing unit) option at 24 MHz, per the 1985 hardware spec. [C]
- RAM: 512 KB minimum, **2 MB maximum**. 1984 announcement said 256 KB/10 MB HDD; earlier expectation 128 KB/320 KB floppy under $1,000. [C]

### Configurations
- **Model 2 (workstation):** high-resolution video, 1024x800, 128 KB dedicated VRAM, hardware blitter, windowing environment with overlapping windows. [C]
- **Model 1 (server):** text-only video, numerous RS-232 ports for terminals, multi-user Coherent timesharing. [C]

### Video
- **Hi-res path:** 1024x800, 128 KB dedicated VRAM, hardware blit support. Chipset unidentified. [TBD]
- **Text/low-res path:** layered story:
  - The **MOS 8563 VDC was originally designed for the Commodore 900** and only reached production in the C128; dedicated (not shared) video RAM, 37 registers, block-copy (blit) within its own VRAM. 8563 supports 80x25 colour text and ~600x400 colour graphics. [C]
  - **BUT** recovered Coherent kernel source (Z-8000 memory-mapped video driver) shows the C900 console actually drives a **6545-1 CRTC ("6845")** with memory-mapped video, emulating a **Heath H-19 / Zenith Z-19** terminal. [C]
  - Possible reconciliation: 8563 in the lo-res workstation configs, 6545-class CRTC on the server console — or design evolution across prototypes. [TBD] Resolve by comparing the separate lo-res and hi-res boot disks.

### Storage
- **Floppy:** 5.25" quad-density 1.2 MB, custom drive similar to the SFD-1000 mechanism. [C] PyReveng3 (bsdphk) contains a CBM900 floppy-controller reverse-engineering example. [C]
- **Hard disk:** 20 MB minimum (Seagate ST-225; the surviving server runs a Miniscribe 3425), options 40/67 MB. [C]
  - Controller chip: **WD1003**. [C] (datamuseum.dk)
  - **Custom on-disk formatting** — a standard Seagate 20 MB disk cannot be read by the controller. MFM emulator auto-detects the prototype disk as: Intel_iSBC_214_512B format, 17 sectors, 4 heads, 616 cylinders, 512 B sectors, header CRC 0x1021 (16-bit), data CRC 0x140a0445 (32-bit). This is the disk-image geometry to emulate. [C]
  - In practice the HDD controller **does not raise interrupts** — the Z8001 spins on the command block's done flag. Emulator must model this polling behaviour for fidelity. [C]
  - C900 hard-disk partitioning is custom, "different to the PC way"; even the surviving machine's owner lacks the partitioning disk. [C]

### I/O
- Server config: multiple RS-232 ports (terminal multiplexing). Serial tops out at 19,200 bps. [C]

## 2. Operating system: Coherent

- **Mark Williams Coherent**, a clean-room Unix clone (roughly V7 with twists and fewer features), customized for the 900 as **v0.7.3 (some disks 0.7.2)**. [C]
- Commodore publicity claimed "fully compatible with AT&T's Unix System V, version 5.2"; contemporary assessment (Rochkind, Byte 11/1985) put it at V7 level. [C]
- Chosen for small footprint/overhead and System V compatibility without infringement; AT&T's delegation (incl. Dennis Ritchie) examined Coherent and found no infringement. [C]
- Delivered on **four floppies: lo-res boot, hi-res boot, common volume 2, common volume 3**. [C]
- Package included C compiler, BASIC compiler, and utilities. **No TCP/IP stack in any Coherent incarnation** (all networking utilities absent). [C]
- Positioning: "mainframe-class" multitasking, timesharing, virtual memory, multi-user. [C]
- **Licensing: Coherent became open source in 2015, BSD-3-Clause** — the 900's OS media is in principle redistributable (subject to the 0.7.3 C900 port's provenance). [C]

## 3. Surviving assets

| Asset | Where | Value |
|---|---|---|
| Running CBM900 server + reverse-engineered ROMs | datamuseum.dk (DDHF / Poul-Henning Kamp) — wiki Commodore/CBM900, BitArchive aa/cbm900 | primary hardware ground truth; boot-ROM disassembly notes |
| Prototype HDD image with partial OS source | datamuseum.dk Bits:30001972 (UNIX V7 filesystem) | sys/z8001/drv/hd.c (HDD driver), 6545-1/H-19 video driver, cmd/sh shell sources, alien/kermit, bin/nroff, bin/ME editor, make |
| C900 ROMs and disk images | zimmers.net /pub/cbm/firmware/computers/c900/ | boot ROMs + Coherent boot disks |
| Coherent 0.7.3 floppy images | autometer.de (linked from floodgap) | installable OS |
| Frank Hughes C900 Hardware Spec (1985-03-01) | archive.org/details/commodorec900hardwarespec | the primary technical document |
| C900 System Hardware Specification (PDF) | vintagecomputer.ca/files/Commodore/C900/ | Z8010 MMU statement and more |
| PyReveng3 CBM900 floppy-controller RE | github.com/bsdphk/PyReveng3 | FDC register-level understanding |
| Owner-restored C900 server | vintagecomputer.ca/commodore-900/ | boot experience, demos ("csoup"/"chicken" Commodore-logo starfield), hardware photos |
| Secret Weapons of Commodore: CBM 900 | floodgap.com/retrobits/ckb/secret/900.html | curated history, hardware facts, binary links |
| Z8000 CPU Technical Manual (Mar81) | bitsavers PDF | Z8001 ISA reference for the core |

## 4. Historical context

- Early 1983: Commodore-Zilog agreement; Commodore abandoned its own 16-bit CPU project to adopt the Z8000, gaining rights to manufacture Z8000s. [C]
- Z8000 contemporaries: Olivetti L1 series (M30/M40/M60), Plexus P40, Zilog ZEUS, Onyx C8002 (V7 Unix / System III pioneer). [C]
- 1984: announced spec 256 KB/10 MB at Hanover; by 1985 settled 512 KB/20 MB, ~$2,700, West German manufacture, US availability Q3 1985. [C]
- Cancelled after the Amiga acquisition; the Unix workstation role was eventually reprised by the Amiga 3000UX (SVR4) in 1991. [C]

*Compiled 2026-11-28 from: Wikipedia (Commodore 900; Zilog Z8000; MOS 8563; Coherent; Mark Williams Company), datamuseum.dk CBM900 wiki + BitArchive, floodgap.com Secret Weapons, zimmers.net, vintagecomputer.ca, archive.org, bitsavers.org, Hacker News discussions.*
