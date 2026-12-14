"""A build or unit-test run launched in the background: its Fact waits for the run's end.

Claude Code has no hook event for a finished background task, and the PostToolUse of a background call carries the
task id (`tool_response.backgroundTaskId`) but no exit code. The end arrives as a `<task-notification>` naming the
task, its status and, in its summary, the exit code: as the prompt of a UserPromptSubmit between turns, and as a
line of the session's transcript.

So the facts hook writes, per run, a pending record into the Journal's state folder instead of a Fact (remember);
a later hook call of the same session that sees the notification records the Fact and deletes the record (resolve).
The record holds what PASS and what FAIL would record (the facts hook's own reading of the command line at launch): a
run whose exit code is not the command's stays UNKNOWN whatever the notification says. A record still pending when its
session ends is recorded as UNKNOWN `background` (end_session), and one never resolved (a session that crashed) a day
after its launch (expire), so the run is never lost and never counted twice.

The record: <state folder>/bg-<key>-<session>-<task>-<n>.json, the key fastpath.pending_key's of the run's checkout (a
hook finds its worktree's records by name alone), the session a short hash of its transcript's path, n the run's place
in the command; JSON {worktree, task_id, type, evidence, fallback, outcomes, transcript, offset, ts, attempts}.
Deleting it claims it: of two hook calls that see the same notification, only the one whose delete succeeds records.
A record whose Fact cannot be recorded is put back for a later call, and dropped after MAX_ATTEMPTS failures.

Stdlib only. Callers keep the hooks' contract: never a decision, never a changed result; errors go to their own
fail-open handling.
"""
import hashlib
import json
import os
import re
import sys
import time

from . import HOOKS

if HOOKS not in sys.path:  # the fast path: the checkout key its filter shares with this module
    sys.path.insert(0, HOOKS)
import fastpath  # noqa: E402

AGENT = "hook:telemetry_facts"  # the facts hook's agent: the Fact is the run's, recorded late
NOTIFICATION = re.compile(r"<task-notification>(.*?)</task-notification>", re.DOTALL)
TASK_ID = re.compile(r"<task-id>\s*([^<]*?)\s*</task-id>")
STATUS = re.compile(r"<status>\s*([^<]*?)\s*</status>")
SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.DOTALL)
# The exit code ends the summary (`... failed with exit code 1`, `... completed (exit code 0)`); an earlier one is the
# command's own text, quoted in it.
EXIT_CODE = re.compile(r"exit code (-?\d+)\)?\.?\s*$")
TAG = "<task-notification>"
UNRESOLVED = "background"  # the evidence of a run whose end was never seen (and of one launched without a task id)
MAX_AGE = 86400
CHUNK = 4 * 1024 * 1024  # the most of a transcript one hook call reads
TAIL = 256 * 1024  # how far back from its end at launch a transcript is read
OFFSET = ".offset"  # a record's sidecar: how far its transcript has been read
MAX_ATTEMPTS = 3  # failed recordings of one record before it is dropped
EVIDENCE = 200  # the longest evidence recorded, the suffix included


def _folder():
    from . import helper
    return str(helper.state_dir())


def _prefix(worktree):
    return fastpath.PENDING + fastpath.pending_key(worktree) + "-"


def _checkout(worktree):
    return os.path.normcase(fastpath.checkout_of(worktree) or os.path.abspath(worktree))


def _transcript(path):
    """A transcript path as compared: normalised, None without one."""
    return os.path.normcase(os.path.abspath(path)) if path else None


def _session(transcript):
    """The session part of a record's name: eight hex digits of its transcript path's hash."""
    return hashlib.sha1((_transcript(transcript) or "").encode("utf-8", "replace")).hexdigest()[:8]


def remember(worktree, task_id, type_, evidence, transcript, index=0, outcomes=None, fallback=None, offset=0):
    """A pending record for the run `index` of a background call: its Fact type, its evidence, what PASS and FAIL
    would record ({"PASS": [verdict, evidence], "FAIL": [...]}; by default the verdict itself with `evidence`), the
    evidence to record instead when the summary check refuses the run's own (`fallback`), the transcript the
    notification will be written to, and the byte offset its reading starts at."""
    folder = _folder()
    os.makedirs(folder, exist_ok=True)
    task = re.sub(r"[^\w]", "_", str(task_id))[:64]
    name = "%s%s-%s-%d%s" % (_prefix(worktree), _session(transcript), task, index, fastpath.PENDING_EXT)
    record = {"worktree": fastpath.checkout_of(worktree) or os.path.abspath(worktree), "task_id": str(task_id),
              "type": type_, "evidence": evidence, "fallback": fallback or evidence,
              "outcomes": outcomes or {"PASS": ["PASS", evidence], "FAIL": ["FAIL", evidence]},
              "transcript": transcript, "offset": offset, "ts": time.time()}
    path = os.path.join(folder, name)
    temp = "%s.tmp-%d" % (path, os.getpid())  # whole or nothing: a reader never sees half a record
    with open(temp, "w", encoding="utf-8") as fh:
        json.dump(record, fh)
    os.replace(temp, path)


def pending(worktree, transcript=None):
    """This worktree's pending records (one scandir of the state folder), oldest first; each with `_path`, its file;
    with a `transcript`, only the records of that session. A record that cannot be read is left out."""
    prefix, mine, found = _prefix(worktree), _checkout(worktree), []
    session = _transcript(transcript)
    try:
        with os.scandir(_folder()) as entries:
            names = [e.path for e in entries if e.name.startswith(prefix) and e.name.endswith(fastpath.PENDING_EXT)]
    except OSError:
        return []
    for path in names:
        try:
            with open(path, encoding="utf-8") as fh:
                record = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(record, dict) or os.path.normcase(str(record.get("worktree"))) != mine:
            continue  # a key shared by chance: another worktree's record
        if session and _transcript(record.get("transcript")) != session:
            continue  # another session's run
        record["_path"] = path
        found.append(record)
    return sorted(found, key=lambda r: (r.get("ts") or 0, r["_path"]))


def notifications(text):
    """{task id: (status, exit code or None)} of every `<task-notification>` in `text`."""
    found = {}
    for body in NOTIFICATION.findall(text or "") if isinstance(text, str) else ():
        task, status = TASK_ID.search(body), STATUS.search(body)
        if not task or not task.group(1):
            continue
        summary = SUMMARY.search(body)
        code = EXIT_CODE.search(summary.group(1).strip()) if summary else None
        found[task.group(1)] = ((status.group(1).lower() if status else ""), int(code.group(1)) if code else None)
    return found


def verdict_of(status, code):
    """failed -> FAIL whatever the code (the tool itself says the command failed); completed -> PASS, or FAIL with an
    exit code other than 0; anything else -> UNKNOWN."""
    if status == "failed":
        return "FAIL"
    if status != "completed":
        return "UNKNOWN"
    return "PASS" if code in (None, 0) else "FAIL"


def _suffix(status, code):
    if code is not None:
        return " (background, exit code %d)" % code
    return " (background)" if status in ("completed", "failed") else " (background, %s)" % (status or "no status")


def _claim(record):
    """Delete the record: True for the one caller whose delete succeeded."""
    try:
        os.unlink(record["_path"])
        return True
    except OSError:
        return False


def _put_back(record):
    data = {k: v for k, v in record.items() if k != "_path"}
    temp = "%s.tmp-%d" % (record["_path"], os.getpid())
    with open(temp, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(temp, record["_path"])


def _record(record, verdict, evidence, fallback, suffix=""):
    """The run's one Fact, its evidence cut so that the `suffix` always survives; the fallback evidence when the
    summary check refuses the run's own. A failure puts the record back with one attempt more, so a later call can
    still record it (it keeps its launch time, so it still expires), drops it after MAX_ATTEMPTS, and raises."""
    from . import helper
    keep = EVIDENCE - len(suffix)
    try:
        try:
            helper.record(record["type"], AGENT, worktree=record["worktree"], verdict=verdict,
                          evidence=evidence[:keep] + suffix)
        except helper.TelemetryError as err:
            if err.code != "journal.summary_rejected":
                raise
            helper.record(record["type"], AGENT, worktree=record["worktree"], verdict=verdict,
                          evidence=fallback[:keep] + suffix)
    except Exception:
        record["attempts"] = int(record.get("attempts") or 0) + 1
        if record["attempts"] < MAX_ATTEMPTS:
            _put_back(record)
        else:
            _drop(record["_path"] + OFFSET)
        raise


def _settle(record, status, code):
    if not _claim(record):
        return 0
    seen = verdict_of(status, code)
    if seen == "UNKNOWN":
        verdict, evidence = "UNKNOWN", record["evidence"]
    else:
        verdict, evidence = (record.get("outcomes") or {}).get(seen) or [seen, record["evidence"]]
    _record(record, verdict, evidence, record.get("fallback") or record["evidence"], _suffix(status, code))
    return 1


def _give_up(record):
    """Record a run whose end was never seen as UNKNOWN `background`; -> 1 when this call claimed it."""
    if not _claim(record):
        return 0
    _drop(record["_path"] + OFFSET)
    _record(record, "UNKNOWN", UNRESOLVED, UNRESOLVED)
    return 1


def resolve(worktree, text, transcript=None):
    """Record the Fact of every pending record of this worktree (of the session of `transcript`, when given) whose task
    a notification in `text` names; -> how many were recorded."""
    found = notifications(text)
    if not found:
        return 0
    done = 0
    for record in pending(worktree, transcript):
        if record.get("task_id") in found:
            done += _settle(record, *found[record["task_id"]])
    return done


def launch_offset(transcript, back=TAIL):
    """Where a new record's transcript reading starts: the first whole line in the last `back` bytes of the
    transcript as it is at launch (a task that fails at once may be written before the launch's hook runs); 0
    without a transcript."""
    try:
        with open(transcript, "rb") as fh:
            size = fh.seek(0, os.SEEK_END)
            if size <= back:
                return 0
            fh.seek(size - back)
            tail = fh.read(back)
    except (OSError, TypeError, ValueError):
        return 0
    cut = tail.find(b"\n")
    return size - back + cut + 1 if cut >= 0 else size


def _delivered(entry):
    """The notifications a transcript line delivers: a queue-operation's content, a queued_command attachment's prompt,
    a user message (its string content or a text block) that starts with the notification. Never a tool result or the
    agent's own text: a notification quoted there (grep output, an answer) is not one."""
    if not isinstance(entry, dict):
        return []
    kind = entry.get("type")
    if kind == "queue-operation":
        texts = [entry.get("content")]
    elif kind == "attachment":
        attachment = entry.get("attachment")
        texts = [attachment.get("prompt")] if isinstance(attachment, dict) and \
            attachment.get("type") == "queued_command" else []
    elif kind == "user":
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) and \
            message.get("role", "user") == "user" else None
        if isinstance(content, list):
            content = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        texts = [t for t in (content if isinstance(content, list) else [content])
                 if isinstance(t, str) and t.lstrip().startswith(TAG)]
    else:
        texts = []
    return [t for t in texts if isinstance(t, str) and TAG in t]


def _read(transcript, offset, partial):
    """(notification text, new offset, partial) from the transcript's whole lines after `offset`, at most CHUNK
    bytes; `partial`: the reading starts inside a line, which is skipped. A line longer than CHUNK is skipped whole.
    None when the transcript cannot be read."""
    try:
        with open(transcript, "rb") as fh:
            fh.seek(offset)
            data = fh.read(CHUNK)
    except (OSError, TypeError, ValueError):
        return None
    cut = data.rfind(b"\n")
    if cut < 0:  # no line ends here yet - or one longer than a chunk, skipped
        return ("", offset + len(data), True) if len(data) == CHUNK else ("", offset, partial)
    whole = data[:cut + 1]
    if partial:
        whole = whole[whole.find(b"\n") + 1:]
    texts = []
    for line in whole.split(b"\n"):
        if b"task-notification" not in line:
            continue
        try:
            texts.extend(_delivered(json.loads(line.decode("utf-8", "replace"))))
        except ValueError:
            continue
    return "\n".join(texts), offset + cut + 1, False


def _progress(record):
    """(offset, partial) of a record's transcript reading: its sidecar file's, else the record's own."""
    try:
        with open(record["_path"] + OFFSET, encoding="utf-8") as fh:
            saved = json.load(fh)
        return int(saved["offset"]), bool(saved.get("partial"))
    except (OSError, ValueError, KeyError, TypeError):
        return int(record.get("offset") or 0), False


def resolve_from_transcript(worktree, transcript=None):
    """Read each pending record's transcript on from where the last reading stopped (whole lines only, at most
    CHUNK bytes per call) and record the Fact of every run whose notification is there; -> how many were recorded.
    With a `transcript`, only that session's records (and so only that transcript) are read.
    A transcript that is missing or cannot be read records nothing and raises nothing. The progress is kept in a
    sidecar file (<record>.offset), never in the record: a record another hook call claimed meanwhile is not
    brought back."""
    done, cache = 0, {}
    for record in pending(worktree, transcript):
        path = record.get("transcript")
        if not path:
            continue
        offset, partial = _progress(record)
        key = (path, offset, partial)
        if key not in cache:
            cache[key] = _read(path, offset, partial)
        got = cache[key]
        if got is None:
            continue
        text, new_offset, new_partial = got
        found = notifications(text)
        if record.get("task_id") in found:
            done += _settle(record, *found[record["task_id"]])
            _drop(record["_path"] + OFFSET)
        elif (new_offset, new_partial) != (offset, partial) and os.path.exists(record["_path"]):
            try:
                with open(record["_path"] + OFFSET, "w", encoding="utf-8") as fh:
                    json.dump({"offset": new_offset, "partial": new_partial}, fh)
            except OSError:
                pass
    return done


def _drop(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def end_session(worktree, transcript):
    """SessionEnd: read the session's transcript once more, then record each of its runs still pending as UNKNOWN
    `background` (its end was never seen); another session's records wait on. -> how many were recorded."""
    if not transcript:
        return 0
    done = resolve_from_transcript(worktree, transcript)
    for record in pending(worktree, transcript):
        done += _give_up(record)
    return done


def expire(worktree, max_age=MAX_AGE):
    """Record every pending record of this worktree launched more than `max_age` seconds ago (its own `ts`, which a
    record put back keeps) as UNKNOWN `background` (its end was never seen: a session that crashed); -> how many were
    recorded."""
    limit, done = time.time() - max_age, 0
    for record in pending(worktree):
        try:
            launched = float(record.get("ts") or 0)
        except (TypeError, ValueError):
            launched = 0
        if launched <= limit:
            done += _give_up(record)
    _prune(worktree, limit)
    return done


def _prune(worktree, limit):
    """Drop this worktree's sidecars whose record is gone (claimed while a reading saved its progress) and records
    older than the limit that cannot be read."""
    prefix = _prefix(worktree)
    try:
        with os.scandir(_folder()) as entries:
            mine = [e.path for e in entries if e.name.startswith(prefix)]
    except OSError:
        return
    for path in mine:
        if path.endswith(OFFSET):
            if not os.path.exists(path[:-len(OFFSET)]):
                _drop(path)
            continue
        try:
            if os.stat(path).st_mtime <= limit:  # left after the readable ones were recorded
                _drop(path)
        except OSError:
            pass
