"""The host rule's PreToolUse hook: the payload in, the answer out. Run by the
Journal's fastpath.py in guard mode, after may_concern() matched; fastpath merges the answer with the guard's. An
`ask` leaves the call's exception marker, which fastpath's PostToolUse (facts mode) hands to record_exception() once
the test author allowed the call. When the merged answer asks, fastpath prints it and calls record_question(): the
Journal then holds the question, whatever becomes of the call and its marker.

The work runs in a worker thread under DEADLINE: an exception, or the deadline, gives A4 (no decision, a warning), so
the hook never blocks a call on its own failure and stays well inside the hook's 10 s timeout. The tests lengthen
the deadline with TEST_DEADLINE_VARIABLE, so a busy machine does not turn their answer into A4."""
import math
import os
import sys
import threading

from . import JOURNAL, calls, call_text, may_concern, pathgate, record, state
from . import answer as A
from .classify import (EXCEPTION_KINDS, FILE_TOOLS, GUI_KINDS, PROTECTED_KINDS, PROJECT_EXTENSIONS, SCRIPT_LIMIT,
                       SHELL_TOOLS, app_names, assembly_name, classify_call)

DEADLINE = 3  # seconds; the hook's timeout in hooks.json is 10
# For the tests only: seconds in place of DEADLINE. The DESKCHECK_TEST_ prefix: the runner refuses any other unknown
# DESKCHECK_ name in its environment, and the tests' variable reaches every process they start. Not clamped:
# the tests start the hook themselves, not under hooks.json's 10 s, and two gates at once missed even 7 s; their own
# subprocess timeout guards a hang. Without the variable the deadline is DEADLINE, as in production.
TEST_DEADLINE_VARIABLE = "DESKCHECK_TEST_HOSTRULE_DEADLINE"
AGENT = "hook:hostrule"  # the one writer of the two host-exception Events (the helper's VERDICT_OWNER)
asked = None  # decide(): the host exception (EXCEPTION_KINDS) this process's call is asked about; one call per process


def read_script(path):
    """A script's text for the classifier: UTF-8 (a byte-order mark tolerated, a stray byte replaced), or None when it
    cannot be read, is no file, is over SCRIPT_LIMIT bytes, or is a path pathgate refuses (another machine, a device,
    a link on the way): the rule runs before the permission decision and never opens one, as that would contact
    another machine, which may be sent the developer's credentials."""
    try:
        data = pathgate.read_bytes(path, SCRIPT_LIMIT)
    except (OSError, ValueError):
        return None
    return data.decode("utf-8-sig", "replace")


def project_name(path):
    """The name of what `dotnet run --project <path>` builds (classify.assembly_name). `path` is a project file or a
    folder that holds exactly one (as dotnet run requires); None when there is none, it cannot be read, or pathgate
    refuses it."""
    try:
        if pathgate.isdir(path):
            found = [n for n in pathgate.listdir(path) if n.lower().endswith(PROJECT_EXTENSIONS)]
            if len(found) != 1:
                return None
            path = os.path.join(path, found[0])
    except (OSError, ValueError):
        return None
    text = read_script(path) if path.lower().endswith(PROJECT_EXTENSIONS) else None
    return None if text is None else assembly_name(path, text)


def _absolute(folder, path):
    """A path as the call names it: `~` expanded, a relative path taken from the call's folder (the Journal's
    Call.folder: the payload's cwd, else the project, else this process's folder - the one base of the call)."""
    path = os.path.expanduser(path)
    return path if os.path.isabs(path) else os.path.join(folder, path)


def read_script_at(folder, path):
    return read_script(_absolute(folder, path))


def project_name_at(folder, path):
    return project_name(_absolute(folder, path))


def _resolver(folder, read):
    """A reader of a path as the call names it (_absolute)."""
    return lambda path: read(_absolute(folder, path))


def _app(data):
    """state.app(), but a deskcheck.toml that cannot be read is no error where there is no record: the rule refuses
    nothing then, so the call goes on without application names."""
    try:
        return state.app(data)
    except Exception:
        if record.read(record.record_path()) == record.ABSENT:
            return None, None
        raise


def _concerns(data, exe, process):
    """The pre-filter with the names deskcheck.toml gives now, where fastpath asked with the cached ones."""
    return may_concern(call_text(data), tuple(app_names(exe, process)))


def _decide(data, stage, cancelled, exception=None):
    """The rule's answer; the kind of host exception it asks about is appended to the list `exception`."""
    tool = data.get("tool_name")
    if tool not in SHELL_TOOLS + FILE_TOOLS:
        return None
    stage[0] = "reading deskcheck.toml"
    exe, process = _app(data)
    if not _concerns(data, exe, process):
        return None
    stage[0] = "classifying"
    path = record.record_path()
    this = calls.of(data)
    reader = _resolver(this.folder, read_script)
    judgements = classify_call(tool, data.get("tool_input"), exe, process, read_script=reader, read_file=reader,
                               record=path, read_project=_resolver(this.folder, project_name))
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
    if asks and judgement.kind in EXCEPTION_KINDS:  # only a host exception has an Event, so a marker
        state.write_marker(data, judgement.kind)  # both copies: losing either folder loses no Event
        if exception is not None:
            exception.append(judgement.kind)
    return out


def _worktree(data):
    """The own checkout the Journal is asked about - the Call's record: the repository of the call's folder when it is
    own - or None (the Journal is not asked: never a repository only because the session went into it, whose
    deskcheck.local.toml would decide what runs there)."""
    return calls.of(data).record_root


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
    return worktree is not None and helper is not None and helper.recording_on(worktree)


def record_question(data, late=False):
    """PreToolUse whose merged answer asks: one `host-exception-asked` Event for the host exception decide() asked about.
    Nothing where it asked about none, or where the checkout does not record. `late`: the hook has no time left for the
    Journal's lock, so only the gap marker is left."""
    if asked is not None:
        _record(data, "host-exception-asked", "Host exception asked: %s", asked, late)


def record_exception(data):
    """PostToolUse of an allowed `ask`: take the call's marker and record one `host-exception` Event as hook:hostrule.
    Without a marker that names the action, the call's question in the Journal names it; neither, no Event."""
    action = state.take_marker(data)
    if action is None:
        worktree, helper = _worktree(data), _helper()
        if worktree is None or helper is None or not helper.recording_on(worktree) \
                or not _concerns(data, *_app(data)):
            return
        action = helper.asked_action(worktree, data.get("tool_use_id"))
    if action is not None:
        _record(data, "host-exception", "Host exception used: %s, approved by the test author", action)


def _record(data, type_, summary, action, late=False):
    """One Event of the call where its checkout records. A failure leaves the helper's gap marker and a warning for the
    session's next hook; it never changes the hook's answer or the call's result."""
    worktree = _worktree(data)
    helper = _helper()
    if worktree is None or helper is None or not helper.recording_on(worktree):
        return
    try:
        if late:
            raise TimeoutError("no time left to record")
        helper.record(type_, AGENT, summary % A.DESCRIPTIONS.get(action, action), worktree=worktree,
                      origin=calls.of(data).origin, action=action)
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
    global asked
    asked, exception = None, []
    if deadline is None:
        deadline = effective_deadline()
    stage, result, cancelled = ["starting"], {}, threading.Event()

    def work():
        try:
            result["out"] = _decide(data, stage, cancelled, exception)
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
    asked = exception[0] if exception else None
    return result["out"]
