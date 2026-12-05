#!/usr/bin/env python3
"""Regenerate c900/cpu/z8000tbl.json and c900/cpu/opmap.json from the
vendored MAME Z8000 opcode table (c900/cpu/z8000tbl.hxx, BSD-3-Clause,
notice retained in the file header and THIRD_PARTY_NOTICES.md).

Reproducibility note (2026-12-06 review): both generated tables used
to be produced by an uncommitted one-off script, so neither the
differential oracle (the MAME port needs z8000tbl.json) nor the
native core's decode table (opmap.json) could be re-derived from a
fresh clone. This generator closes that gap:

  python3 tools/gen_tables.py            # regenerate both files
  python3 tools/gen_tables.py --check   # verify committed files match

Sources:
  z8000tbl.hxx  MAME src/devices/cpu/z8000/z8000tbl.hxx, master
                (fetched 2026-12-06; copyright-holders Juergen
                Buchmueller, Ernesto Corvi; BSD-3-Clause).
                Entries: { beg, end, step, words, cycles,
                           &z8002_device::METHOD }, applied IN
                ORDER with later entries overriding earlier ones
                (same semantics as the port's _build_dispatch and
                MAME's own table init).
  opmap-mnemonics.json  our own annotation layer: handler name ->
                Zilog-style mnemonic. The handler/opcode mapping is
                MAME-derived; the mnemonic STRINGS are our own
                (hand-transcribed from the Zilog Z8000 CPU Technical
                Manual during milestone 1), kept as data so the
                generator is fully offline and deterministic.

House conventions: stdlib only, visible errors.
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CPU = os.path.join(ROOT, 'c900', 'cpu')

TBL_HPP = os.path.join(CPU, 'z8000tbl.hxx')
TBL_JSON = os.path.join(CPU, 'z8000tbl.json')
OPMAP_JSON = os.path.join(CPU, 'opmap.json')
MNEMONICS_JSON = os.path.join(CPU, 'opmap-mnemonics.json')

# Reserved-instruction families [S: MAME z8000tbl.hxx rows for
# 0x36xx/0x38xx/0x78xx/0x7Exx/0x9Dxx/0x9Fxx/0xB9xx/0xBFxx; Zilog
# Z8000 CPU Technical Manual reserved-opcode table]. The PORT keeps
# them (its handlers raise the reserved-instruction trap, as MAME
# does); the NATIVE opmap.json omits them as deliberate table gaps —
# reserved opcodes there raise the trap via the table-miss path
# [S: docs/04 coverage section].
RESERVED_HANDLERS = {
    'Z36_imm8', 'Z38_imm8', 'Z78_imm8', 'Z7E_imm8',
    'Z9D_imm8', 'Z9F_imm8', 'ZB9_imm8', 'ZBF_imm8',
}

ENTRY_RE = re.compile(
    r'\{\s*(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+),\s*(\d+),'
    r'\s*(\d+),\s*(\d+),\s*&z8002_device::(\w+)\s*\}')
TERMINATOR_RE = re.compile(r'\{\s*0,\s*0,\s*0,\s*0,\s*0,\s*nullptr\s*\}')


def parse_hxx(path):
    """Extract [beg, end, step, method] entries in file order."""
    src = open(path, encoding='utf-8').read()
    if not TERMINATOR_RE.search(src):
        raise RuntimeError(
            'z8000tbl.hxx looks truncated: no nullptr terminator row')
    entries = []
    for m in ENTRY_RE.finditer(src):
        beg, end, step = int(m.group(1), 16), int(m.group(2), 16), int(m.group(3))
        meth = m.group(6)
        if not (0 <= beg <= 0xFFFF and 0 <= end <= 0xFFFF and step >= 1):
            raise RuntimeError('bad entry: %s' % m.group(0))
        entries.append([beg, end, step, meth])
    if not entries or entries[0][3] != 'zinvalid':
        raise RuntimeError(
            'expected the zinvalid default row first, got %r'
            % (entries[0] if entries else None))
    return entries


def build_dispatch(entries):
    """65536-entry opcode -> handler map, port semantics: entries
    apply in order; zinvalid only fills unassigned slots."""
    dispatch = [None] * 65536
    for beg, end, step, meth in entries:
        for val in range(beg, end + 1, step):
            if meth != 'zinvalid':
                dispatch[val] = meth
            elif dispatch[val] is None:
                dispatch[val] = meth
    for i in range(65536):
        if dispatch[i] is None:
            dispatch[i] = 'zinvalid'
    return dispatch


def write_z8000tbl(entries):
    with open(TBL_JSON, 'w', encoding='utf-8') as f:
        json.dump(entries, f, separators=(',', ':'))
        f.write('\n')


def build_opmap(dispatch, mnemonics):
    """Compress the dispatch into (handlers, runs).

    zinvalid and the reserved-instruction families are EXCLUDED: the
    native core treats reserved opcodes as table gaps (reserved-
    instruction trap via the miss path), so the opmap contains only
    the 58,361 real-instruction opcodes.

    handlers: [method, mnemonic] sorted by first appearance (matches
    the committed opmap.json's order). runs: [start, count, index]
    maximal runs of consecutive opcodes with the same handler.
    """
    order = []
    for meth in dispatch:
        if meth in RESERVED_HANDLERS or meth == 'zinvalid':
            continue
        if meth not in order:
            order.append(meth)
    handlers = []
    for meth in order:
        if meth not in mnemonics:
            if meth == 'zinvalid':
                mn = 'zinvalid'
            else:
                raise RuntimeError(
                    'no mnemonic for handler %r in opmap-mnemonics.json' % meth)
        else:
            mn = mnemonics[meth]
        handlers.append([meth, mn])
    index = {m: i for i, (m, _) in enumerate(handlers)}
    runs = []
    start = 0
    cur = dispatch[0]
    for op in range(1, 65536):
        if dispatch[op] != cur:
            if cur not in RESERVED_HANDLERS and cur != 'zinvalid':
                runs.append([start, op - start, index[cur]])
            start, cur = op, dispatch[op]
    if cur not in RESERVED_HANDLERS and cur != 'zinvalid':
        runs.append([start, 65536 - start, index[cur]])
    return {'handlers': handlers, 'runs': runs}


def extract_mnemonics_from_opmap():
    """One-time bootstrap: handler -> mnemonic from the committed
    opmap.json. Kept as opmap-mnemonics.json so the generator no
    longer depends on the file it regenerates."""
    raw = json.load(open(OPMAP_JSON, encoding='utf-8'))
    return {h[0]: h[1] for h in raw['handlers']}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true',
                    help='verify committed tables match regeneration')
    ap.add_argument('--bootstrap-mnemonics', action='store_true',
                    help='(one-time) write opmap-mnemonics.json from the '
                         'committed opmap.json instead of regenerating')
    args = ap.parse_args()

    entries = parse_hxx(TBL_HPP)
    print('z8000tbl.hxx: %d entries' % len(entries))

    if args.bootstrap_mnemonics:
        mns = extract_mnemonics_from_opmap()
        with open(MNEMONICS_JSON, 'w', encoding='utf-8') as f:
            json.dump(mns, f, indent=1, sort_keys=True)
            f.write('\n')
        print('wrote %s (%d handlers)' % (MNEMONICS_JSON, len(mns)))
        return

    mnemonics = json.load(open(MNEMONICS_JSON, encoding='utf-8'))
    dispatch = build_dispatch(entries)
    opmap = build_opmap(dispatch, mnemonics)

    if args.check:
        ok = True
        committed_tbl = json.load(open(TBL_JSON, encoding='utf-8')) \
            if os.path.exists(TBL_JSON) else None
        committed_opmap = json.load(open(OPMAP_JSON, encoding='utf-8')) \
            if os.path.exists(OPMAP_JSON) else None
        if committed_tbl != entries:
            ok = False
            print('MISMATCH: z8000tbl.json does not match z8000tbl.hxx')
        if committed_opmap != opmap:
            ok = False
            print('MISMATCH: opmap.json does not match regeneration')
        print('check: %s' % ('OK' if ok else 'FAILED'))
        sys.exit(0 if ok else 1)

    write_z8000tbl(entries)
    with open(OPMAP_JSON, 'w', encoding='utf-8') as f:
        json.dump(opmap, f, separators=(',', ':'))
        f.write('\n')
    print('wrote %s (%d entries)' % (TBL_JSON, len(entries)))
    print('wrote %s (%d handlers, %d runs, %d opcodes)' % (
        OPMAP_JSON, len(opmap['handlers']), len(opmap['runs']),
        sum(r[1] for r in opmap['runs'])))


if __name__ == '__main__':
    main()
