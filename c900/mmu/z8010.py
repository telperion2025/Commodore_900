"""Z8010 Memory Management Unit model (Tier 2, functional).

Semantics per the Zilog Z8010 Z8000 MMU Product Specification, April
1985 (bitsavers components/zilog/z8000/z8000DataSheets/z8010_mmu.pdf),
cross-checked against the 1988 Zilog Z8000 Family Data Book command
tables and Fawcett's Z8000 Design Handbook ch. 9.  MAME does not model
this device (its C900 driver says "TODO: Z8010 MMU"), so the datasheet
is the arbiter.  Choices the datasheet leaves open are marked [C] in
docs/06-z8010-mmu.md and pinned by tests/test_z8010_conformance.py.

Stdlib only, per house conventions.
"""

# descriptor attribute bits (bit 7 -> bit 0)
A_REF = 0x80      # referenced (auto-set on any clean access)
A_CHG = 0x40      # changed  (auto-set on any clean write)
A_DIRW = 0x20     # descending / stack segment (write warning at low block)
A_DMAI = 0x10     # DMA access inhibited
A_EXC = 0x08      # execute only (fetch / relative cycles only)
A_CPUI = 0x04     # CPU access inhibited
A_SYS = 0x02      # system-mode access only
A_RD = 0x01       # read only

# Mode Register bits
M_MSEN = 0x80     # master enable
M_TRNS = 0x40     # translation enabled (0 = pass-through)
M_URS = 0x20      # translate segments whose SN6 matches this bit
M_MST = 0x10      # multiple segment tables present (N/S selection)
M_NMS = 0x08      # N/S level this table serves
M_ID = 0x07       # MMU identity for segment trap acknowledge

# Violation Type Register bits (bit 7 -> bit 0)
V_FAIL = 0x80
V_SWW = 0x40
V_PWW = 0x20
V_EXCV = 0x10
V_CPUIV = 0x08
V_SLV = 0x04
V_SYSV = 0x02
V_RDV = 0x01

_V_ALL = (V_RDV | V_SYSV | V_CPUIV | V_EXCV | V_SLV | V_PWW
          | V_SWW | V_FAIL)

# command opcodes (Special I/O, byte on AD8-AD15, /CS asserted)
CMD_MODE = 0x00
CMD_SAR = 0x01
CMD_DSC = 0x20
CMD_RD_VTR = 0x02
CMD_RD_VSEG = 0x03
CMD_RD_VOFF = 0x04
CMD_RD_BUS = 0x05
CMD_RD_ISEG = 0x06
CMD_RD_IOFF = 0x07
CMD_BASE = 0x08
CMD_LIMIT = 0x09
CMD_ATTR = 0x0A
CMD_DESC = 0x0B
CMD_BASE_INC = 0x0C
CMD_LIMIT_INC = 0x0D
CMD_ATTR_INC = 0x0E
CMD_DESC_INC = 0x0F
CMD_RESET_VTR = 0x11
CMD_RESET_SWW = 0x13
CMD_RESET_FAIL = 0x14
CMD_SET_ALL_CPUI = 0x15
CMD_SET_ALL_DMAI = 0x16


class MachineError(Exception):
    """Visible failure for undefined MMU usage (house convention)."""


class Z8010CommandError(MachineError):
    pass


class Z8010:
    """One Z8010 MMU: 64 segment descriptors + control + status."""

    def __init__(self):
        self.reset()

    def reset(self):
        # 64 descriptors: [base(16), limit(8), attr(8)]
        self.desc = [[0, 0, 0] for _ in range(64)]
        self.mode = 0            # MSEN=0: disabled (datasheet gives no
        self.sar = 0             # power-on state; [C] reset = safe/off)
        self.dsc = 0
        self.vtr = 0
        self.v_seg = 0           # violation address (upper 15 bits)
        self.v_off_hi = 0
        self.i_seg = 0           # instruction address latched at the
        self.i_off_hi = 0        # FIRST violation only [S]
        self.instr_seg = 0       # current instruction address (board)
        self.instr_off_hi = 0
        self.bus_status = 0
        self.segment_trap = False

    # ------------------------------------------------------- helpers

    def _desc(self, seg):
        return self.desc[seg & 63]

    def _translate_active(self, seg, ns_normal):
        """MSEN / URS / MST gating: is this MMU on the cycle's path?"""
        if not self.mode & M_MSEN:
            return False
        if bool((seg >> 6) & 1) != bool(self.mode & M_URS):
            return False                      # SN6 must match URS [S]
        if self.mode & M_MST and ns_normal != bool(self.mode & M_NMS):
            return False                      # wrong table for N/S [S]
        return True

    def _legal(self, attr, limit, offset):
        """Limit check [S]: normal 0..256N+255; DIRW 256N..65535."""
        if attr & A_DIRW:
            return 256 * limit <= offset <= 0xFFFF
        return offset <= 256 * limit + 255

    def _phys(self, base, offset):
        # physical = base(16, bits 8-23) + offset high byte, low byte
        # bypasses the MMU [S].  Bit-24 carry is dropped [C, pinned].
        return (((base + (offset >> 8)) & 0xFFFF) << 8) | (offset & 0xFF)

    def note_instruction(self, seg, offset):
        """Board informs the MMU of each fetched instruction's address;
        the status registers latch 'the last instruction fetched before
        the first access violation' [S]."""
        self.instr_seg = seg & 0x7F
        self.instr_off_hi = (offset >> 8) & 0xFF

    # ------------------------------------------------------- translation

    def translate(self, seg, offset, ns_normal=False, is_write=False,
                  is_fetch_or_rel=False, is_dma=False, status=0):
        """Translate one logical (segment, offset) memory cycle.

        Returns (physical, vtr_flags, suppress):
          physical    24-bit physical address
          vtr_flags   VTR bits newly set by THIS cycle (0 if none)
          suppress    True iff the memory write/data must be suppressed
        Raises self.segment_trap (sticky) per the datasheet rules; the
        board polls segment_trap for trap delivery [C].
        """
        seg &= 0x7F
        offset &= 0xFFFF
        if not self._translate_active(seg, ns_normal):
            return (seg << 16) | offset, 0, False   # bypassed MMU [C]
        if not self.mode & M_TRNS:
            # pass-through: segment zero-extended, no checks [S]
            return (seg << 16) | offset, 0, False

        d = self._desc(seg)
        base, limit, attr = d

        # --- attribute / limit evaluation [C: order pinned] ----------
        flags = 0
        if not self._legal(attr, limit, offset):
            flags |= V_SLV
        if is_write and attr & A_RD:
            flags |= V_RDV        # RD protects against any write [S]
        if ns_normal and attr & A_SYS:
            flags |= V_SYSV       # SYS protects against any Normal
                                 # mode access [S]
        if attr & A_CPUI:
            flags |= V_CPUIV      # CPUI inhibits CPU access only [S];
                                  # DMA cycles returned early below
        if is_dma:
            # DMA cycles: no traps, no VTR latching [S]; Suppress for
            # the cycle on any violation [C: RD/SYS/SLV evaluated for
            # DMA as they protect against "any" access].  DMAI is a
            # DMA-only inhibit with no VTR bit.
            return (self._phys(base, offset), 0,
                    bool(flags & ~V_CPUIV) or bool(attr & A_DMAI))

        if not is_fetch_or_rel and attr & A_EXC and not flags:
            # EXC: only fetch / relative cycles are legal [S].
            # [C] EXC is not evaluated once a stronger violation exists.
            flags |= V_EXCV

        if flags:
            new = self._latch_violation(seg, offset, flags, ns_normal,
                                        is_write, status)
            return self._phys(base, offset), new, True

        # --- write warning (DIRW stack segments) ---------------------
        # legal DIRW range starts at 256N; the lowest 256-byte block is
        # [256N, 256N+255]; a write there warns [S].  A warning is NOT a
        # violation, so the access still sets REF/CHG [S].
        if is_write and attr & A_DIRW and offset < 256 * limit + 256:
            d[2] |= A_REF | A_CHG
            new = self._latch_warning(seg, offset, ns_normal, is_write,
                                      status)
            # warnings trap but do NOT suppress [S]
            return self._phys(base, offset), new, False

        # --- clean access: REF (and CHG on write) bookkeeping [S] ----
        d[2] |= A_REF
        if is_write:
            d[2] |= A_CHG
        return self._phys(base, offset), 0, False

    # ------------------------------------------------------- latching

    def _latch(self, seg, offset, flags, ns_normal, is_write, status):
        self.v_seg = seg & 0x7F
        self.v_off_hi = (offset >> 8) & 0xFF
        if not (self.vtr & _V_ALL):
            # first violation: latch the instruction address too [S]
            self.i_seg = self.instr_seg
            self.i_off_hi = self.instr_off_hi
        self.bus_status = ((status & 7)
                           | (0x08 if not is_write else 0)
                           | (0x10 if ns_normal else 0))
        self.vtr |= flags

    def _latch_violation(self, seg, offset, flags, ns_normal, is_write,
                         status):
        prior = bool(self.vtr & _V_ALL)
        self._latch(seg, offset, flags, ns_normal, is_write, status)
        # FAIL traps until it is reset; the FAIL-SETTING violation still
        # requests a trap [S "Once set, no Trap Request ... on
        # SUBSEQUENT violations"; pinned [C]].
        if not (self.vtr & V_FAIL):
            self.segment_trap = True
        if prior:
            # violation while a flag is already set -> fatal [S]
            self.vtr |= V_FAIL
            return flags | V_FAIL
        return flags

    def _latch_warning(self, seg, offset, ns_normal, is_write, status):
        prior = bool(self.vtr & _V_ALL)
        if not prior:
            self._latch(seg, offset, V_PWW, ns_normal, is_write, status)
            self.segment_trap = True
            return V_PWW
        if ns_normal:
            # write warning in Normal mode with a flagged VTR -> FAIL
            # [S "FAIL ... set when any other flag ... is set and
            # either a violation is detected or a write warning
            # condition occurs in Normal mode"]
            self._latch(seg, offset, V_FAIL, ns_normal, is_write, status)
            if not (self.vtr & V_FAIL):
                self.segment_trap = True
            self.vtr |= V_FAIL
            return V_FAIL
        # System-mode warning with a flagged VTR -> SWW [S]; the first
        # SWW traps, subsequent warnings do not [S]
        if not (self.vtr & V_SWW):
            self.vtr |= V_SWW
            self.segment_trap = True
            return V_SWW
        return 0


# ---------------------------------------------------------------- commands

_INC_CMDS = (0x08, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F)


def _advance(z, cmd):
    """Auto-increment command semantics [S: "The SAR is
    autoincremented at the end of the field"]: the DSC byte-select
    walks within the field after each access, and the SAR increments
    (with DSC reset to 0) once the field is complete.

    base   (0x0C): 2 bytes (BAH, BAL) - SAR incs after the low byte
    limit  (0x0D): 1 byte             - SAR incs immediately
    attr   (0x0E): 1 byte             - SAR incs immediately
    desc   (0x0B): 4 bytes, DSC walks per byte, SAR NEVER increments
    desc   (0x0F): 4 bytes            - SAR incs after byte 3
    """
    if cmd == 0x0B:
        z.dsc = (z.dsc + 1) & 3       # byte walk only, no SAR inc [S]
    elif cmd in (0x08, 0x0C):
        # base field: DSC walks high byte -> low byte on EVERY access
        # (0x08 as well as 0x0C); only 0x0C increments SAR after the
        # low byte [S: Michal Pleban's emulator src/mmu.c cmd 0x08/0x0C]
        if z.dsc & 1:
            z.dsc = 0
            if cmd == 0x0C:
                z.sar = (z.sar + 1) & 63
        else:
            z.dsc = 1
    elif cmd in (0x0D, 0x0E):
        z.sar = (z.sar + 1) & 63
    else:                                    # 0x0F
        z.dsc = (z.dsc + 1) & 3
        if z.dsc == 0:
            z.sar = (z.sar + 1) & 63


def _desc_byte(z):
    """Whole-descriptor access: byte selected by DSC, in the datasheet
    order base-hi, base-lo, limit, attribute [S].  DSC advance is
    left to _advance() (cmd_read calls it after every auto-inc
    read); advancing here too double-stepped the walk (found by the
    read-back self-test)."""
    d = z.desc[z.sar]
    idx = z.dsc & 3
    if idx == 0:
        return (d[0] >> 8) & 0xFF
    elif idx == 1:
        return d[0] & 0xFF
    elif idx == 2:
        return d[1]
    else:
        return d[2]


def cmd_read(z, cmd):
    """Special I/O read command (SIN family). Returns one byte."""
    if not isinstance(cmd, int) or not 0 <= cmd <= 0xFF:
        raise Z8010CommandError('bad MMU command %r' % (cmd,))
    d = z.desc[z.sar]
    if cmd == 0x00:
        return z.mode
    if cmd == 0x01:
        return z.sar
    if cmd == 0x20:
        return z.dsc
    if cmd == 0x02:
        return z.vtr
    if cmd == 0x03:
        return z.v_seg
    if cmd == 0x04:
        return z.v_off_hi
    if cmd == 0x05:
        return z.bus_status
    if cmd == 0x06:
        return z.i_seg
    if cmd == 0x07:
        return z.i_off_hi
    if cmd in (0x11, 0x13, 0x14, 0x15, 0x16):
        raise Z8010CommandError('MMU command %02x is write-only' % cmd)
    if cmd in (0x08, 0x0C):
        val = (d[0] >> (8 if not z.dsc & 1 else 0)) & 0xFF
    elif cmd in (0x09, 0x0D):
        val = d[1]
    elif cmd in (0x0A, 0x0E):
        val = d[2]
    elif cmd in (0x0B, 0x0F):
        val = _desc_byte(z)
    else:
        raise Z8010CommandError('unknown MMU command %02x' % cmd)
    if cmd in _INC_CMDS:
        # reads through auto-increment forms advance the DSC/SAR
        # exactly like the writes, so a read-back self-test walks
        # the fields in step [S: Michal Pleban's emulator src/mmu.c
        # mmu_cmd_read]
        _advance(z, cmd)
    return val


def cmd_write(z, cmd, val):
    """Special I/O write command (SOUT family)."""
    if not isinstance(cmd, int) or not 0 <= cmd <= 0xFF:
        raise Z8010CommandError('bad MMU command %r' % (cmd,))
    val &= 0xFF
    d = z.desc[z.sar]
    if cmd == 0x00:
        z.mode = val
    elif cmd == 0x01:
        # select descriptor; loading SAR re-anchors the field pointer
        # (DSC reset to 0) [S: Michal Pleban's emulator src/mmu.c cmd 0x01]
        z.sar = val & 63
        z.dsc = 0
    elif cmd == 0x20:
        z.dsc = val & 3
    elif cmd in (0x08, 0x0C):
        if z.dsc & 1:
            d[0] = (d[0] & 0xFF00) | val
        else:
            d[0] = (d[0] & 0x00FF) | (val << 8)
    elif cmd in (0x09, 0x0D):
        d[1] = val
    elif cmd in (0x0A, 0x0E):
        d[2] = val
    elif cmd in (0x0B, 0x0F):
        idx = z.dsc & 3
        if idx == 0:
            d[0] = (d[0] & 0x00FF) | (val << 8)
        elif idx == 1:
            d[0] = (d[0] & 0xFF00) | val
        elif idx == 2:
            d[1] = val
        else:
            d[2] = val
    elif cmd == 0x11:
        z.vtr = 0
        z.v_seg = z.v_off_hi = 0
        z.i_seg = z.i_off_hi = 0
        z.bus_status = 0
        z.segment_trap = False      # re-arm trap delivery [C pinned]
    elif cmd == 0x13:
        z.vtr &= ~V_SWW
    elif cmd == 0x14:
        z.vtr &= ~V_FAIL
    elif cmd == 0x15:
        for dd in z.desc:
            dd[2] |= A_CPUI
    elif cmd == 0x16:
        for dd in z.desc:
            dd[2] |= A_DMAI
    else:
        raise Z8010CommandError('unknown MMU command %02x' % cmd)
    if cmd in _INC_CMDS:
        _advance(z, cmd)