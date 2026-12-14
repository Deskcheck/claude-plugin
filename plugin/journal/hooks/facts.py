#!/usr/bin/env python
"""The Journal's facts hook (deskcheck_journal.facts), run directly. The settings start it through fastpath.py
(`facts.py`)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the module's folder: the package
from deskcheck_journal import facts  # noqa: E402

if __name__ == "__main__":
    facts.cli()
