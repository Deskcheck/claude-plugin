#!/usr/bin/env python
"""Claude Code hook (SessionStart, UserPromptSubmit, Stop, SessionEnd, Pre/PostToolUse on AskUserQuestion):
the Journal's timing stamps.

SessionStart      where this machine records ([journal] record), on a branch other
                  than the default one ([journal] default_branch): one line of Agent context - the
                  Journal is active (last id N), or the Agent must apply the branch-ownership
                  procedure of [journal] ownership_doc (without one: ask the Developer) and start a
                  Journal before investigating. With [journal] auto_start = true the hook starts that
                  Journal itself (a late start when the branch already holds work) and says so.
                  Also a line when the plugin copy is older than its marketplace (deskcheck_journal.stale).
UserPromptSubmit  records a `developer-message` Event: its time only. The prompt text is never
                  read into the Journal, a file, or any output. A background task's
                  `<task-notification>` is not the Developer: it records no message, only the
                  Fact of the background run it names (deskcheck_journal.background). A message queued behind
                  /clear fires this event twice, when it is typed and when it runs in the new session, and
                  nothing in the call tells the two apart: both are recorded.
Stop              records a `turn-end` Event.
SessionEnd        records no Event of its own: the session's transcript is read once more for the
                  notifications of its background runs, and each of its runs still pending is
                  recorded as UNKNOWN `background`, the commits of its background calls as git has
                  them (background.end_session).
SessionStart and Stop also record the Facts of background runs whose notification is in the
session transcript, and a run still pending a day after its launch as UNKNOWN `background` (a
commit call's commits as git has them); in a checkout that records nothing, or is gone, it is dropped then.
SessionStart and Stop also import the GUI fleet's run records (helper.import_runs_if_changed):
silent, and one scandir when nothing changed.
SessionStart also records a `gap` when the Journal's last Event is 6 h or more old and the Developer typed on the
branch since with no stamp (the hooks were silent), and says so in one line (deskcheck_journal.silent).
SessionStart also makes the Journal's configuration cache check (journal_config.ensure): one
`deskcheck config --resolved --json` call only when the cache is stale (a toml file or the runner changed, or there is no
cache yet, or the last call failed), nothing otherwise - on every machine, since `record` comes from it. Every other
hook makes the same check through the helper (the Journal's paths and `record` come from it) but leaves a failed call
final for the session.
PreToolUse /      on AskUserQuestion: the dialog opening is a `turn-end`, the answer a
PostToolUse       `developer-message` - no UserPromptSubmit fires for an answer given there.
                  The questions and answers are never read.

The Journal's `developer-message` id is the message id a `human-intervention --message` links
to; intervention time = message time - preceding turn-end time.
Fails open: any error exits 0, warns the Agent once per session (additionalContext on
UserPromptSubmit; Stop cannot carry it and leaves it pending for the next hook that can, which
emits it even when it succeeds) and leaves the marker from which the helper appends a gap with the
next good record. `[journal] record` and an existing Journal gate every write; where this
machine does not record, every event is silent. Contract: journal/README.md.
"""
import io
import json
import sys

AGENT = "hook:telemetry_timing"
ACTIVE = ("Telemetry: Journal active for {branch}, last id {last}. "
          "Record Events through the journal skill.")
# [journal] auto_start: the hook started the Journal itself
STARTED = ("Telemetry: Journal started for {branch} ([journal] auto_start), last id {last}. "
           "Record Events through the journal skill.")
NO_JOURNAL = ("Telemetry: no Journal for {branch}. Apply the branch-ownership procedure in {doc}; if this "
              "is the Developer's branch and you will work it, start a Journal before "
              "investigating; otherwise say nothing about telemetry.")
# Without [journal] ownership_doc there is no procedure to name - the Developer is asked.
NO_JOURNAL_ASK = ("Telemetry: no Journal for {branch}. Before its first Event, ask the Developer whether {branch} is "
                  "their branch; if it is and you will work it, start a Journal before investigating; otherwise say "
                  "nothing about telemetry.")
NO_CONFIG = ("Telemetry: the Journal's settings ([journal] in deskcheck.toml, .deskcheck/journal.toml or "
             "deskcheck.local.toml) cannot be read, so nothing is recorded for {branch} until they can.")
# Never `git sparse-checkout reapply`: it deletes ignored files outside the cone (measured, git 2.39.1). --worktree:
# git sparse-checkout sets index.sparse in the worktree's own config, which wins over the repository's.
RECORD_UNKNOWN = ("Telemetry: nothing is recorded for {branch}: the project root's deskcheck.local.toml sets [journal] "
                  "record and the repository's index cannot be read (a split or sparse index, say) to tell whether the "
                  "repository brings that file. {fix}, or let git write a normal index: for a split one git config "
                  "core.splitIndex false, then git update-index --no-split-index; for a sparse one git config "
                  "--worktree index.sparse false, then git update-index --force-write-index.")
RECORD_UNKNOWN_FIX = ("Set record in this machine's deskcheck.local.toml instead (it counts only when it and its folder "
                      "are no link and belong to Administrators, SYSTEM or your account)")
# The machine's file sets record already (the two answers differ): the project root's file is the one to change.
RECORD_UNKNOWN_FIX_ROOT = ("As this machine's deskcheck.local.toml sets record already, remove record from the "
                           "project root's deskcheck.local.toml")
# The machine's file has to answer and names a record nobody can tell: that file is the cause, whatever the index says.
RECORD_UNTOLD = ("Telemetry: nothing is recorded for {branch}: this machine's deskcheck.local.toml sets [journal] record, "
                 "and its value cannot be read (a typo in the file, or a Python older than 3.11). Correct that file, or "
                 "run a newer Python.")
STAMPS = {"UserPromptSubmit": "developer-message", "Stop": "turn-end"}
# A question dialog: its answer is the Developer's message, the dialog opening ends the Agent's
# turn - no UserPromptSubmit fires for it.
QUESTION_TOOL = "AskUserQuestion"
QUESTION_STAMPS = {"PreToolUse": "turn-end", "PostToolUse": "developer-message"}
CAUSES = {"SessionStart": "session start", "UserPromptSubmit": "a Developer message",
          "Stop": "a turn end", "SessionEnd": "a session end", "PreToolUse": "a question dialog",
          "PostToolUse": "a question dialog"}


def _with_drift(text, root):
    from . import skills  # a plugin update may have renamed a mapped skill
    drift = skills.warning(root)
    return text + " " + drift if drift else text


def session_context(worktree, recording=True):
    from . import helper
    if not recording:  # This machine does not record here - silent, unless its settings cannot be read at all or its
        # local files leave `record` unknown (record_unknown)
        root = helper.branch_and_root(worktree)[1]
        if not root:
            return None
        config = helper.settings(root)
        if config["paths_known"] and not config["record_unknown"]:
            return None
    status = helper.status(worktree)
    if status["reason"] in ("record_off", "no_branch", "not_opted_in", "not_own"):
        return None
    root = helper.branch_and_root(worktree)[1] or worktree
    if helper.is_default_branch(root, status["branch"]):  # Never a Journal there (resolved here only)
        return None
    if status["reason"] == "no_config":  # No folder known, so no Journal to name or start
        return NO_CONFIG.format(branch=status["branch"])
    if status["reason"] == "record_unknown":
        from . import config as journal_config
        record = journal_config.machine_record()
        if record is journal_config.UNTOLD:
            return RECORD_UNTOLD.format(branch=status["branch"])
        fix = RECORD_UNKNOWN_FIX if record in (None, journal_config.UNREADABLE) else RECORD_UNKNOWN_FIX_ROOT
        return RECORD_UNKNOWN.format(branch=status["branch"], fix=fix)
    if status["journal"]:
        last = status["last_id"] if status["last_id"] is not None else "unknown (unreadable)"
        return _with_drift(ACTIVE.format(branch=status["branch"], last=last), root)
    if helper.auto_skipped(helper.settings(root), status["branch"]):  # a land line: no Journal, nothing to say
        return None
    started = helper.auto_start(AGENT, worktree)  # [journal] auto_start; None: off, or the start was refused
    if started:
        return _with_drift(STARTED.format(branch=status["branch"], last=started["ids"][-1]), root)
    doc = helper.settings(root)["ownership_doc"]  # Named only when the project names one
    if doc:
        return NO_JOURNAL.format(branch=status["branch"], doc=doc)
    return NO_JOURNAL_ASK.format(branch=status["branch"])


def ensure_config(worktree):
    """The Journal's settings, resolved by the Deskcheck runner and cached in the state dir (journal_config); the
    runner is asked only when the cache is stale, so a session start with a warm cache spawns nothing; a failed
    last call counts as stale here, once per session start. On every machine: `record` comes from it.
    Silent and fail-open: without a runner nothing is spawned; the files answer (journal_config's fallback)."""
    try:
        from . import config as journal_config
        from . import helper
        journal_config.ensure(helper.branch_and_root(worktree)[1] or worktree, retry_failed=True)
    except Exception:
        return


def background_runs(payload, worktree, event, prompt=None, stream=None):
    """The Facts of background runs that have ended (deskcheck_journal.background), of this session's runs only when
    the payload names its transcript: from a notification `prompt`, else from the session transcript; at SessionEnd
    each of the session's runs still pending as UNKNOWN `background`; then a record launched more than a day ago as
    UNKNOWN `background`; a commit call's commits as git has them. In a checkout known to record nothing
    (helper.records_nothing) a record launched more than a day ago is dropped. The prompt text is read for its task ids
    and statuses only, never kept. Fails open like every write here."""
    from . import helper
    try:
        from . import background
        if not background.pending(worktree):
            return
        if not helper.recording_on(worktree):
            if helper.records_nothing(worktree):
                background.discard(worktree)
            return
        from . import call as calls
        transcript = calls.of(payload).transcript
        if prompt is not None:
            background.resolve(worktree, prompt, transcript)
            return
        if event == "SessionEnd":
            background.end_session(worktree, transcript)
        else:
            background.resolve_from_transcript(worktree, transcript)
        background.expire(worktree)
    except Exception as err:
        helper.hook_failed(err, payload.get("session_id"), worktree, event, stream=stream)


def settles(payload):
    """The events whose hook settles background runs (background_runs): SessionStart, Stop, SessionEnd and a
    notification prompt - for the session's own folder and, by runs_elsewhere, for its runs in other checkouts."""
    from . import call as calls
    event = payload.get("hook_event_name")
    return event in ("SessionStart", "Stop", "SessionEnd") or (
        event == "UserPromptSubmit" and calls.is_notification(payload.get("prompt")))


def runs_elsewhere(payload, worktree, event, stream=None):
    """SessionStart, Stop, SessionEnd and a notification prompt also settle this session's background runs that belong
    to another checkout than `worktree` (a call that moved into a recording worktree started them): background_runs
    there, its warning on `stream` (SessionStart: one JSON document on stdout). Only in an own checkout (ownrepo): of
    another repository's folder a record names, only its `.git` is read, to tell whether the checkout is gone."""
    from . import call as calls
    from . import ownrepo
    prompt = payload.get("prompt") if event == "UserPromptSubmit" else None
    try:
        from . import background
        transcript = calls.of(payload).transcript
        others = background.elsewhere(worktree, transcript)
    except Exception:
        return
    for other in others:
        try:
            if background.gone(other):  # a removed worktree: nobody else settles its records
                background.discard_elsewhere(other, transcript)
            elif ownrepo.is_own(other, base=worktree):
                background_runs(payload, other, event, prompt=prompt, stream=stream)
        except Exception:
            continue


def silent_hooks(payload, worktree):
    """At SessionStart: a `gap` for the open stretch in which the hooks recorded nothing while the Developer typed on
    the branch (deskcheck_journal.silent); -> its lines of Agent context. Fails open and quiet: a check that cannot
    read the transcripts or the Journal is not a failed recording, so it leaves no gap marker and no Agent warning,
    one line on stderr only."""
    from . import helper
    try:
        from . import silent
        if not helper.recording_on(worktree):
            return []
        from . import call as calls
        return silent.check(worktree, calls.of(payload).transcript)
    except Exception as err:
        sys.stderr.buffer.write(("[telemetry] silent-hooks check skipped: %s\n" % type(err).__name__)
                                .encode("utf-8"))
        return []


def _stale_only():
    """SessionStart outside every own checkout: only the stale plugin copy's line, said on every machine."""
    from . import stale
    text = stale.warning()
    if text:
        sys.stdout.buffer.write((json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                                    "additionalContext": text}},
                                            ensure_ascii=False) + "\n").encode("utf-8"))


def main(payload):
    from . import call as calls
    from . import helper
    this = calls.of(payload)
    event = this.event
    # The own checkout the call records in (the Call's record); the session's folder in no own checkout records
    # nothing and runs no git there (the maintainer's ruling, 2026-12-18): its stamps are lost meanwhile.
    worktree = this.record_root
    if worktree is None:
        if event == "SessionStart":
            _stale_only()
        return
    warning = io.StringIO()  # SessionStart: one JSON document on stdout
    if event == "SessionStart":
        # First, and on every machine: `record` - whether this machine records here - comes from this config,
        # and every later read of it (the backstop's Journal paths) finds the entry this check left, so a
        # failing runner is asked once per session start, not twice.
        ensure_config(worktree)
    if settles(payload):
        runs_elsewhere(payload, worktree, event, stream=warning if event == "SessionStart" else None)
    recording = helper.record_enabled(worktree)
    if not recording and settles(payload):
        # What waits since recording was on is dropped after a day
        background_runs(payload, worktree, event, stream=warning if event == "SessionStart" else None)
    if not recording and event != "SessionStart":
        return  # this machine does not record here - nothing recorded, nothing said
    silent_lines = []
    if recording:
        try:
            # A Journal lost between sessions or in the Developer's own terminal comes back.
            helper.backstop(worktree, CAUSES.get(event, "a hook"))
        except Exception as err:
            helper.hook_failed(err, payload.get("session_id"), worktree, event,
                                  stream=warning if event == "SessionStart" else None)
            if event != "SessionStart":
                return
        if event == "SessionStart":
            # Before the runs and background Facts below are recorded: they are stamped now and would end the stretch
            silent_lines = silent_hooks(payload, worktree)
        if event in ("SessionStart", "Stop"):
            # The GUI fleet's finished runs join the Journal; silent, one scandir when unchanged.
            helper.import_runs_if_changed(worktree)
        if settles(payload) and event != "UserPromptSubmit":  # a notification prompt: below, with its text
            background_runs(payload, worktree, event, stream=warning if event == "SessionStart" else None)
            if event == "SessionEnd":
                return
    if event == "SessionStart":  # where this machine does not record, only the unreadable settings can speak
        answer = json.loads(warning.getvalue().splitlines()[0]) if warning.getvalue() else {  # the first warning
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ""}}
        context = answer["hookSpecificOutput"]
        lines = [session_context(worktree, recording)] + silent_lines
        from . import stale  # a plugin copy older than its marketplace runs old hooks: said on every machine
        lines.append(stale.warning())
        text = "\n".join(t for t in lines if t)
        if text:
            context["additionalContext"] = "\n".join(
                t for t in (context["additionalContext"], text) if t)
        if context["additionalContext"]:
            sys.stdout.buffer.write((json.dumps(answer, ensure_ascii=False) + "\n")
                                    .encode("utf-8"))
        return
    if event == "UserPromptSubmit" and settles(payload):
        background_runs(payload, worktree, event, prompt=payload.get("prompt"))
        return
    if event in QUESTION_STAMPS:
        if payload.get("tool_name") != QUESTION_TOOL:
            return
        type_ = QUESTION_STAMPS[event]
    else:
        type_ = STAMPS.get(event)
    if not type_ or not helper.recording_on(worktree):
        return
    try:
        helper.record(type_, AGENT, worktree=worktree, origin=this.origin)
    except Exception as err:
        helper.hook_failed(err, payload.get("session_id"), worktree, event)
        return
    helper.pending_warning(payload.get("session_id"), event)


def cli():
    """The hook's entry (../hooks/timing.py)."""
    try:
        from . import helper
        helper.remember_branch()  # one process, one branch: ask git once
        main(helper.read_hook_payload())  # `record` decides inside
    except Exception as exc:  # never block the Developer's message or the turn
        sys.stderr.buffer.write(("[telemetry] hook failed: %s — work continues\n"
                                 % type(exc).__name__).encode("utf-8"))
    sys.exit(0)
