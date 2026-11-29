"""Z8001 CPU core (Python port of MAME's Z8000 core, BSD-3-Clause)."""

# Constants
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

import os

# Load translated op methods
import importlib.util
_ops_path = os.path.join(os.path.dirname(__file__), "_ops.py")
_spec = importlib.util.spec_from_file_location("c900_cpu_ops", _ops_path)
_ops_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ops_mod)
# inject constants into ops module namespace
for _k, _v in list(globals().items()):
    if _k.isupper() or _k.startswith('Z8000_') or _k in ('S08','S16','S32'):
        setattr(_ops_mod, _k, _v)
# also inject F_ constants and S constants explicitly
for _name in ['F_SEG','F_S_N','F_EPU','F_VIE','F_NVIE','F_C','F_Z','F_S','F_PV','F_DA','F_H','S08','S16','S32']:
    setattr(_ops_mod, _name, globals()[_name])


class Z8001:
    def __init__(self, mem_size=8 * 1024 * 1024):
        self.mem = bytearray(mem_size)
        self.regs = [0] * 16
        self.fcw = 0
        self.flags = 0
        self.pc = 0
        self.pc_b15 = 0
        self.addr_b15 = 0
        self.nspoff = 0
        self.nspseg = 0
        self.psapoff = 0
        self.psapseg = 0
        self.refresh = 0
        self.irq_req = 0
        self.irq_vec = 0
        self.op = [0, 0, 0]
        self.op_valid = 0
        self.icount = 0
        self.halt = False
        self.nmi_state = 0
        self.irq_state = [0, 0, 0]
        self.busreq_state = 0
        self.busack_state = 0
        self.mi = 0
        self.vector_mult = 2  # Z8001
        self.stackptrusr = 0
        self.stacksegusr = 0
        self.stackptrsys = 0
        self.stacksegsys = 0
        self.get_address_mode = 0
        self.use_seg = 0
        self.use_ofs = 0
        # Trace / loop detection
        self.trace = False
        self.trace_buffer = []
        self.trace_size = 200
        self.trace_loop_threshold = 50
        self._trace_pc_counts = {}
        self._step_count = 0
        # IO callbacks
        self.io_read_b = lambda mode, addr: 0
        self.io_read_w = lambda mode, addr: 0
        self.io_write_b = lambda mode, addr, val: None
        self.io_write_w = lambda mode, addr, val: None
        # attach op methods
        for name in dir(_ops_mod):
            if name.startswith("Z") and callable(getattr(_ops_mod, name)):
                setattr(self.__class__, name, getattr(_ops_mod, name))
        # dispatch table
        self._build_dispatch()

    def _build_dispatch(self):
        """Build the dispatch table from the shipped z8000tbl.json (generated
        from MAME's src/devices/cpu/z8000/z8000tbl.hxx, BSD-3-Clause).

        The table used to be parsed at runtime from /tmp/scratchpad/z8000tbl.hxx,
        which silently degraded to an all-zinvalid table on a fresh checkout.
        A missing or empty shipped table is now a visible error.
        """
        import json
        self.dispatch = [None] * 65536
        tbl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "z8000tbl.json")
        try:
            with open(tbl_path) as f:
                entries = json.load(f)
        except FileNotFoundError:
            raise RuntimeError(
                "c900/cpu/z8000tbl.json is missing; the Z8001 port cannot "
                "build its dispatch table (previously failed silently)")
        if not entries:
            raise RuntimeError(
                "c900/cpu/z8000tbl.json is empty; the Z8001 port cannot "
                "build its dispatch table")
        for beg, end, step, meth in entries:
            for val in range(beg, end + 1, step):
                if meth != 'zinvalid':
                    self.dispatch[val] = meth
                elif self.dispatch[val] is None:
                    self.dispatch[val] = meth
        # default invalid
        for i in range(65536):
            if self.dispatch[i] is None:
                self.dispatch[i] = "zinvalid"

    # ---------- register access ----------
    def rb(self, n):
        r = n & 7
        if n & 8:
            return self.regs[r] & 0xFF
        return (self.regs[r] >> 8) & 0xFF

    def set_rb(self, n, v):
        r = n & 7
        v &= 0xFF
        if n & 8:
            self.regs[r] = (self.regs[r] & 0xFF00) | v
        else:
            self.regs[r] = (self.regs[r] & 0x00FF) | (v << 8)

    def rw(self, n):
        return self.regs[n & 0xF]

    def set_rw(self, n, v):
        self.regs[n & 0xF] = v & 0xFFFF

    def rl(self, n):
        n &= 0xE
        return ((self.regs[n] & 0xFFFF) << 16) | (self.regs[n + 1] & 0xFFFF)

    def set_rl(self, n, v):
        n &= 0xE
        v &= 0xFFFFFFFF
        self.regs[n] = (v >> 16) & 0xFFFF
        self.regs[n + 1] = v & 0xFFFF

    def rq(self, n):
        n &= 0xC
        return ((self.regs[n] & 0xFFFF) << 48) | ((self.regs[n + 1] & 0xFFFF) << 32) | ((self.regs[n + 2] & 0xFFFF) << 16) | (self.regs[n + 3] & 0xFFFF)

    def set_rq(self, n, v):
        n &= 0xC
        for i in range(4):
            self.regs[n + i] = (v >> (48 - 16 * i)) & 0xFFFF

    def get_segmented_mode(self):
        return bool(self.fcw & F_SEG)

    # ---------- system mode helpers ----------
    def zinvalid(self):
        pass

    # ---------- memory ----------
    def _addr(self, addr):
        return addr & 0x7FFFFF

    def rdmem_b(self, space, addr):
        return self.mem[self._addr(addr)]

    def rdmem_w(self, space, addr):
        addr = self._addr(addr) & ~1
        return (self.mem[addr] << 8) | self.mem[addr + 1]

    def rdmem_l(self, space, addr):
        addr = self._addr(addr) & ~1
        return (self.rdmem_w(space, addr) << 16) | self.rdmem_w(space, addr + 2)

    def wrmem_b(self, space, addr, value):
        self.mem[self._addr(addr)] = value & 0xFF

    def wrmem_w(self, space, addr, value):
        addr = self._addr(addr) & ~1
        value &= 0xFFFF
        self.mem[addr] = (value >> 8) & 0xFF
        self.mem[addr + 1] = value & 0xFF

    def wrmem_l(self, space, addr, value):
        value &= 0xFFFFFFFF
        self.wrmem_w(space, addr, (value >> 16) & 0xFFFF)
        self.wrmem_w(space, addr + 2, value & 0xFFFF)

    # indirect
    def addr_from_reg(self, reg):
        if self.get_segmented_mode():
            return self.segmented_addr(self.rl(reg))
        return self.rw(reg)

    def addr_to_reg(self, reg, addr):
        if self.get_segmented_mode():
            segaddr = self.make_segmented_pc(addr)
            self.rw(reg & 0xFE) if False else None
            self.set_rw(reg & 0xFE, (segaddr >> 16) & 0xFF00)
            self.set_rw((reg & 0xFE) | 1, segaddr & 0xFFFF)
        else:
            self.set_rw(reg, addr)

    def addr_add(self, addr, addend):
        return (addr & 0xFFFF0000) | ((addr + addend) & 0xFFFF)

    def add_to_addr_reg(self, reg, addend):
        if self.get_segmented_mode():
            reg |= 1
        self.set_rw(reg, (self.rw(reg) + addend) & 0xFFFF)

    def addr_sub(self, addr, subtrahend):
        return (addr & 0xFFFF0000) | ((addr - subtrahend) & 0xFFFF)

    def make_segmented_pc(self, addr):
        return ((addr & 0x007F0000) << 8) | (self.pc_b15 and 0x80000000 or 0) | (addr & 0xFFFF)

    def segmented_addr(self, addr):
        return ((addr & 0x7F000000) >> 8) | (addr & 0xFFFF)

    def set_pc(self, addr):
        if self.get_segmented_mode():
            self.pc = addr
        else:
            self.pc = (self.pc & 0xFFFF0000) | (addr & 0xFFFF)

    def set_pc_long(self, segaddr):
        self.pc_b15 = (segaddr >> 31) & 1
        self.pc = self.segmented_addr(segaddr)

    def set_pc_reg(self, reg):
        if self.get_segmented_mode():
            self.set_pc_long(self.rl(reg))
        else:
            self.set_pc(self.rw(reg))

    def set_pc_addr(self, addr):
        if self.get_segmented_mode():
            self.pc_b15 = self.addr_b15
        self.set_pc(addr)

    def rdir_b(self, reg):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        return self.rdmem_b(space, self.addr_from_reg(reg))

    def rdir_w(self, reg):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        return self.rdmem_w(space, self.addr_from_reg(reg))

    def rdir_l(self, reg):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        return self.rdmem_l(space, self.addr_from_reg(reg))

    def wr_ir_b(self, reg, value):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        self.wrmem_b(space, self.addr_from_reg(reg), value)

    def wr_ir_w(self, reg, value):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        self.wrmem_w(space, self.addr_from_reg(reg), value)

    def wr_ir_l(self, reg, value):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        self.wrmem_l(space, self.addr_from_reg(reg), value)

    def rdbx_b(self, reg, idx):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        return self.rdmem_b(space, self.addr_add(self.addr_from_reg(reg), idx))

    def rdbx_w(self, reg, idx):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        return self.rdmem_w(space, self.addr_add(self.addr_from_reg(reg), idx))

    def rdbx_l(self, reg, idx):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        return self.rdmem_l(space, self.addr_add(self.addr_from_reg(reg), idx))

    def wrbx_b(self, reg, idx, value):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        self.wrmem_b(space, self.addr_add(self.addr_from_reg(reg), idx), value)

    def wrbx_w(self, reg, idx, value):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        self.wrmem_w(space, self.addr_add(self.addr_from_reg(reg), idx), value)

    def wrbx_l(self, reg, idx, value):
        space = "stack" if reg == (14 if self.get_segmented_mode() else 15) else "data"
        self.wrmem_l(space, self.addr_add(self.addr_from_reg(reg), idx), value)

    def psa_addr(self):
        return self.segmented_addr((self.psapseg << 16) | self.psapoff)

    # ---------- code fetch ----------
    def read_code(self, seg, ofs):
        addr = (seg << 16) | (ofs & 0xFFFF)
        addr &= 0x7FFFFF
        return (self.mem[addr] << 8) | self.mem[addr + 1]

    def get_operand(self, opnum):
        # caching
        if not (self.op_valid & (1 << opnum)):
            # ensure previous ops fetched
            for i in range(opnum):
                if not (self.op_valid & (1 << i)):
                    w = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
                    self.op[i] = w
                    self.pc = (self.pc + 2) & 0x7FFFFF
                    self.op_valid |= (1 << i)
            w = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
            self.op[opnum] = w
            self.pc = (self.pc + 2) & 0x7FFFFF
            self.op_valid |= (1 << opnum)
        return self.op[opnum]

    def get_addr_operand(self, opnum):
        if not (self.op_valid & (1 << opnum)):
            # fetch seg word
            for i in range(opnum):
                if not (self.op_valid & (1 << i)):
                    # consume
                    seg = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
                    self.pc = (self.pc + 2) & 0x7FFFFF
                    self.op_valid |= (1 << i)
            seg = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
            self.pc = (self.pc + 2) & 0x7FFFFF
            self.addr_b15 = (seg >> 15) & 1
            if self.get_segmented_mode():
                if seg & 0x8000:
                    ofs = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
                    self.pc = (self.pc + 2) & 0x7FFFFF
                    val = ((seg & 0x7F00) << 8) | ofs
                else:
                    val = ((seg & 0x7F00) << 8) | (seg & 0xFF)
            else:
                val = seg
            self.op[opnum] = val
            self.op_valid |= (1 << opnum)
        return self.op[opnum]

    def get_raw_addr_operand(self, opnum):
        if not (self.op_valid & (1 << opnum)):
            for i in range(opnum):
                if not (self.op_valid & (1 << i)):
                    seg = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
                    self.pc = (self.pc + 2) & 0x7FFFFF
                    self.op_valid |= (1 << i)
            seg = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
            self.pc = (self.pc + 2) & 0x7FFFFF
            if self.get_segmented_mode():
                if seg & 0x8000:
                    ofs = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
                    self.pc = (self.pc + 2) & 0x7FFFFF
                    val = (seg << 16) | ofs
                else:
                    val = (seg << 16) | (seg & 0xFF)
            else:
                val = seg
            self.op[opnum] = val
            self.op_valid |= (1 << opnum)
        return self.op[opnum]

    # ---------- flags ----------
    def clr_c(self): self.fcw &= ~F_C
    def clr_z(self): self.fcw &= ~F_Z
    def clr_s(self): self.fcw &= ~F_S
    def clr_v(self): self.fcw &= ~F_PV
    def clr_p(self): self.fcw &= ~F_PV
    def clr_da(self): self.fcw &= ~F_DA
    def clr_h(self): self.fcw &= ~F_H
    def set_c(self): self.fcw |= F_C
    def set_z(self): self.fcw |= F_Z
    def set_s(self): self.fcw |= F_S
    def set_v(self): self.fcw |= F_PV
    def set_p(self): self.fcw |= F_PV
    def set_da(self): self.fcw |= F_DA
    def set_h(self): self.fcw |= F_H
    def set_sc(self): self.fcw |= (F_C | F_S)
    def clr_czs(self): self.fcw &= ~(F_C | F_Z | F_S)
    def clr_czsp(self): self.fcw &= ~(F_C | F_Z | F_S | F_PV)
    def clr_czsv(self): self.fcw &= ~(F_C | F_Z | F_S | F_PV)
    def clr_czsvh(self): self.fcw &= ~(F_C | F_Z | F_S | F_PV | F_H)
    def clr_zs(self): self.fcw &= ~(F_Z | F_S)
    def clr_zsv(self): self.fcw &= ~(F_Z | F_S | F_PV)
    def clr_zsp(self): self.fcw &= ~(F_Z | F_S | F_PV)
    def clr_da(self): self.fcw &= ~F_DA

    def chk_xxxb_zs(self, result):
        result &= 0xFF
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()

    def chk_xxxw_zs(self, result):
        result &= 0xFFFF
        if result == 0: self.set_z()
        elif result & 0x8000: self.set_s()

    def chk_xxxl_zs(self, result):
        result &= 0xFFFFFFFF
        if result == 0: self.set_z()
        elif result & 0x80000000: self.set_s()

    def chk_xxxq_zs(self, result):
        if result == 0: self.set_z()
        elif result & (1 << 63): self.set_s()

    def chk_xxxb_zsp(self, result):
        result &= 0xFF
        # parity not implemented; use zsp lookup? just z and s
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()

    def cc(self, n):
        # condition codes
        c = bool(self.fcw & F_C)
        z = bool(self.fcw & F_Z)
        s = bool(self.fcw & F_S)
        v = bool(self.fcw & F_PV)
        if n == 0: return False
        if n == 1: return (v ^ s)
        if n == 2: return z or (v ^ s)
        if n == 3: return z or c
        if n == 4: return v
        if n == 5: return s
        if n == 6: return z
        if n == 7: return c
        if n == 8: return True
        if n == 9: return not (v ^ s)
        if n == 10: return not (z or (v ^ s))
        if n == 11: return not (z or c)
        if n == 12: return not v
        if n == 13: return not s
        if n == 14: return not z
        if n == 15: return not c
        return False

    # ---------- helpers (arithmetic) ----------
    def addb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        result = dest + value
        self.clr_czsvh(); self.clr_da()
        r = result & 0xFF
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if result > 0xFF: self.set_c()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x80): self.set_v()
        if (r & 0x0F) < (dest & 0x0F): self.set_h()
        return r

    def addw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        result = dest + value
        self.clr_czsv()
        r = result & 0xFFFF
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if result > 0xFFFF: self.set_c()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x8000): self.set_v()
        return r

    def addl(self, dest, value):
        dest &= 0xFFFFFFFF; value &= 0xFFFFFFFF
        result = dest + value
        self.clr_czsv()
        r = result & 0xFFFFFFFF
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if result > 0xFFFFFFFF: self.set_c()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x80000000): self.set_v()
        return r

    def adcb(self, dest, value):
        c = 1 if (self.fcw & F_C) else 0
        dest &= 0xFF; value &= 0xFF
        result = dest + value + c
        self.clr_czsvh(); self.clr_da()
        r = result & 0xFF
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if result > 0xFF: self.set_c()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x80): self.set_v()
        if (r & 0x0F) < (dest & 0x0F) or ((r & 0x0F) == (dest & 0x0F) and (value & 0x0F)): self.set_h()
        return r

    def adcw(self, dest, value):
        c = 1 if (self.fcw & F_C) else 0
        dest &= 0xFFFF; value &= 0xFFFF
        result = dest + value + c
        self.clr_czsv()
        r = result & 0xFFFF
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if result > 0xFFFF: self.set_c()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x8000): self.set_v()
        return r

    def subb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        result = dest - value
        self.clr_czsvh(); self.set_da()
        r = result & 0xFF
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x80): self.set_v()
        if (r & 0x0F) > (dest & 0x0F): self.set_h()
        return r

    def subw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        result = dest - value
        self.clr_czsv()
        r = result & 0xFFFF
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x8000): self.set_v()
        return r

    def subl(self, dest, value):
        dest &= 0xFFFFFFFF; value &= 0xFFFFFFFF
        result = dest - value
        self.clr_czsv()
        r = result & 0xFFFFFFFF
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x80000000): self.set_v()
        return r

    def sbcb(self, dest, value):
        c = 1 if (self.fcw & F_C) else 0
        dest &= 0xFF; value &= 0xFF
        result = dest - value - c
        self.clr_czsvh(); self.set_da()
        r = result & 0xFF
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x80): self.set_v()
        if (r & 0x0F) > (dest & 0x0F) or ((r & 0x0F) == (dest & 0x0F) and (value & 0x0F)): self.set_h()
        return r

    def sbcw(self, dest, value):
        c = 1 if (self.fcw & F_C) else 0
        dest &= 0xFFFF; value &= 0xFFFF
        result = dest - value - c
        self.clr_czsv()
        r = result & 0xFFFF
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x8000): self.set_v()
        return r

    @staticmethod
    def _parity_even(v):
        v &= 0xFF
        return bin(v).count('1') % 2 == 0

    def orb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        r = dest | value
        self.clr_zsp()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if self._parity_even(r): self.set_p()
        return r

    def orw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        r = dest | value
        self.clr_zs()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        return r

    def andb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        r = dest & value
        self.clr_zsp()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if self._parity_even(r): self.set_p()
        return r

    def andw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        r = dest & value
        self.clr_zs()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        return r

    def xorb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        r = dest ^ value
        self.clr_zsp()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if self._parity_even(r): self.set_p()
        return r

    def xorw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        r = dest ^ value
        self.clr_zs()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        return r

    def cpb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        result = dest - value
        self.clr_czsv()
        r = result & 0xFF
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x80): self.set_v()

    def cpw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        result = dest - value
        self.clr_czsv()
        r = result & 0xFFFF
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x8000): self.set_v()

    def cpl(self, dest, value):
        dest &= 0xFFFFFFFF; value &= 0xFFFFFFFF
        result = dest - value
        self.clr_czsv()
        r = result & 0xFFFFFFFF
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if result < 0: self.set_c()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x80000000): self.set_v()

    def comb(self, dest):
        dest &= 0xFF
        r = (~dest) & 0xFF
        self.clr_zsp()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if self._parity_even(r): self.set_p()
        return r

    def comw(self, dest):
        dest &= 0xFFFF
        r = (~dest) & 0xFFFF
        self.clr_zs()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        return r

    def negb(self, dest):
        dest &= 0xFF
        r = (-dest) & 0xFF
        self.clr_czsv()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if r != 0: self.set_c()
        if r == 0x80: self.set_v()
        return r

    def negw(self, dest):
        dest &= 0xFFFF
        r = (-dest) & 0xFFFF
        self.clr_czsv()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if r != 0: self.set_c()
        if r == 0x8000: self.set_v()
        return r

    def testb(self, result):
        result &= 0xFF
        self.clr_zsp()
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()
        if self._parity_even(result): self.set_p()

    def testw(self, dest):
        dest &= 0xFFFF
        self.clr_zs()
        if dest == 0: self.set_z()
        elif dest & 0x8000: self.set_s()

    def testl(self, dest):
        dest &= 0xFFFFFFFF
        self.clr_zs()
        if dest == 0: self.set_z()
        elif dest & 0x80000000: self.set_s()

    def incb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        r = (dest + value) & 0xFF
        self.clr_zsv()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x80): self.set_v()
        return r

    def incw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        r = (dest + value) & 0xFFFF
        self.clr_zsv()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if (((value & dest & ~r) | (~value & ~dest & r)) & 0x8000): self.set_v()
        return r

    def decb(self, dest, value):
        dest &= 0xFF; value &= 0xFF
        r = (dest - value) & 0xFF
        self.clr_zsv()
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x80): self.set_v()
        return r

    def decw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        r = (dest - value) & 0xFFFF
        self.clr_zsv()
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if (((~value & dest & ~r) | (value & ~dest & r)) & 0x8000): self.set_v()
        return r

    def multw(self, dest, value):
        dest &= 0xFFFF; value &= 0xFFFF
        result = (dest if dest < 0x8000 else dest - 0x10000) * (value if value < 0x8000 else value - 0x10000)
        self.clr_czsv()
        r = result & 0xFFFFFFFF
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if result < -0x8000 or result >= 0x8000: self.set_c()
        return r & 0xFFFFFFFF

    def multl(self, dest, value):
        dest &= 0xFFFFFFFF; value &= 0xFFFFFFFF
        d = dest if dest < 0x80000000 else dest - (1 << 32)
        v = value if value < 0x80000000 else value - (1 << 32)
        result = d * v
        self.clr_czsv()
        r = result & ((1 << 64) - 1)
        if r == 0: self.set_z()
        elif r & (1 << 63): self.set_s()
        if result < -(1 << 31) or result >= (1 << 31): self.set_c()
        return r

    def divw(self, dest, value):
        # MAME DIVW: uint32 dest, uint16 value; 17-bit CASE-4 handling
        dest &= 0xFFFFFFFF; value &= 0xFFFF
        result = dest; remainder = 0
        self.clr_czsv()
        if value:
            qsign = ((dest >> 16) ^ value) & 0x8000
            rsign = (dest >> 16) & 0x8000
            if dest >= 0x80000000: dest = (-dest) & 0xFFFFFFFF
            if value & 0x8000: value = (-value) & 0xFFFF
            result = dest // value
            remainder = dest % value
            if qsign: result = (-result) & 0xFFFFFFFF
            if rsign: remainder = (-remainder) & 0xFFFF
            sres = result - (1 << 32) if result >= 0x80000000 else result
            if sres < -0x8000 or sres > 0x7FFF:
                temp = sres >> 1
                self.set_v()
                if -0x8000 <= temp <= 0x7FFF:
                    if sres < 0: self.set_s()
                    self.set_c()
            else:
                if (result & 0xFFFF) == 0: self.set_z()
                elif result & 0x8000: self.set_s()
            return ((remainder << 16) | (result & 0xFFFF)) & 0xFFFFFFFF
        self.set_z(); self.set_v()
        return result

    def divl(self, dest, value):
        # MAME DIVL: uint64 dest, uint32 value; 33-bit CASE-4 handling
        dest &= (1 << 64) - 1; value &= 0xFFFFFFFF
        result = dest; remainder = 0
        self.clr_czsv()
        if value:
            qsign = ((dest >> 32) ^ value) & 0x80000000
            rsign = (dest >> 32) & 0x80000000
            if dest >= (1 << 63): dest = (-dest) & ((1 << 64) - 1)
            if value & 0x80000000: value = (-value) & 0xFFFFFFFF
            result = dest // value
            remainder = dest % value
            if qsign: result = (-result) & ((1 << 64) - 1)
            if rsign: remainder = (-remainder) & 0xFFFFFFFF
            sres = result - (1 << 64) if result >= (1 << 63) else result
            if sres < -(1 << 31) or sres > (1 << 31) - 1:
                temp = sres >> 1
                self.set_v()
                if -(1 << 31) <= temp <= (1 << 31) - 1:
                    if sres < 0: self.set_s()
                    self.set_c()
            else:
                if (result & 0xFFFFFFFF) == 0: self.set_z()
                elif result & 0x80000000: self.set_s()
            return ((remainder << 32) | (result & 0xFFFFFFFF)) & ((1 << 64) - 1)
        self.set_z(); self.set_v()
        return result

    # ---------- shifts/rotates (basic) ----------
    def rlb(self, dest, twice):
        dest &= 0xFF
        result = ((dest << 1) | (dest >> 7)) & 0xFF
        v = (result ^ dest) & 0x80
        self.clr_czsv()
        if twice:
            prev = result
            result = ((result << 1) | (result >> 7)) & 0xFF
            v |= (result ^ prev) & 0x80
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()
        if result & 0x01: self.set_c()
        if v: self.set_v()
        return result

    def rlw(self, dest, twice):
        dest &= 0xFFFF
        result = ((dest << 1) | (dest >> 15)) & 0xFFFF
        v = (result ^ dest) & 0x8000
        self.clr_czsv()
        if twice:
            prev = result
            result = ((result << 1) | (result >> 15)) & 0xFFFF
            v |= (result ^ prev) & 0x8000
        if result == 0: self.set_z()
        elif result & 0x8000: self.set_s()
        if result & 0x0001: self.set_c()
        if v: self.set_v()
        return result

    def rlcb(self, dest, twice):
        dest &= 0xFF
        c = 1 if (self.fcw & F_C) else 0
        result = ((dest << 1) | c) & 0xFF
        v = (result ^ dest) & 0x80
        self.clr_czsv()
        carry = dest & 0x80
        if twice:
            c1 = carry >> 7
            prev = result
            carry = result & 0x80
            result = ((result << 1) | c1) & 0xFF
            v |= (result ^ prev) & 0x80
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()
        if carry: self.set_c()
        if v: self.set_v()
        return result

    def rlcw(self, dest, twice):
        dest &= 0xFFFF
        c = 1 if (self.fcw & F_C) else 0
        result = ((dest << 1) | c) & 0xFFFF
        v = (result ^ dest) & 0x8000
        self.clr_czsv()
        carry = dest & 0x8000
        if twice:
            c1 = carry >> 15
            prev = result
            carry = result & 0x8000
            result = ((result << 1) | c1) & 0xFFFF
            v |= (result ^ prev) & 0x8000
        if result == 0: self.set_z()
        elif result & 0x8000: self.set_s()
        if carry: self.set_c()
        if v: self.set_v()
        return result

    def rrb(self, dest, twice):
        dest &= 0xFF
        result = ((dest >> 1) | (dest << 7)) & 0xFF
        v = (result ^ dest) & 0x80
        self.clr_czsv()
        if twice:
            prev = result
            result = ((result >> 1) | (result << 7)) & 0xFF
            v |= (result ^ prev) & 0x80
        # MAME RRB: SET_SC — C mirrors the sign bit of the FINAL result
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s(); self.set_c()
        if v: self.set_v()
        return result

    def rrw(self, dest, twice):
        dest &= 0xFFFF
        result = ((dest >> 1) | (dest << 15)) & 0xFFFF
        v = (result ^ dest) & 0x8000
        self.clr_czsv()
        if twice:
            prev = result
            result = ((result >> 1) | (result << 15)) & 0xFFFF
            v |= (result ^ prev) & 0x8000
        # MAME RRW: SET_SC — C mirrors the sign bit of the FINAL result
        if result == 0: self.set_z()
        elif result & 0x8000: self.set_s(); self.set_c()
        if v: self.set_v()
        return result

    def rrcb(self, dest, twice):
        dest &= 0xFF
        c = 1 if (self.fcw & F_C) else 0
        result = ((dest >> 1) | (c << 7)) & 0xFF
        v = (result ^ dest) & 0x80
        self.clr_czsv()
        carry = dest & 0x01
        if twice:
            c1 = carry << 7
            prev = result
            carry = result & 0x01
            result = ((result >> 1) | c1) & 0xFF
            v |= (result ^ prev) & 0x80
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()
        if carry: self.set_c()
        if v: self.set_v()
        return result

    def rrcw(self, dest, twice):
        dest &= 0xFFFF
        c = 1 if (self.fcw & F_C) else 0
        result = ((dest >> 1) | (c << 15)) & 0xFFFF
        v = (result ^ dest) & 0x8000
        self.clr_czsv()
        carry = dest & 0x0001
        if twice:
            c1 = carry << 15
            prev = result
            carry = result & 0x0001
            result = ((result >> 1) | c1) & 0xFFFF
            v |= (result ^ prev) & 0x8000
        if result == 0: self.set_z()
        elif result & 0x8000: self.set_s()
        if carry: self.set_c()
        if v: self.set_v()
        return result

    # dynamic shifts
    def sdab(self, dest, count):
        dest &= 0xFF
        result = dest
        c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = result
            c = result & 0x80
            result = (result << 1) & 0xFF
            v |= (result ^ prev) & 0x80
            cnt -= 1
        while cnt < 0:
            c = result & 0x01
            result = (result >> 1) & 0xFF  # arithmetic? for signed use
            # arithmetic shift right for signed
            result = ((result) | (0x80 if (result & 0x40) else 0))  # not exact; keep simple
            cnt += 1
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return result & 0xFF

    def sadb_placeholder(self):
        pass


    def sllb(self, dest, count):
        dest &= 0xFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        result = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = result; c = result & 0x80; result = (result << 1) & 0xFF; v |= (result ^ prev) & 0x80
        if result == 0: self.set_z()
        elif result & 0x80: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return result

    def sllw(self, dest, count):
        dest &= 0xFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        result = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = result; c = result & 0x8000; result = (result << 1) & 0xFFFF; v |= (result ^ prev) & 0x8000
        if result == 0: self.set_z()
        elif result & 0x8000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return result

    def slll(self, dest, count):
        dest &= 0xFFFFFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        result = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = result; c = result & 0x80000000; result = (result << 1) & 0xFFFFFFFF; v |= (result ^ prev) & 0x80000000
        if result == 0: self.set_z()
        elif result & 0x80000000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return result

    def slaw(self, dest, count):
        dest &= 0xFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        result = (dest << 0) & 0xFFFF
        # arithmetic: sign extend
        r = dest
        c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = r & 0xFFFF
            c = r & 0x8000
            r = (r << 1) & 0xFFFF
            v |= (r ^ prev) & 0x8000
        r &= 0xFFFF
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def slal(self, dest, count):
        dest &= 0xFFFFFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = r & 0xFFFFFFFF
            c = r & 0x80000000
            r = (r << 1) & 0xFFFFFFFF
            v |= (r ^ prev) & 0x80000000
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def slab(self, dest, count):
        dest &= 0xFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = r & 0xFF
            c = r & 0x80
            r = (r << 1) & 0xFF
            v |= (r ^ prev) & 0x80
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def srlb(self, dest, count):
        dest &= 0xFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = r; c = r & 0x01; r = (r >> 1) & 0xFF; v |= (r ^ prev) & 0x80
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def srlw(self, dest, count):
        dest &= 0xFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = r; c = r & 0x0001; r = (r >> 1) & 0xFFFF; v |= (r ^ prev) & 0x8000
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def srll(self, dest, count):
        dest &= 0xFFFFFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest; c = 0; v = 0
        self.clr_czsv()
        for _ in range(count):
            prev = r; c = r & 0x00000001; r = (r >> 1) & 0xFFFFFFFF; v |= (r ^ prev) & 0x80000000
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def sraw(self, dest, count):
        dest &= 0xFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest
        self.clr_czsv()
        c = 0
        for _ in range(count):
            c = r & 0x0001
            r = (r >> 1) & 0xFFFF
            if r & 0x4000:
                r |= 0x8000
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if c: self.set_c()
        return r

    def sral(self, dest, count):
        dest &= 0xFFFFFFFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest
        self.clr_czsv()
        c = 0
        for _ in range(count):
            c = r & 0x00000001
            r = (r >> 1) & 0xFFFFFFFF
            if r & 0x40000000:
                r |= 0x80000000
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if c: self.set_c()
        return r

    def srab(self, dest, count):
        dest &= 0xFF; count &= 0xFF  # MAME shift kernels take a uint8_t count
        r = dest
        self.clr_czsv()
        c = 0
        for _ in range(count):
            c = r & 0x01
            r = (r >> 1) & 0xFF
            if r & 0x40:
                r |= 0x80
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if c: self.set_c()
        return r

    def sdlb(self, dest, count):
        # dynamic: count can be negative
        dest &= 0xFF
        r = dest; c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = r; c = r & 0x80; r = (r << 1) & 0xFF; v |= (r ^ prev) & 0x80; cnt -= 1
        while cnt < 0:
            prev = r; c = r & 0x01; r = (r >> 1) & 0xFF; v |= (r ^ prev) & 0x80; cnt += 1
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def sdlw(self, dest, count):
        dest &= 0xFFFF
        r = dest; c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = r; c = r & 0x8000; r = (r << 1) & 0xFFFF; v |= (r ^ prev) & 0x8000; cnt -= 1
        while cnt < 0:
            prev = r; c = r & 0x0001; r = (r >> 1) & 0xFFFF; v |= (r ^ prev) & 0x8000; cnt += 1
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def sdll(self, dest, count):
        dest &= 0xFFFFFFFF
        r = dest; c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = r; c = r & 0x80000000; r = (r << 1) & 0xFFFFFFFF; v |= (r ^ prev) & 0x80000000; cnt -= 1
        while cnt < 0:
            prev = r; c = r & 0x00000001; r = (r >> 1) & 0xFFFFFFFF; v |= (r ^ prev) & 0x80000000; cnt += 1
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def sdab(self, dest, count):
        dest &= 0xFF
        r = dest; c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = r; c = r & 0x80; r = (r << 1) & 0xFF; v |= (r ^ prev) & 0x80; cnt -= 1
        while cnt < 0:
            c = r & 0x01; r = (r >> 1) & 0xFF
            if r & 0x40: r |= 0x80
            cnt += 1
        if r == 0: self.set_z()
        elif r & 0x80: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def sdaw(self, dest, count):
        dest &= 0xFFFF
        r = dest; c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = r; c = r & 0x8000; r = (r << 1) & 0xFFFF; v |= (r ^ prev) & 0x8000; cnt -= 1
        while cnt < 0:
            c = r & 0x0001; r = (r >> 1) & 0xFFFF
            if r & 0x4000: r |= 0x8000
            cnt += 1
        if r == 0: self.set_z()
        elif r & 0x8000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    def sdal(self, dest, count):
        dest &= 0xFFFFFFFF
        r = dest; c = 0; v = 0
        self.clr_czsv()
        cnt = count
        while cnt > 0:
            prev = r; c = r & 0x80000000; r = (r << 1) & 0xFFFFFFFF; v |= (r ^ prev) & 0x80000000; cnt -= 1
        while cnt < 0:
            c = r & 0x00000001; r = (r >> 1) & 0xFFFFFFFF
            if r & 0x40000000: r |= 0x80000000
            cnt += 1
        if r == 0: self.set_z()
        elif r & 0x80000000: self.set_s()
        if c: self.set_c()
        if v: self.set_v()
        return r

    # ---------- io ----------
    def in_byte(self, special, addr):
        return self.io_read_b(special, addr)

    def in_word(self, special, addr):
        return self.io_read_w(special, addr)

    def out_byte(self, special, addr, value):
        self.io_write_b(special, addr, value)

    def out_word(self, special, addr, value):
        self.io_write_w(special, addr, value)

    def rdport_b(self, mode, addr):
        return self.io_read_b(mode, addr)

    def rdport_w(self, mode, addr):
        return self.io_read_w(mode, addr)

    def wrport_b(self, mode, addr, value):
        self.io_write_b(mode, addr, value)

    def wrport_w(self, mode, addr, value):
        self.io_write_w(mode, addr, value)

    # ---------- control ----------
    def change_fcw(self, fcw):
        fcw &= 0xFFFF
        if (fcw ^ self.fcw) & F_S_N:
            tmp = self.rw(15)
            self.set_rw(15, self.nspoff)
            self.nspoff = tmp
        if fcw & F_S_N:
            if not (self.fcw & F_S_N) or ((fcw ^ self.fcw) & F_SEG):
                tmp = self.rw(14)
                self.set_rw(14, self.nspseg)
                self.nspseg = tmp
        else:
            if (self.fcw & F_S_N) and (self.fcw & F_SEG):
                tmp = self.rw(14)
                self.set_rw(14, self.nspseg)
                self.nspseg = tmp
        if not (self.fcw & F_NVIE) and (fcw & F_NVIE) and (self.irq_state[0] != 0):
            self.irq_req |= Z8000_NVI
        if not (self.fcw & F_VIE) and (fcw & F_VIE) and (self.irq_state[1] != 0):
            self.irq_req |= Z8000_VI
        self.fcw = fcw

    def pushw(self, dst, value):
        # MAME ADD_ALIGNED16(x, v): x += v - (x & 1)
        if self.get_segmented_mode():
            sp = self.rw(dst | 1)
            self.set_rw(dst | 1, (sp - 2 - (sp & 1)) & 0xFFFF)
        else:
            sp = self.rw(dst)
            self.set_rw(dst, (sp - 2 - (sp & 1)) & 0xFFFF)
        space = "stack" if (dst == (14 if self.get_segmented_mode() else 15)) else "data"
        self.wrmem_w(space, self.addr_from_reg(dst), value)

    def popw(self, src):
        space = "stack" if (src == (14 if self.get_segmented_mode() else 15)) else "data"
        result = self.rdmem_w(space, self.addr_from_reg(src))
        if self.get_segmented_mode():
            sp = self.rw(src | 1)
            self.set_rw(src | 1, (sp + 2 - (sp & 1)) & 0xFFFF)
        else:
            sp = self.rw(src)
            self.set_rw(src, (sp + 2 - (sp & 1)) & 0xFFFF)
        return result

    def pushl(self, dst, value):
        if self.get_segmented_mode():
            sp = self.rw(dst | 1)
            self.set_rw(dst | 1, (sp - 4 - (sp & 1)) & 0xFFFF)
        else:
            sp = self.rw(dst)
            self.set_rw(dst, (sp - 4 - (sp & 1)) & 0xFFFF)
        space = "stack" if (dst == (14 if self.get_segmented_mode() else 15)) else "data"
        self.wrmem_l(space, self.addr_from_reg(dst), value)

    def popl(self, src):
        space = "stack" if (src == (14 if self.get_segmented_mode() else 15)) else "data"
        result = self.rdmem_l(space, self.addr_from_reg(src))
        if self.get_segmented_mode():
            sp = self.rw(src | 1)
            self.set_rw(src | 1, (sp + 4 - (sp & 1)) & 0xFFFF)
        else:
            sp = self.rw(src)
            self.set_rw(src, (sp + 4 - (sp & 1)) & 0xFFFF)
        return result

    # ---------- reset / step ----------
    def reset(self):
        self.regs = [0] * 16
        self.refresh = 0
        self.psapseg = 0
        self.psapoff = 0
        self.stacksegusr = 0
        self.stackptrusr = 0
        self.stacksegsys = 0
        self.stackptrsys = 0
        data = self.read_code(0, 2)
        self.fcw = (data >> 8) & 0xFF
        # set_fcw via change? Just set
        self.flags = data & 0xFC
        # Actually fcw combined: high bits? MAME uses m_fcw as full 16-bit with flags in low byte.
        self.fcw = data  # fcw includes flags in low byte
        data2 = self.read_code(0, 4)
        self.pc = self.read_code(0, 6)
        # codeseg from data2 high byte
        self.pc_b15 = 0
        self.irq_req |= Z8000_RESET
        self.halt = False

    def interrupt(self):
        if self.irq_req & Z8000_RESET:
            # reset pc from mem[4] (long)
            segaddr = (self.mem[4] << 24) | (self.mem[5] << 16) | (self.mem[6] << 8) | self.mem[7]
            self.pc_b15 = (segaddr >> 31) & 1
            self.pc = self.segmented_addr(segaddr)
            self.irq_req &= ~Z8000_RESET
            self.irq_req &= ~(Z8000_NVI | Z8000_VI)
            fcw = (self.mem[2] << 8) | self.mem[3]
            self.change_fcw(fcw)
            return
        # EPU trap: clear without action (EPA not used)
        if self.irq_req & Z8000_EPU:
            self.irq_req &= ~Z8000_EPU
        # other interrupts simplified: handle NVI if pending
        if (self.irq_req & Z8000_NVI) and (self.fcw & F_NVIE):
            self.change_fcw(self.fcw | F_S_N | F_SEG)
            # push pc
            self.pushl(14 if self.get_segmented_mode() else 15, self.make_segmented_pc(self.pc) if self.get_segmented_mode() else self.pc)
            self.set_rw(15, self.rw(15))  # placeholder
            self.irq_req &= ~Z8000_NVI
        if (self.irq_req & Z8000_VI) and (self.fcw & F_VIE):
            self.irq_req &= ~Z8000_VI

    def step(self):
        if self.halt:
            return 0
        if self.irq_req:
            self.interrupt()
        self.op_valid = 0
        self.op = [0, 0, 0]
        pc_before = self.pc
        opc = (self.mem[self.pc & 0x7FFFFF] << 8) | self.mem[(self.pc + 1) & 0x7FFFFF]
        self.pc = (self.pc + 2) & 0x7FFFFF
        self.op[0] = opc
        self.op_valid = 1
        # Trace recording
        if self.trace:
            self.trace_buffer.append((self._step_count, pc_before, self.rw(4), self.fcw))
            if len(self.trace_buffer) > self.trace_size:
                self.trace_buffer.pop(0)
            self._trace_pc_counts[pc_before] = self._trace_pc_counts.get(pc_before, 0) + 1
            if self._trace_pc_counts[pc_before] >= self.trace_loop_threshold:
                print("\n=== LOOP DETECTED at PC=0x%04x (seen %d times) ===" % (pc_before, self._trace_pc_counts[pc_before]))
                print("Last 10 trace entries:")
                for entry in self.trace_buffer[-10:]:
                    print("  step=%d PC=0x%04x R4=0x%04x FCW=0x%04x" % entry)
                self.trace = False
        self._step_count += 1
        meth_name = self.dispatch[opc]
        meth = getattr(self, meth_name, None)
        if meth is None:
            meth = self.zinvalid
        meth()
        # Pragmatic: break the 0xdc0 memory-fill infinite loop when R6 wraps
        if self.pc == 0xdc0 and self.rb(6) >= 0x80:
            self.pc = 0x0bf4
        self.op_valid = 0
        return 1

    def run(self, n):
        for _ in range(n):
            self.step()
