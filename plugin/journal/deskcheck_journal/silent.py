"""Silent hooks: a stretch of 6 h or more with no Event while the Developer typed on the branch.

The hooks can go silent with no trace: a session whose hooks were loaded before a plugin change, `record` off for a
checkout, a configuration that cannot be read, a missing Python. Then prompts go unstamped and no `gap` follows. The
next session start finds such a stretch and records it: the timing hook calls check() at SessionStart, which appends
one `gap` and says so in one line of Agent context.

The stretch is the open one: from the Journal's last Event to this session start, when it is 6 h or more and at least
one prompt typed on this branch inside it has no `developer-message` within 10 s. The gap's `from` is that last Event
and its time is now, so the report's UNKNOWN span (from `from` to the gap) is that stretch. A stretch whose prompts
all have their stamp is an idle gap, not a silent hook. A stretch the hooks closed themselves (they came back inside a
running session: `/reload-plugins`, `record` turned back on, settings readable again) is not looked at: record it
with `gap` by hand. The check runs before the session start records anything of its own (imported runs, background
Facts), which would end the stretch.

The prompts come from this session's transcript folder (the folder of the payload's `transcript_path`, named after the
folder the session was started in): entries of type `user` whose `gitBranch` is the branch, outside a subagent, typed
by the Developer - not an entry whose `origin.kind` names someone else - and typed text that is not a meta entry, a
tool result, a compaction summary, an interrupt or a tag Claude Code writes (a task notification, a slash command's
lines, a message sent during a turn). One that waited in the queue counts at the time it was typed (`sentAtMs`), when
the hook stamps one typed in the terminal; its line stands where it ran. A session started in another folder keeps its
transcript elsewhere: its prompts are not seen. Their text is never kept. Interrupts fire no hook and are not
counted. Any Event ends the stretch, also one the hooks did not write (the Agent's own record, a GUI run): a silence
with such Events in it is missed.

Cheap: the transcripts are read only when the open stretch is 6 h or more, and only the files written since it began.
Every file is read through pathgate (a transcript folder behind a link is not read). Stdlib only; the hook fails open
around check().
"""
import json
import os
from datetime import datetime, timezone

from . import call as calls
from . import pathgate  # stdlib only: every file read here goes through the gate

SPAN = 6 * 3600  # seconds with no Event
WINDOW = 10  # seconds between a typed prompt and its developer-message
REASON = "hooks silent from {start} to {end}: {n} typed prompt(s) on this branch without a developer-message"
CONTEXT = ("Telemetry: the hooks recorded nothing on {branch} from {start} to {end} while {n} prompt(s) were typed; "
           "a gap is recorded for it (Event {id}).")
# Text Claude Code writes as a user entry that the Developer did not type (where the entry names no origin)
# - and, even from the Developer, what the hook may not stamp at its own time: a message sent during a turn (inserted
# later, in a system reminder) and a slash command's lines. Leaving one out counts fewer prompts, never a false gap.
NOT_TYPED = ("[Request interrupted by user", calls.TAG, "<command-name>", "<command-message>",
             "<command-args>", "<local-command-stdout>", "<local-command-stderr>", "<local-command-caveat>",
             "<bash-input>", "<bash-stdout>", "<bash-stderr>", "<user-prompt-submit-hook>", "<system-reminder>")


def _epoch(ts):
    """Seconds since the epoch of an ISO time, with or without a zone (a transcript's ends in Z); None if unreadable."""
    try:
        when = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp()


def events(path):
    """[(id, epoch, type)] of the Journal at `path`, unreadable lines left out."""
    out = []
    with pathgate.open_binary(path) as fh:
        for line in fh:
            try:
                event = json.loads(line)
                when = _epoch(event["ts"])
                if when is not None:
                    out.append((int(event["id"]), when, event.get("type")))
            except (ValueError, KeyError, TypeError):
                continue
    return out


def _typed(entry, branch):
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return False
    if entry.get("isCompactSummary") or entry.get("isVisibleInTranscriptOnly"):
        return False
    if entry.get("gitBranch") != branch:
        return False
    origin = entry.get("origin")
    if isinstance(origin, dict) and origin.get("kind") != "human":  # the entry says someone else wrote it
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, list):  # a tool result, or a prompt sent as parts: its text parts count
        parts = [p for p in content if isinstance(p, dict)]
        if any(p.get("type") == "tool_result" for p in parts):
            return False
        content = "\n".join(p.get("text", "") for p in parts if p.get("type") == "text")
    return isinstance(content, str) and content.strip() != "" and not content.lstrip().startswith(NOT_TYPED)


def _when(entry):
    """The time the entry's prompt was typed; None when it is not known (a queued one without `sentAtMs`)."""
    if entry.get("promptSource") == "queued":
        sent = entry.get("sentAtMs")
        return sent / 1000 if isinstance(sent, (int, float)) else None
    return _epoch(entry.get("timestamp"))


def prompts(folder, branch, since):
    """Epoch times of the typed prompts of `branch` in the transcripts of `folder` written at `since` or later, each
    entry once (a resumed session's transcript repeats earlier entries)."""
    found = {}
    # A quick filter before the JSON parse, whatever the spacing: the branch as a JSON string, and "user"
    needle = json.dumps(branch, ensure_ascii=False).encode("utf-8")
    try:
        names = [n for n in pathgate.listdir(folder) if n.endswith(".jsonl")]
    except OSError:
        return []
    for name in names:
        path = os.path.join(folder, name)
        try:
            if pathgate.stat_of(path).st_mtime < since:
                continue
            with pathgate.open_binary(path) as fh:
                for line in fh:
                    if needle not in line or b'"user"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    when = _when(entry)
                    if when is not None and when >= since and _typed(entry, branch):
                        found[entry.get("uuid") or (name, when)] = when
        except OSError:
            continue
    return sorted(found.values())


def open_stretch(journal_events, now):
    """(last id, its time) when the Journal's last Event is SPAN or more before `now`, else None."""
    if not journal_events:
        return None
    last_id, last_ts, _ = max(journal_events, key=lambda e: e[0])
    return (last_id, last_ts) if now - last_ts >= SPAN else None


def unstamped(journal_events, typed, start, end):
    """The typed prompts strictly inside (start, end) with no developer-message within WINDOW seconds."""
    stamps = [when for _, when, t in journal_events if t == "developer-message"]
    return [p for p in typed if start < p < end and not any(abs(p - s) <= WINDOW for s in stamps)]


def _iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).astimezone().replace(microsecond=0).isoformat()


def check(worktree, transcript_path, now=None):
    """At SessionStart: a gap for the open silent stretch; -> the lines of Agent context ([] when none). Raises what
    the helper raises; the hook fails open around it."""
    from . import helper
    if not transcript_path:
        return []
    journal = helper.Journal(worktree)
    if not journal.branch or journal.path is None or not pathgate.isfile(journal.path):
        return []
    now = now if now is not None else datetime.now(timezone.utc).timestamp()
    journal_events = events(journal.path)
    stretch = open_stretch(journal_events, now)
    if stretch is None:
        return []
    last_id, start = stretch
    n = len(unstamped(journal_events, prompts(os.path.dirname(transcript_path), journal.branch, start), start, now))
    if not n:
        return []
    # Another session that started at the same time may have recorded it meanwhile: its gap is the last Event now
    if open_stretch(events(journal.path), now) != stretch:
        return []
    reason = REASON.format(start=_iso(start), end=_iso(now), n=n)
    gap_id = helper.record("gap", "hook:telemetry_timing", worktree=worktree, **{"from": last_id, "reason": reason})
    return [CONTEXT.format(branch=journal.branch, start=_iso(start), end=_iso(now), n=n, id=gap_id)]
