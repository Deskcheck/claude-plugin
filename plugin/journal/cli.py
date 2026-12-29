#!/usr/bin/env python
"""The Journal helper's command line (deskcheck_journal.helper): the only writer of a branch's Journal.

    python <module>/cli.py [--worktree <path>] <command> [options]
    commands: start, record <type>, gap, status, import-runs, set-aside

Exit codes: 0 done, 1 internal error, 2 invalid Event (nothing appended), 3 recording off,
4 recording failed (failure marker set: warn once, keep working), 5 start or set-aside refused.
Every refusal writes one JSON line to stderr: {"code", "message", "details"}.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the module's folder: the package
from deskcheck_journal import helper  # noqa: E402

if __name__ == "__main__":
    sys.exit(helper.cli(sys.argv[1:]))
