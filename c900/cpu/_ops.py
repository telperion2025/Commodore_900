F_SEG = 0x8000
F_S_N = 0x4000
F_EPU = 0x2000
F_VIE = 0x1000
F_NVIE = 0x0800
F_C = 0x0080
F_Z = 0x0040
F_S = 0x0020
F_PV = 0x0010
F_DA = 0x0008
F_H = 0x0004
S08 = 0x80
S16 = 0x8000
S32 = 0x80000000
Z8000_RESET = 4
Z8000_TRAP = 1
Z8000_EPU = 2
Z8000_NVI = 8
Z8000_VI = 16
Z8000_NMI = 32
Z8000_SEGTRAP = 64
Z8000_SYSCALL = 128
# Auto-generated from MAME z8000ops.hxx (BSD-3-Clause)

def Z00_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.set_rb(dst, self.addb(self.rb(dst), imm8))

def Z00_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.addb(self.rb(dst), self.rdir_b(src)))

def Z01_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.addw(self.rw(dst), imm16))

def Z01_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.addw(self.rw(dst), self.rdir_w(src)))

def Z02_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.set_rb(dst, self.subb(self.rb(dst), imm8))

def Z02_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.subb(self.rb(dst), self.rdir_b(src)))

def Z03_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.subw(self.rw(dst), imm16))

def Z03_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.subw(self.rw(dst), self.rdir_w(src)))

def Z04_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.set_rb(dst, self.orb(self.rb(dst), imm8))

def Z04_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.orb(self.rb(dst), self.rdir_b(src)))

def Z05_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.orw(self.rw(dst), imm16))

def Z05_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.orw(self.rw(dst), self.rdir_w(src)))

def Z06_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.set_rb(dst, self.andb(self.rb(dst), imm8))

def Z06_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.andb(self.rb(dst), self.rdir_b(src)))

def Z07_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.andw(self.rw(dst), imm16))

def Z07_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.andw(self.rw(dst), self.rdir_w(src)))

def Z08_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.set_rb(dst, self.xorb(self.rb(dst), imm8))

def Z08_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.xorb(self.rb(dst), self.rdir_b(src)))

def Z09_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.xorw(self.rw(dst), imm16))

def Z09_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.xorw(self.rw(dst), self.rdir_w(src)))

def Z0A_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.cpb(self.rb(dst), imm8)

def Z0A_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.cpb(self.rb(dst), self.rdir_b(src))

def Z0B_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.cpw(self.rw(dst), imm16)

def Z0B_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.cpw(self.rw(dst), self.rdir_w(src))

def Z0C_ddN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_b("data", addr, self.comb(self.rdmem_b("data", addr)))

def Z0C_ddN0_0001_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm8 = self.get_operand(1) & 0xff

    self.cpb(self.rdir_b(dst), imm8)

def Z0C_ddN0_0010(self):

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_b("data", addr, self.negb(self.rdmem_b("data", addr)))

def Z0C_ddN0_0100(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.testb(self.rdir_b(dst))

def Z0C_ddN0_0101_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm8 = self.get_operand(1) & 0xff

    self.wr_ir_b(dst, imm8)

def Z0C_ddN0_0110(self):

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    if self.rdmem_b("data", addr) & S08: self.set_s()
    else: self.clr_s()

    self.wrmem_b("data", addr, 0xff)

def Z0C_ddN0_1000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.wr_ir_b(dst, 0)

def Z0D_ddN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_w("data", addr, self.comw(self.rdmem_w("data", addr)))

def Z0D_ddN0_0001_imm16(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.cpw(self.rdir_w(dst), imm16)

def Z0D_ddN0_0010(self):

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_w("data", addr, self.negw(self.rdmem_w("data", addr)))

def Z0D_ddN0_0100(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.testw(self.rdir_w(dst))

def Z0D_ddN0_0101_imm16(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.wr_ir_w(dst, imm16)

def Z0D_ddN0_0110(self):

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    if self.rdmem_w("data", addr) & S16: self.set_s()
    else: self.clr_s()

    self.wrmem_w("data", addr, 0xffff)

def Z0D_ddN0_1000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.wr_ir_w(dst, 0)

def Z0D_ddN0_1001_imm16(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.pushw(dst, imm16)

def Z0E_imm8(self):

    if not (self.fcw & F_EPU): self.irq_req |= Z8000_EPU; return

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z0F_imm8(self):

    if not (self.fcw & F_EPU): self.irq_req |= Z8000_EPU; return

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z10_0000_dddd_imm32(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm32 = self.get_operand(1)
    imm32 = (imm32 << 16) + self.get_operand(2)

    self.cpl(self.rl(dst), imm32)

def Z10_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.cpl(self.rl(dst), self.rdir_l(src))

def Z11_ddN0_ssN0(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.pushl(dst, self.rdir_l(src))

def Z12_0000_dddd_imm32(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm32 = self.get_operand(1)
    imm32 = (imm32 << 16) + self.get_operand(2)

    self.set_rl(dst, self.subl(self.rl(dst), imm32))

def Z12_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.subl(self.rl(dst), self.rdir_l(src)))

def Z13_ddN0_ssN0(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.pushw(dst, self.rdir_w(src))

def Z14_0000_dddd_imm32(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm32 = self.get_operand(1)
    imm32 = (imm32 << 16) + self.get_operand(2)

    self.set_rl(dst, imm32)

def Z14_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.rdir_l(src))

def Z15_ssN0_ddN0(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.wr_ir_l(dst, self.popl(src))

def Z16_0000_dddd_imm32(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm32 = self.get_operand(1)
    imm32 = (imm32 << 16) + self.get_operand(2)

    self.set_rl(dst, self.addl(self.rl(dst), imm32))

def Z16_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.addl(self.rl(dst), self.rdir_l(src)))

def Z17_ssN0_ddN0(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.wr_ir_w(dst, self.popw(src))

def Z18_00N0_dddd_imm32(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm32 = self.get_operand(1)
    imm32 = (imm32 << 16) + self.get_operand(2)

    self.set_rq(dst, self.multl(self.rq(dst), imm32))

def Z18_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rq(dst, self.multl(self.rq(dst), self.rdir_l(src)))

def Z19_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rl(dst, self.multw(self.rl(dst), imm16))

def Z19_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.multw(self.rl(dst), self.rdir_w(src)))

def Z1A_0000_dddd_imm32(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm32 = self.get_operand(1)
    imm32 = (imm32 << 16) + self.get_operand(2)

    self.set_rq(dst, self.divl(self.rq(dst), imm32))

def Z1A_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rq(dst, self.divl(self.rq(dst), self.rdir_l(src)))

def Z1B_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rl(dst, self.divw(self.rl(dst), imm16))

def Z1B_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.divw(self.rl(dst), self.rdir_w(src)))

def Z1C_ddN0_1000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.testl(self.rdir_l(dst))

def Z1C_ddN0_1001_0000_ssss_0000_nmin1(self):

    dst = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 0) & 15

    src = (self.get_operand(1) >> 8) & 15



    addr = self.addr_from_reg(dst)

    for _ in range(cnt + 1):

        self.wrmem_w("data", addr, self.rw(src))

        addr = self.addr_add(addr, 2)

        src = (src+1) & 15




def Z1C_ssN0_0001_0000_dddd_0000_nmin1(self):

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15



    addr = self.addr_from_reg(src)

    for _ in range(cnt + 1):

        self.set_rw(dst, self.rdmem_w("data", addr))

        addr = self.addr_add(addr, 2)

        dst = (dst+1) & 15




def Z1D_ddN0_ssss(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.wr_ir_l(dst, self.rl(src))

def Z1E_ddN0_cccc(self):

    cc = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_pc_reg(dst)


    if _sw == 1:
        if self.cc(1): self.set_pc_reg(dst)


    if _sw == 2:
        if self.cc(2): self.set_pc_reg(dst)


    if _sw == 3:
        if self.cc(3): self.set_pc_reg(dst)


    if _sw == 4:
        if self.cc(4): self.set_pc_reg(dst)


    if _sw == 5:
        if self.cc(5): self.set_pc_reg(dst)


    if _sw == 6:
        if self.cc(6): self.set_pc_reg(dst)


    if _sw == 7:
        if self.cc(7): self.set_pc_reg(dst)


    if _sw == 8:
        if self.cc(8): self.set_pc_reg(dst)


    if _sw == 9:
        if self.cc(9): self.set_pc_reg(dst)


    if _sw == 10:
        if self.cc(10): self.set_pc_reg(dst)


    if _sw == 11:
        if self.cc(11): self.set_pc_reg(dst)


    if _sw == 12:
        if self.cc(12): self.set_pc_reg(dst)


    if _sw == 13:
        if self.cc(13): self.set_pc_reg(dst)


    if _sw == 14:
        if self.cc(14): self.set_pc_reg(dst)


    if _sw == 15:
        if self.cc(15): self.set_pc_reg(dst)





def Z1F_ddN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    if self.get_segmented_mode(): self.pushl((14 if self.get_segmented_mode() else 15), self.make_segmented_pc(self.pc))
    else: self.pushw((14 if self.get_segmented_mode() else 15), self.pc)

    self.set_pc_reg(dst)

def Z20_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.rdir_b(src))

def Z21_0000_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, imm16)

def Z21_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.rdir_w(src))

def Z22_0000_ssss_0000_dddd_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15

    self.set_rb(dst, self.rb(dst) & ~(1 << (self.rw(src) & 7)))

def Z22_ddN0_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_b("data", addr, self.rdmem_b("data", addr) & ~bit)

def Z23_0000_ssss_0000_dddd_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15

    self.set_rw(dst, self.rw(dst) & ~(1 << (self.rw(src) & 15)))

def Z23_ddN0_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_w("data", addr, self.rdmem_w("data", addr) & ~bit)

def Z24_0000_ssss_0000_dddd_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15

    self.set_rb(dst, self.rb(dst) | (1 << (self.rw(src) & 7)))

def Z24_ddN0_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_b("data", addr, self.rdmem_b("data", addr) | bit)

def Z25_0000_ssss_0000_dddd_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15

    self.set_rw(dst, self.rw(dst) | (1 << (self.rw(src) & 15)))

def Z25_ddN0_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_w("data", addr, self.rdmem_w("data", addr) | bit)

def Z26_0000_ssss_0000_dddd_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15

    if self.rb(dst) & (1 << (self.rw(src) & 7)): self.clr_z()
    else: self.set_z()

def Z26_ddN0_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    if self.rdir_b(dst) & bit: self.clr_z()
    else: self.set_z()

def Z27_0000_ssss_0000_dddd_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(1) >> 8) & 15

    if self.rw(dst) & (1 << (self.rw(src) & 15)): self.clr_z()
    else: self.set_z()

def Z27_ddN0_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    if self.rdir_w(dst) & bit: self.clr_z()
    else: self.set_z()

def Z28_ddN0_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_b("data", addr, self.incb(self.rdmem_b("data", addr), i4p1))

def Z29_ddN0_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_w("data", addr, self.incw(self.rdmem_w("data", addr), i4p1))

def Z2A_ddN0_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_b("data", addr, self.decb(self.rdmem_b("data", addr), i4p1))

def Z2B_ddN0_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(dst)

    self.wrmem_w("data", addr, self.decw(self.rdmem_w("data", addr), i4p1))

def Z2C_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(src)

    tmp = self.rdmem_b("data", addr)

    self.wrmem_b("data", addr, self.rb(dst))

    self.set_rb(dst, tmp)

def Z2D_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15



    addr = self.addr_from_reg(src)

    tmp = self.rdmem_w("data", addr)

    self.wrmem_w("data", addr, self.rw(dst))

    self.set_rw(dst, tmp)

def Z2E_ddN0_ssss(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.wr_ir_b(dst, self.rb(src))

def Z2F_ddN0_ssss(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.wr_ir_w(dst, self.rw(src))

def Z30_0000_dddd_dsp16(self):

    dst = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.set_rb(dst, self.rdmem_b("program", dsp16))

def Z30_ssN0_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    self.set_rb(dst, self.rdbx_b(src, idx16))

def Z31_0000_dddd_dsp16(self):

    dst = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.set_rw(dst, self.rdmem_w("program", dsp16))

def Z31_ssN0_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    self.set_rw(dst, self.rdbx_w(src, idx16))

def Z32_0000_ssss_dsp16(self):

    src = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.wrmem_b("program", dsp16, self.rb(src))

def Z32_ddN0_ssss_imm16(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    self.wrbx_b(dst, idx16, self.rb(src))

def Z33_0000_ssss_dsp16(self):

    src = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.wrmem_w("program", dsp16, self.rw(src))

def Z33_ddN0_ssss_imm16(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    self.wrbx_w(dst, idx16, self.rw(src))

def Z34_0000_dddd_dsp16(self):

    dst = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.addr_to_reg(dst, dsp16)

def Z34_ssN0_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    if self.get_segmented_mode():

        self.set_rl(dst, self.rl(src))




    else:

        self.set_rw(dst, self.rw(src))

    # MAME add_to_addr_reg takes uint16_t addend (unsigned, mod 2^16)
    self.add_to_addr_reg(dst, idx16 & 0xFFFF)

def Z35_0000_dddd_dsp16(self):

    dst = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.set_rl(dst, self.rdmem_l("program", dsp16))

def Z35_ssN0_dddd_imm16(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    self.set_rl(dst, self.rdbx_l(src, idx16))

def Z36_0000_0000(self):


    self.irq_req |= Z8000_TRAP

def Z36_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z37_0000_ssss_dsp16(self):

    src = (self.get_operand(0) >> 0) & 15

    tmp16 = self.get_operand(1)
    dsp16 = self.addr_add(self.pc, (tmp16 if tmp16 < 32768 else tmp16-65536))

    self.wrmem_l("program", dsp16, self.rl(src))

def Z37_ddN0_ssss_imm16(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    idx16 = self.get_operand(1)

    self.wrbx_l(dst, idx16, self.rl(src))

def Z38_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z39_ssN0_0000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    fcw = 0
    if self.get_segmented_mode():

        addr = self.addr_from_reg(src)

        fcw = self.rdmem_w("data", addr + 2)

        self.set_pc_long(self.rdmem_l("data", addr + 4))




    else:

        fcw = self.rdmem_w("data", self.rw(src))

        self.set_pc(self.rdmem_w("data", (self.rw(src) + 2)))





    self.change_fcw(fcw)

def Z3A_ssss_0000_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_b(dst, self.rdport_b( 0, self.rw(src)))

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_ssss_0001_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_b(dst, self.rdport_b( 1, self.rw(src)))

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_ssss_0010_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_b( 0, self.rw(dst), self.rdir_b(src))

    self.add_to_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_ssss_0011_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_b( 1, self.rw(dst), self.rdir_b(src))

    self.add_to_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_dddd_0100_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.set_rb(dst, self.rdport_b( 0, imm16))

def Z3A_dddd_0101_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.set_rb(dst, self.rdport_b( 1, imm16))

def Z3A_ssss_0110_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.wrport_b( 0, imm16, self.rb(src))

def Z3A_ssss_0111_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.wrport_b( 1, imm16, self.rb(src))

def Z3A_ssss_1000_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_b(dst, self.rdport_b( 0, self.rw(src)))

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_ssss_1001_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_b(dst, self.rdport_b( 1, self.rw(src)))

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_ssss_1010_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_b( 0, self.rw(dst), self.rdir_b(src))

    sub_from_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3A_ssss_1011_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_b( 1, self.rw(dst), self.rdir_b(src))

    sub_from_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_0000_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_w(dst, self.rdport_w( 0, self.rw(src)))

    self.add_to_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_0001_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_w(dst, self.rdport_w( 1, self.rw(src)))

    self.add_to_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_0010_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_w( 0, self.rw(dst), self.rdir_w(src))

    self.add_to_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_0011_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_w( 1, self.rw(dst), self.rdir_w(src))

    self.add_to_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_dddd_0100_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.rdport_w( 0, imm16))

def Z3B_dddd_0101_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.set_rw(dst, self.rdport_w( 1, imm16))

def Z3B_ssss_0110_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.wrport_w( 0, imm16, self.rw(src))

def Z3B_ssss_0111_imm16(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    self.wrport_w( 1, imm16, self.rw(src))

def Z3B_ssss_1000_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_w(dst, self.rdport_w( 0, self.rw(src)))

    sub_from_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_1001_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_w(dst, self.rdport_w( 1, self.rw(src)))

    sub_from_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_1010_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_w( 0, self.rw(dst), self.rdir_w(src))

    sub_from_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3B_ssss_1011_0000_aaaa_dddd_x000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wrport_w( 1, self.rw(dst), self.rdir_w(src))

    sub_from_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def Z3C_ssss_dddd(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    dst = (self.get_operand(0) >> 0) & 15

    self.set_rb(dst, self.rdport_b( 0, self.rw(src)))

def Z3D_ssss_dddd(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    dst = (self.get_operand(0) >> 0) & 15

    self.set_rw(dst, self.rdport_w( 0, self.rw(src)))

def Z3E_dddd_ssss(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(0) >> 0) & 15

    self.wrport_b( 0, self.rw(dst), self.rb(src))

def Z3F_dddd_ssss(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(0) >> 0) & 15

    self.wrport_w( 0, self.rw(dst), self.rw(src))

def Z40_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rb(dst, self.addb(self.rb(dst), self.rdmem_b("data", addr)))

def Z40_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rb(dst, self.addb(self.rb(dst), self.rdmem_b("data", addr)))

def Z41_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rw(dst, self.addw(self.rw(dst), self.rdmem_w("data", addr)))

def Z41_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rw(dst, self.addw(self.rw(dst), self.rdmem_w("data", addr)))

def Z42_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rb(dst, self.subb(self.rb(dst), self.rdmem_b("data", addr)))

def Z42_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rb(dst, self.subb(self.rb(dst), self.rdmem_b("data", addr)))

def Z43_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rw(dst, self.subw(self.rw(dst), self.rdmem_w("data", addr)))

def Z43_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rw(dst, self.subw(self.rw(dst), self.rdmem_w("data", addr)))

def Z44_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rb(dst, self.orb(self.rb(dst), self.rdmem_b("data", addr)))

def Z44_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rb(dst, self.orb(self.rb(dst), self.rdmem_b("data", addr)))

def Z45_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rw(dst, self.orw(self.rw(dst), self.rdmem_w("data", addr)))

def Z45_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rw(dst, self.orw(self.rw(dst), self.rdmem_w("data", addr)))

def Z46_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rb(dst, self.andb(self.rb(dst), self.rdmem_b("data", addr)))

def Z46_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rb(dst, self.andb(self.rb(dst), self.rdmem_b("data", addr)))

def Z47_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rw(dst, self.andw(self.rw(dst), self.rdmem_w("data", addr)))

def Z47_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rw(dst, self.andw(self.rw(dst), self.rdmem_w("data", addr)))

def Z48_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rb(dst, self.xorb(self.rb(dst), self.rdmem_b("data", addr)))

def Z48_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rb(dst, self.xorb(self.rb(dst), self.rdmem_b("data", addr)))

def Z49_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rw(dst, self.xorw(self.rw(dst), self.rdmem_w("data", addr)))

def Z49_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rw(dst, self.xorw(self.rw(dst), self.rdmem_w("data", addr)))

def Z4A_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.cpb(self.rb(dst), self.rdmem_b("data", addr))

def Z4A_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.cpb(self.rb(dst), self.rdmem_b("data", addr))

def Z4B_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.cpw(self.rw(dst), self.rdmem_w("data", addr))

def Z4B_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.cpw(self.rw(dst), self.rdmem_w("data", addr))

def Z4C_0000_0000_addr(self):

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.comb(self.rdmem_b("data", addr)))

def Z4C_0000_0001_addr_imm8(self):

    addr = self.get_addr_operand(1)

    imm8 = self.get_operand(2) & 0xff

    self.cpb(self.rdmem_b("data", addr), imm8)

def Z4C_0000_0010_addr(self):

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.negb(self.rdmem_b("data", addr)))

def Z4C_0000_0100_addr(self):

    addr = self.get_addr_operand(1)

    self.testb(self.rdmem_b("data", addr))

def Z4C_0000_0101_addr_imm8(self):

    addr = self.get_addr_operand(1)

    imm8 = self.get_operand(2) & 0xff

    self.wrmem_b("data", addr, imm8)

def Z4C_0000_0110_addr(self):

    addr = self.get_addr_operand(1)

    if self.rdmem_b("data", addr) & S08: self.set_s()
    else: self.clr_s()

    self.wrmem_b("data", addr, 0xff)

def Z4C_0000_1000_addr(self):

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, 0)

def Z4C_ddN0_0000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.comb(self.rdmem_b("data", addr)))

def Z4C_ddN0_0001_addr_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    imm8 = self.get_operand(2) & 0xff

    addr = self.addr_add(addr, self.rw(dst))

    self.cpb(self.rdmem_b("data", addr), imm8)

def Z4C_ddN0_0010_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.negb(self.rdmem_b("data", addr)))

def Z4C_ddN0_0100_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.testb(self.rdmem_b("data", addr))

def Z4C_ddN0_0101_addr_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    imm8 = self.get_operand(2) & 0xff

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, imm8)

def Z4C_ddN0_0110_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    if self.rdmem_b("data", addr) & S08: self.set_s()
    else: self.clr_s()

    self.wrmem_b("data", addr, 0xff)

def Z4C_ddN0_1000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, 0)

def Z4D_0000_0000_addr(self):

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.comw(self.rdmem_w("data", addr)))

def Z4D_0000_0001_addr_imm16(self):

    addr = self.get_addr_operand(1)

    imm16 = self.get_operand(2)

    self.cpw(self.rdmem_w("data", addr), imm16)

def Z4D_0000_0010_addr(self):

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.negw(self.rdmem_w("data", addr)))

def Z4D_0000_0100_addr(self):

    addr = self.get_addr_operand(1)

    self.testw(self.rdmem_w("data", addr))

def Z4D_0000_0101_addr_imm16(self):

    addr = self.get_addr_operand(1)

    imm16 = self.get_operand(2)

    self.wrmem_w("data", addr, imm16)

def Z4D_0000_0110_addr(self):

    addr = self.get_addr_operand(1)

    if self.rdmem_w("data", addr) & S16: self.set_s()
    else: self.clr_s()

    self.wrmem_w("data", addr, 0xffff)

def Z4D_0000_1000_addr(self):

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, 0)

def Z4D_ddN0_0000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.comw(self.rdmem_w("data", addr)))

def Z4D_ddN0_0001_addr_imm16(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    imm16 = self.get_operand(2)

    addr = self.addr_add(addr, self.rw(dst))

    self.cpw(self.rdmem_w("data", addr), imm16)

def Z4D_ddN0_0010_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.negw(self.rdmem_w("data", addr)))

def Z4D_ddN0_0100_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.testw(self.rdmem_w("data", addr))

def Z4D_ddN0_0101_addr_imm16(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    imm16 = self.get_operand(2)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, imm16)

def Z4D_ddN0_0110_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    if self.rdmem_w("data", addr) & S16: self.set_s()
    else: self.clr_s()

    self.wrmem_w("data", addr, 0xffff)

def Z4D_ddN0_1000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, 0)

def Z4E_ddN0_ssN0_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.rb(src))

def Z4F_ext(self):

    if not (self.fcw & F_EPU): self.irq_req |= Z8000_EPU; return

    if self.fcw & F_EPU:
        pass




def Z50_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.cpl(self.rl(dst), self.rdmem_l("data", addr))

def Z50_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.cpl(self.rl(dst), self.rdmem_l("data", addr))

def Z51_ddN0_0000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    self.pushl(dst, self.rdmem_l("data", addr))

def Z51_ddN0_ssN0_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.pushl(dst, self.rdmem_l("data", addr))

def Z52_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rl(dst, self.subl(self.rl(dst), self.rdmem_l("data", addr)))

def Z52_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rl(dst, self.subl(self.rl(dst), self.rdmem_l("data", addr)))

def Z53_ddN0_0000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    self.pushw(dst, self.rdmem_w("data", addr))

def Z53_ddN0_ssN0_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.pushw(dst, self.rdmem_w("data", addr))

def Z54_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rl(dst, self.rdmem_l("data", addr))

def Z54_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rl(dst, self.rdmem_l("data", addr))

def Z55_ssN0_0000_addr(self):

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    self.wrmem_l("data", addr, self.popl(src))

def Z55_ssN0_ddN0_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_l("data", addr, self.popl(src))

def Z56_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rl(dst, self.addl(self.rl(dst), self.rdmem_l("data", addr)))

def Z56_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rl(dst, self.addl(self.rl(dst), self.rdmem_l("data", addr)))

def Z57_ssN0_0000_addr(self):

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.popw(src))

def Z57_ssN0_ddN0_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.popw(src))

def Z58_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rq(dst, self.multl(self.rq(dst), self.rdmem_l("data", addr)))

def Z58_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rq(dst, self.multl(self.rq(dst), self.rdmem_l("data", addr)))

def Z59_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rl(dst, self.multw(self.rl(dst), self.rdmem_w("data", addr)))

def Z59_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rl(dst, self.multw(self.rl(dst), self.rdmem_w("data", addr)))

def Z5A_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rq(dst, self.divl(self.rq(dst), self.rdmem_l("data", addr)))

def Z5A_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rq(dst, self.divl(self.rq(dst), self.rdmem_l("data", addr)))

def Z5B_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rl(dst, self.divw(self.rl(dst), self.rdmem_w("data", addr)))

def Z5B_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rl(dst, self.divw(self.rl(dst), self.rdmem_w("data", addr)))

def Z5C_0000_0001_0000_dddd_0000_nmin1_addr(self):

    dst = (self.get_operand(1) >> 8) & 15

    cnt = (self.get_operand(1) >> 0) & 15

    addr = self.get_addr_operand(2)

    for _ in range(cnt + 1):

        self.set_rw(dst, self.rdmem_w("data", addr))

        dst = (dst+1) & 15

        addr = addr_add (addr, 2)




def Z5C_0000_1000_addr(self):

    addr = self.get_addr_operand(1)

    self.testl(self.rdmem_l("data", addr))

def Z5C_0000_1001_0000_ssss_0000_nmin1_addr(self):

    src = (self.get_operand(1) >> 8) & 15

    cnt = (self.get_operand(1) >> 0) & 15

    addr = self.get_addr_operand(2)

    for _ in range(cnt + 1):

        self.wrmem_w("data", addr, self.rw(src))

        src = (src+1) & 15

        addr = addr_add (addr, 2)




def Z5C_ddN0_1000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.testl(self.rdmem_l("data", addr))

def Z5C_ddN0_1001_0000_ssN0_0000_nmin1_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    cnt = (self.get_operand(1) >> 0) & 15

    addr = self.get_addr_operand(2)

    addr = self.addr_add(addr, self.rw(dst))

    for _ in range(cnt + 1):

        self.wrmem_w("data", addr, self.rw(src))

        src = (src+1) & 15

        addr = self.addr_add(addr, 2)




def Z5C_ssN0_0001_0000_dddd_0000_nmin1_addr(self):

    src = (self.get_operand(0) >> 4) & 15

    dst = (self.get_operand(1) >> 8) & 15

    cnt = (self.get_operand(1) >> 0) & 15

    addr = self.get_addr_operand(2)

    addr = self.addr_add(addr, self.rw(src))

    for _ in range(cnt + 1):

        self.set_rw(dst, self.rdmem_w("data", addr))

        dst = (dst+1) & 15

        addr = self.addr_add(addr, 2)




def Z5D_0000_ssss_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.wrmem_l("data", addr, self.rl(src))

def Z5D_ddN0_ssss_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_l("data", addr, self.rl(src))

def Z5E_0000_cccc_addr(self):

    cc = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_pc_addr(addr)


    if _sw == 1:
        if self.cc(1): self.set_pc_addr(addr)


    if _sw == 2:
        if self.cc(2): self.set_pc_addr(addr)


    if _sw == 3:
        if self.cc(3): self.set_pc_addr(addr)


    if _sw == 4:
        if self.cc(4): self.set_pc_addr(addr)


    if _sw == 5:
        if self.cc(5): self.set_pc_addr(addr)


    if _sw == 6:
        if self.cc(6): self.set_pc_addr(addr)


    if _sw == 7:
        if self.cc(7): self.set_pc_addr(addr)


    if _sw == 8:
        if self.cc(8): self.set_pc_addr(addr)


    if _sw == 9:
        if self.cc(9): self.set_pc_addr(addr)


    if _sw == 10:
        if self.cc(10): self.set_pc_addr(addr)


    if _sw == 11:
        if self.cc(11): self.set_pc_addr(addr)


    if _sw == 12:
        if self.cc(12): self.set_pc_addr(addr)


    if _sw == 13:
        if self.cc(13): self.set_pc_addr(addr)


    if _sw == 14:
        if self.cc(14): self.set_pc_addr(addr)


    if _sw == 15:
        if self.cc(15): self.set_pc_addr(addr)





def Z5E_ddN0_cccc_addr(self):

    cc = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_pc_addr(addr)


    if _sw == 1:
        if self.cc(1): self.set_pc_addr(addr)


    if _sw == 2:
        if self.cc(2): self.set_pc_addr(addr)


    if _sw == 3:
        if self.cc(3): self.set_pc_addr(addr)


    if _sw == 4:
        if self.cc(4): self.set_pc_addr(addr)


    if _sw == 5:
        if self.cc(5): self.set_pc_addr(addr)


    if _sw == 6:
        if self.cc(6): self.set_pc_addr(addr)


    if _sw == 7:
        if self.cc(7): self.set_pc_addr(addr)


    if _sw == 8:
        if self.cc(8): self.set_pc_addr(addr)


    if _sw == 9:
        if self.cc(9): self.set_pc_addr(addr)


    if _sw == 10:
        if self.cc(10): self.set_pc_addr(addr)


    if _sw == 11:
        if self.cc(11): self.set_pc_addr(addr)


    if _sw == 12:
        if self.cc(12): self.set_pc_addr(addr)


    if _sw == 13:
        if self.cc(13): self.set_pc_addr(addr)


    if _sw == 14:
        if self.cc(14): self.set_pc_addr(addr)


    if _sw == 15:
        if self.cc(15): self.set_pc_addr(addr)





def Z5F_0000_0000_addr(self):

    addr = self.get_addr_operand(1)

    if self.get_segmented_mode(): self.pushl((14 if self.get_segmented_mode() else 15), self.make_segmented_pc(self.pc))
    else: self.pushw((14 if self.get_segmented_mode() else 15), self.pc)

    self.set_pc_addr(addr)

def Z5F_ddN0_0000_addr(self):

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    if self.get_segmented_mode(): self.pushl((14 if self.get_segmented_mode() else 15), self.make_segmented_pc(self.pc))
    else: self.pushw((14 if self.get_segmented_mode() else 15), self.pc)

    addr = self.addr_add(addr, self.rw(dst))

    self.set_pc_addr(addr)

def Z60_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rb(dst, self.rdmem_b("data", addr))

def Z60_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rb(dst, self.rdmem_b("data", addr))

def Z61_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.set_rw(dst, self.rdmem_w("data", addr))

def Z61_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(src))

    self.set_rw(dst, self.rdmem_w("data", addr))

def Z62_0000_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.rdmem_b("data", addr) & ~bit)

def Z62_ddN0_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.rdmem_b("data", addr) & ~bit)

def Z63_0000_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.rdmem_w("data", addr) & ~bit)

def Z63_ddN0_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.rdmem_w("data", addr) & ~bit)

def Z64_0000_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.rdmem_b("data", addr) | bit)

def Z64_ddN0_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.rdmem_b("data", addr) | bit)

def Z65_0000_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.rdmem_w("data", addr) | bit)

def Z65_ddN0_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.rdmem_w("data", addr) | bit)

def Z66_0000_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    addr = self.get_addr_operand(1)

    if self.rdmem_b("data", addr) & bit: self.clr_z()
    else: self.set_z()

def Z66_ddN0_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    if self.rdmem_b("data", addr) & bit: self.clr_z()
    else: self.set_z()

def Z67_0000_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    addr = self.get_addr_operand(1)

    if self.rdmem_w("data", addr) & bit: self.clr_z()
    else: self.set_z()

def Z67_ddN0_imm4_addr(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    if self.rdmem_w("data", addr) & bit: self.clr_z()
    else: self.set_z()

def Z68_0000_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.incb(self.rdmem_b("data", addr), i4p1))

def Z68_ddN0_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.incb(self.rdmem_b("data", addr), i4p1))

def Z69_0000_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.incw(self.rdmem_w("data", addr), i4p1))

def Z69_ddN0_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.incw(self.rdmem_w("data", addr), i4p1))

def Z6A_0000_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.decb(self.rdmem_b("data", addr), i4p1))

def Z6A_ddN0_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.decb(self.rdmem_b("data", addr), i4p1))

def Z6B_0000_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.decw(self.rdmem_w("data", addr), i4p1))

def Z6B_ddN0_imm4m1_addr(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.decw(self.rdmem_w("data", addr), i4p1))

def Z6C_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    tmp = self.rdmem_b("data", addr)

    self.wrmem_b("data", addr, self.rb(dst))

    self.set_rb(dst, tmp)

def Z6C_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    tmp = 0
    addr = self.addr_add(addr, self.rw(src))

    tmp = self.rdmem_b("data", addr)

    self.wrmem_b("data", addr, self.rb(dst))

    self.set_rb(dst, tmp)

def Z6D_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    tmp = self.rdmem_w("data", addr)

    self.wrmem_w("data", addr, self.rw(dst))

    self.set_rw(dst, tmp)

def Z6D_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    tmp = 0
    addr = self.addr_add(addr, self.rw(src))

    tmp = self.rdmem_w("data", addr)

    self.wrmem_w("data", addr, self.rw(dst))

    self.set_rw(dst, tmp)

def Z6E_0000_ssss_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.wrmem_b("data", addr, self.rb(src))

def Z6E_ddN0_ssss_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_b("data", addr, self.rb(src))

def Z6F_0000_ssss_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    addr = self.get_addr_operand(1)

    self.wrmem_w("data", addr, self.rw(src))

def Z6F_ddN0_ssss_addr(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    addr = self.addr_add(addr, self.rw(dst))

    self.wrmem_w("data", addr, self.rw(src))

def Z70_ssN0_dddd_0000_xxxx_0000_0000(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    self.set_rb(dst, self.rdbx_b(src, self.rw(idx)))

def Z71_ssN0_dddd_0000_xxxx_0000_0000(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    self.set_rw(dst, self.rdbx_w(src, self.rw(idx)))

def Z72_ddN0_ssss_0000_xxxx_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    self.wrbx_b(dst, self.rw(idx), self.rb(src))

def Z73_ddN0_ssss_0000_xxxx_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    self.wrbx_w(dst, self.rw(idx), self.rw(src))

def Z74_ssN0_dddd_0000_xxxx_0000_0000(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    index = self.rw(idx)

    if self.get_segmented_mode():

        self.set_rl(dst, self.rl(src))




    else:

        self.set_rw(dst, self.rw(src))




    self.add_to_addr_reg(dst, index)

def Z75_ssN0_dddd_0000_xxxx_0000_0000(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    self.set_rl(dst, self.rdbx_l(src, self.rw(idx)))

def Z76_0000_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    addr = self.get_raw_addr_operand(1)

    if self.get_segmented_mode():

        self.set_rl(dst, addr)




    else:

        self.set_rw(dst, addr)




def Z76_ssN0_dddd_addr(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_raw_addr_operand(1)

    temp = self.rw(src)

    if self.get_segmented_mode():

        self.set_rl(dst, addr)




    else:

        self.set_rw(dst, addr)

    self.add_to_addr_reg(dst, temp)

def Z77_ddN0_ssss_0000_xxxx_0000_0000(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    idx = (self.get_operand(1) >> 8) & 15

    self.wrbx_l(dst, self.rw(idx), self.rl(src))

def Z78_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z79_0000_0000_addr(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    addr = self.get_addr_operand(1)

    fcw = 0
    if self.get_segmented_mode():

        fcw = self.rdmem_w("data", addr + 2)

        self.set_pc_long(self.rdmem_l("data", addr + 4))




    else:

        fcw = self.rdmem_w("data", addr)

        self.set_pc(self.rdmem_w("data", (addr + 2)))




    self.change_fcw(fcw)

def Z79_ssN0_0000_addr(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    src = (self.get_operand(0) >> 4) & 15

    addr = self.get_addr_operand(1)

    fcw = 0
    addr = self.addr_add(addr, self.rw(src))

    if self.get_segmented_mode():

        fcw = self.rdmem_w("data", addr + 2)

        self.set_pc_long(self.rdmem_l("data", addr + 4))




    else:

        fcw = self.rdmem_w("data", addr)

        self.pc = self.rdmem_w("data", (addr + 2))





    self.change_fcw(fcw)

def Z7A_0000_0000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    self.halt = True

    if self.icount > 0: self.icount = 0

def Z7B_0000_0000(self):

    tag, fcw

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    tag = self.popw((14 if self.get_segmented_mode() else 15))

    fcw = self.popw((14 if self.get_segmented_mode() else 15))

    if self.get_segmented_mode(): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))
    else: self.pc    = self.popw((14 if self.get_segmented_mode() else 15))

    self.change_fcw(fcw)


def Z7B_0000_1000(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return


def Z7B_0000_1001(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return


def Z7B_0000_1010(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    # MBIT: set S when MI is asserted. The C900 ties MI asserted
    # [S: Pleban's emulator; native core 3e semantics]. The original
    # mechanical port left this handler as a bare privilege check.
    self.set_s()

def Z7B_dddd_1101(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    # MREQ rd: request the shared resource, wait for MI. The C900
    # ties MI asserted and the grant is immediate, so the granted
    # path sets S and Z [S: Pleban's emulator; native core 3e
    # semantics]. The original mechanical port carried unbound
    # m_mi / m_mo_out names (NameError in system mode); the MO pin
    # is not modelled by this reference port, so only the flag
    # effects are reproduced.
    self.set_z()
    self.set_s()



def Z7C_0000_00ii(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    imm2 = (self.get_operand(0) >> 0) & 3

    fcw = self.fcw

    fcw &= (imm2 << 11) | 0xe7ff

    self.change_fcw(fcw)

def Z7C_0000_01ii(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    imm2 = (self.get_operand(0) >> 0) & 3

    fcw = self.fcw

    fcw |= ((~imm2) << 11) & 0x1800

    self.change_fcw(fcw)

def Z7D_dddd_0ccc(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    imm3 = (self.get_operand(0) >> 0) & 7

    dst = (self.get_operand(0) >> 4) & 15

    _sw = imm3

    if _sw == 2:
        self.set_rw(dst, self.fcw)



    if _sw == 3:
        self.set_rw(dst, m_refresh)



    if _sw == 4:

        self.set_rw(dst, self.psapseg)



    if _sw == 5:
        self.set_rw(dst, self.psapoff & 0xff00)



    if _sw == 6:
        self.set_rw(dst, self.nspseg)



    if _sw == 7:
        self.set_rw(dst, self.nspoff)







def Z7D_ssss_1ccc(self):

    if not (self.fcw & F_S_N): self.irq_req |= Z8000_TRAP; return

    imm3 = (self.get_operand(0) >> 0) & 7

    src = (self.get_operand(0) >> 4) & 15

    _sw = imm3

    if _sw == 2:


            fcw = 0
            fcw = self.rw(src)

            self.change_fcw(fcw)






    if _sw == 3:
        m_refresh = self.rw(src)



    if _sw == 4:
        self.psapseg = self.rw(src)



    if _sw == 5:
        self.psapoff &= ~0xff00

        self.psapoff |= self.rw(src) & 0xff00



    if _sw == 6:
        self.nspseg = self.rw(src)



    if _sw == 7:
        self.nspoff = self.rw(src)







def Z7E_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z7F_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    self.irq_req |= Z8000_SYSCALL



def Z80_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.addb(self.rb(dst), self.rb(src)))

def Z81_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.addw(self.rw(dst), self.rw(src)))

def Z82_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.subb(self.rb(dst), self.rb(src)))

def Z83_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.subw(self.rw(dst), self.rw(src)))

def Z84_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.orb(self.rb(dst), self.rb(src)))

def Z85_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.orw(self.rw(dst), self.rw(src)))

def Z86_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.andb(self.rb(dst), self.rb(src)))

def Z87_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.andw(self.rw(dst), self.rw(src)))

def Z88_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.xorb(self.rb(dst), self.rb(src)))

def Z89_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.xorw(self.rw(dst), self.rw(src)))

def Z8A_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.cpb(self.rb(dst), self.rb(src))

def Z8B_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.cpw(self.rw(dst), self.rw(src))

def Z8C_dddd_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.comb(self.rb(dst)))

def Z8C_dddd_0010(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.negb(self.rb(dst)))

def Z8C_dddd_0100(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.testb(self.rb(dst))

def Z8C_dddd_0110(self):

    dst = (self.get_operand(0) >> 4) & 15

    if self.rb(dst) & S08: self.set_s()
    else: self.clr_s()

    self.set_rb(dst, 0xff)

def Z8C_dddd_0001(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.fcw & 0xfc)

def Z8C_dddd_1000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, 0)

def Z8C_dddd_1001(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.fcw &= ~0x00fc

    self.fcw |= (self.rb(dst) & 0xfc)

def Z8D_0000_0111(self):
    pass

def Z8D_dddd_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.comw(self.rw(dst)))

def Z8D_dddd_0010(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.negw(self.rw(dst)))

def Z8D_dddd_0100(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.testw(self.rw(dst))

def Z8D_dddd_0110(self):

    dst = (self.get_operand(0) >> 4) & 15

    if self.rw(dst) & S16: self.set_s()
    else: self.clr_s()

    self.set_rw(dst, 0xffff)

def Z8D_dddd_1000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, 0)

def Z8D_imm4_0001(self):

    self.fcw |= self.op[0] & 0x00f0

def Z8D_imm4_0011(self):

    self.fcw &= ~(self.op[0] & 0x00f0)

def Z8D_imm4_0101(self):

    self.fcw ^= (self.op[0] & 0x00f0)

    self.fcw ^= F_H

def Z8E_imm8(self):

    if not (self.fcw & F_EPU): self.irq_req |= Z8000_EPU; return

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z8F_imm8(self):

    if not (self.fcw & F_EPU): self.irq_req |= Z8000_EPU; return

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z90_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.cpl(self.rl(dst), self.rl(src))

def Z91_ddN0_ssss(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.pushl(dst, self.rl(src))

def Z92_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.subl(self.rl(dst), self.rl(src)))

def Z93_ddN0_ssss(self):

    src = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15

    self.pushw(dst, self.rw(src))

def Z94_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.rl(src))

def Z95_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.popl(src))

def Z96_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.addl(self.rl(dst), self.rl(src)))

def Z97_ssN0_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.popw(src))

def Z98_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rq(dst, self.multl(self.rq(dst), self.rl(src)))

def Z99_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.multw(self.rl(dst), self.rw(src)))

def Z9A_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rq(dst, self.divl(self.rq(dst), self.rl(src)))

def Z9B_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rl(dst, self.divw(self.rl(dst), self.rw(src)))

def Z9C_dddd_1000(self):

    dst = (self.get_operand(0) >> 4) & 15

    self.clr_zs()

    if not self.rl(dst): self.set_z()
    elif self.rl(dst) & S32: self.set_s()

def Z9D_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def Z9E_0000_cccc(self):

    cc = (self.get_operand(0) >> 0) & 15

    if self.get_segmented_mode():

        _sw = cc

        if _sw == 0:
            if self.cc(0): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 1:
            if self.cc(1): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 2:
            if self.cc(2): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 3:
            if self.cc(3): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 4:
            if self.cc(4): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 5:
            if self.cc(5): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 6:
            if self.cc(6): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 7:
            if self.cc(7): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 8:
            if self.cc(8): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 9:
            if self.cc(9): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 10:
            if self.cc(10): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 11:
            if self.cc(11): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 12:
            if self.cc(12): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 13:
            if self.cc(13): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 14:
            if self.cc(14): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))


        if _sw == 15:
            if self.cc(15): self.set_pc_long(self.popl((14 if self.get_segmented_mode() else 15)))








    else:

        _sw = cc

        if _sw == 0:
            if self.cc(0): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 1:
            if self.cc(1): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 2:
            if self.cc(2): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 3:
            if self.cc(3): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 4:
            if self.cc(4): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 5:
            if self.cc(5): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 6:
            if self.cc(6): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 7:
            if self.cc(7): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 8:
            if self.cc(8): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 9:
            if self.cc(9): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 10:
            if self.cc(10): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 11:
            if self.cc(11): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 12:
            if self.cc(12): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 13:
            if self.cc(13): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 14:
            if self.cc(14): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))


        if _sw == 15:
            if self.cc(15): self.set_pc(self.popw((14 if self.get_segmented_mode() else 15)))








def Z9F_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass







def ZA0_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.rb(src))

def ZA1_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.rw(src))

def ZA2_dddd_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.rb(dst) & ~bit)

def ZA3_dddd_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.rw(dst) & ~bit)

def ZA4_dddd_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.rb(dst) | bit)

def ZA5_dddd_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.rw(dst) | bit)

def ZA6_dddd_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    if self.rb(dst) & bit: self.clr_z()
    else: self.set_z()

def ZA7_dddd_imm4(self):

    bit = 1 << (self.get_operand(0) & 15)

    dst = (self.get_operand(0) >> 4) & 15

    if self.rw(dst) & bit: self.clr_z()
    else: self.set_z()

def ZA8_dddd_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.incb(self.rb(dst), i4p1))

def ZA9_dddd_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.incw(self.rw(dst), i4p1))

def ZAA_dddd_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.decb(self.rb(dst), i4p1))

def ZAB_dddd_imm4m1(self):

    i4p1 = ((self.get_operand(0) >> 0) & 15) + 1

    dst = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.decw(self.rw(dst), i4p1))

def ZAC_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    tmp = self.rb(src)

    self.set_rb(src, self.rb(dst))

    self.set_rb(dst, tmp)

def ZAD_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    tmp = self.rw(src)

    self.set_rw(src, self.rw(dst))

    self.set_rw(dst, tmp)

def ZAE_dddd_cccc(self):

    cc = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15


    cond = False

    _sw = cc

    if _sw == 0:
        cond = self.cc(0)


    if _sw == 1:
        cond = self.cc(1)


    if _sw == 2:
        cond = self.cc(2)


    if _sw == 3:
        cond = self.cc(3)


    if _sw == 4:
        cond = self.cc(4)


    if _sw == 5:
        cond = self.cc(5)


    if _sw == 6:
        cond = self.cc(6)


    if _sw == 7:
        cond = self.cc(7)


    if _sw == 8:
        cond = self.cc(8)


    if _sw == 9:
        cond = self.cc(9)


    if _sw == 10:
        cond = self.cc(10)


    if _sw == 11:
        cond = self.cc(11)


    if _sw == 12:
        cond = self.cc(12)


    if _sw == 13:
        cond = self.cc(13)


    if _sw == 14:
        cond = self.cc(14)


    if _sw == 15:
        cond = self.cc(15)





    if cond: self.set_rb(dst, self.rb(dst) | 1)

def ZAF_dddd_cccc(self):

    cc = (self.get_operand(0) >> 0) & 15

    dst = (self.get_operand(0) >> 4) & 15


    cond = False

    _sw = cc

    if _sw == 0:
        cond = self.cc(0)


    if _sw == 1:
        cond = self.cc(1)


    if _sw == 2:
        cond = self.cc(2)


    if _sw == 3:
        cond = self.cc(3)


    if _sw == 4:
        cond = self.cc(4)


    if _sw == 5:
        cond = self.cc(5)


    if _sw == 6:
        cond = self.cc(6)


    if _sw == 7:
        cond = self.cc(7)


    if _sw == 8:
        cond = self.cc(8)


    if _sw == 9:
        cond = self.cc(9)


    if _sw == 10:
        cond = self.cc(10)


    if _sw == 11:
        cond = self.cc(11)


    if _sw == 12:
        cond = self.cc(12)


    if _sw == 13:
        cond = self.cc(13)


    if _sw == 14:
        cond = self.cc(14)


    if _sw == 15:
        cond = self.cc(15)





    if cond: self.set_rw(dst, self.rw(dst) | 1)

def ZB0_dddd_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    result = self.rb(dst)

    subtract = self.fcw & F_DA

    lowfix = (self.fcw & F_H)  or  ((result & 0x0f) > 0x09)

    if lowfix: result = (result - 0x06) if subtract else (result + 0x06)

    highfix = (self.fcw & F_C)  or  (((result >> 4) & 0x0f) > 0x09)

    if highfix: result = (result - 0x60) if subtract else (result + 0x60)

    self.clr_czs()

    self.chk_xxxb_zs(result)

    if highfix: self.set_c()

    self.set_rb(dst, result)

def ZB1_dddd_0000(self):
    # MAME: RW(dst) = (int16_t)(int8_t)RW(dst)
    dst = (self.get_operand(0) >> 4) & 15
    v = self.rw(dst) & 0xFF
    if v & 0x80: v |= 0xFF00
    self.set_rw(dst, v)

def ZB1_dddd_0111(self):
    # MAME: RQ(dst) = (int64_t)(int32_t)RQ(dst)
    dst = (self.get_operand(0) >> 4) & 15
    v = self.rq(dst) & 0xFFFFFFFF
    if v & 0x80000000: v |= 0xFFFFFFFF00000000
    self.set_rq(dst, v)

def ZB1_dddd_1010(self):
    # MAME: RL(dst) = (int32_t)(int16_t)RL(dst) (sign-extend the LOW word)
    dst = (self.get_operand(0) >> 4) & 15
    v = self.rl(dst)
    if v & 0x8000: v = 0xFFFF0000 | (v & 0xFFFF)
    else: v = v & 0xFFFF
    self.set_rl(dst, v)

def ZB2_dddd_0001_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm8 = self.get_operand(1) & 0xff

    if imm8 & S08: self.set_rb(dst, self.srlb(self.rb(dst), -imm8))
    else: self.set_rb(dst, self.sllb(self.rb(dst), imm8))

def ZB2_dddd_0011_0000_ssss_0000_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    self.set_rb(dst, self.sdlb(self.rb(dst), self.rw(src)))

def ZB2_dddd_00I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rb(dst, self.rlb(self.rb(dst), imm1))

def ZB2_dddd_01I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rb(dst, self.rrb(self.rb(dst), imm1))

def ZB2_dddd_1001_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm8 = self.get_operand(1) & 0xff

    if imm8 & S08: self.set_rb(dst, self.srab(self.rb(dst), -imm8))
    else: self.set_rb(dst, self.slab(self.rb(dst), imm8))

def ZB2_dddd_1011_0000_ssss_0000_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    self.set_rb(dst, self.sdab(self.rb(dst),  self.rw(src)))

def ZB2_dddd_10I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rb(dst, self.rlcb(self.rb(dst), imm1))

def ZB2_dddd_11I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rb(dst, self.rrcb(self.rb(dst), imm1))

def ZB3_dddd_0001_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    if imm16 & S16: self.set_rw(dst, self.srlw(self.rw(dst), -imm16))
    else: self.set_rw(dst, self.sllw(self.rw(dst), imm16))

def ZB3_dddd_0011_0000_ssss_0000_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    self.set_rw(dst, self.sdlw(self.rw(dst), self.rw(src)))

def ZB3_dddd_00I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rw(dst, self.rlw(self.rw(dst), imm1))

def ZB3_dddd_0101_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    if imm16 & S16: self.set_rl(dst, self.srll(self.rl(dst), -imm16))
    else: self.set_rl(dst, self.slll(self.rl(dst), imm16))

def ZB3_dddd_0111_0000_ssss_0000_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    self.set_rl(dst, self.sdll(self.rl(dst), self.rw(src)))

def ZB3_dddd_01I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rw(dst, self.rrw(self.rw(dst), imm1))

def ZB3_dddd_1001_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    if imm16 & S16: self.set_rw(dst, self.sraw(self.rw(dst), -imm16))
    else: self.set_rw(dst, self.slaw(self.rw(dst), imm16))

def ZB3_dddd_1011_0000_ssss_0000_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    self.set_rw(dst, self.sdaw(self.rw(dst), self.rw(src)))

def ZB3_dddd_10I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rw(dst, self.rlcw(self.rw(dst), imm1))

def ZB3_dddd_1101_imm8(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm16 = self.get_operand(1)

    if imm16 & S16: self.set_rl(dst, self.sral(self.rl(dst), -imm16))
    else: self.set_rl(dst, self.slal(self.rl(dst), imm16))

def ZB3_dddd_1111_0000_ssss_0000_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 8) & 15

    self.set_rl(dst, self.sdal(self.rl(dst), self.rw(src)))

def ZB3_dddd_11I0(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm1 = (self.get_operand(0) >> 0) & 2

    self.set_rw(dst, self.rrcw(self.rw(dst), imm1))

def ZB4_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.adcb(self.rb(dst), self.rb(src)))

def ZB5_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.adcw(self.rw(dst), self.rw(src)))

def ZB6_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rb(dst, self.sbcb(self.rb(dst), self.rb(src)))

def ZB7_ssss_dddd(self):

    dst = (self.get_operand(0) >> 0) & 15

    src = (self.get_operand(0) >> 4) & 15

    self.set_rw(dst, self.sbcw(self.rw(dst), self.rw(src)))

def ZB8_ddN0_0010_0000_rrrr_ssN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    xlt = self.rdbx_b(src, self.rdir_b(dst))

    if xlt: self.clr_z()
    else: self.set_z()

    self.set_rb(1, xlt)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZB8_ddN0_0110_0000_rrrr_ssN0_1110(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    xlt = self.rdbx_b(src, self.rdir_b(dst))

    if xlt: self.clr_z()
    else: self.set_z()

    self.set_rb(1, xlt)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):

        self.clr_v()

        if not xlt: self.pc -= 4




    else: self.set_v()

def ZB8_ddN0_1010_0000_rrrr_ssN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    xlt = self.rdbx_b(src, self.rdir_b(dst))

    if xlt: self.clr_z()
    else: self.set_z()

    sub_from_addr_reg(dst, 1)

    self.set_rb(1, xlt)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZB8_ddN0_1110_0000_rrrr_ssN0_1110(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    xlt = self.rdbx_b(src, self.rdir_b(dst))

    if xlt: self.clr_z()
    else: self.set_z()

    self.set_rb(1, xlt)

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):

        self.clr_v()

        if not xlt: self.pc -= 4




    else: self.set_v()

def ZB8_ddN0_0000_0000_rrrr_ssN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15


    dstaddr = self.addr_from_reg(dst)

    xlt = self.rdbx_b(src, self.rdmem_b("data", dstaddr))

    self.set_rb(1, xlt)

    self.wrmem_b("data", self.addr_from_reg(dst), xlt)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZB8_ddN0_0100_0000_rrrr_ssN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15


    dstaddr = self.addr_from_reg(dst)

    xlt = self.rdbx_b(src, self.rdmem_b("data", dstaddr))

    self.set_rb(1, xlt)

    self.wrmem_b("data", self.addr_from_reg(dst), xlt)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.pc -= 4


    else: self.set_v()

def ZB8_ddN0_1000_0000_rrrr_ssN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15


    dstaddr = self.addr_from_reg(dst)

    xlt = self.rdbx_b(src, self.rdmem_b("data", dstaddr))

    self.set_rb(1, xlt)

    self.wrmem_b("data", self.addr_from_reg(dst), xlt)

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZB8_ddN0_1100_0000_rrrr_ssN0_0000(self):

    dst = (self.get_operand(0) >> 4) & 15

    src = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15


    dstaddr = self.addr_from_reg(dst)

    xlt = self.rdbx_b(src, self.rdmem_b("data", dstaddr))

    self.set_rb(1, xlt)

    self.wrmem_b("data", self.addr_from_reg(dst), xlt)

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.pc -= 4


    else: self.set_v()

def ZB9_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass









def ZBA_ssN0_0000_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rb(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBA_ssN0_0001_0000_rrrr_ddN0_x000(self):

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_b(dst, self.rdir_b(src))

    self.add_to_addr_reg(src, 1)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def ZBA_ssN0_0010_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rdir_b(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 1)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBA_ssN0_0100_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rb(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBA_ssN0_0110_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rdir_b(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 1)

    self.add_to_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBA_ssN0_1000_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rb(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBA_ssN0_1001_0000_rrrr_ddN0_x000(self):

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_b(dst, self.rdir_b(src))

    sub_from_addr_reg(src, 1)

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def ZBA_ssN0_1010_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rdir_b(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 1)

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBA_ssN0_1100_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rb(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBA_ssN0_1110_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpb(self.rdir_b(dst), self.rdir_b(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 1)

    sub_from_addr_reg(dst, 1)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBB_ssN0_0000_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rw(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBB_ssN0_0001_0000_rrrr_ddN0_x000(self):

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_w(dst, self.rdir_w(src))

    self.add_to_addr_reg(src, 2)

    self.add_to_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def ZBB_ssN0_0010_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rdir_w(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 2)

    self.add_to_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBB_ssN0_0100_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rw(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBB_ssN0_0110_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rdir_w(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    self.add_to_addr_reg(src, 2)

    self.add_to_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBB_ssN0_1000_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rw(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBB_ssN0_1001_0000_rrrr_ddN0_x000(self):

    src = (self.get_operand(0) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    self.wr_ir_w(dst, self.rdir_w(src))

    sub_from_addr_reg(src, 2)

    sub_from_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        self.clr_z()
        if cc == 0: self.pc -= 4


    else:
        self.set_v()
        self.set_z()



def ZBB_ssN0_1010_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rdir_w(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 2)

    sub_from_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt): self.clr_v()
    else: self.set_v()

def ZBB_ssN0_1100_0000_rrrr_dddd_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rw(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBB_ssN0_1110_0000_rrrr_ddN0_cccc(self):

    src = (self.get_operand(0) >> 4) & 15

    cc = (self.get_operand(1) >> 0) & 15

    dst = (self.get_operand(1) >> 4) & 15

    cnt = (self.get_operand(1) >> 8) & 15

    self.cpw(self.rdir_w(dst), self.rdir_w(src))

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_z()
    else: self.clr_z()


    if _sw == 1:
        if self.cc(1): self.set_z()
    else: self.clr_z()


    if _sw == 2:
        if self.cc(2): self.set_z()
    else: self.clr_z()


    if _sw == 3:
        if self.cc(3): self.set_z()
    else: self.clr_z()


    if _sw == 4:
        if self.cc(4): self.set_z()
    else: self.clr_z()


    if _sw == 5:
        if self.cc(5): self.set_z()
    else: self.clr_z()


    if _sw == 6:
        if self.cc(6): self.set_z()
    else: self.clr_z()


    if _sw == 7:
        if self.cc(7): self.set_z()
    else: self.clr_z()


    if _sw == 8:
        if self.cc(8): self.set_z()
    else: self.clr_z()


    if _sw == 9:
        if self.cc(9): self.set_z()
    else: self.clr_z()


    if _sw == 10:
        if self.cc(10): self.set_z()
    else: self.clr_z()


    if _sw == 11:
        if self.cc(11): self.set_z()
    else: self.clr_z()


    if _sw == 12:
        if self.cc(12): self.set_z()
    else: self.clr_z()


    if _sw == 13:
        if self.cc(13): self.set_z()
    else: self.clr_z()


    if _sw == 14:
        if self.cc(14): self.set_z()
    else: self.clr_z()


    if _sw == 15:
        if self.cc(15): self.set_z()
    else: self.clr_z()





    sub_from_addr_reg(src, 2)

    sub_from_addr_reg(dst, 2)

    self.set_rw(cnt, self.rw(cnt) - 1)
    if self.rw(cnt):
        self.clr_v()
        if not (self.fcw & F_Z): self.pc -= 4


    else: self.set_v()

def ZBC_aaaa_bbbb(self):

    b = self.op[0] & 15

    a = (self.op[0] >> 4) & 15

    tmp = self.rb(a)

    self.set_rb(a, (self.rb(a) >> 4) | (self.rb(b) << 4))

    self.set_rb(b, (self.rb(b) & 0xf0) | (tmp & 0x0f))

    self.clr_zs()

    if not self.rb(b): self.set_z()
    elif self.rb(b) & S08: self.set_s()

def ZBD_dddd_imm4(self):

    dst = (self.get_operand(0) >> 4) & 15

    imm4 = (self.get_operand(0) >> 0) & 15

    self.set_rw(dst, imm4)

def ZBE_aaaa_bbbb(self):

    b = self.op[0] & 15

    a = (self.op[0] >> 4) & 15

    tmp = self.rb(a)

    self.set_rb(a, (self.rb(a) << 4) | (self.rb(b) & 0x0f))

    self.set_rb(b, (self.rb(b) & 0xf0) | (tmp >> 4))

    self.clr_zs()

    if not self.rb(b): self.set_z()
    elif self.rb(b) & S08: self.set_s()

def ZBF_imm8(self):

    imm8 = self.get_operand(0) & 0xff


    if self.fcw & F_EPU:
        pass









def Z20_0000_dddd_imm8(self):

    dst = (self.get_operand(0) >> 0) & 15

    imm8 = self.get_operand(1) & 0xff

    self.set_rb(dst, imm8)

def ZC_dddd_imm8(self):

    dst = (self.get_operand(0) >> 8) & 15

    imm8 = self.get_operand(0) & 0xff

    self.set_rb(dst, imm8)

def ZD_dsp12(self):

    dsp12 = self.op[0] & 0xfff

    if self.get_segmented_mode(): self.pushl((14 if self.get_segmented_mode() else 15), self.make_segmented_pc(self.pc))
    else: self.pushw((14 if self.get_segmented_mode() else 15), self.pc)

    dsp12 = (4096 - 2 * (dsp12 & 2047)) if (dsp12 & 2048) else (-2 * (dsp12 & 2047))

    self.set_pc(self.addr_add(self.pc, dsp12))

def ZE_cccc_dsp8(self):

    dsp8 = self.get_operand(0) & 0xFF
    dsp8 = dsp8 if dsp8 < 128 else dsp8 - 256

    cc = (self.get_operand(0) >> 8) & 15

    _sw = cc

    if _sw == 0:
        if self.cc(0): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 1:
        if self.cc(1): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 2:
        if self.cc(2): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 3:
        if self.cc(3): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 4:
        if self.cc(4): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 5:
        if self.cc(5): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 6:
        if self.cc(6): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 7:
        if self.cc(7): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 8:
        if self.cc(8): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 9:
        if self.cc(9): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 10:
        if self.cc(10): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 11:
        if self.cc(11): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 12:
        if self.cc(12): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 13:
        if self.cc(13): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 14:
        if self.cc(14): self.set_pc(self.addr_add(self.pc, dsp8 * 2))


    if _sw == 15:
        if self.cc(15): self.set_pc(self.addr_add(self.pc, dsp8 * 2))





def ZF_dddd_0dsp7(self):

    dst = (self.get_operand(0) >> 8) & 15

    dsp7 = self.get_operand(0) & 127

    self.set_rb(dst, self.rb(dst) - 1)

    if self.rb(dst):

        self.set_pc(self.addr_sub(self.pc, 2 * dsp7))




def ZF_dddd_1dsp7(self):

    dst = (self.get_operand(0) >> 8) & 15

    dsp7 = self.get_operand(0) & 127

    self.set_rw(dst, self.rw(dst) - 1)

    if self.rw(dst):

        self.set_pc(self.addr_sub(self.pc, 2 * dsp7))
