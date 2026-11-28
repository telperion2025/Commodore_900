"""WD1003-class HDD controller (Tier 1: command block polling)."""

import os


class HardDiskController:
    def __init__(self, image_path=None):
        self.regs = [0] * 16
        self.image = None
        self.geometry = (612, 4, 17, 512)  # cyl, heads, sectors, bytes
        self.cb_addr = 0x00080000  # default command block address
        self.wdu_active = False
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                self.image = bytearray(f.read())

    def _sector_count(self):
        c, h, s, b = self.geometry
        return c * h * s

    def _read_sector(self, lba):
        off = lba * 512
        if self.image and off + 512 <= len(self.image):
            return bytes(self.image[off:off + 512])
        return bytes(512)

    def _write_sector(self, lba, data):
        off = lba * 512
        if self.image and off + 512 <= len(self.image):
            self.image[off:off + 512] = data[:512]

    def read(self, mode, addr):
        # port 0x0500 (WDIO) word register
        return 0

    def write(self, mode, addr, value):
        port = addr & 0x0FFF
        if port == 0x0500:
            if value & 1:
                self._process_command()
            # reset IEO on 0
        self.regs[port & 0x0F] = value & 0xFF

    def _process_command(self):
        # Read command block from memory via CPU reference
        # The CPU is set by the bus/board; store reference
        cpu = getattr(self, '_cpu', None)
        if cpu is None:
            return
        cb = self.cb_addr
        # Read 16-byte command block
        def rd(off):
            return cpu.mem[(cb + off) & 0x7FFFFF]
        opcode = rd(0)
        lunhi = rd(1)
        midaddr = rd(2)
        lowaddr = rd(3)
        blockcnt = rd(4)
        control = rd(5)
        highdma = rd(6)
        middma = rd(7)
        lowdma = rd(8)
        # sector address (24-bit, low 5 bits of lunhi + mid + low)
        lba = ((lunhi & 0x1F) << 16) | (midaddr << 8) | lowaddr
        # lun
        lun = (lunhi >> 5) & 0x07
        # DMA address
        dma_addr = (highdma << 16) | (middma << 8) | lowdma
        # block count
        nblocks = blockcnt if blockcnt else 1
        # Handle commands
        if opcode == 0x00:  # test drive ready
            pass
        elif opcode == 0x01:  # restore
            pass
        elif opcode == 0x03:  # request status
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
        elif opcode == 0x0C:  # set drive params
            pass
        elif opcode == 0x0F:  # change command block address
            # new address in c_highdma/middma/lowdma? Actually WDCCBA uses buffer
            # For simplicity, accept and keep current
            pass
        # Mark command complete: errorbits = 0 (success)
        cpu.mem[(cb + 12) & 0x7FFFFF] = 0x00
