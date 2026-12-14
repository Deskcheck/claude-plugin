#!/usr/bin/env python
"""The Journal's timing hook (deskcheck_journal.timing): Claude Code's SessionStart, UserPromptSubmit, Stop and
Pre/PostToolUse on AskUserQuestion."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the module's folder: the package
from deskcheck_journal import timing  # noqa: E402

if __name__ == "__main__":
    timing.cli()
