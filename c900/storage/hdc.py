"""PDMAC disk card (Tier 1): WD2010 hard-disk + Commodore floppy.

Source pins: Michal Pleban's emulator src/bus.c (hdc_process /
hdc_doorbell, MIT) plus the real boot ROM's own doorbell trace [C].

Protocol [S: Pleban bus.c; C — boot-ROM doorbell trace after the
two-keystroke manual-boot gate]:
- One PDMAC doorbell serves BOTH controllers on the disk card: any
  write to I/O ports 0x0500-0x05FF with a nonzero value rings it.
- Each controller owns a 16-byte SASI-style command block: the hard
  disk at cb (default physical 0x080000) and the floppy immediately
  after it at cb+0x10. A block is "armed" when its error byte
  (offset 0x0C) holds 0xFF; the doorbell skips unarmed blocks and
  overwrites the error byte with a completion status:
    0x00  success (non-transfer commands)
    0x80  read/write completed (also FormatDisk with media)
    0x81  bad opcode
    0x92  drive not ready / no image / block out of range
- Completion also echoes block[1] -> block[0x0D] and block[2] ->
  block[0x0E].
- Block layout: [0] opcode, [1] LUN<<5 | LBA bits 16-20, [2] LBA
  bits 8-15, [3] LBA bits 0-7, [4] block count (0 = 1 for reads by
  the ROM), [5] control, [6..8] 24-bit DMA address.
- Opcodes: 0x00 TestDriveReady, 0x01 Restore, 0x03 RequestStatus,
  0x05 CheckTrackFormat, 0x04 FormatDisk (floppy), 0x08 Read,
  0x0A Write, 0x0C SetDriveParams, 0x0F ChangeCmdBlockAddr (hard
  disk: new base in the DMA fields), anything else 0x81.
- Media addressing is a flat linear block number (LBA x 512 in the
  image); the card raises a disk-completion vectored interrupt
  (vector 0x80) — [TBD 5b: board interrupt wiring; the boot ROM
  polls the completion byte instead of waiting for it, so Tier 1
  sets ``vi_pending`` and the flag is not yet delivered].

Geometry & the image container (7b): media addressing is a flat
linear block number (LBA x 512 in the image) and the card accepts
any image size. The nominal drive geometry is 612 cylinders x 4
heads x 17 sectors x 512 bytes [S: Pleban bus.c
machine_attach_disk — and his disk/hdd.bin is exactly 21307392 =
612*4*17*512 bytes]; the datamuseum MFM capture records 616
cylinders for the raw capture format [S: DDHF]; a flat image
container follows Pleban's 612 (this closes the docs/02 [TBD 3f]
placeholder discrepancy).

The container is "image + sidecar": a geometry sidecar named
``<image>.geom`` (one line: cylinders heads sectors_per_track
bytes_per_sector) may sit next to the image and overrides the
nominal geometry, so the Hughes-spec HDD options (20/40/67 MB)
coexist as images without code changes. The sidecar is nominal
metadata only — the card always addresses the medium LBA-flat, and
a malformed or partial sidecar falls back to the default.
"""

import os

PDMAC_PORT = 0x0500          # doorbell port range base [S: Pleban bus.c]
PDMAC_PORT_HI = 0x05FF
DOORBELL_WRITE = 1           # any nonzero write rings [S: Pleban bus.c]
CB_DEFAULT = 0x080000        # default command block address (WDCMDBLKPADDR)
FLOPPY_OFFSET = 0x10         # floppy block follows the hard-disk block
ARMED = 0xFF                  # error byte while armed [S: Pleban bus.c]

ST_OK = 0x00                 # success (non-transfer commands)
ST_DONE = 0x80               # read/write completed / format accepted
ST_BAD_OPCODE = 0x81
ST_NOT_READY = 0x92          # no drive / no image / out of range

DISK_VI_VECTOR = 0x80        # disk-completion vectored interrupt [S]

# nominal drive geometry [S: Pleban bus.c attach_disk]
GEOMETRY = (612, 4, 17, 512)


class _Drive:
    """One attached medium: flat image + presence."""

    def __init__(self, image_path=None, geometry=GEOMETRY):
        self.image = None
        self.image_path = image_path
        self.sectors = 0
        self.geometry = geometry      # nominal (cyl, heads, spt, bps)
        self.default_geometry = geometry
        self.load(image_path)

    def load(self, image_path):
        self.image_path = image_path
        self.image = None
        self.sectors = 0
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                self.image = bytearray(f.read())
            self.sectors = len(self.image) // 512
            self.geometry = self._read_sidecar(image_path,
                                              self.default_geometry)

    @staticmethod
    def _read_sidecar(image_path, default):
        """Geometry sidecar ``<image>.geom``: one line of four
        integers (cylinders heads sectors/track bytes/sector).
        Malformed -> the default (7b: nominal metadata only)."""
        path = image_path + '.geom'
        try:
            with open(path, "r") as f:
                parts = f.read().split()
            vals = tuple(int(p) for p in parts)
            if len(vals) == 4 and all(v > 0 for v in vals):
                return vals
        except (OSError, ValueError):
            pass
        return default

    @property
    def present(self):
        return self.image is not None

    def read_blocks(self, lba, count):
        """Return up to count*512 bytes from LBA; a short image
        zero-fills the remainder [S: Pleban bus.c Read path]."""
        n = count * 512
        out = bytearray(n)
        off = lba * 512
        avail = max(0, len(self.image) - off) if self.image else 0
        if avail:
            out[:min(n, avail)] = self.image[off:off + min(n, avail)]
        return bytes(out)

    def write_blocks(self, lba, data):
        if self.image is None:
            return
        off = lba * 512
        end = min(off + len(data), len(self.image))
        if off < len(self.image):
            self.image[off:end] = data[:end - off]


class HardDiskController:
    """The disk-card doorbell device (hard disk + floppy)."""

    def __init__(self, hd_image=None, floppy_image=None):
        self.hd = _Drive(hd_image)          # nominal 612x4x17x512 [S]
        self.floppy = _Drive(floppy_image, geometry=None)
        self.cb_addr = CB_DEFAULT
        self.vi_pending = False        # [TBD 5b: not delivered yet]
        self.command_log = []           # (controller, opcode, lba, n, dma)
        self._cpu = None

    # -- I/O port interface (0x0500-0x05FF) ------------------------
    def read(self, mode, addr):
        return 0                        # no readable PDMAC registers [S]

    def write(self, mode, addr, value):
        if (addr & 0x0FFF) in range(PDMAC_PORT, PDMAC_PORT_HI + 1) \
                and value != 0:
            self.doorbell()

    # -- command-block protocol ------------------------------------
    def doorbell(self):
        """Service whichever command block is armed: hard disk first,
        then the floppy at cb+0x10 [S: Pleban bus.c hdc_doorbell]."""
        self._process(self.cb_addr, self.hd, is_floppy=False)
        self._process(self.cb_addr + FLOPPY_OFFSET, self.floppy,
                      is_floppy=True)

    def _rd(self, off):
        return self._cpu.mem[(self.cb_addr + off) & 0x7FFFFF] \
            if self._cpu is not None else 0

    def _rd_at(self, addr):
        return self._cpu.mem[addr & 0x7FFFFF] if self._cpu is not None else 0

    def _wr_at(self, addr, val):
        if self._cpu is not None:
            self._cpu.mem[addr & 0x7FFFFF] = val & 0xFF

    def _process(self, cb, drive, is_floppy):
        if self._cpu is None:
            return
        if self._rd_at(cb + 0x0C) != ARMED:
            return                      # not armed for this block [S]
        opcode = self._rd_at(cb + 0x00)
        lunhi = self._rd_at(cb + 0x01)
        mid = self._rd_at(cb + 0x02)
        low = self._rd_at(cb + 0x03)
        bcnt = self._rd_at(cb + 0x04)
        dma = ((self._rd_at(cb + 0x06) << 16) |
               (self._rd_at(cb + 0x07) << 8) |
               self._rd_at(cb + 0x08))
        lba = ((lunhi & 0x1F) << 16) | (mid << 8) | low
        n = bcnt if bcnt != 0 else 1    # [C — ROM's read uses bcnt=1]

        self.command_log.append(('fd' if is_floppy else 'hd',
                                 opcode, lba, n, dma))

        if opcode in (0x00, 0x01, 0x03, 0x05, 0x0C):
            # TestDriveReady / Restore / RequestStatus /
            # CheckTrackFormat / SetDriveParams [S]
            status = ST_OK if drive.present else ST_NOT_READY
        elif opcode == 0x04:
            # FormatDisk (floppy only): accepted, nothing modelled [S]
            status = ST_DONE if drive.present else ST_NOT_READY
        elif opcode == 0x0F:
            # ChangeCmdBlockAddr — new base in the DMA fields, hd [S]
            if not is_floppy:
                self.cb_addr = dma
            status = ST_OK
        elif opcode == 0x08:
            # Read [S]: range-checked, zero-filled past image end
            if not drive.present or lba + n > drive.sectors:
                status = ST_NOT_READY
            else:
                data = drive.read_blocks(lba, n)
                for i, b in enumerate(data):
                    self._wr_at(dma + i, b)
                status = ST_DONE
        elif opcode == 0x0A:
            # Write [S]
            if not drive.present or lba + n > drive.sectors:
                status = ST_NOT_READY
            else:
                data = bytes(self._rd_at(dma + i)
                             for i in range(n * 512))
                drive.write_blocks(lba, data)
                status = ST_DONE
        else:
            status = ST_BAD_OPCODE

        self._wr_at(cb + 0x0C, status)  # completion sentinel [S]
        self._wr_at(cb + 0x0D, lunhi)
        self._wr_at(cb + 0x0E, mid)
        self.vi_pending = True          # [TBD 5b: vector 0x80 delivery]
