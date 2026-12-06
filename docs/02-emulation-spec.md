# 02 — Emulation Specification: Commodore 900

**Target:** Commodore 900 (C900 / Z-Machine) — Z8000-based Unix workstation/server, cancelled 1985, ~50 prototypes.

House conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first with the campaign ladder (Python → Numba/Cython → Go → C/Rust).

**Emulation tier:** Tier 2 (cycle-approximate at bus/DMA level) is the goal; Tier 1 (functional/instruction-accurate) is the first milestone. Behavioural fidelity against surviving ROMs and Coherent, not nanosecond timing.

## 1. Core architecture

### 1.1 CPU
- **Zilog Z8001**, 16-bit segmented. **6 MHz prototype clock [S: Hughes System Hardware Specification Rev 1.5 (3/22/85); landed 2026-12-06]** — the board default (`c900.board.CPU_CLOCK_HZ`), with the announce-era 10 MHz available as a flag (`cli --cpu-clock 10` or `make_machine(cpu_clock_hz=CPU_CLOCK_ANNOUNCED_HZ)`). Tier 1 runs on instruction budgets; the clock is the board's clock-domain metadata (Tier 2 scheduler input).
- System/normal (protected) CPU modes with privileged instructions and traps. [C]
- **Z8070 APU** option, 24 MHz [C] — bus-attached co-processor, absent in minimum config. Coherent usage: [TBD].

### 1.2 Memory management
- **Zilog Z8010 MMU** — required device; system/normal mode address translation goes through it. [C]
- **C900 wiring pin (Hughes spec §3.1):** A8 & A9 are always passed UNtranslated, changing the translation granularity to 1024 bytes instead of the usual 256 [S]. The MMU control registers are in special I/O space at port-low 0xFC [S] (matches our SIO wiring pin). Tier-2 review item: confirm our Z8010 model's granularity handling against this pin.
- RAM: 512 KB min, 2 MB max. [C]
- Memory map layout: [TBD] — reconstruct from datamuseum.dk ROM dumps and the recovered Coherent kernel source (the drivers are effectively a memory map written in C).
- Hi-res config: 128 KB dedicated VRAM separate from main RAM. [C]

### 1.3 Video

**Three display options, on a separate PCB** (Hughes spec §2.1.4/§3.3) [S] — resolves the old console-vs-8563 confusion:

1. **Hi-res bitmap (option A):** 1024x800 monochrome, pixels = bits in segments 0x3E and 0x3F, bit 1 = illuminated, upper-left pixel = bit 15 (MSB) of the word at 0x3E:0000, lower-right = bit 0 of the word at 0x3F:0x8FFE. Scan rates 53 kHz H / 60 Hz V, custom monitor. Timing via "custom logic" (the blitter question stays open, Q4).
2. **Monochrome character (option B):** "IBM PC compatible" 80x25 with attributes — reverse video, flash, underline, half brightness; VRAM in physical segment 0x37; IBM PC mono monitor signal [S]. This is the card we modelled in 4a/4b (CRTC ports 0x0410/0x0412/0x0418, 16 KB VRAM at 0x370000) — the attribute byte semantics for 6a-2 are IBM-MDA-style, not 6545-1-generic.
3. **Low-cost color (option C):** the **MOS 8563 VDC** — 80x25 programmable-font color text plus graphics up to 640x400, RGBI monitor, four ICs (8563 + 2 RAMs + 1 TTL); **display RAM is isolated from the system bus by the 8563** (chip-port access only, ~50k baud effective update); I/O block **0x0180-0x01FF** (Hughes I/O map §3.12) [S].

The boot ROM probes only 0x3E (A) / 0x37 (B) / serial — option C would be detected by software, not the ROM's probe loop [S+C].

### 1.4 Storage
- **Floppy:** 5.25" quad-density 1.2 MB, SFD-1000-similar custom drive; "up to two 1.1 MB double-sided drives" [S — Hughes §2.1]. Controller model from PyReveng3's CBM900 FDC reverse engineering. [C]
- **Tape controller:** third controller on the DMA bus, command block at segment 8 offset 0x0020 (physical 0x080020) [S — Hughes §3.11]. Not modelled; presence noted for completeness.
- **Hard disk:** WD1003-class controller [C]; 20 MB min (ST-225 / Miniscribe 3425), 40/67 MB options. [C]
  - **Image geometry (resolved 5a):** the raw MFM capture records
    17 sectors, 4 heads, 616 cylinders, 512 B/sector, header CRC
    0x1021, data CRC 0x140a0445 [C — datamuseum capture format];
    the flat image container follows Michal Pleban's shipped
    hdd.bin, exactly 612 cylinders × 4 × 17 × 512 = 21307392
    bytes [S: his src/bus.c machine_attach_disk], and the card
    addresses media by flat LBA so any image size loads.
  - **No controller interrupts** — the Z8001 polls the command block done flag. Model the polling. [C]
  - **Command-block law (Hughes §3.11.1) [S]:** command blocks are SASI-style, 16 bytes, at physical segment 8 — hard disk offset 0x0000, floppy 0x0010, tape 0x0020 (matches our 0x080000/+0x10 pins); controllers check byte 12 for 0xFF to recognize a valid command (matches our "armed = error byte 0x0C == 0xFF"); the first controller with a valid command BLOCKS the interrupt from later ones; DMA addresses are PHYSICAL (do not pass through the MMU).
  - Container: sector image + sidecar header carrying the geometry, so multiple HDD options coexist. **Implemented 7b (v1.23, docs/07 §22): the sidecar is a `<image>.geom` text file (cylinders heads sectors/track bytes/sector) next to the image, nominal metadata only (addressing stays LBA-flat), default geometry Pleban's 612x4x17x512.**
- Custom C900 partitioning, different from the PC scheme. [C]

### 1.5 I/O
- Server config: multiple RS-232 ports, terminal multiplex, 19,200 bps max. **Two serial ports in the HiRes system, four in the character-mode system** (aux ports are Z8030s Aux1-Aux4 at I/O blocks 0x0300-0x037F, 0x0380-0x03FF, 0x0600-0x067F, 0x0680-0x06FF); a **LAN controller** occupies 0x0700-0x07FF [S — Hughes §3.12].
- **Normal I/O map (Hughes §3.12) [S]:** 0x0000-0x007F keyboard/TOD/Centronics; 0x0080-0x00FF IEEE-488/Centronics/Sound; 0x0100-0x017F SCC serial Line1/Line2; 0x0180-0x01FF 8563 color display; 0x0200-0x02FF single-step/IEEE REN; 0x0400-0x04FF **House/Video Configuration Registers** (our pins inside this block: CRTC 0x0410/12/18, hi-res 0x0404); 0x0500-0x05FF DMA device for disk/tape; 0x0800-0x0FFF reserved.
- **Sound:** simple tone generator — CIO counter/timer #2, external output on PB0, clocked at 750 kHz (min ~5 Hz), linkable to counter #1 for duration/modulation [S — Hughes §3.4]. Not modelled; candidate for a later polish bite.
- **TOD clock:** battery-backed real-time clock (MSM52831) on a 4-bit multiplexed bus behind the CIO, software-simulated transactions (TODSEL / STOP / ADWRITE / READ / WRITE on D0-D3, protocol fully specified) [S — Hughes §3.7/§3.9]. Not modelled.
- **Single step:** bit 0 of a latch at 0x201; an access sets the NVI line during the second instruction following — intended for Coherent's DB debugger [S — Hughes §3.10]. Not modelled.
- **Vectored interrupt priority (daisy chain) [S — Hughes §3.13]:** APU (highest) > keyboard CIO (also TOD) > RS-232 SCC > IEEE CIO > DMA disk/tape (lowest). Corroborates our board priority (keyboard > CT3 > SCC Rx > disk).
- **Chip-designation discrepancy:** the Hughes spec labels the keyboard/TOD/Centronics and IEEE/488/Centronics/sound chips "Z8038"; empirically (boot ROM register usage + Pleban's emulator) the keyboard channel is a **Z8036 CIO** register file. Recorded as a spec-vs-ROM discrepancy; the ROM behaviour wins.

### 1.6 Software
- **Coherent v0.7.3** (some 0.7.2), Mark Williams clean-room Unix clone, ~V7. Four floppies: lo-res boot, hi-res boot, common volumes 2-3. [C]
- Coherent is BSD-3-Clause open source since 2015 [C]. The Coherent media are committed in `assets/` for development; the boot EPROM dumps are NOT committed (upload-path corruption; MD5s and fetch path in docs/07 §1) and remain Commodore/MOS firmware — development-only use, no abandonware claim (README policy).

## 2. Emulator architecture (Python-first)

```
c900/
  cpu/z8001.py        # Z8001 core: decode, execute, segmented addressing
  cpu/z8070.py        # APU co-processor (optional device)
  mmu/z8010.py        # Z8010 MMU: system/normal mode translation
  bus.py              # memory map, DMA arbitration
  video/crtc6545.py   # server console: 6545-1 + H-19 terminal emulation
  video/vdc8563.py    # lo-res graphics path
  video/hires.py     # 1024x800 path + blitter (Tier 1 software model first)
  storage/fdc.py     # floppy controller
  storage/hdc.py      # WD1003-class HDD controller + image container
  serial.py           # RS-232 / terminal mux (server config)
  board.py            # clock domains, device wiring, reset logic
  machine.py          # config presets: 'workstation', 'server'
  loader.py           # ROM loading, image validation, checksum manifest
  tests/
```

Key decisions:
- **MMU in the path:** all system-mode accesses translate through the Z8010 model; segment translation lives in mmu/z8010.py so segmentation bugs surface in one place.
- **Clocking:** board.py owns clock-domain ratios (CPU 6 MHz default [S: Hughes spec Rev 1.5], announce-era 10 MHz via flag, APU 24 MHz, video dot clocks). Tier 1 = instruction budgets; Tier 2 = cycle-driven scheduler.
- **Devices as bus-attachable objects** with tick budgets (Olivetti house conventions).

## 3. Validation strategy

1. **CPU unit:** Z8001 core against the Zilog Z8000 CPU Technical Manual (bitsavers, Mar81) and published Z8000 test material; cross-check behaviourally against existing Z8000 cores (own emulator, not wrapper).
2. **Driver-source validation:** transcribe the recovered Coherent kernel drivers (hd.c, 6545-1 video, cmd/sh) into a host-side reference of expected device behaviour. The BitArchive source is effectively a hardware spec written in C.
3. **ROM level:** boot the datamuseum/zimmers ROM dumps to first diagnostic output.
4. **OS level:** Coherent 0.7.3 boots to multi-user shell. **Definition of project success.**
5. **Interactive:** shell session, hi-res windowing demo (the recovered "csoup"/"chicken" starfield demos as visual checks), server terminal service.
6. Register all ROMs/images with checksums in the campaign core-asset register.

## 4. Milestones

| # | Milestone | Gate |
|---|---|---|
| 0 | Asset collection: ROMs, Coherent disks, kernel source inventory, memory map reconstruction | Asset register entry |
| 1 | Z8001 core passes instruction test suite | Tier 1 CPU |
| 2 | Z8010 MMU + system/normal mode translation correct | Protected modes work |
| 3 | ROMs boot to diagnostic output | Tier 1 machine (3a memory map + 3b MMU wiring + 3c board skeleton + 3d trap-ack + **3e first output, DONE 2026-12-05** — the real boot ROM prints its banner, `Memory test: 1024K OK` and the CIO1 register-test line on the SCC console and halts in the getchar keyboard-wait; root causes fixed: LDM store form, mbit family, block-family semantics re-pinned to Michal Pleban's emulator, presence-aware memory with open-bus 0xFF, single Z8010 at port-lows 0xFC/0xF8 → docs/06 §9-10, docs/07 §11; **3f-prep DONE 2026-12-05, commit 22254be: 100% instruction coverage** — ZB8 translate family, EPU extended-instruction escapes (architectural EPU trap, pushed PC = second word), BPT vector pinned to the TRAP PSA entry [S: MAME Z36_0000_0000]; suites 445 checks all green, 8 suites (conformance 129, edge 106, mmu 75, mmu-wiring 27, block-io 19, board 26, trap-ack 60, cli 3 — the cli suite added in the 2026-12-06 review pass; on a fresh clone without the uncommitted EPROMs, 442 pass and 3 real-ROM checks skip); **2026-12-06 review debt closed**: differential oracle reproducible from a fresh clone (vendored `z8000tbl.hxx` + `tools/gen_tables.py`, `--check` and `--fuzz 500 --known-ok` in CI), multibus privilege bug found by the restored oracle and fixed with regression test — suites then 451 checks (edge 112); **3f-1/2/3 DONE 2026-12-06**: Z8036 CIO Tier 1 (zero-read contract, keyboard channel, getchar round-trip), Z80C30 SCC Tier 2 (direct register decode, RR0 0x04, WR2/RR2 vector readback), new cio suite — 489 checks, 9 suites (conformance 129, edge 112, mmu 75, mmu-wiring 27, block-io 19, board 26, cio 38, trap-ack 60, cli 3; on a fresh clone 3 real-ROM checks skip); **remaining: 3f-4 monitor menu visibility (video-gated, needs milestone 4)**, then the Coherent boot path) |
| 4 | 6545-1 console renders H-19-style output | **4a/4b/4c DONE 2026-12-05** — CRTC register model, console card wiring (config='lores') and the hi-res bitmap console (config='hires'): putchar's glyph driver renders the monitor into 1024x800 bitmap VRAM at 0x3E0000 and typed keys echo on screen; server-console interactivity to come with the disk-boot milestone |
| 5 | Coherent boots to shell | **Project success gate** |
| 6 | 8563 lo-res graphics + hi-res 1024x800 Tier 1 model | Workstation config |
| 7 | Server config: serial terminals + HDD image (WD1003 polling model) | Full machine |
| 8 | Tier 2 timing upgrade if software demands it | Performance/timing gate |

### Roadmap detail (session-sized bites)

Sub-milestone cuts for milestones 3-8. Each bite is a self-contained
unit: open the sandbox, do the thing, run the gates, push, go home.
Updated 2026-12-05 after the 3f-prep coverage pass.

**Milestone 3f — the interactive serial machine (2026-12-06)**

- 3f-1. Keyboard input — **DONE**: getchar (ROM 0x104a, wait loop
  0x1074-0x107e → inner poll 0x3f1e) drives CIO1 (U78): poll port
  0x0011 (register 8) for bit 1 = key ready, read the 7-bit key from
  port 0x001B (register 0xD), check port 0x001F (register 0xF) bit 2
  clear = accept [C: getchar trace; keyboard strobe write 0x20 to
  0x0011 at 0x3f3c observed]. `c900/cio.py` implements the keyboard
  channel; `board.keyboard.press()` injects keys and the ROM consumes
  them (both getchar call sites 0x04be/0x04c8 verified in the inject
  gate, tests/test_cio_keyboard.py).
- 3f-2. Real Z80C30 SCC model — **DONE (Tier 2)**: direct register
  decode (register n at port 0x0101+2n, channel B at n=0x10-0x1F),
  RR0 = 0x04 Tx-empty, WR2/RR2 interrupt-vector readback, channel A
  data capture [S: Michal Pleban's emulator src/emul/scc.asm; C: the
  ROM's SCC init writes match the decode]. Interrupt-driven receive
  and channel-B RS-232 remain [TBD 3g].
- 3f-3. Real Z8036 CIO model (U78/U66) — **DONE (Tier 1)**: the
  zero-read contract — every CIO read returns 0x00 outside the
  keyboard channel, writes logged but not read back — is what the
  ROM's "CIO1 (U78) register test" expects; a write/read-back
  register file breaks the boot [C: observed empirically]. CIO2
  (U66) attaches around the MMU SIO port-lows 0xF8/0xFC so it does
  not shadow MMU cycles [S: emul.asm router; docs/06 §10]. *Gate met:
  the ROM passes its CIO test live.*
- 3f-4. Monitor menu reachable — **PARTIAL, video-gated**: the ROM
  consumes the two keystrokes and proceeds down its interactive
  path, but the menu itself is drawn on the **video console**:
  putchar (0x0fc2) dispatches on the console-mode byte at 1:0x17ff
  (set to 2 during boot init at ~0x3c46) to HiResPutChar (0x20cc →
  glyph stamping into MMU-mapped video RAM) [C: putchar dispatch
  trace; PHK's disassembly labels 0x20cc/0x420c]. Boot/diagnostic
  messages go to the SCC serial console (puts at 0x0900 → serial
  0x0db4), so a headless machine shows the banner but no menu.
  *Gate (a monitor command round-trips) needs the milestone-4 video
  model to make the menu visible; the input side of the round-trip
  is done.*

**Milestone 4 — 6545-1 console**

- 4a. CRTC register model (all 18 registers + address counters).
  **DONE** (2026-12-05): `c900/video/crtc6545.py` — MOS 6545-1
  register file per the Commodore Semiconductor Group data sheet
  (5-bit address register, R0-R17 with R0-R11 write-only and
  R12-R17 read-back at 6/8-bit masks, status register with VBLANK/
  LPEN bits, LPEN latch clears on R16/R17 read, /RES clears the
  scan counters but not the registers) plus the character-clock
  counter model (h/row/ra/MA walk, field = (R4+1)×(R9+1) scan
  lines + R5 adjust lines, MA reload from the start address each
  field) and the boot ROM's own HD6845 parameter table at ROM
  0x434A (16 word entries, R0=0x61…R15=0 → 80×25, 14-line cells).
  *Gate met: `tests/test_crtc6545.py` (36 checks) in run_all.* Not
  yet wired into make_machine — the C900 server-console CRTC port
  addresses are [TBD 4b], where the model + renderer land.
- 4b. Screen refresh from video RAM to framebuffer. **DONE**
  (2026-12-05): console card wired. `c900/video/lores.py`
  (LoresConsole): CRTC at ports 0x0410 (register select, read =
  status) / 0x0412 (data) / 0x0418 (strobe, 0x00 setup / 0x28
  post-init, role [TBD 4c]) wired into the 4a Crtc6545 register
  file — the boot ROM writes its own HD6845_PARAMS table R0-R15
  through the ports verbatim; 16 KB character VRAM at physical
  0x370000 (80x25 cells of char+attribute words, cursor R14/R15
  in cell units) exposed via the new Board.attach_memory device
  regions; `text()` renders the screen with geometry from the
  CRTC (R1/R6/start address). `make_machine(config='lores')`.
  *Gate met: real-ROM boot renders the banner, `Memory test:
  1024K OK` and the CIO1 line from video RAM*
  (tests/test_video_lores.py, 29 checks). Empirical pins from
  boot traces: console VRAM at physical 0x370000 (NOT the 0x3A
  window, which stays zeroed; docs/07 §3 corrected); hi-res
  bitmap VRAM at 0x3E0000, 128-byte scanlines, text rows in
  14-line boxes at +0x1200 + n*0x1000 [hi-res render TBD 4c].
- 4c. H-19/monitor console: the interactive keystroke loop.
  **DONE** (2026-12-05): the hi-res video card is modelled and the
  monitor's glyph console renders into it — the 4c gate met (typed
  keys echo visibly on screen). The root-cause hunt established
  that the monitor menu does NOT go through the lo-res text
  driver: monitor entry writes console-mode bytes (1:0x17ff ←
  probe result, 1:0x1800) and putchar (0x0fc2) dispatches on the
  mode byte to one of three drivers — 0x20cc glyph console
  ("HiResPutChar"), 0x420c lo-res text, 0x0bc8 serial. On the
  lo-res config the glyph console writes garbage into RAM
  (invisible): its cursor long at 1:0x614 is built at ROM 0x148
  from a byte-shuffled NSPSEG (parked normal-mode stack segment
  0x020d → cursor (0x0002,0x000d)) — genuine ROM behaviour, not
  a CPU bug. 4c is therefore the HI-RES card: `c900/video/
  hires.py` (HiResConsole) — 0x19000 bytes of 1024x800 1bpp
  bitmap VRAM at physical 0x3E0000 (the FIRST video probe
  segment; presence makes the probe succeed, NSPOFF=1, and the
  ROM programs MMU descriptors 0x3A/0x3B to bases 0x3E00/0x3F00);
  chargen extraction from ROM 0x45FE (66-byte records, word 4 =
  (code << 8) | 0x0010, pixel words 9..30) and the renderer:
  128-byte scanlines, text rows at window offset 0x1200 + n*0x1000
  (22-scanline glyph boxes, 32-scanline pitch), 64 columns of
  2-byte cells, 24 rows; a glyph render writes the record's pixel
  words 9..30 to the cell's scanlines 0..21 verbatim, so text()
  decodes by strict template match. `make_machine(config=
  'hires')`. *Gate met: real-ROM boot on the hires config renders
  the full diagnostics screen from the bitmap and a pressed 'a'
  (raw scan code 0x1E via board.keyboard.press) echoes at row 6
  (tests/test_video_hires.py, 44 checks). The boot lands in the
  CIO1 register-test FAILURE handler ("Manual boot required — hit
  any key twice") because the Tier-1 CIO zero-read model fails
  the write/read-back test — known Tier-1 limitation [TBD 3f-4
  revisit].*

**Milestone 5 — Coherent to shell (the success gate)**

- 5a. Storage controller model. **DONE** (2026-12-06): the PDMAC
  disk card (c900/storage/hdc.py) — one doorbell (any write to
  0x0500-0x05FF) serving BOTH controllers on the card: the WD2010
  hard disk (16-byte SASI-style command block at physical
  0x080000, armed = error byte 0x0C == 0xFF) and the Commodore
  floppy (block at cb+0x10). Completion statuses [S: Pleban
  src/bus.c]: 0x00 ok, 0x80 read/write done, 0x81 bad opcode, 0x92
  not ready/out of range; completion echoes block[1]→+0x0D,
  block[2]→+0x0E; opcode 0x0F moves the hard-disk command block
  (new base in the DMA fields). LBA-flat image container
  (geometry note above; the 612-vs-616 placeholder discrepancy
  closed). make_machine(hd_image=..., floppy_image=...). *Gate
  met [C — real-ROM doorbell trace]: after the two-keystroke
  manual-boot gate the ROM arms the FLOPPY block first (READ
  lba 2 → DMA 0x080400, completes 0x92 with no floppy), then a
  hard-disk 0x0C command, then the hard-disk BOOT BLOCK READ
  (opcode 0x08, lba 2, 1 sector → DMA 0x080400): completion 0x80
  and the 512 bytes land at 0x080400 verbatim*
  (tests/test_storage_pdmac.py, 41 checks). The disk-completion
  vectored interrupt (vector 0x80) is latched on the card but
  not yet delivered [TBD 5b] — the ROM polls the completion
  byte, so boot works without it. The ROM validates the boot
  block after reading (a synthetic pattern is rejected, no jump)
  — the valid-block format is a 5b/5c input [TBD].
- 5b. Kernel boot sequence to init. **DONE** (2026-12-06): with the
  real Coherent Vol 1 disk image attached (the committed
  assets/Coherent.0.7.3.Vol1.Hi.Res.bin, 1184768 bytes, MD5
  6448f98c...), the ROM validates the image's boot block (LBA 2 =
  00 80 00 00), chain-loads through the PDMAC card (hd reads lba
  25, 16, then 112 single-sector reads lba 1232-1353, all DMA
  0x80520) and the Coherent kernel prints its banner on the SCC
  console — "Coherent (914K, 10752) Version 0.7.2" — after the ROM
  diagnostics (tests/test_boot_coherent.py, 12 checks). The kernel
  then issues its own doorbell commands (hd SetDriveParams 0x0C, fd
  READ lba 1 → DMA 0x99600, no floppy attached) and parks in a
  Z8001 HALT at logical pc 0x300fc2 (physical 0x80fc2 via MMU
  segment 0x30, FCW 0xd000) waiting for the CIO1 CT3 100 Hz timer
  / disk vectored interrupt — interrupt delivery (CT3 timer model,
  VI/NVI request path, vector acknowledge) is milestone 5c work
  [TBD]. Gate met (kernel messages on console).
- 5c. `login:` prompt, shell session. **DONE (2026-12-06) — PROJECT SUCCESS GATE MET.** The interrupt machinery (the native core's level-sensitive VI line with per-vector PC slots, the CIO Tier-2 register file with CT3 100 Hz timer and keyboard Port A interrupt, the SCC Tier-3 model with Ch-B Rx interrupt, board priority keyboard > CT3 > SCC Rx > disk, and the disk vectored interrupt on vector 0x80) lets the kernel leave its 5b idle HALT: with the real Coherent Vol 1 image on the hires config the machine boots (park at pc 0x300fc2), init prints `load: kv: device busy` and drops to its single-user `# ` prompt; typing `/etc/getty` + Enter pages getty in and it writes the `Coherent login: ` banner — asserted as a byte-literal resident in physical RAM at 0x96aab (the write(4) ABI carries single chars in regs[12]; block writes are not capturable, docs/07 §15.7) — and typing `root` + Enter logs in, the post-login `# ` shell prompt arriving through single-char write(4)s (tests/test_login_shell.py, 7 checks; keyboard injection must respect the ISR's PACS-clear window — after each consumed key, settle before injecting the next). Known limitation: `/etc/load kv` returns EBUSY (SC 64 programs MMU descriptor port-lows 0x08FC/0x0CFC, select port 0x1FC), so unattended multi-user init is blocked [TBD].

**Milestone 6 — graphics and the readable console (bite plan, 2026-12-06) — COMPLETE 2026-12-06 (v1.19/v1.20)**

Milestone 6 as originally scoped (8563 lo-res + hi-res blitter) is partly
absorbed by 4a-4c: the lo-res console and the hi-res bitmap model already
exist. What remains splits into one prerequisite bite, a lo-res
investigation fork, and a hi-res investigation fork. Doctrine: model only
what surviving software demands; every bite is self-contained (open the
sandbox, do the thing, run the gates, push, go home).

**6-prep — the kernel font and the readable video console (do first).**

- 6-prep-a. Kernel font archaeology. The Coherent kernel renders to
  video with its OWN font (5c finding: the ROM-chargen template match
  decodes kernel console output as all '?'), so no 6 gate that reads the
  screen is possible until this lands. Locate the font: scan RAM/VRAM
  after boot for the glyph cells getty stamps (5c saw cells at the last
  screen row, VRAM offset ~99200, 16-pixel cells, scanlines 775-799);
  cross-check the recovered BitArchive kernel source for the font data;
  extract glyph bitmaps and the cell geometry (width/pitch/format).
  *Gate: the kernel font is extracted and documented in docs/07 with [C]
  marks (address/format/provenance).* **DONE 2026-12-06 — docs/07 §18
  [C]: 85x32 grid, 12-px pitch, 25-scanline cells, font table 128 x 50
  bytes ASCII-indexed at RAM 0xA3AE6 (pattern = top 12 bits of each BE
  word, low nibble unrendered), disk provenance at image offset
  0xC2916; the prompt line decodes exactly from raw VRAM.***
- 6-prep-b. Second chargen in the hires renderer: `text()` template-matches
  against BOTH the ROM chargen and the kernel font; the 5c login-shell
  test gains a screen-text assertion (`Coherent login: ` decoded from
  the bitmap) alongside the RAM-literal one. *Gate: kernel console output
  is readable; test asserts login text from the SCREEN.* **DONE
  2026-12-06 — c900/video/hires.py gained the second chargen
  (load_kernel_font signature scan of physical RAM + kernel_text()
  85x32 decoder per the docs/07 §18 law; the ROM grid text() is
  unchanged); tests/test_login_shell.py now asserts, from the decoded
  bitmap: the `# ` shell prompt (only row 31 non-blank), the
  `/etc/getty` echo, `Coherent login: `, `Coherent login: root` and
  the post-login `# ` prompt — 13 checks, all green.***
- 6-prep-c (optional, only if 6-prep-a shows the font is loaded from
  disk): the 22 fd-2 writes from the 5b boot (steps 8.04M-8.06M,
  destination unknown, docs/07 §15.6) are re-checked with the font
  knowledge — if they carry font/console data, document; if not, close
  the item. **CLOSED 2026-12-06 — they are init's console text: fd 2
  is the console tty, the 22 writes are exactly `load: kv: device
  busy\n` one char per write(4) (plus the two `# ` prompt writes at
  8.56M, 24 fd-2 writes total); no font data crosses the write path
  (the font arrives via disk reads, docs/07 §18.3). docs/07 §15.6
  updated.***

**6a — lo-res graphics (fork on whether Coherent targets the color option).**

Q5 is resolved at the document level (Hughes spec, §1.3 above): the
0x0410/12/18 console card is the option-B MONOCHROME character display,
and the 8563 is the option-C COLOR card at I/O 0x0180-0x01FF with
bus-isolated VRAM. What the trace bite must now decide is purely: do the
Coherent disks ever drive the color option?

- 6a-1. Color-option census by trace. Boot the committed Vol1.Low.Res
  image on the lores config (hd AND floppy both Vol1.Low.Res per the
  rootdev lesson) and log ALL traffic to (a) the 8563 block
  0x0180-0x01FF and (b) the console CRTC ports 0x0410/0x0412/0x0418.
  Zero 8563-block traffic → the color option is not exercised by
  surviving software, 6a-3 is retired, Q5 fully closed. *Gate: a
  register-usage table in docs/07 with the verdict recorded [C].*
  **DONE 2026-12-06 (v1.19): zero genuine 8563 events (the in-range
  cycles are all MMU SIO at port-low 0xF8/0xFC — filter recorded);
  CRTC table in docs/07 §19.3; 6a-3 retired, Q5 fully closed.**
- 6a-2 (always). Attribute-byte decoding and rendering in
  c900/video/lores.py. Semantics are IBM-MDA-style per the spec
  (reverse, flash, underline, half-brightness; boot attr 0x20 pinned
  in 4b) — decode the exact bit meanings empirically from what Coherent
  writes. *Gate: tests assert attribute effects on rendered output.*
  **DONE 2026-12-06 (v1.19): Coherent writes only attr 0x07 (and its
  cell words byte-swapped vs the ROM console — docs/07 §19.4), so the
  exact bit meanings stay [S]/[TBD]; lores.py gains byte-order
  auto-detection + attr_flags() rendering, tests assert attribute
  effects (15 synthetic checks) plus a real-ROM-gated Coherent
  Low.Res screen decode.**
- 6a-3 (only if 6a-1 finds 8563 traffic). Full MOS 8563 VDC model:
  37 registers, bus-isolated 16 KB VRAM behind the chip ports,
  attribute modes, block copy/fill (the 8563's own DMA-style
  operations), validated against C128 emulator behaviour (the chip
  reached production in the C128; well-documented). Wire at
  0x0180-0x01FF. *Gate: Coherent lo-res software drives the extended
  path; block copy/fill round-trip tests green.*
- 6a-4 (either branch). The 0x0418 strobe role (0x00 setup / 0x28
  post-init, [TBD 4c]) is re-examined with the Coherent driver traffic in
  hand; documented or modelled.

**6b — hi-res blitter (Tier 1, demand-driven).**

- 6b-1. The kv dependency check (cheap, do early). Determine whether
  interactive hi-res software needs /etc/load kv (the keyboard/video
  console driver whose SC 64 EBUSY failure drops us to the single-user
  shell, docs/07 §15.7): read the disk's rc/scripts, run the target
  software from the single-user shell. If kv is required, the EBUSY
  root-cause hunt (SC 64 programs MMU descriptor port-lows 0x08FC/
  0x0CFC, select port 0x1FC) is PROMOTED to a 6b blocker bite and comes
  first. *Gate: verdict recorded; if blocker, EBUSY root-caused and kv
  load succeeds.* **DONE 2026-12-06 (v1.20, docs/07 §20.1): /etc/rc
  does NOT load kv (the EBUSY is init's own startup step) and
  interactive console use works WITHOUT kv (shell, ls, cat, getty
  all render through the built-in kernel console driver across the
  census session) — kv is NOT a 6b blocker; the EBUSY hunt is
  demoted to an optional curiosity.**
- 6b-2. Port census under real software. With the console readable
  (6-prep) and the shell live, run the recovered hi-res software — the
  "csoup"/"chicken" starfield demos if present on the disks (validation
  strategy item 5), else whatever hi-res graphics binaries the images
  carry — and log ALL I/O port traffic beyond the known devices
  (CIO/SCC/CRTC/PDMAC/MMU SIO). Classify 0x0404 (two 0xFF writes in the
  ROM, role [TBD]) and any unknown ports; a blitter-shaped pattern
  (source/dest/extent + trigger) defines the Tier-1 interface.
  *Gate: port-census table in docs/07; blitter demand decided [C].*
  **DONE 2026-12-06 (v1.20, docs/07 §20.2): census table recorded —
  the only unknown-port traffic over boot + an interactive shell
  session is 0x0205 (keyboard enable), the kernel's one-shot Z8030
  Aux1/Aux2 init at 0x0300-0x03FF, and the ROM's two 0x0404 strobe
  writes; ZERO unknown-port reads; the disks carry NO graphics
  binaries (byte-scan: no csoup/chicken/blit anywhere) — NO
  blitter-shaped pattern exists.**
- 6b-3. Blitter Tier 1 model, ONLY if 6b-2 finds demand: a software
  bitblt on the 1024x800 bitmap behind the register shape observed,
  plus scroll/erase acceleration if the software uses it. *Gate: the
  starfield demo runs and renders correctly on the emulated screen.*
  **RETIRED 2026-12-06 (v1.20): 6b-2 found no demand.**
- 6b-4 (if 6b-2 finds NO demand): document the blitter as not exercised
  by surviving software, close Q4 as such, and re-scope the milestone-6
  gate to the demo/graphics paths that DO exist on the disks. *Gate:
  Q4 closed with the evidence.* **DONE 2026-12-06 (v1.20, docs/07
  §20.3): Q4 closed as NOT EXERCISED — no surviving software touches
  any port beyond the documented set and no graphics binaries exist
  on the disks; the milestone-6 gate re-scopes to the kernel console
  path, decoded and asserted since 6-prep.**

**Ordering.** 6-prep first (it feeds every later gate and upgrades the
login-shell test), then 6a-1 and 6b-1 (both cheap traces/reads, can run in
either order or the same session), then the branch bites (6a-2 or 6a-3,
6b-3 or 6b-4) per the verdicts.

**Milestone 7 — full server config**

- 7a. Serial terminal mux. **Bite plan (v1.21):**
  - 7a-1. Aux census: boot the server config (no video) with the
    Vol 1 image and log every I/O cycle in 0x0200-0x07FF; pin the
    Aux Z8030 port law, init sequence and read behaviour.
    *Gate: census table + register-init pin in docs/07 [C].*
    **DONE 2026-12-06 (docs/07 §21.1): the SERVER config boots
    Coherent fully (park 0x300fc2 + single-user shell, no video
    card); Aux1/Aux2 carry the same Z8030 decode as the main SCC,
    one-shot init at pc 0x300c98, vectors 0x20/0x30, int-on-next-Rx
    armed, zero aux reads ever; Aux3/4 + LAN untouched.**
  - 7a-2. Aux Z8030 model: SccConsole gains a port-block base;
    machine attaches Aux1+Aux2 (hires/server) + Aux3/Aux4 (lores,
    Hughes §3.12), SIO port-lows kept clear. *Gate: tests assert
    the register law, wiring and the kernel init landing verbatim.*
    **DONE 2026-12-06 (docs/07 §21.2, tests/test_aux_scc.py).**
  - 7a-3. The terminal gate: launch a getty/line-discipline on an
    Aux line from the single-user shell, inject serial input
    (board.aux_sccs[i].send()) through the kernel's line driver,
    and log in on the second terminal. Includes: where the aux Rx
    interrupt enables get set (the init leaves WR9 MIE clear), and
    where the server-config console output physically goes.
    *Gate: a login from a second emulated terminal [C].*
    **DONE 2026-12-06 (v1.22, docs/07 §21.3): GATE MET — the
    Low.Res disk is the only one that reaches MULTI-USER (its
    /drv/kv driver file is real; the Hi.Res disk's is a dead inode-0
    entry and init respawns the single-user shell forever — `exit`
    just forks another shell). init reads /etc/ttys (enabled:
    tty50 serial + tty80 video) and spawns gettys; injecting
    `root` + Enter over the tty50 serial line completes
    getty -> login -> shell on that terminal (`Coherent login:
    root` + `# ` in the SCC transcript, every char consumed via the
    Rx interrupt). The aux Rx enables are NEVER set by surviving
    software (aux chips stay at the one-shot init, MIE clear);
    getty takes no tty argument (line selection is init's, via
    ttys); the server console output goes to main SCC chB
    (0x0101 RR0 poll + 0x0111 WR8, the kernel banner path). Board
    fix: the VI chain now polls EVERY SCC in attach order (main
    first, then aux) — the 7a-2 chain held only the last chip and
    silently dropped the console Rx VI.**
- 7b. WD1003 HDD polling model + image container (if not already
  delivered at 5a).
  **DONE 2026-12-06 (v1.23, docs/07 §22): the polling model itself
  was already delivered at 5a (the controller never raises its
  completion interrupt; the Z8000 polls the done flag — modelled
  from the first doorbell, docs/07 §7). 7b adds the missing
  container piece — the geometry sidecar (`<image>.geom`, nominal
  metadata, LBA-flat addressing unchanged, default 612x4x17x512) —
  and the full-machine proof: the bare SERVER config boots the
  Low.Res disk to MULTI-USER, logs in over the tty50 serial line,
  and a REAL hard-disk filesystem is mounted and read from that
  shell (`mount /dev/hd0 /hd` -> hd READ lba 1; `ls /hd` -> hd
  READs lba 2 + 25 + the hd root listing on the serial terminal),
  every block serviced by the WD1003 polling path. Gated in
  tests/test_storage_pdmac.py (41 -> 56 checks). Milestone 7
  COMPLETE.**

**Milestone 8 — Tier 2 timing**

- Only if Coherent demands it; likely last.

## 5. Open questions

| ID | Question | Resolution path |
|---|---|---|
| Q1 | Exact memory map and I/O port assignments | **Largely resolved 2026-12-05, milestone 3a — see docs/07-memory-map.md** (PHK PyReveng3 RE + boot ROM disassembly); remaining TBDs tracked there |
| Q2 | Actual prototype clock rate (6 vs 10 MHz) | **RESOLVED 2026-12-06 [S — Hughes spec Rev 1.5: 6 MHz CPU, 24 MHz APU option]**; code default switched to 6 MHz (v1.18), 10 MHz kept as a flag |
| Q3 | Floppy controller register interface | PyReveng3 CBM900 example |
| Q4 | Hi-res blitter chipset and register interface | **RESOLVED 2026-12-06 [C — 6b-2 census, docs/07 §20]: NOT EXERCISED by surviving software.** No graphics binaries exist on the surviving disks (byte-scan: no csoup/chicken), and a full boot + interactive shell session shows zero unknown-port reads and no blitter-shaped writes — the only non-device traffic is the keyboard-enable 0x0205, the kernel's one-shot Z8030 Aux1/Aux2 init (0x0300-0x03FF, Hughes-documented), and the ROM's two 0x0404 strobe writes. The hi-res card needs only its RAM window; the blitter is closed without a model. |
| Q5 | 8563 vs 6545-1 across configs (lo-res vs server boot disks) | **RESOLVED 2026-12-06 [S — Hughes spec §2.1.4/§3.12 + C — 6a-1 census]: the 8563 is the option-C low-cost COLOR card at I/O 0x0180-0x01FF with bus-isolated VRAM; the 0x0410/12/18 console card is the option-B monochrome character display (6545-1, VRAM at physical 0x37). The surviving Coherent software NEVER touches the color option (full-boot census: zero genuine 8563-block events, docs/07 §19.2) — Q5 fully closed, 6a-3 retired.** |
| Q6 | APU presence in shipped prototypes; Coherent usage | software archaeology |
| Q7 | Server serial mux hardware (UART type, port count) | **RESOLVED 2026-12-06 [S — Hughes §2.1.1/§3.12 + C — 7a-1 census, docs/07 §21]: Z8030 Aux SCCs at 0x0300-0x037F (Aux1) and 0x0380-0x03FF (Aux2) — both programmed by the kernel on hires AND server boots, same register decode as the main SCC, vectors 0x20/0x30 — plus Aux3/Aux4 at 0x0600/0x0680 in character-mode systems [S]; LAN at 0x0700-0x07FF untouched by surviving software. Aux chips modelled (7a-2); the terminal login gate is 7a-3.** |

## 6. Sources

- Wikipedia: Commodore 900 (LeBold, Commodore Microcomputers 9/1985; Hughes 1985 hardware spec; Computerworld 1983/1985; Commodore User 5/1984; Rochkind, Byte 11/1985; Bagnall, On the Edge)
- datamuseum.dk — CBM900 wiki, BitArchive aa/cbm900, Bits:30001972 (kernel source), Bits:30001199 (HDD format)
- Frank Hughes C900 Hardware Spec scan — archive.org/details/commodorec900hardwarespec
- C900 System Hardware Specification — vintagecomputer.ca/files/Commodore/C900/ — **the whole directory is a primary-document archive (2026-12-06 survey, docs/07 §17)**: the floppy specification (Pruden & Hughes, Q3 primary doc), Coherent driver sources (console/keyboard hr.c, async SCC line driver, WD disk driver), Z8000HR/S8000 MMU documents, bootstrap docs, the full Coherent 0.7.3 manual set (Manuals/), the owner's machine + MFM flux captures (MyC900/), prototype photos (pics/), and two scanned schematics (display card — the Q4 candidate; text extraction yields nothing, image reading needed)
- floodgap.com "Secret Weapons of Commodore: The CBM 900"
- zimmers.net /pub/cbm/firmware/computers/c900/ (ROMs + disk images)
- github.com/bsdphk/PyReveng3 (FDC RE)
- bitsavers Z8000 CPU Technical Manual (Mar81)

*Spec v1.6, 2026-12-06 — v1.5 at 3f-prep. v1.6 (3f): Z8036 CIO Tier 1 and Z80C30 SCC Tier 2 landed; the getchar keyboard protocol is pinned to CIO1 ports 0x0011/0x001B/0x001F; the monitor-menu bite is re-scoped as video-gated (the ROM draws its interactive menu through the hi-res console, putchar 0x0fc2 → HiResPutChar 0x20cc, while boot messages go to the SCC serial console). v1.6.1 (4a): the 6545-1 CRTC register model landed (c900/video/crtc6545.py + tests/test_crtc6545.py); docs/07's HD6845_PARAMS entry count corrected to 16.* v1.7 (4b): console card wired — CRTC ports 0x0410/0x0412/0x0418 into the 4a model, character VRAM region at physical 0x370000 (empirically re-pinned; the 0x3A window is unused by the boot console), make_machine(config='lores'), screen renderer; gate met (banner renders from video RAM).* v1.8 (4c): the hi-res video card landed — bitmap VRAM at physical 0x3E0000 (0x19000 bytes, 1024x800 1bpp), chargen extraction (ROM 0x45FE, 66-byte records, word 4 = (code << 8) | 0x0010, pixel words 9..30), template-match renderer (64x24, rows at +0x1200 + n*0x1000, 128-byte scanlines), make_machine(config='hires'); putchar's three-driver dispatch pinned (0x20cc glyph / 0x420c lo-res / 0x0bc8 serial); the glyph console's 1:0x614 cursor is byte-shuffled NSPSEG — genuine ROM behaviour; gate met (typed 'a' echoes on screen).* v1.9 (5a): the PDMAC disk card landed — shared doorbell 0x0500-0x05FF, armed SASI command blocks (hd at 0x080000, floppy at +0x10), Pleban completion statuses, LBA-flat image container (612-cyl pin closes the 612/616 TBD), make_machine(hd_image=...); gate met (the ROM's manual-boot path reads the boot block, lba 2 → 0x080400).* *v1.10 (5b): Coherent kernel boot gate met — the real Vol 1 image validates at LBA 2, chain-loads through the PDMAC, and the kernel banner prints on the SCC console; the kernel's own doorbell commands and its idle HALT (pc 0x300fc2, awaiting the CT3/VI interrupt, 5c) are pinned in tests/test_boot_coherent.py.* *v1.10.1 (5c WIP): interrupt machinery landed — the native CPU's level-sensitive VI line (request_vi/_deliver_vi, per-vector PC slots at psap+0x3C+2*vec, vector 0 = fixed VI entry), the CIO Tier-2 register file (reset latch, CT3 timer, keyboard Port A interrupt) and the SCC Tier-3 register model with the Ch-B Rx interrupt; board VI priority keyboard > CT3 > SCC Rx > disk. The syscall-trap blocker is resolved: PSAPOFF carries the full 16-bit offset and PSA entries store the PC as TWO WORDS (PC-seg bits 14:8 + PC-off), not a packed long [S: Pleban cpu.c]. The kernel now enters its syscall handler with the segment intact; the login/shell gate stays open (docs/07 §15).* *v1.11 (5c): the success gate is met — interrupt delivery (VI line, CT3 timer, SCC Rx, disk vector 0x80) carries the kernel past its idle HALT; init's single-user `# ` prompt, getty's `Coherent login: ` banner and a root login to a `# ` shell prompt are exercised in tests/test_login_shell.py; suite totals now 677 checks across 15 suites (fresh clone: 606 pass, 71 real-ROM-gated checks skip).* *v1.12: milestone 6 broken into bites (6-prep kernel font, 6a lo-res color-option census, 6b blitter port census).* *v1.13 (6a WIP, documentation): the Frank Hughes System Hardware Specification Rev 1.5 (3/22/85) full text ingested — Q5 resolved at the document level (three display options: A bitmap 0x3E/0x3F with MSB-first pixel order, B mono character 6545-1 + VRAM 0x37 + IBM-MDA attributes, C color 8563 at I/O 0x0180-0x01FF with bus-isolated VRAM), Q2 largely resolved (6 MHz CPU), the full normal I/O map (0x0400-0x04FF house/video config registers; LAN controller 0x0700-0x07FF), Q7 resolved (Z8030 Aux1-4 serial + 4 ports in character-mode systems), DMA command-block law (byte-12 0xFF validity, first-controller interrupt blocking, physical DMA addresses, tape controller at 0x080020), the Z8010 A8/A9-untranslated 1KB-granularity pin, sound (CIO CT2 at 750 kHz, PB0), TOD (MSM52831 software bit-bang protocol) and single-step (0x201 latch, NVI on the second instruction); the Z8038/Z8036 chip-designation discrepancy recorded (ROM behaviour wins). New pins recorded with [S] marks; code changes (6 MHz default, etc.) are pending bites.*

 *v1.14 (6a WIP, documentation): vintagecomputer.ca archive surveyed — Coherent console/keyboard driver source ingested as pins (0x0205 RE-PINNED as the keyboard enable port, not a floppy strobe; hrkey ISR: PADATA&0x7f + Port-C bit-2 break flag, PAIV vector 8 — all corroborating the Tier-2 CIO model), the async SCC line driver source (7a reference), the WD disk driver source (HR addresses, cousin reference), the C900 Floppy Specification identified as the Q3 primary document (GCR primary format), the S8000 three-MMU design recorded as HR-lineage context (not C900 wiring), and the Manuals/ Coherent 0.7.3 manual set + scanned display-card schematic (Q4 candidate, image reading needed) catalogued — docs/07 §17.*
 *v1.15 (6-prep-a): the kernel font is decoded — the Coherent bitmap console is an 85x32 grid of 12x25-px cells (glyph rows in the last 20 scanlines, ink = 0-bits on a 0xFF background, 16x25 solid-block cursor); the font table is 128 ASCII-indexed 50-byte entries of 25 BE words (screen cell = word >> 4; low nibble unrendered), observed at RAM 0xA3AE6 with disk provenance at image offset 0xC2916 (printable glyphs byte-identical); template-match decode recovers `# qwertyuiop asdfghjkl` exactly from raw VRAM — docs/07 §18, all [C]. 6-prep-b (second chargen in hires text() + screen-text login assertion) is the next bite.*
 *v1.16 (6-prep-b): the second chargen is wired into the hires renderer — c900/video/hires.py load_kernel_font() finds the kernel font table in physical RAM by structural signature scan (space entry blank, printable rows 20-24 zero, control slots hold code bytes; hint 0xA3AE6) and kernel_text() decodes the 85x32 grid by strict template match; tests/test_login_shell.py asserts the shell prompt, the /etc/getty echo, `Coherent login: `, `Coherent login: root` and the post-login prompt all from the decoded SCREEN bitmap — 677 → 683 checks across 15 suites, ALL GREEN (fresh clone 606 pass, 77 real-ROM-gated skips).*
 *v1.17 (6-prep-c): the 22 fd-2 writes of the 5b boot are resolved — fd 2 is the console tty and the writes (steps 8.04M-8.06M) carry exactly `load: kv: device busy\n` one char per single-char write(4); the two later fd-2 writes are the `# ` prompt. No font data crosses the write path (font provenance is disk reads, docs/07 §18.3); item closed, docs/07 §15.6 updated.*
 *v1.18 (Q2 close-out): the code clock default switches to the 6 MHz prototype rate — c900/board.py gains the clock-domain constants (CPU_CLOCK_HZ 6 MHz [S: Hughes spec Rev 1.5], CPU_CLOCK_ANNOUNCED_HZ 10 MHz, APU_CLOCK_HZ 24 MHz) and Board.cpu_clock_hz; make_machine(cpu_clock_hz=...) and cli --cpu-clock (MHz, default 6.0) override it; Q2 fully resolved. Tier 1 note recorded: instruction budgets, the clock is metadata for reporting and the future Tier 2 scheduler. cli suite 3 → 6 checks; totals 686 checks / 15 suites ALL GREEN (fresh clone 609 pass, 77 skips).*
 *v1.19 (6a): the lo-res color-option census and attribute decode land — 6a-1: Vol1.Low.Res boots fully on the lores config to a multi-user `Coherent login:` prompt (new pin, docs/07 §19.1); a full-boot census of the 8563 block 0x0180-0x01FF finds ZERO genuine events (the 6,431 in-range cycles are all MMU Special-I/O at port-low 0xF8/0xFC — census filter recorded, §19.2), so the color option is never exercised by surviving software: 6a-3 RETIRED, Q5 fully closed. CRTC register-usage table recorded (ROM phase full HD6845_PARAMS setup; Coherent phase R14/R15 cursor-only, no reads, §19.3). 6a-2: the Coherent lo-res kernel writes cell words BYTE-SWAPPED vs the ROM console (char high, attr 0x07 low — §19.4) and uses attr 0x07 exclusively, so exact attribute bit meanings stay [S]/[TBD]; c900/video/lores.py gains byte-order auto-detection (cell_order), order-aware decoders (cells/console_text/render) and attr_flags() effect decoding (flash 0x80, reverse 0x40, underline 0x10, half-bright 0x08 [S]; observed 0x20/0x07 decode normal [C]). video suite 30 → 50 checks (15 synthetic attribute checks + a real-ROM-gated Coherent Low.Res boot gate); totals 706 checks / 15 suites ALL GREEN (fresh clone 624 pass, 82 skips).*
 *v1.20 (6b, milestone 6 COMPLETE): the hi-res blitter census closes the fork with NO demand — 6b-1: /etc/rc does NOT load kv (the EBUSY is init's own step) and interactive console use works without kv (shell/ls/cat/getty render via the built-in kernel console driver all session), so kv is not a blocker and the EBUSY hunt is demoted to an optional curiosity; 6b-2: full-boot + interactive-session port census (every bus I/O cycle logged) — the only unknown-port traffic is 0x0205 (keyboard enable), the kernel's one-shot Z8030 Aux1/Aux2 init at 0x0300-0x03FF [S: Hughes §3.12, unmodelled] and the ROM's two 0x0404 strobe writes; zero unknown-port reads; the disks carry NO graphics binaries (byte-scan of Vol1.Hi.Res and Vol2: no csoup/chicken/blit; /bin is 40 utilities, /usr/bin empty, /drv holds hrtty only) — no blitter-shaped pattern exists; 6b-4 taken, 6b-3 retired: Q4 closed as NOT EXERCISED by surviving software (docs/07 §20). Milestone 6 gate re-scopes to the kernel console path (delivered 6-prep). No code changes: suite totals stay 706 checks / 15 suites ALL GREEN (fresh clone 624 pass, 82 skips).*
 *v1.21 (7a-1 + 7a-2): the terminal-mux chips land — NEW PIN: the bare SERVER config boots Coherent fully (idle park + init's kv failure + single-user `# ` shell on the write(4) console, no video card attached); the Aux census pins the terminal port law: Aux1 (0x0300-0x037F) and Aux2 (0x0380-0x03FF) are Z8030s driven with the SAME decode as the main SCC (chan = AD5, reg = AD4:AD1), one-shot init at pc 0x300c98 (~step 7.14M) identical on hires/server, interrupt vectors 0x20/0x30, int-on-next-Rx armed but WR9 MIE left clear, and ZERO aux reads ever; Aux3/4 (0x0600/0x0680) and LAN (0x0700) untouched. Landed: SccConsole gains a port-block base (one Z8030 register law, many chips) and make_machine attaches the Aux chips (Aux1+Aux2 on hires/server, + Aux3/4 on lores [S: Hughes §3.12]; blocks attached AROUND the MMU SIO port-lows 0x03F8/0x03FC so Special I/O still wins; board.aux_sccs = harness injection point). New suite tests/test_aux_scc.py (32 checks: register law, wiring + MMU shadow, Rx injection, and a real-ROM-gated SERVER-config boot asserting the census init body landing verbatim in the aux register files); cio suite 55 → 56 (aux attach pin). Totals 739 checks / 16 suites ALL GREEN (fresh clone 645 pass, 94 skips). Remaining 7a: 7a-3, the terminal login gate (getty on an Aux line + serial input injection).*
 *v1.22 (7a-3, milestone 7a COMPLETE): THE TERMINAL LOGIN GATE IS MET — a login from a second emulated terminal: boot lores + the Low.Res disk, the machine reaches MULTI-USER (NEW PIN: only that disk can — /drv/kv is a real 9108-byte l.out driver there, while the Hi.Res disk's /drv/kv is a dead inode-0 entry, so Hi.Res init respawns the single-user shell forever; `exit` just forks another shell). init reads /etc/ttys (enabled: tty50 + tty80) and spawns gettys; injecting `root`+Enter over the tty50 serial line (main SCC chB, WR1=0x13/WR9=0x09 armed by the line open) completes getty -> login -> shell on that terminal — `Coherent login: root` + `# ` in the SCC transcript, every char consumed via the Rx interrupt. Pinned: getty takes NO tty argument (only `Coherent login: ` and `/bin/login` strings; line selection is init's via /etc/ttys); /dev rdevs (tty=major 1, tty50-55=major 5 minors 0-5, tty80=major 8, modem aliases tty51); keyboard shift works but is STICKY (no break handling); aux Rx enables are NEVER set by surviving software (aux chips stay MIE-clear, zero reads — the aux VI path stays unexercised); server console output = main SCC chB (RR0 poll at 0x0101 + WR8 at 0x0111, the banner path). CODE FIX: board.py's VI chain now polls EVERY SCC in attach order (main console first, then the aux chips, each with its own WR2+status vector) — the 7a-2 chain kept only the LAST SccConsole (an aux chip) and silently dropped the console Rx VI, which is exactly why injected serial chars went unconsumed before the fix. tests/test_aux_scc.py 32 -> 45 checks (new: synthetic multi-chip VI-order test + the real-ROM-gated multi-user login gate asserting the serial prompt, the armed register body, the untouched aux chips, the consumed chars and the final transcript). Totals 752 checks / 16 suites ALL GREEN (fresh clone 648 pass, 95 skips, 13 skip sites). Milestone 7a COMPLETE; 7b remains.*
 *v1.23 (7b, milestone 7 COMPLETE): the full machine is proven on the bare server config — the Low.Res disk boots the SERVER config to MULTI-USER (NEW PIN: multi-user is per-DISK, not per-config — the 7a-1 census stopped at single-user only because it used the Hi.Res disk; with no console card only the tty50 getty comes up on the serial console, and an init respawn race at startup must settle before the login injection is deterministic), a root login completes over the tty50 serial line, and a REAL hard-disk filesystem is mounted and read from that shell: `mkdir /hd; mount /dev/hd0 /hd` issues the superblock READ (hd 0x08 lba 1), `ls /hd` issues hd READs lba 2 + 25 and lists the hd's root on the serial terminal — every block serviced by the WD1003 polling path (session `ls /` + `cat /etc/rc` are fd READs: the kernel roots on the floppy, rootdev doctrine). The image container gains its missing 7b piece: the geometry sidecar `<image>.geom` (cylinders heads sectors/track bytes/sector, nominal metadata only — addressing stays LBA-flat — default Pleban 612x4x17x512, malformed/partial sidecars fall back; a reload fallback bug was caught by the new checks and fixed). tests/test_storage_pdmac.py 41 -> 56 checks (test_container_sidecar + the real-ROM-gated test_full_machine_gate). Totals 767 checks / 16 suites ALL GREEN (fresh clone 655 pass, 96 skips, 14 sites). Milestone 7 COMPLETE; remaining: milestone 8 (Tier 2 timing, only if Coherent demands it).*
