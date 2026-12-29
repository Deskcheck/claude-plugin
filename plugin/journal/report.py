#!/usr/bin/env python
"""The Autonomy report's command line (deskcheck_journal.report): every field computed from a branch's Journal.

    python <module>/report.py [--branch <name>] [--head <commit>] [--json] [--events <field>]
    python <module>/report.py --journal <file> [--through-event <n>] [--json] [--events <field>]

Exit codes: 0 report computed (integrity warnings are part of it), 2 usage / report.unknown_field / report.no_event,
3 report.no_journal, 4 report.unreadable.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # the module's folder: the package
from deskcheck_journal import report  # noqa: E402

if __name__ == "__main__":
    sys.exit(report.cli(sys.argv[1:]))
