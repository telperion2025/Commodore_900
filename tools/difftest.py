#!/usr/bin/env python3
"""Differential test harness: Z8001Native vs the MAME-derived Z8001 port.

Runs identical single-instruction (fuzz) or swept programs on both cores and
compares, after each step: all 16 word registers, FCW, PC, pc_b15, halt, and
a hash of the touched memory window. Any divergence is reported with the
instruction words and the before/after state of both cores.

Modes:
  --sweep            every candidate handler x d,s in 0..15, seeded data
  --fuzz N --seed S  N seeded random programs of 1..16 instructions
  --family A,B,...   restrict to given base mnemonics
  --list             show the candidate handler set
  --verbose          print every case (default: only divergences + summary)

Candidate set = base mnemonics implemented in the native core, minus
control flow, FCW/system-state changers and I/O (both cores must stay
lock-stepped), minus multi-word1 forms the generator cannot yet build
(e.g. ldm, bit reg-reg, block families).

Semantics reference: MAME Z8000 core (BSD-3-Clause), z8000tbl.hxx /
z8000ops.hxx / z8000cpu.h. Trap representations differ between the cores
(native trap_req vs port irq_req bits), so trap state is reported, not
compared bit-for-bit. The port's reset() reads its FCW from word 1 (a
known C900 boot-ROM-era convention), so this harness sets registers
directly instead of using reset images. Programs load at 0x1000, away
from the port's pc==0xdc0 boot-ROM hack.
"""

import argparse
import hashlib
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS = os.path.abspath(os.path.join(_HERE, '..', 'tests'))
_CPU = os.path.abspath(os.path.join(_HERE, '..', 'c900', 'cpu'))
for p in (_TESTS, _CPU):
    if p not in sys.path:
        sys.path.insert(0, p)

import _z8001_kit as K                      # noqa: E402
from z8001_native import Z8001Native, MachineError   # noqa: E402
from z8001 import Z8001 as Z8001Port         # noqa: E402

LOAD_ADDR = 0x1000
HASH_LO, HASH_HI = 0x0000, 0x10000           # compared memory window

# Base mnemonics excluded from generation (not bugs, by design):
#  - control flow / pc effects:   calr jr djnz jp call ret retcc iret
#  - FCW + system state:          ldctl ldctlb di ei ldps comflg halt maddr
#  - I/O:                         in inb out outb sin sinb sout soutb
#  - interrupt entry:             (none one-word)
EXCLUDED_BASES = {
    'calr', 'jr', 'djnz', 'jp', 'call', 'ret', 'retcc', 'iret',
    'ldctl', 'ldctlb', 'di', 'ei', 'ldps', 'comflg', 'halt', 'maddr',
    'in', 'inb', 'out', 'outb', 'sin', 'sinb', 'sout', 'soutb',
}

# Handlers with a KNOWN, documented divergence class between the two
# cores (docs/05 §"accepted divergence class"): the native core raises
# the trap immediately (PSA vector fetch + pc rewind so the trap is
# replayable), while the MAME port latches irq_req and takes the trap
# at the next instruction boundary, so pc advances and the diverged
# comparison is a trap-representation difference, not a semantics bug.
# Members: sc (Z7F), EPU escapes (Z0E/Z0F/Z8E/Z8F), BPT Z36_0000_0000,
# and the privileged multibus family mset/mres/mbit/mreq executed in
# normal mode (Z7B_0000_1000/1001/1010/dddd_1101).  Handler names are
# listed in both the sweep form (full field pattern) and the fuzz form
# (imm8 tail = EPU control word / sc constant).
KNOWN_DIVERGENT = {
    'Z7F_0000_0000', 'Z7F_imm8',       # sc
    'Z36_0000_0000',                   # bpt
    'Z0E_dddd_0000', 'Z0F_dddd_0000',
    'Z8E_dddd_0000', 'Z8F_dddd_0000',  # EPU escapes (sweep form)
    'Z0E_imm8', 'Z0F_imm8', 'Z8E_imm8', 'Z8F_imm8',  # (fuzz form)
    'Z7B_0000_1000', 'Z7B_0000_1001',
    'Z7B_0000_1010', 'Z7B_dddd_1101',  # mset/mres/mbit/mreq
}

IMM_TOKENS = {'imm8', 'imm16', 'imm32', 'addr'}


def _imm_words(tokens, handler=None):
    """Number of fetched words after word1 for trailing operand tokens."""
    if handler == 'ZC_dddd_imm8':
        return 0     # ldb rbd,imm8: imm8 is the LOW BYTE OF WORD1
                     # (MAME GET_IMM8(0)); there is no fetched operand
    n = 0
    for tok in tokens:
        if tok in IMM_TOKENS:
            n += 2 if tok == 'imm32' else 1
        elif n:
            return None              # token beyond the first fetched operand
    return n


def candidate_handlers():
    """[(base, handler, imm_words)] for one-word handlers of implemented,
    non-excluded base mnemonics."""
    seen = set()
    out = []
    for handler, mnem in K.OPMAP.values():
        if not handler:
            continue
        toks = (mnem or '').split()
        if not toks:
            continue
        base = toks[0].lower().rstrip(',')
        if base not in K._IMPL and base.rstrip('b') not in K._IMPL:
            # native table keys are the base mnemonics
            if base not in K._IMPL:
                continue
        if base in EXCLUDED_BASES or handler in seen:
            continue
        parts = handler.split('_')[1:]
        prefix_nibbles = len(handler.split('_')[0]) - 1
        if prefix_nibbles + len([t for t in parts
                                 if t not in IMM_TOKENS]) > 4:
            continue                 # word1 overflow: multi-word form
        iw = _imm_words(parts, handler)
        if iw is None:
            continue
        seen.add(handler)
        out.append((base, handler, iw))
    return sorted(out)


# ---------------------------------------------------------------- runner

class DiffRunner:
    def __init__(self, seed=1, verbose=False):
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.native = Z8001Native(bytearray(8 << 20))
        self.port = Z8001Port()
        self.pristine = bytes(HASH_HI - HASH_LO)
        self.cases = 0
        self.matches = 0
        self.divergences = []
        self.known_divergences = 0
        self.errors = []

    def _reset_cores(self):
        for c in (self.native, self.port):
            c.regs = [0] * 16
            c.fcw = 0
            c.pc = 0
            c.pc_b15 = 0
            c.halt = False
            c.step_count = 0
        self.native.trap_req = 0
        self.native.addr_b15 = 0
        self.native.refresh = 0
        self.port.irq_req = 0
        self.port.addr_b15 = 0
        self.port.refresh = 0
        self.port.op = [0, 0, 0]
        self.port.op_valid = 0
        self.port._step_count = 0
        self.port._trace_pc_counts = {}
        self.port.trace = False
        # restore compared memory window
        self.native.mem[HASH_LO:HASH_HI] = self.pristine
        self.port.mem[HASH_LO:HASH_HI] = self.pristine

    def _random_setup(self, max_val=0x7FFF):
        """Seeded random register + flag pre-state, identical on both cores."""
        regs = [self.rng.randrange(0, max_val) for _ in range(16)]
        # byte-register packing exercises both bytes of each word
        for i in range(16):
            regs[i] = (self.rng.randrange(0, 0x100) << 8) | self.rng.randrange(0, 0x100)
        fcw = self.rng.choice([0x0000, 0x00FC, 0x00F0, 0x000C,
                              self.rng.randrange(0, 0x100)])
        return regs, fcw

    def _apply(self, regs, fcw):
        for c in (self.native, self.port):
            c.regs = list(regs)
            c.fcw = fcw

    def _state(self, c):
        return (list(c.regs), c.fcw, c.pc, c.pc_b15, c.halt)

    def _memhash(self, c):
        return hashlib.sha1(bytes(c.mem[HASH_LO:HASH_HI])).hexdigest()

    @staticmethod
    def _is_known(label):
        """True if the divergence's handler is in KNOWN_DIVERGENT.
        Sweep labels are '<handler> d=.. s=..'; fuzz labels are
        'prog#N [h1,h2,...]' and count as known if ANY used handler
        is in the accepted class (a known handler poisons the case)."""
        if label.startswith('prog#'):
            hs = label.split('[', 1)[1].rstrip(']').split(',')
            return any(h in KNOWN_DIVERGENT for h in hs)
        return label.split(' ')[0] in KNOWN_DIVERGENT

    def run_case(self, words, regs, fcw, label, steps=None):
        """Load `words` at LOAD_ADDR and run both cores step-by-step,
        comparing full state after EVERY step. Stops early on halt, on a
        PC leaving the code region, or on an exception on either core."""
        self.cases += 1
        self._reset_cores()
        self._apply(regs, fcw)
        for c in (self.native, self.port):
            K.load(c, words, LOAD_ADDR)
            c.pc = LOAD_ADDR
        end = LOAD_ADDR + 2 * len(words)
        if steps is None:
            steps = len(words) + 8
        n_err = p_err = None
        ns = ps = nm = pm = None
        for i in range(steps):
            if self.native.halt or self.port.halt:
                break
            if not (LOAD_ADDR <= self.native.pc < end):
                break
            try:
                self.native.step()
            except MachineError as e:
                n_err = 'MachineError: %s' % e
            try:
                self.port.step()
            except Exception as e:                   # noqa: BLE001
                p_err = '%s: %s' % (type(e).__name__, e)
            ns = self._state(self.native)
            ps = self._state(self.port)
            nm, pm = self._memhash(self.native), self._memhash(self.port)
            if not (ns == ps and nm == pm and n_err == p_err):
                self.divergences.append(
                    (label, words, regs, fcw, i, ns, ps, nm, pm,
                     n_err, p_err))
                if self._is_known(label):
                    self.known_divergences += 1
                if self.verbose or len(self.divergences) <= 50:
                    print('DIVERGENCE %s (step %d)' % (label, i))
                    self._report(words, regs, fcw, ns, ps, nm, pm,
                                n_err, p_err)
                return False
        self.matches += 1
        return True

    @staticmethod
    def _report(words, regs, fcw, ns, ps, nm, pm, n_err, p_err):
        print('  words   : %s' % ' '.join('%04x' % w for w in words))
        print('  pre fcw: %04x  pre r0-r7: %s' %
              (fcw, ' '.join('%04x' % r for r in regs[:8])))
        print('  native  : regs=%s fcw=%04x pc=%06x halt=%s mem=%s%s' % (
            ' '.join('%04x' % r for r in ns[0]), ns[1], ns[2], ns[4],
            nm[:8], ' ' + n_err if n_err else ''))
        print('  port    : regs=%s fcw=%04x pc=%06x halt=%s mem=%s%s' % (
            ' '.join('%04x' % r for r in ps[0]), ps[1], ps[2], ps[4],
            pm[:8], ' ' + p_err if p_err else ''))

    # ------------------------------------------------------- generators

    def _fields(self):
        return {
            'd': self.rng.randrange(16), 's': self.rng.randrange(16),
            'a': self.rng.randrange(16), 'b': self.rng.randrange(16),
            'r': self.rng.randrange(16), 'c': self.rng.randrange(16),
            'i': self.rng.randrange(16), 'x': self.rng.randrange(2),
        }

    def _imm_values(self, n):
        return [self.rng.randrange(0x10000) for _ in range(n)]

    def gen_instruction(self, cand):
        base, handler, iw = cand
        f = self._fields()
        try:
            w1 = K.asm(handler, **f)
        except (AssertionError, KeyError) as e:
            return None, '%s asm failed: %s' % (handler, e)
        got = K.OPMAP.get(w1)
        if not got or got[0] != handler:
            return None, None      # out-of-range encoding: not this handler
        return [w1] + self._imm_values(iw), None

    def sweep(self, families=None):
        cands = candidate_handlers()
        if families:
            want = set(families)
            cands = [c for c in cands if c[0] in want]
        print('sweeping %d handlers...' % len(cands))
        for base, handler, iw in cands:
            for d in range(16):
                for s in range(16):
                    regs, fcw = self._random_setup()
                    f = self._fields()
                    f['d'], f['s'] = d, s
                    try:
                        w1 = K.asm(handler, **f)
                    except (AssertionError, KeyError) as e:
                        print('SKIP %s: %s' % (handler, e))
                        break
                    got = K.OPMAP.get(w1)
                    if not got or got[0] != handler:
                        continue    # out-of-range encoding: skip
                    words = [w1] + self._imm_values(iw)
                    label = '%s d=%d s=%d' % (handler, d, s)
                    self.run_case(words, regs, fcw, label)

    def fuzz(self, n, maxlen=16):
        cands = candidate_handlers()
        print('fuzzing %d programs over %d handlers...' % (n, len(cands)))
        for prog in range(n):
            k = self.rng.randrange(1, maxlen + 1)
            words = []
            used = []
            for _ in range(k):
                cand = self.rng.choice(cands)
                iw, err = self.gen_instruction(cand)
                if err or iw is None:
                    continue
                words.extend(iw)
                used.append(cand[1])
            if not words:
                continue
            regs, fcw = self._random_setup()
            self.run_case(words, regs, fcw,
                          'prog#%d [%s]' % (prog, ','.join(used)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sweep', action='store_true')
    ap.add_argument('--fuzz', type=int, metavar='N')
    ap.add_argument('--seed', type=int, default=20261129)
    ap.add_argument('--family', default=None,
                    help='comma-separated base mnemonics')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--known-ok', action='store_true',
                    help='exit 0 when every divergence is in the '
                         'documented accepted class (docs/05)')
    args = ap.parse_args()

    if args.list:
        for base, handler, iw in candidate_handlers():
            print('%-28s base=%-8s imm_words=%d' % (handler, base, iw))
        return 0

    runner = DiffRunner(seed=args.seed, verbose=args.verbose)
    fam = args.family.split(',') if args.family else None
    if args.sweep:
        runner.sweep(fam)
    if args.fuzz:
        runner.fuzz(args.fuzz)
    if not args.sweep and not args.fuzz:
        ap.print_help()
        return 2

    print('\n cases: %d   matches: %d   divergences: %d'
          '   (known-class: %d)' %
          (runner.cases, runner.matches, len(runner.divergences),
           runner.known_divergences))
    if args.known_ok:
        unknown = len(runner.divergences) - runner.known_divergences
        return 1 if unknown else 0
    return 1 if runner.divergences else 0


if __name__ == '__main__':
    sys.exit(main())
