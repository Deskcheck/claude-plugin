"""deskcheck_journal - the Journal module: an append-only record of an AI agent's work on a branch, written by its
helper and by Claude Code hooks, and the Autonomy report computed from it. A project uses it by having a [journal]
table in its deskcheck.toml (in .deskcheck/journal.toml where it has no deskcheck.toml).

    helper   the Journal's only writer (the command line: ../cli.py)
    report   the Autonomy report (../report.py); gatelog - the gate's run log, read for it
    guard, facts, timing   the hooks (../hooks/: fastpath.py starts guard and facts, timing.py the timing hook)
    background   a background run's pending record, until its task notification gives the Fact
    config   the [journal] settings, as the hooks read them; summary - the summary check; shell - a shell command
             line as the hooks read it; skills - the skill map
    pathgate   the one gate for a path a hook did not make itself; ownrepo - the project's own repository and
             the hooks' one git runner

Stdlib only, Python 3.11.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the module's folder: cli.py, report.py, hooks/
HOOKS = os.path.join(ROOT, "hooks")  # the hook scripts, fastpath.py among them
