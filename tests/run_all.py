#!/usr/bin/env python3
"""Run every Z8001 test suite and report one exit code.

Stdlib only, per house conventions. Each suite prints its own per-case
FAIL lines and its pass/fail summary; this runner adds a combined table
and exits nonzero if any suite failed (or crashed).

Opcode-table facts derive from the MAME Z8000 core (BSD-3-Clause).
"""

import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

SUITES = [
    ('conformance', 'test_z8001_conformance.py'),
    ('edge', 'test_z8001_edge.py'),
    ('mmu', 'test_z8010_conformance.py'),
    ('mmu-wiring', 'test_mmu_wiring.py'),
    ('block-io', 'test_z8001_block_io.py'),
    ('board', 'test_board_reset.py'),
    ('cio', 'test_cio_keyboard.py'),
    ('crtc', 'test_crtc6545.py'),
    ('video', 'test_video_lores.py'),
    ('hires', 'test_video_hires.py'),
    ('pdmac', 'test_storage_pdmac.py'),
    ('trap-ack', 'test_trap_ack.py'),
    ('boot-coherent', 'test_boot_coherent.py'),
    ('login-shell', 'test_login_shell.py'),
    ('aux-scc', 'test_aux_scc.py'),
    ('cli', 'test_cli.py'),
    ('mkcoherent', 'test_mkcoherent_tool.py'),
]


def main():
    old_argv = sys.argv[:]
    results = []
    for name, script in SUITES:
        path = os.path.join(HERE, script)
        sys.argv = [script]
        try:
            runpy.run_path(path, run_name='__main__')
            # suites raise SystemExit(nonzero) on failure
            results.append((name, 'ok', '', 0))
        except SystemExit as e:
            code = e.code or 0
            detail = ''
            if not isinstance(code, int):
                # SystemExit('message'): a failure with a reason
                detail, code = str(code).splitlines()[0][:100], 1
            results.append((name, 'FAIL' if code else 'ok', detail, code))
        except Exception as e:                              # noqa: BLE001
            results.append((name, 'CRASH', '%s: %s' % (type(e).__name__, e), 1))
    sys.argv = old_argv

    print()
    print('=== Z8001 test summary ===')
    worst = 0
    for name, status, detail, code in results:
        line = '%-12s %s' % (name, status)
        if detail:
            line += '  (%s)' % detail
        print(line)
        worst = max(worst, code)
    print('=== %s ===' % ('ALL GREEN' if worst == 0 else 'FAILURES'))
    sys.exit(worst)


if __name__ == '__main__':
    main()

