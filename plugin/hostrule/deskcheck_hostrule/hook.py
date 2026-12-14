"""The host rule's PreToolUse hook: the payload in, the answer out. Run by the
Journal's fastpath.py in guard mode, after may_concern() matched; fastpath merges the answer with the guard's. An
`ask` leaves the call's exception marker, which fastpath's PostToolUse (facts mode) hands to record_exception() once
the test author allowed the call.

The work runs in a worker thread under DEADLINE: an exception, or the deadline, gives A4 (no decision, a warning), so
the hook never blocks a call on its own failure and stays well inside the hook's 10 s timeout. The tests lengthen
the deadline with TEST_DEADLINE_VARIABLE, so a busy machine does not turn their answer into A4."""
import math
import os
import sys
import threading

from . import answer as A
from . import call_text, may_concern, record, state
from .classify import (FILE_TOOLS, GUI_KINDS, PROTECTED_KINDS, SHELL_TOOLS, app_names, classify_call, project_name,
                       read_script)

DEADLINE = 3  # seconds; the hook's timeout in hooks.json is 10
# For the tests only: seconds in place of DEADLINE. The DESKCHECK_TEST_ prefix: the runner refuses any other unknown
# DESKCHECK_ name in its environment, and the tests' variable reaches every process they start. Not clamped:
# the tests start the hook themselves, not under hooks.json's 10 s, and two gates at once missed even 7 s; their own
# subprocess timeout guards a hang. Without the variable the deadline is DEADLINE, as in production.
TEST_DEADLINE_VARIABLE = "DESKCHECK_TEST_HOSTRULE_DEADLINE"
AGENT = "hook:hostrule"  # the one writer of a host-exception Event (the helper's VERDICT_OWNER)
# The Journal module's folder (the package deskcheck_journal), beside this package's in the plugin.
JOURNAL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "journal")


def _resolver(cwd, read):
    """A reader of a path as the call names it: `~` expanded, a relative path taken from the call's cwd."""
    def reader(path):
        path = os.path.expanduser(path)
        return read(path if os.path.isabs(path) else os.path.join(cwd or os.getcwd(), path))
    return reader


def _app(data):
    """state.app(), but a deskcheck.toml that cannot be read is no error where there is no record: the rule refuses
    nothing then, so the call goes on without application names."""
    try:
        return state.app(data)
    except Exception:
        if record.read(record.record_path()) == record.ABSENT:
            return None, None
        raise


def _decide(data, stage, cancelled):
    tool = data.get("tool_name")
    if tool not in SHELL_TOOLS + FILE_TOOLS:
        return None
    stage[0] = "reading deskcheck.toml"
    exe, process = _app(data)
    if not may_concern(call_text(data), tuple(app_names(exe, process))):
        return None
    stage[0] = "classifying"
    path = record.record_path()
    reader = _resolver(data.get("cwd"), read_script)
    judgements = classify_call(tool, data.get("tool_input"), exe, process, read_script=reader, read_file=reader,
                               record=path, read_project=_resolver(data.get("cwd"), project_name))
    judgement = next((j for j in judgements if j.kind in GUI_KINDS + PROTECTED_KINDS), None)
    if judgement is None:
        return None
    stage[0] = "reading the record"
    verdict = record.read(path)
    notice = verdict == record.ABSENT and judgement.kind in GUI_KINDS and not state.noticed(data)
    asks = verdict != record.ABSENT and data.get("permission_mode") in A.PROMPTING_MODES
    records = journal_records(_worktree(data)) if asks else True
    out = A.answer(judgement, verdict, data.get("permission_mode"), path, journal_records=records, notice=notice)
    if cancelled.is_set():  # past the deadline the hook already answered A4: no marker, no notice
        return None
    if notice and out is not None:
        state.mark_noticed(data)
    if asks:
        state.write_marker(data, judgement.kind)
    return out


def _worktree(data):
    return data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def _helper():
    """The Journal helper (deskcheck_journal.helper, the Journal's one writer), from the plugin's journal folder; None
    when it cannot be imported."""
    if JOURNAL not in sys.path:
        sys.path.insert(0, JOURNAL)
    try:
        from deskcheck_journal import helper
    except ImportError:
        return None
    return helper


def journal_records(worktree):
    """True when the checkout of `worktree` records its Journal (helper.recording_on): an allowed exception is then
    recorded, and the prompt says nothing of it."""
    helper = _helper()
    return helper is not None and helper.recording_on(worktree)


def record_exception(data):
    """PostToolUse of an allowed `ask`: take the call's marker and record one `host-exception`
    Event as hook:hostrule. No marker, no Event. A failure leaves the helper's gap marker and a warning for the
    session's next hook; it never changes the call's result."""
    action = state.take_marker(data)
    if action is None:
        return
    worktree = _worktree(data)
    helper = _helper()
    if helper is None or not helper.recording_on(worktree):
        return
    summary = "Host exception used: %s, approved by the test author" % A.DESCRIPTIONS.get(action, action)
    try:
        helper.record("host-exception", AGENT, summary, worktree=worktree, action=action)
    except Exception as err:
        helper.hook_failed(err, data.get("session_id"), worktree)


def effective_deadline():
    """DEADLINE, or the seconds TEST_DEADLINE_VARIABLE names: it only lengthens the deadline (a number at or below
    DEADLINE, or one that is not a finite number, is ignored)."""
    try:
        seconds = float(os.environ.get(TEST_DEADLINE_VARIABLE, ""))
    except ValueError:
        return DEADLINE
    if not math.isfinite(seconds) or seconds <= DEADLINE:
        return DEADLINE
    return seconds


def decide(data, deadline=None):
    """The hook's stdout JSON for the payload, or None for no output. No deadline given: effective_deadline()."""
    if deadline is None:
        deadline = effective_deadline()
    stage, result, cancelled = ["starting"], {}, threading.Event()

    def work():
        try:
            result["out"] = _decide(data, stage, cancelled)
        except Exception as e:  # any failure of the rule itself: A4, never a blocked call
            result["error"] = e

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(deadline)
    if worker.is_alive():
        cancelled.set()
        return A.cannot_run(A.why("deadline"))
    if "error" in result:
        return A.cannot_run(A.why(stage[0], result["error"]))
    return result["out"]
