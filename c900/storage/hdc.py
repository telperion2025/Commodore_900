"""WD1003-class HDD controller (Tier 1: command block polling per wd.c)."""

import os


class HardDiskController:
    def __init__(self, image_path=None):
        self.regs = [0] * 16
        self.image = None
        # cyl, heads, sectors, bytes. NOTE: docs/02 §2 records the
        # datamuseum MFM capture as 616 cylinders; this placeholder
        # used 612. Discrepancy flagged [TBD 3f]: pin the geometry
        # from the MFM capture / Kevin Dedon's drivers before the
        # disk-boot milestone, since a wrong cylinder count truncates
        # or over-reads the image.
        self.geometry = (612, 4, 17, 512)
        self.cb_addr = 0x00080000  # default command block address (WDCMDBLKPADDR)
        self._cpu = None
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                self.image = bytearray(f.read())

    def _sector_size(self):
        return 512

    def _total_sectors(self):
        c, h, s, b = self.geometry
        return c * h * s

    def _read_sector(self, lba):
        off = lba * 512
        if self.image and 0 <= off and off + 512 <= len(self.image):
            return bytes(self.image[off:off + 512])
        return bytes(512)

    def _write_sector(self, lba, data):
        off = lba * 512
        if self.image and 0 <= off and off + 512 <= len(self.image):
            self.image[off:off + 512] = data[:512]

    def read(self, mode, addr):
        port = addr & 0x0FFF
        if port == 0x0500:
            return 0
        return 0

    def write(self, mode, addr, value):
        port = addr & 0x0FFF
        if port == 0x0500:
            if value & 1:
                self._process_command()
        self.regs[port & 0x0F] = value & 0xFF

    def _process_command(self):
        cpu = self._cpu
        if cpu is None:
            return
        cb = self.cb_addr

        def rd(off):
            return cpu.mem[(cb + off) & 0x7FFFFF]

        def wr(off, val):
            cpu.mem[(cb + off) & 0x7FFFFF] = val & 0xFF

        opcode = rd(0)
        lunhi = rd(1)
        midaddr = rd(2)
        lowaddr = rd(3)
        blockcnt = rd(4)
        control = rd(5)
        highdma = rd(6)
        middma = rd(7)
        lowdma = rd(8)

        # sector address
        lba = ((lunhi & 0x1F) << 16) | (midaddr << 8) | lowaddr
        lun = (lunhi >> 5) & 0x07
        # DMA address
        dma_addr = (highdma << 16) | (middma << 8) | lowdma
        nblocks = blockcnt if blockcnt != 0 else 1

        if opcode == 0x00:  # test drive ready
            pass
        elif opcode == 0x01:  # restore to cyl 0
            pass
        elif opcode == 0x03:  # request status
            pass
        elif opcode == 0x05:  # check track format
            pass
        elif opcode == 0x06:  # format track
            pass
        elif opcode == 0x08:  # read
            for i in range(nblocks):
                data = self._read_sector(lba + i)
                off = dma_addr + i * 512
                for j, b in enumerate(data):
                    cpu.mem[(off + j) & 0x7FFFFF] = b
        elif opcode == 0x0A:  # write
            for i in range(nblocks):
                off = dma_addr + i * 512
                data = bytes(cpu.mem[(off + j) & 0x7FFFFF] for j in range(512))
                self._write_sector(lba + i, data)
        elif opcode == 0x0C:  # set drive parameters
            pass
        elif opcode == 0x0F:  # change command block address
            # New address comes from the DMA address fields
            self.cb_addr = dma_addr
        elif opcode == 0xE3:  # drive diagnostics
            pass
        elif opcode == 0xE4:  # controller diagnostics
            pass

        # Mark command complete: errorbits = 0 (success)
        wr(12, 0x00)
