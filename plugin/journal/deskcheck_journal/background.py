"""A build, a unit-test run or a `git commit` in the background: what it records waits for its end.

Claude Code has no hook event for a finished background task, and the PostToolUse of a background call - launched
there, or moved there after its timeout (facts.is_background) - carries no exit code, and the task id
(`tool_response.backgroundTaskId`) when Claude Code sends one. The end arrives as a `<task-notification>` naming the
task, its status and, in its summary, the exit code: as the prompt of a UserPromptSubmit between turns, and as a
line of the session's transcript.

So the facts hook writes, per run, a pending record into the Journal's state folder instead of a Fact (remember);
a later hook call of the same session that sees the notification records the Fact and deletes the record (resolve).
The record holds what PASS and what FAIL would record (the facts hook's own reading of the command line at launch): a
run whose exit code is not the command's stays UNKNOWN whatever the notification says. A record still pending when its
session ends is recorded as UNKNOWN `background` (end_session), and one never resolved (a session that crashed) a day
after its launch (expire), so the run is never lost and never counted twice - except in a checkout that records
nothing by then, or is gone: its record is dropped a day after the launch (discard), as there is no Journal for it.

A `git commit` in the background waits the same way (remember_commit): its record keeps HEAD before the call and the
subjects its command line names, and whatever ends it - any status, the session's end, the expiry - its commits are
read from git (facts.commits_of) and each is recorded as a `commit` Event: a commit is a fact in git whatever the exit
code says, never UNKNOWN. One launched without a task id waits under its call's id, for the session's end or the expiry.

The record: <state folder>/bg-<key>-<session>-<task>-<n>.json, the key fastpath.pending_key's of the run's checkout (a
hook finds its worktree's records by name alone), the session a short hash of its transcript's path, n the run's place
in the command, a commit's after the runs; JSON {worktree, task_id, type, evidence, fallback, outcomes, transcript,
offset, ts, origin, attempts}
- a commit's has baseline and subjects in place of evidence, fallback and outcomes -
(origin: the launching call's helper.origin_fields, since another call, or another session, may settle the run).
Deleting it claims it: of two hook calls that see the same notification, only the one whose delete succeeds records.
A record whose Fact cannot be recorded is put back for a later call, and dropped after MAX_ATTEMPTS failures; a
commit's is then kept, untouched by later tool calls, for the session's end or the expiry (_waits).

Stdlib only. Callers keep the hooks' contract: never a decision, never a changed result; errors go to their own
fail-open handling.
"""
import functools
import json
import os
import re
import sys
import time

from . import HOOKS, pathgate
from . import call as calls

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
COMMIT = "commit"  # the type of a record that waits for commits (remember_commit)
UNRESOLVED = "background"  # the evidence of a run whose end was never seen (and of one launched without a task id)
MAX_AGE = 86400
CHUNK = 4 * 1024 * 1024  # the most of a transcript one hook call reads
TAIL = 256 * 1024  # how far back from its end at launch a transcript is read
OFFSET = ".offset"  # a record's sidecar: how far its transcript has been read
MAX_ATTEMPTS = 3  # failed recordings of one record before it is dropped, a commit's before it only waits (_waits)
GIT_TIMEOUT = 2.5  # seconds for each of a commit record's git reads, three as a rule: under the hooks' own 10 s
# For the tests only: seconds in place of GIT_TIMEOUT, so a busy machine's slow git is not taken for a silent one (as
# config.TEST_RUNNER_TIMEOUT_VARIABLE, which says why the name begins so).
TEST_GIT_TIMEOUT_VARIABLE = "DESKCHECK_TEST_JOURNAL_GIT_TIMEOUT"
EVIDENCE = 200  # the longest evidence recorded, the suffix included
RECORD_LIMIT = 1 << 20  # a pending record or its sidecar: a few hundred bytes


def _folder():
    from . import helper
    return str(helper.state_dir())


def _prefixes(worktree):
    """(this worktree's record prefix, the prefix a release before pathgate.key() named its records by)."""
    return tuple(fastpath.PENDING + k + "-" for k in fastpath.pending_keys(worktree))


def _prefix(worktree):
    return _prefixes(worktree)[0]


def _root(worktree):
    """The checkout at or above `worktree` (ownrepo.repo_root, through pathgate), else the folder itself."""
    from . import ownrepo
    return ownrepo.repo_root(worktree) or worktree


def _transcript(path):
    """A transcript path as compared: its text as Claude Code names it (one source: the payload's transcript_path),
    normalised; None without one."""
    return os.path.normcase(path) if path else None


def _session(transcript):
    """The session part of a record's name: eight hex digits of its transcript path's hash."""
    return fastpath.session_key(transcript)


def elsewhere(worktree, transcript):
    """The other checkouts this session's pending records belong to, `worktree`'s own left out: runs the session
    started in a checkout its own folder is not (a call that moved into a recording worktree from a folder where
    nothing records). One scandir; the records of the session only."""
    if not transcript:
        return []
    mine, found = _root(worktree), []
    for _, record in _of_session(transcript):
        other = record["worktree"]
        if not pathgate.same(other, mine) and not any(pathgate.same(other, seen) for seen in found):
            found.append(other)
    return found


def _of_session(transcript):
    """(path, record) of each readable pending record of the session that names its checkout, whichever that is."""
    session, found = _session(transcript), []
    try:  # a record's name holds its key (this release's or the old one's: both eight digits) and the session's
        names = [e.path for e in pathgate.scandir(_folder())
                 if e.name.endswith(fastpath.PENDING_EXT) and fastpath.session_record(e.name, session)]
    except OSError:
        return []
    for path in names:
        try:
            record = json.loads(pathgate.read_text(path, RECORD_LIMIT, errors="strict"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and isinstance(record.get("worktree"), str):
            found.append((path, record))
    return found


def remember(worktree, task_id, type_, evidence, transcript, index=0, outcomes=None, fallback=None, offset=0,
             origin=None):
    """A pending record for the run `index` of a background call: its Fact type, its evidence, what PASS and FAIL
    would record ({"PASS": [verdict, evidence], "FAIL": [...]}; by default the verdict itself with `evidence`), the
    evidence to record instead when the summary check refuses the run's own (`fallback`), the transcript the
    notification will be written to, the byte offset its reading starts at, and the launching call's origin."""
    _remember(worktree, task_id, type_, transcript, index, offset, origin,
              evidence=evidence, fallback=fallback or evidence,
              outcomes=outcomes or {"PASS": ["PASS", evidence], "FAIL": ["FAIL", evidence]})


def remember_commit(worktree, task_id, baseline, subjects, transcript, index=0, offset=0, origin=None):
    """A pending record for the commits of a background call: HEAD before the call, and the subjects its command line
    gives them (None: not all can be read). `task_id`: the task's, or the call's own id, which no notification names."""
    _remember(worktree, task_id, COMMIT, transcript, index, offset, origin, baseline=baseline, subjects=subjects)


def _remember(worktree, task_id, type_, transcript, index, offset, origin, **fields):
    from . import helper
    folder = _folder()
    task = re.sub(r"[^\w]", "_", str(task_id))[:64]
    name = "%s%s-%s-%d%s" % (_prefix(worktree), _session(transcript), task, index, fastpath.PENDING_EXT)
    record = dict(fields, worktree=_root(worktree), task_id=str(task_id), type=type_, transcript=transcript,
                  offset=offset, ts=time.time(), origin=helper.origin_fields(origin))
    path = os.path.join(folder, name)
    _write(path, record)


def _write(path, record):
    """The record written whole or not at all (a temp file, then moved): a reader never sees half a record."""
    temp = "%s.tmp-%d" % (path, os.getpid())
    pathgate.write_text(temp, json.dumps(record))
    pathgate.replace(temp, path)


def pending(worktree, transcript=None):
    """This worktree's pending records (one scandir of the state folder), oldest first; each with `_path`, its file;
    with a `transcript`, only the records of that session. A record that cannot be read is left out."""
    prefixes, mine, found = _prefixes(worktree), _root(worktree), []
    session = _transcript(transcript)
    try:
        names = [e.path for e in pathgate.scandir(_folder())
                 if e.name.startswith(prefixes) and e.name.endswith(fastpath.PENDING_EXT)]
    except OSError:
        return []
    for path in names:
        path = _renamed(path, prefixes)
        try:
            record = json.loads(pathgate.read_text(path, RECORD_LIMIT, errors="strict"))
        except (OSError, ValueError):
            continue
        if not isinstance(record, dict) or not pathgate.same(str(record.get("worktree")), mine):
            continue  # a key shared by chance: another worktree's record
        if session and _transcript(record.get("transcript")) != session:
            continue  # another session's run
        record["_path"] = path
        found.append(record)
    return sorted(found, key=lambda r: (r.get("ts") or 0, r["_path"]))


def _renamed(path, prefixes):
    """A record named by the old key (prefixes[1:]) moved to this release's name, with its sidecar; -> its path now.
    The old name is never read again once it is moved; a move that fails leaves it as it is, read by its old name."""
    folder, name = os.path.split(path)
    old = next((p for p in prefixes[1:] if name.startswith(p)), None)
    if old is None:
        return path
    new = os.path.join(folder, prefixes[0] + name[len(old):])
    try:
        if pathgate.lexists(new):
            return path
        pathgate.replace(path, new)
    except OSError:
        return path
    try:
        if pathgate.lexists(path + OFFSET):
            pathgate.replace(path + OFFSET, new + OFFSET)
    except OSError:
        pass
    return new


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
        pathgate.remove(record["_path"])
        return True
    except OSError:
        return False


def _put_back(record):
    data = {k: v for k, v in record.items() if k != "_path"}
    _write(record["_path"], data)


def _record(record, verdict, evidence, fallback, suffix=""):
    """The run's one Fact, its evidence cut so that the `suffix` always survives; the fallback evidence when the
    summary check refuses the run's own. A failure puts the record back with one attempt more, so a later call can
    still record it (it keeps its launch time, so it still expires), drops it after MAX_ATTEMPTS, and raises."""
    from . import helper
    keep = EVIDENCE - len(suffix)
    try:
        try:
            helper.record(record["type"], AGENT, worktree=record["worktree"], verdict=verdict,
                          origin=record.get("origin"), evidence=evidence[:keep] + suffix)
        except helper.TelemetryError as err:
            if err.code != "journal.summary_rejected":
                raise
            helper.record(record["type"], AGENT, worktree=record["worktree"], verdict=verdict,
                          origin=record.get("origin"), evidence=fallback[:keep] + suffix)
    except Exception as err:
        _failed(record, err)
        raise


def _failed(record, err, last=True):
    """A claimed record that could not be recorded: back with one attempt more, or dropped after MAX_ATTEMPTS, which
    leaves the gap marker; never dropped while a `last` try is still to come."""
    from . import helper
    record["attempts"] = int(record.get("attempts") or 0) + 1
    if record["attempts"] < MAX_ATTEMPTS or not last:
        _put_back(record)
    else:
        _drop(record["_path"] + OFFSET)
        helper.Journal(record["worktree"]).fail(
            err if isinstance(err, helper.TelemetryError) else helper.TelemetryError("journal.internal", ""))


def _waits(record):
    """A commit record whose attempts are used up: three quick tool calls on a busy machine must not cost the commit,
    and no later one waits for a git that hangs. The session's end or the expiry tries it once more."""
    return record.get("type") == COMMIT and int(record.get("attempts") or 0) >= MAX_ATTEMPTS


def _git_timeout():
    """GIT_TIMEOUT, or the seconds TEST_GIT_TIMEOUT_VARIABLE names."""
    from . import config
    return config.seconds_of(os.environ.get(TEST_GIT_TIMEOUT_VARIABLE, ""), GIT_TIMEOUT)


def _record_commits(record, last):
    """The `commit` Events of a commit record, read from git now; -> 1 when this call claimed it. `last`: the session's
    end or the expiry asks, so a failure may drop the record (_failed). Git is read before
    the claim: a hook killed while git hangs leaves the record. After a failure in the middle the next attempt reads
    them again: commits_of leaves out what the Journal already has."""
    from . import facts
    worktree = record["worktree"]
    try:
        commits = facts.commits_of(worktree, record.get("baseline"), record.get("subjects"), timeout=_git_timeout())
    except Exception as err:
        if not _claim(record):  # another hook call has it
            return 0
        _failed(record, err, last)
        raise
    if not _claim(record):
        return 0
    try:
        for commit in commits:
            facts.record_commit(worktree, commit, record.get("origin"))
    except Exception as err:
        _failed(record, err, last)
        raise
    return 1


def _settle(record, status, code):
    if record["type"] == COMMIT:
        return 0 if _waits(record) else _record_commits(record, last=False)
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
    """Record a run whose end was never seen as UNKNOWN `background`, a commit call's commits as git has them; -> 1
    when this call claimed it."""
    if record["type"] == COMMIT:
        done = _record_commits(record, last=True)
        _drop(record["_path"] + OFFSET)
        return done
    if not _claim(record):
        return 0
    _drop(record["_path"] + OFFSET)
    _record(record, "UNKNOWN", UNRESOLVED, UNRESOLVED)
    return 1


def _all(steps):
    """The sum of what the steps return. One that raises does not keep the others from running; the first error is
    raised after the last step."""
    done, failed = 0, None
    for step in steps:
        try:
            done += step()
        except Exception as err:
            failed = failed or err
    if failed is not None:
        raise failed
    return done


def resolve(worktree, text, transcript=None):
    """Record the Fact of every pending record of this worktree (of the session of `transcript`, when given) whose task
    a notification in `text` names; -> how many were settled."""
    found = notifications(text)
    if not found:
        return 0
    return _all(functools.partial(_settle, record, *found[record["task_id"]])
                for record in pending(worktree, transcript) if record.get("task_id") in found)


def launch_offset(transcript, back=TAIL):
    """Where a new record's transcript reading starts: the first whole line in the last `back` bytes of the
    transcript as it is at launch (a task that fails at once may be written before the launch's hook runs); 0
    without a transcript."""
    try:
        with pathgate.open_binary(transcript) as fh:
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
                 if isinstance(t, str) and calls.is_notification(t)]
    else:
        texts = []
    return [t for t in texts if isinstance(t, str) and calls.TAG in t]


def _read(transcript, offset, partial):
    """(notification text, new offset, partial) from the transcript's whole lines after `offset`, at most CHUNK
    bytes; `partial`: the reading starts inside a line, which is skipped. A line longer than CHUNK is skipped whole.
    None when the transcript cannot be read."""
    try:  # a transcript read back from a record: through the gate (a UNC path or a link is never opened)
        with pathgate.open_binary(transcript) as fh:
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
        saved = json.loads(pathgate.read_text(record["_path"] + OFFSET, RECORD_LIMIT, errors="strict"))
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
    cache = {}

    def settle(record):
        path = record.get("transcript")
        if not path or _waits(record):
            return 0
        offset, partial = _progress(record)
        key = (path, offset, partial)
        if key not in cache:
            cache[key] = _read(path, offset, partial)
        got = cache[key]
        if got is None:
            return 0
        text, new_offset, new_partial = got
        found = notifications(text)
        if record.get("task_id") in found:
            done = _settle(record, *found[record["task_id"]])
            _drop(record["_path"] + OFFSET)
            return done
        if (new_offset, new_partial) != (offset, partial) and pathgate.exists(record["_path"]):
            try:
                pathgate.write_text(record["_path"] + OFFSET,
                                    json.dumps({"offset": new_offset, "partial": new_partial}))
            except OSError:
                pass
        return 0

    return _all(functools.partial(settle, record) for record in pending(worktree, transcript))


def _drop(path):
    try:
        pathgate.remove(path)
    except OSError:
        pass


def end_session(worktree, transcript):
    """SessionEnd: read the session's transcript once more, then record each of its runs still pending as UNKNOWN
    `background` (its end was never seen) and the commits of its calls as git has them; another session's records wait
    on. -> how many were settled."""
    if not transcript:
        return 0
    return _all((lambda: resolve_from_transcript(worktree, transcript),
                 lambda: _all(functools.partial(_give_up, record) for record in pending(worktree, transcript))))


def expire(worktree, max_age=MAX_AGE):
    """Record every pending record of this worktree launched more than `max_age` seconds ago (its own `ts`, which a
    record put back keeps) as UNKNOWN `background` (its end was never seen: a session that crashed), a commit call's
    commits as git has them; -> how many were settled."""
    limit = time.time() - max_age

    def give_up(record):
        return _give_up(record) if _expired(record, limit) else 0

    try:
        return _all(functools.partial(give_up, record) for record in pending(worktree))
    finally:
        _prune(worktree, limit)


def _expired(record, limit):
    """Launched at `limit` or before; a record without a readable launch time counts as old."""
    try:
        return float(record.get("ts") or 0) <= limit
    except (TypeError, ValueError):
        return True


def discard(worktree, max_age=MAX_AGE):
    """expire() for a checkout that records nothing (helper.records_nothing: `record` is off, not opted in, no Journal
    on its branch): the same records are dropped, not recorded, as each keeps its session on the hooks' slow path."""
    limit = time.time() - max_age
    for record in pending(worktree):
        if _expired(record, limit):
            _discard(record["_path"])
    _prune(worktree, limit)


def gone(worktree):
    """The checkout was removed: its folder has no `.git`, or the git dir its `.git` file names is not there (a file
    that was locked can leave either behind), while the drive of the missing one is there. What cannot be looked at is
    not gone."""
    from . import ownrepo
    missing = worktree
    try:
        missing = ownrepo.git_files(worktree, pathgate.check)[1]
        pathgate.stat_of(missing)
        return False
    except (FileNotFoundError, NotADirectoryError):
        return pathgate.isdir(os.path.splitdrive(missing)[0] + os.sep)
    except (OSError, ValueError):
        return False


def discard_elsewhere(worktree, transcript, max_age=MAX_AGE):
    """discard() for this session's records of `worktree`, a checkout elsewhere() named that is gone. The records are
    found by the folder they name and nothing is read there: a removed worktree's folder has no key of its own any
    more, and the checkout above it is another one."""
    limit = time.time() - max_age
    for path, record in _of_session(transcript):
        if pathgate.same(record["worktree"], worktree) and _expired(record, limit):
            _discard(path)


def _discard(path):
    _drop(path)
    _drop(path + OFFSET)


def _prune(worktree, limit):
    """Drop this worktree's sidecars whose record is gone (claimed while a reading saved its progress) and records
    older than the limit that cannot be read."""
    prefixes = _prefixes(worktree)
    try:
        mine = [e.path for e in pathgate.scandir(_folder()) if e.name.startswith(prefixes)]
    except OSError:
        return
    for path in mine:
        if path.endswith(OFFSET):
            if not pathgate.exists(path[:-len(OFFSET)]):
                _drop(path)
            continue
        try:
            if pathgate.lstat(path).st_mtime <= limit:  # left after the readable ones were recorded
                _drop(path)
        except OSError:
            pass
