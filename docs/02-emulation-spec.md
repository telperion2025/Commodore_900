# 02 — Emulation Specification: Commodore 900

**Target:** Commodore 900 (C900 / Z-Machine) — Z8000-based Unix workstation/server, cancelled 1985, ~50 prototypes.

House conventions: spec before code, [C]/[S]/[TBD] confidence marks, Python-first with the campaign ladder (Python → Numba/Cython → Go → C/Rust).

**Emulation tier:** Tier 2 (cycle-approximate at bus/DMA level) is the goal; Tier 1 (functional/instruction-accurate) is the first milestone. Behavioural fidelity against surviving ROMs and Coherent, not nanosecond timing.

## 1. Core architecture

### 1.1 CPU
- **Zilog Z8001**, 16-bit segmented. 10 MHz announced / 6 MHz in early docs — runtime config (`--cpu-clock`), default 10 MHz. [C] Actual prototype speed [TBD].
- System/normal (protected) CPU modes with privileged instructions and traps. [C]
- **Z8070 APU** option, 24 MHz [C] — bus-attached co-processor, absent in minimum config. Coherent usage: [TBD].

### 1.2 Memory management
- **Zilog Z8010 MMU** — required device; system/normal mode address translation goes through it. [C]
- RAM: 512 KB min, 2 MB max. [C]
- Memory map layout: [TBD] — reconstruct from datamuseum.dk ROM dumps and the recovered Coherent kernel source (the drivers are effectively a memory map written in C).
- Hi-res config: 128 KB dedicated VRAM separate from main RAM. [C]

### 1.3 Video
1. **Server console:** **6545-1 CRTC ("6845") memory-mapped video**, terminal emulation close to Heath H-19 / Zenith Z-19 (per recovered kernel source). [C]
2. **Lo-res graphics path:** **MOS 8563 VDC** (originally designed for the C900; reached production in the C128) — 80x25 colour text, ~600x400 graphics, dedicated VRAM, 37 registers, block copies. Well-documented; C128 emulators as validation reference. [C]
3. **Hi-res workstation path:** 1024x800, 128 KB dedicated VRAM, hardware blitter, overlapping-window environment. [C] Chipset unknown [TBD] — Tier 1 software-composited model first.

### 1.4 Storage
- **Floppy:** 5.25" quad-density 1.2 MB, SFD-1000-similar custom drive. [C] Controller model from PyReveng3's CBM900 FDC reverse engineering. [C]
- **Hard disk:** WD1003-class controller [C]; 20 MB min (ST-225 / Miniscribe 3425), 40/67 MB options. [C]
  - **Image geometry (resolved 5a):** the raw MFM capture records
    17 sectors, 4 heads, 616 cylinders, 512 B/sector, header CRC
    0x1021, data CRC 0x140a0445 [C — datamuseum capture format];
    the flat image container follows Michal Pleban's shipped
    hdd.bin, exactly 612 cylinders × 4 × 17 × 512 = 21307392
    bytes [S: his src/bus.c machine_attach_disk], and the card
    addresses media by flat LBA so any image size loads.
  - **No controller interrupts** — the Z8001 polls the command block done flag. Model the polling. [C]
  - Container: sector image + sidecar header carrying the geometry, so multiple HDD options coexist.
- Custom C900 partitioning, different from the PC scheme. [C]

### 1.5 I/O
- Server config: multiple RS-232 ports, terminal multiplex, 19,200 bps max. Chipset/port count: [TBD].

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
- **Clocking:** board.py owns clock-domain ratios (CPU 10 MHz default, APU 24 MHz, video dot clocks). Tier 1 = instruction budgets; Tier 2 = cycle-driven scheduler.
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

**Milestone 6 — graphics and the readable console (bite plan, 2026-12-06)**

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
  marks (address/format/provenance).*
- 6-prep-b. Second chargen in the hires renderer: `text()` template-matches
  against BOTH the ROM chargen and the kernel font; the 5c login-shell
  test gains a screen-text assertion (`Coherent login: ` decoded from
  the bitmap) alongside the RAM-literal one. *Gate: kernel console output
  is readable; test asserts login text from the SCREEN.*
- 6-prep-c (optional, only if 6-prep-a shows the font is loaded from
  disk): the 22 fd-2 writes from the 5b boot (steps 8.04M-8.06M,
  destination unknown, docs/07 §15.6) are re-checked with the font
  knowledge — if they carry font/console data, document; if not, close
  the item.

**6a — lo-res graphics (fork on the Q5 chip identity).**

- 6a-1. Q5 resolution by trace. Boot the committed Vol1.Low.Res image on
  the lores config (hd AND floppy both Vol1.Low.Res per the rootdev
  lesson) and trace EVERY register select written to CRTC port 0x0410,
  data to 0x0412, strobes to 0x0418, through kernel boot into the
  single-user shell. Classify: writes confined to R0-R17 in strict
  6845/6545-1 fashion → the console card is a 6545-1 and the 8563 claim
  is retired; any access to the extended register space (R18+,
  8563-style R25-R36 block copy/fill/attribute commands) → a real 8563
  model is required. *Gate: a register-usage table in docs/07 with the
  Q5 verdict recorded [C].*
- 6a-2 (6545-1 branch). Attribute-byte decoding and rendering in
  c900/video/lores.py (boot attr 0x20 pinned in 4b; decode colour/reverse
  semantics empirically from what Coherent writes). The card is
  documented as 6545-1 + interleaved char/attr VRAM, Q5 closed.
  *Gate: tests assert attribute effects on rendered output.*
- 6a-3 (8563 branch). Full MOS 8563 VDC model: 37 registers, 16 KB
  VRAM, attribute modes, block copy/fill (the 8563's own DMA-style
  operations), validated against C128 emulator behaviour (the chip
  reached production in the C128; well-documented). Wire at
  0x0410/0x0412/0x0418. *Gate: Coherent lo-res boot uses the extended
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
  load succeeds.*
- 6b-2. Port census under real software. With the console readable
  (6-prep) and the shell live, run the recovered hi-res software — the
  "csoup"/"chicken" starfield demos if present on the disks (validation
  strategy item 5), else whatever hi-res graphics binaries the images
  carry — and log ALL I/O port traffic beyond the known devices
  (CIO/SCC/CRTC/PDMAC/MMU SIO). Classify 0x0404 (two 0xFF writes in the
  ROM, role [TBD]) and any unknown ports; a blitter-shaped pattern
  (source/dest/extent + trigger) defines the Tier-1 interface.
  *Gate: port-census table in docs/07; blitter demand decided [C].*
- 6b-3. Blitter Tier 1 model, ONLY if 6b-2 finds demand: a software
  bitblt on the 1024x800 bitmap behind the register shape observed,
  plus scroll/erase acceleration if the software uses it. *Gate: the
  starfield demo runs and renders correctly on the emulated screen.*
- 6b-4 (if 6b-2 finds NO demand): document the blitter as not exercised
  by surviving software, close Q4 as such, and re-scope the milestone-6
  gate to the demo/graphics paths that DO exist on the disks. *Gate:
  Q4 closed with the evidence.*

**Ordering.** 6-prep first (it feeds every later gate and upgrades the
login-shell test), then 6a-1 and 6b-1 (both cheap traces/reads, can run in
either order or the same session), then the branch bites (6a-2 or 6a-3,
6b-3 or 6b-4) per the verdicts.

**Milestone 7 — full server config**

- 7a. Serial terminal mux.
- 7b. WD1003 HDD polling model + image container (if not already
  delivered at 5a).

**Milestone 8 — Tier 2 timing**

- Only if Coherent demands it; likely last.

## 5. Open questions

| ID | Question | Resolution path |
|---|---|---|
| Q1 | Exact memory map and I/O port assignments | **Largely resolved 2026-12-05, milestone 3a — see docs/07-memory-map.md** (PHK PyReveng3 RE + boot ROM disassembly); remaining TBDs tracked there |
| Q2 | Actual prototype clock rate (6 vs 10 MHz) | surviving hardware notes |
| Q3 | Floppy controller register interface | PyReveng3 CBM900 example |
| Q4 | Hi-res blitter chipset and register interface | board-level RE; Tier 1 approximation may be permanent |
| Q5 | 8563 vs 6545-1 across configs (lo-res vs server boot disks) | boot ROM detects hi-res (0x3E probe) / lo-res (0x37 probe) / serial at reset; VDC 8563 ports 0x0410/12/18 pinned (docs/07); disk variants confirm |
| Q6 | APU presence in shipped prototypes; Coherent usage | software archaeology |
| Q7 | Server serial mux hardware (UART type, port count) | brochures, datamuseum.dk |

## 6. Sources

- Wikipedia: Commodore 900 (LeBold, Commodore Microcomputers 9/1985; Hughes 1985 hardware spec; Computerworld 1983/1985; Commodore User 5/1984; Rochkind, Byte 11/1985; Bagnall, On the Edge)
- datamuseum.dk — CBM900 wiki, BitArchive aa/cbm900, Bits:30001972 (kernel source), Bits:30001199 (HDD format)
- Frank Hughes C900 Hardware Spec scan — archive.org/details/commodorec900hardwarespec
- C900 System Hardware Specification — vintagecomputer.ca/files/Commodore/C900/
- floodgap.com "Secret Weapons of Commodore: The CBM 900"
- zimmers.net /pub/cbm/firmware/computers/c900/ (ROMs + disk images)
- github.com/bsdphk/PyReveng3 (FDC RE)
- bitsavers Z8000 CPU Technical Manual (Mar81)

*Spec v1.6, 2026-12-06 — v1.5 at 3f-prep. v1.6 (3f): Z8036 CIO Tier 1 and Z80C30 SCC Tier 2 landed; the getchar keyboard protocol is pinned to CIO1 ports 0x0011/0x001B/0x001F; the monitor-menu bite is re-scoped as video-gated (the ROM draws its interactive menu through the hi-res console, putchar 0x0fc2 → HiResPutChar 0x20cc, while boot messages go to the SCC serial console). v1.6.1 (4a): the 6545-1 CRTC register model landed (c900/video/crtc6545.py + tests/test_crtc6545.py); docs/07's HD6845_PARAMS entry count corrected to 16.* v1.7 (4b): console card wired — CRTC ports 0x0410/0x0412/0x0418 into the 4a model, character VRAM region at physical 0x370000 (empirically re-pinned; the 0x3A window is unused by the boot console), make_machine(config='lores'), screen renderer; gate met (banner renders from video RAM).* v1.8 (4c): the hi-res video card landed — bitmap VRAM at physical 0x3E0000 (0x19000 bytes, 1024x800 1bpp), chargen extraction (ROM 0x45FE, 66-byte records, word 4 = (code << 8) | 0x0010, pixel words 9..30), template-match renderer (64x24, rows at +0x1200 + n*0x1000, 128-byte scanlines), make_machine(config='hires'); putchar's three-driver dispatch pinned (0x20cc glyph / 0x420c lo-res / 0x0bc8 serial); the glyph console's 1:0x614 cursor is byte-shuffled NSPSEG — genuine ROM behaviour; gate met (typed 'a' echoes on screen).* v1.9 (5a): the PDMAC disk card landed — shared doorbell 0x0500-0x05FF, armed SASI command blocks (hd at 0x080000, floppy at +0x10), Pleban completion statuses, LBA-flat image container (612-cyl pin closes the 612/616 TBD), make_machine(hd_image=...); gate met (the ROM's manual-boot path reads the boot block, lba 2 → 0x080400).* *v1.10 (5b): Coherent kernel boot gate met — the real Vol 1 image validates at LBA 2, chain-loads through the PDMAC, and the kernel banner prints on the SCC console; the kernel's own doorbell commands and its idle HALT (pc 0x300fc2, awaiting the CT3/VI interrupt, 5c) are pinned in tests/test_boot_coherent.py.* *v1.10.1 (5c WIP): interrupt machinery landed — the native CPU's level-sensitive VI line (request_vi/_deliver_vi, per-vector PC slots at psap+0x3C+2*vec, vector 0 = fixed VI entry), the CIO Tier-2 register file (reset latch, CT3 timer, keyboard Port A interrupt) and the SCC Tier-3 register model with the Ch-B Rx interrupt; board VI priority keyboard > CT3 > SCC Rx > disk. The syscall-trap blocker is resolved: PSAPOFF carries the full 16-bit offset and PSA entries store the PC as TWO WORDS (PC-seg bits 14:8 + PC-off), not a packed long [S: Pleban cpu.c]. The kernel now enters its syscall handler with the segment intact; the login/shell gate stays open (docs/07 §15).* *v1.11 (5c): the success gate is met — interrupt delivery (VI line, CT3 timer, SCC Rx, disk vector 0x80) carries the kernel past its idle HALT; init's single-user `# ` prompt, getty's `Coherent login: ` banner and a root login to a `# ` shell prompt are exercised in tests/test_login_shell.py; suite totals now 677 checks across 15 suites (fresh clone: 606 pass, 71 real-ROM-gated checks skip).*

