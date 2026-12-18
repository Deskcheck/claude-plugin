#!/usr/bin/env python
"""The Journal's guard hook (deskcheck_journal.guard), run directly: Claude Code's PreToolUse on
Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell|Monitor. The settings start it through fastpath.py (`guard.py`)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the module's folder: the package
from deskcheck_journal import guard  # noqa: E402

if __name__ == "__main__":
    guard.cli()
