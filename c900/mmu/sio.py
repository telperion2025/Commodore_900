"""Z8010 MMU Special I/O wiring (milestone 3b).

Board wiring per docs/07-memory-map.md §4 [S: PHK's PyReveng3
`z8010_mmu()` port encoding, confirmed by boot-ROM usage]:

    The C900 selects a Z8010 MMU via Special I/O (SIN/SOUT) ports whose
    low byte is the device's port-low (0xFC for the primary MMU, 0xF8
    for the second). The 16-bit SIO port address is:

        port = (Z8010_command << 8) | port_low

so e.g. SOUTB 0x01FC writes the Segment Address Register (command 01)
of the primary MMU, and 0x0FFC streams whole descriptors with the
auto-increment command 0F. The command numbering is the Z8010
Product Specification numbering already implemented in
c900/mmu/z8010.py (`cmd_read` / `cmd_write`).

Because the two MMUs' port sets interleave ((cmd<<8)|FC and
(cmd<<8)|F8), a port-RANGE bus device cannot separate them; the bank
below decodes the low byte instead. It is registered over the whole
I/O port space, but AFTER the specific devices (the Bus dispatches in
registration order), so it only ever sees cycles that no other device
claimed. Ports whose low byte selects no MMU are not claimed (reads 0,
writes ignored, Tier 1 fall-off-bus default).

Byte-wide only: the ROM drives the MMU exclusively with SOUTB/SINB
byte accesses; a word access to a claimed MMU port raises MachineError
(house rule: visible error, never silent). Standard-I/O (mode 0)
accesses to a claimed MMU port are a wiring error and raise.

House conventions: Python stdlib only; [C]/[S] marks per docs/06/07.
"""

from ..cpu.z8001_native import MachineError
from .z8010 import Z8010CommandError, cmd_read, cmd_write

# Z8010 commands are 0x00..0x20 [S: docs/06 command table]
_CMD_MAX = 0x20


class Z8010SioBank:
    """Special I/O window routing (cmd<<8)|low to attached Z8010s."""

    def __init__(self):
        self.by_low = {}       # port-low byte -> Z8010 instance
        self.names = {}        # port-low byte -> label (debug)

    def attach(self, mmu, port_low, name=None):
        """Attach one Z8010 at its Special I/O port-low byte."""
        if not 0 <= port_low <= 0xFF:
            raise MachineError('bad MMU port-low 0x%x' % port_low)
        if port_low in self.by_low:
            raise MachineError(
                'MMU already attached at port-low 0x%02x' % port_low)
        self.by_low[port_low] = mmu
        self.names[port_low] = name or ('Z8010@%02X' % port_low)
        return mmu

    # ------------------------------------------------------- helpers

    def _decode(self, mode, addr):
        """Return (mmu, name, command) or None when not claimed.

        Raises MachineError for cycles that select a claimed MMU but
        cannot be a Z8010 access (wrong mode, oversized command).
        """
        low = addr & 0xFF
        if low not in self.by_low:
            return None                       # not claimed by any MMU
        name = self.names[low]
        if mode != 1:
            raise MachineError(
                '%s: Special I/O device addressed via standard I/O '
                '(mode %d, port 0x%04x)' % (name, mode, addr))
        cmd = (addr >> 8) & 0xFF
        if cmd > _CMD_MAX:
            raise MachineError(
                '%s: command byte 0x%02x exceeds the Z8010 command '
                'space (port 0x%04x)' % (name, cmd, addr))
        return self.by_low[low], name, cmd

    # ---------------------------------------------------- bus device

    def read(self, mode, addr):
        d = self._decode(mode, addr)
        if d is None:
            return 0
        mmu, _, cmd = d
        return cmd_read(mmu, cmd) & 0xFF

    def write(self, mode, addr, value):
        d = self._decode(mode, addr)
        if d is None:
            return
        mmu, _, cmd = d
        cmd_write(mmu, cmd, value & 0xFF)

    # word accessors: the Z8010 command port is byte-wide [C: ROM
    # uses SOUTB/SINB only]; word cycles on a claimed port are a
    # wiring error. Unclaimed ports keep the fall-off-bus default.
    def read_w(self, mode, addr):
        d = self._decode(mode, addr)
        if d is None:
            return 0
        raise MachineError(
            '%s: word read from byte-wide MMU port 0x%04x'
            % (d[1], addr))

    def write_w(self, mode, addr, value):
        d = self._decode(mode, addr)
        if d is None:
            return
        raise MachineError(
            '%s: word write to byte-wide MMU port 0x%04x'
            % (d[1], addr))

    # convenience: the port range to register with the Bus (registered
    # last, so earlier-registered specific devices take precedence)
    def port_range(self):
        return (0x0000, 0xFFFF)
