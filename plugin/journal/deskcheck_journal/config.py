#!/usr/bin/env python
"""The Journal's configuration, as the hooks read it.

The Journal's settings are the `[journal]` tables of `deskcheck.toml` (project) and `deskcheck.local.toml` (this machine's
`%ProgramData%\\Deskcheck\\` file, then the project root's). A checkout with no deskcheck.toml (one the Runner does not
test, such as the Deskcheck repository itself) has its project table in `.deskcheck/journal.toml` at its root instead:
read like deskcheck.toml's [journal] table (`record` dropped, the local files laid over it), always here and never by
the runner, which has no deskcheck.toml to read there (status "journal-file"); where a deskcheck.toml exists that file
is ignored, by the stamp too. The hooks never ask the Deskcheck runner on an ordinary call:
the resolved `journal` object is cached in the state dir as `config-<crc32 of the project root>.json`, together with a
stamp of what it was built from - the mtimes of those three files (and of .deskcheck/journal.toml where there is no
deskcheck.toml) and the runner's identity (resolved path, mtime, size; None when no runner was found).

    ensure(project_root)   the cache entry; rebuilt only when it is missing, unreadable, of another schema or root, or any
                           stamp differs. Every hook that reads the settings makes this check, so a warm cache
                           spawns nothing. SessionStart alone passes retry_failed=True: an entry whose call
                           FAILED (the runner was found) is then stale too, so a transient failure heals at the next
                           session start; the other hooks treat it as final for the session
    load(project_root)     the effective settings (a dict, see defaults()) from ensure()
    peek(project_root)     the settings of a FRESH cache, else None - never a build, never a spawn (the fast path)
    resolved(journal)      the settings of a journal object the caller holds (a project's tests of its own toml)
    find_runner(root)      `DESKCHECK_JOURNAL_RUNNER` when it names a file, else None. Never an exe in the project's
                           tree: a cloned repository decides what lies there, and the hooks run at session start
    state_dir()            the ONE state folder of the Journal (cache, failure markers, session files, memos):
                           DESKCHECK_JOURNAL_STATE_DIR, else <temp>\\deskcheck-journal

`record` - whether this machine records the Journal of the checkout - decides whether the hooks act at all: the timing
and facts hooks record, the backstop restores and the guard refuses only where it is true.

    wants_record(root)     where the settings did NOT resolve: whether the local files ask to record (a machine that
                           records hears that its settings cannot be read; a machine that does not record, with no
                           local file or no `record` key, hears nothing). Also where an older kept entry holds no
                           `record`: unknown, so the local files decide

A rebuild asks the runner once (`deskcheck config --resolved --json`). With no runner the module reads
the three files itself (stdlib tomllib) and resolves them as the Runner does - key by key in the order deskcheck.toml,
the machine's deskcheck.local.toml, the project root's (subtables merged, anything else replaced), `record` dropped
from the project file, a journal object only when the PROJECT has a [journal] table, and the Runner's refusal
of a secret (a key named like a password, token or secret, or `password=` / `pwd=` spelled out, in any of the files -
nothing of it reaches the cache); status "fallback". A test holds that resolver to the built Runner. A failed runner
call is a failed resolution: the files answer as they do without a runner - the paths and `record`, checked
after it like any answer - so a runner that times out on a busy host pauses neither the Journal nor its guard; the
status stays "failed", so the next SessionStart asks the runner again. When nothing resolves (a file that
cannot be parsed, a refusal, no tomllib on Python 3.10) the entry is "unresolved": it keeps `dir` and
`shadow_dir` from the last good entry of that root - and its `record` (a typo neither switches a recording
machine off nor a quiet one on), its `[journal.summary] patterns` and its `branch_sample` (nor lets a summary
through that the project refuses, nor changes what the guard refuses) and its `legacy_shadow_dirs` - and with
none the paths are unknown (`paths_known` false) - the hooks then record and restore nothing; never the defaults'
folders, which would give the backstop a second Journal to restore into. An invalid `dir` (empty, rooted, a drive,
`..`), `shadow_dir` (not one folder name) or `legacy_shadow_dirs` (not a list of folder names) is such a failure too,
whether the runner or the files gave it; .deskcheck/journal.toml fails the same ways. A checkout that has not opted in -
neither deskcheck.toml nor .deskcheck/journal.toml, or no [journal] table of its own - is no Journal's place (`opted_in`
false): the hooks record, restore and move nothing there, its entry is never the last good one, and with neither file
nothing is written to the state dir for it. A state dir that cannot be
written is never a reason to ask the runner: the fallback answers, and nothing is spawned per hook call. Every outcome
is cached like an answer, so nothing is
asked again until a stamp changes (or, for a failed call, the next SessionStart). `DESKCHECK_JOURNAL_*` cannot set
`[journal]` values, so the environment needs no other stamp. `record` is true only for a real boolean true from a local
file. Every value is checked here (a wrong type, or a path that leaves the project, falls back to its default): the cache
is a file in a temp folder, not a trusted source.

Stdlib only, and cheap: a call is a few stat()s and one small JSON file; subprocess is imported only to ask the runner,
tomllib only to read the files without one. A hook process calls remember() first: each root's entry is then read once
per process, however many hooks' parts ask.
"""
import json
import math
import os
import zlib

SCHEMA = 3  # 2: `unresolved` and `kept`; 3: opt-in and path checks. An older entry rebuilds once. The journal-file
# status and its stamp key need no new schema: only a root without deskcheck.toml has them, and such a root had
# no entry before. An older hook on the same root (an older installed plugin) does not read such an entry: it finds no
# deskcheck.toml, deletes the entry and records nothing, so the last good folders it kept are lost. A new schema would
# not keep them either - the older hook deletes the entry whatever its schema
RUNNER_ENV = "DESKCHECK_JOURNAL_RUNNER"
STATE_ENV = "DESKCHECK_JOURNAL_STATE_DIR"
STATE_FOLDER = "deskcheck-journal"
RUNNER_TIMEOUT = 5.0  # seconds; a hook has 10
# For the tests only: seconds in place of RUNNER_TIMEOUT, so a busy machine does not time out a fake runner before it
# starts. The DESKCHECK_TEST_ prefix: the runner refuses any other unknown DESKCHECK_ name in its environment.
TEST_RUNNER_TIMEOUT_VARIABLE = "DESKCHECK_TEST_JOURNAL_RUNNER_TIMEOUT"
ARGUMENTS = ("config", "--resolved", "--json")
PROJECT_FILE = "deskcheck.toml"
JOURNAL_FILE = ".deskcheck/journal.toml"  # the project file's part where there is no deskcheck.toml
LOCAL_FILE = "deskcheck.local.toml"
MACHINE = "machine"
TABLE = "journal"
LOCAL_ONLY = "record"

# Statuses of a cache entry: ok (the runner answered), fallback (no runner: the files read here), journal-file (no
# deskcheck.toml: .deskcheck/journal.toml and the local files read here, the runner never asked), no-runner (no
# tomllib to read the files), no-project (neither deskcheck.toml nor .deskcheck/journal.toml), failed (the call
# failed, or a file could not be read).
OK = "ok"
FALLBACK = "fallback"
JOURNAL_FILE_STATUS = "journal-file"
FAILED = "failed"
ANSWERS = (OK, FALLBACK, JOURNAL_FILE_STATUS, FAILED)  # an entry of these statuses holds an answer's journal object

# What the Runner refuses as a secret (its SecretKeys): a key containing one of these, or a string value spelling out a
# credential assignment, anywhere in the project file or a local file.
SECRET_FRAGMENTS = ("password", "passwd", "pwd", "token", "secret")
CREDENTIAL = r"(?i)\b(password|pwd)\s*="

# Words are matched as text in a command; a configured list ADDS to these (a project cannot take a built-in word away).
BUILD_WORDS = ["msbuild", "dotnet build"]
UNIT_TEST_WORDS = ["dotnet test", "python -m unittest", "pytest"]

_UNSAVED = {}  # project root -> an entry this process built but could not write: asked once per process at most
_MEMO = None  # project root -> entry, once remember() turned it on (a hook process): each cache read once


def remember():
    """A hook process: from now on each root's entry is read (or built) once and kept for the process."""
    global _MEMO
    if _MEMO is None:
        _MEMO = {}


def forget():
    """Back to reading the cache at every call (the CLI's way; a test that turned remember() on)."""
    global _MEMO
    _MEMO = None


def defaults():
    """The built-in settings: what a project without `[journal]`, or without a runner, gets. A fresh dict each call.
    `default_branch` None means "origin/HEAD, else main, else master" (the caller resolves it); `main_app` None means
    every build counts; `skill_map` None means the module's own neutral map; `summary.patterns` are the extra
    patterns a summary is checked against, on top of the module's own; `legacy_shadow_dirs` are shadow folder names an
    earlier configuration used: the backstop moves a branch's copy out of one once, and the guard and
    the fast path keep guarding them, since that move reads them."""
    return {
        "dir": ".deskcheck/journal",
        "record": False,
        "default_branch": None,
        "branch_sample": "x-1-y",
        "shadow_dir": "deskcheck-journal",
        "regression_suite": "enrolled",
        "main_app": None,
        "skill_map": None,
        "ownership_doc": None,
        "auto_start": False,  # true: the hooks start a branch's Journal themselves; only a boolean true counts
        "auto_start_skip": [],  # branch name prefixes auto_start leaves alone (a land line: "land/")
        "facts": {"build": list(BUILD_WORDS), "unit_test": list(UNIT_TEST_WORDS)},
        "summary": {"patterns": []},
        "legacy_shadow_dirs": [],
        "paths_known": True,  # false: the resolution failed with no good entry before it - no folder to use
        "opted_in": False,  # true: the project has a [journal] table of its own (deskcheck.toml, else
        # .deskcheck/journal.toml, or the root's deskcheck.local.toml beside either); false - no Journal here
    }


def state_dir():
    """The Journal's one state folder: the config cache, the helper's failure markers, session files and memos.
    DESKCHECK_JOURNAL_STATE_DIR, else deskcheck-journal in the temp folder."""
    folder = os.environ.get(STATE_ENV)
    return str(folder) if folder else os.path.join(_temp_dir(), STATE_FOLDER)


def _temp_dir():
    """tempfile.gettempdir()'s folder without importing tempfile (~20 ms, more than a skipped hook costs): the first of
    TMPDIR, TEMP, TMP that names a folder (Git Bash may hand a hook TMPDIR=/tmp, no Windows folder), else gettempdir()."""
    for name in ("TMPDIR", "TEMP", "TMP"):
        value = os.environ.get(name)
        if value and os.path.isdir(value):
            return os.path.abspath(value)
    import tempfile
    return tempfile.gettempdir()


def _root_key(project_root):
    return os.path.normcase(str(project_root))


def cache_path(project_root):
    return os.path.join(state_dir(), "config-%08x.json" % zlib.crc32(_root_key(project_root).encode("utf-8")))


def machine_file():
    """The machine-wide local file, %ProgramData%\\Deskcheck\\deskcheck.local.toml; None where there is no ProgramData."""
    base = os.environ.get("ProgramData")
    return os.path.join(base, "Deskcheck", LOCAL_FILE) if base else None


def _mtime(path):
    try:
        return os.stat(path).st_mtime_ns if path else None
    except OSError:
        return None


def find_runner(project_root):
    """The runner to ask, or None: DESKCHECK_JOURNAL_RUNNER when it is an absolute path to a file (a relative one would
    resolve against the hook's current folder, often the project). A deskcheck.exe in the project's tree
    (a built or vendored Deskcheck) is never started: the repository decides what lies there, so a hook that ran it would
    run the repository's program at session start. The files answer without a runner, as the Runner does."""
    explicit = os.environ.get(RUNNER_ENV)
    if explicit and os.path.isabs(explicit) and os.path.isfile(explicit):
        return explicit
    return None


def _stamps(project_root, runner):
    stamp = None
    if runner:
        try:
            stat = os.stat(runner)
            stamp = {"path": os.path.normcase(os.path.abspath(runner)), "mtime": stat.st_mtime_ns, "size": stat.st_size}
        except OSError:
            stamp = None
    project = _mtime(os.path.join(project_root, PROJECT_FILE))
    found = {PROJECT_FILE: project,
             LOCAL_FILE: _mtime(os.path.join(project_root, LOCAL_FILE)),
             MACHINE: _mtime(machine_file()),
             "runner": stamp}
    if project is None:  # .deskcheck/journal.toml counts only without a deskcheck.toml; with one, the stamp of before
        found[JOURNAL_FILE] = _mtime(_journal_file(project_root))
    return found


def _journal_file(project_root):
    return os.path.join(str(project_root), *JOURNAL_FILE.split("/"))


def stamps(project_root):
    """What the cache is built from: the mtimes (ns) of the three toml files (None for a file that is not there) - and,
    only where there is no deskcheck.toml, of .deskcheck/journal.toml - and the
    runner's identity - path, mtime, size - or None when no runner is found (setting the runner variable later changes the stamp)."""
    return _stamps(str(project_root), find_runner(project_root))


def _runner_timeout():
    """RUNNER_TIMEOUT, or the seconds TEST_RUNNER_TIMEOUT_VARIABLE names (only a positive finite number counts)."""
    try:
        seconds = float(os.environ.get(TEST_RUNNER_TIMEOUT_VARIABLE, ""))
    except ValueError:
        return RUNNER_TIMEOUT
    return seconds if math.isfinite(seconds) and seconds > 0 else RUNNER_TIMEOUT


def _ask(runner, project_root):
    """(status, journal object or None) from one `config --resolved --json` call. Never raises. The runner's output goes to
    a temporary file, not a pipe: a pipe is held open by every descendant of the runner, so a hung runner we kill
    - or one that leaves a child behind - could keep this call waiting for the child. With a file the call returns about when
    the runner exits or _runner_timeout() expires; the temporary file is deleted when it is closed."""
    import subprocess
    import tempfile
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        with tempfile.TemporaryFile() as out:
            try:
                proc = subprocess.Popen([runner] + list(ARGUMENTS), cwd=str(project_root), stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=subprocess.DEVNULL, creationflags=flags)
            except (OSError, ValueError):
                return FAILED, None
            try:
                proc.wait(timeout=_runner_timeout())
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
                return FAILED, None
            if proc.returncode != 0:
                return FAILED, None
            out.seek(0)
            text = out.read()
    except OSError:
        return FAILED, None
    try:
        document = json.loads(text.decode("utf-8-sig"))
    except ValueError:
        return FAILED, None
    if not isinstance(document, dict):
        return FAILED, None
    journal = document.get("journal")
    return OK, journal if isinstance(journal, dict) else None


# -- without a runner: the Runner's resolution of the [journal] tables ------------------------------
def _toml(path, tomllib):
    """The parsed file, or None when it is not there. Read like the Runner reads it (UTF-8, a BOM skipped)."""
    if not path:
        return None
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except FileNotFoundError:
        return None
    return tomllib.loads(data.decode("utf-8-sig"))


def _plain(value):
    """A TOML value as JSON holds it: a date or time becomes its ISO text (the cache is JSON)."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, (str, bool, int, float)) or value is None:
        return value
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _table(document):
    table = document.get(TABLE) if isinstance(document, dict) else None
    return _plain(table) if isinstance(table, dict) else None


def _holds_secret(value, pattern):
    """The Runner's refusal: a key containing a SECRET_FRAGMENTS word, or a string (also inside a list) matching
    CREDENTIAL, at any depth."""
    if isinstance(value, dict):
        return any(any(f in str(k).lower() for f in SECRET_FRAGMENTS) or _holds_secret(v, pattern)
                   for k, v in value.items())
    if isinstance(value, list):
        return any(_holds_secret(v, pattern) for v in value)
    return isinstance(value, str) and pattern.search(value) is not None


def _overlay(under, over):
    """`over` laid over `under` key by key; two tables merge the same way, anything else is replaced (the Runner's
    JournalSettings.Overlay)."""
    if under is None or over is None:
        return over if over is not None else under
    merged = dict(under)
    for key, value in over.items():
        lower = merged.get(key)
        merged[key] = _overlay(lower, value) if isinstance(lower, dict) and isinstance(value, dict) else value
    return merged


def _fallback(project_root, project_file=None):
    """(status, journal object or None) without the runner: the [journal] tables of deskcheck.toml (its `record`
    dropped), the machine's deskcheck.local.toml and the project root's, merged as the Runner merges them; a journal object
    only when deskcheck.toml or the project root's file has a [journal] table (the project opts in). `project_file`
    (.deskcheck/journal.toml, where there is no deskcheck.toml) takes deskcheck.toml's place, and an answer's status is
    then "journal-file". Never raises: no tomllib is "no-runner", a file that cannot be read or parsed, or one holding
    a secret, is "failed"."""
    try:
        import tomllib
    except ImportError:
        return "no-runner", None
    import re
    root = str(project_root)
    answered = JOURNAL_FILE_STATUS if project_file else FALLBACK
    try:
        documents = [_toml(path, tomllib) for path in (project_file or os.path.join(root, PROJECT_FILE),
                                                       machine_file(), os.path.join(root, LOCAL_FILE))]
    except (OSError, ValueError):  # tomllib.TOMLDecodeError and a bad UTF-8 byte are ValueErrors
        return FAILED, None
    credential = re.compile(CREDENTIAL)
    if any(_holds_secret(d, credential) for d in documents if d is not None):
        return FAILED, None  # the Runner refuses the configuration; nothing of it is kept
    project, machine, local = (_table(d) for d in documents)
    if project is None and local is None:
        return answered, None
    if project is not None:
        project.pop(LOCAL_ONLY, None)
    return answered, _overlay(project, _overlay(machine, local)) or {}


# -- the cache -----------------------------------------------------------------------------------------------------------
def _can_write(path):
    """Whether the cache file can be written next to `path` - checked BEFORE the runner is asked, so an unwritable state
    dir never costs a spawn per hook call."""
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8"):
            pass
        os.remove(tmp)
        return True
    except OSError:
        return False


def _valid_paths(journal):
    """`dir` (when given) a relative path naming a folder inside the project - not empty, not rooted, no
    drive, no `..` - and `shadow_dir` (when given) one folder name; `legacy_shadow_dirs` (when given) a list of such names.
    Anything else fails the resolution."""
    if not isinstance(journal, dict):
        return True
    if "dir" in journal and _folder(journal["dir"]) is None:
        return False
    if "legacy_shadow_dirs" in journal and _names(journal["legacy_shadow_dirs"]) is None:
        return False
    return not ("shadow_dir" in journal and _name(journal["shadow_dir"]) is None)


def _last_good(path, key):
    """{"dir", "shadow_dir", "record", "summary", "branch_sample", "legacy_shadow_dirs"} of the entry the cache held for
    this root before - resolved and opted in, or itself keeping some - or None (`record`,
    `summary` - the [journal.summary] patterns - `branch_sample` and `legacy_shadow_dirs`, each only once the schema had it).
    An entry of an older schema counts only as a runner's or the files' answer with a [journal] object and valid paths:
    its failed or kept states may hold the defaults."""
    previous = _UNSAVED.get(key) or _read(path)
    if not isinstance(previous, dict) or previous.get("project_root") != key:
        return None
    current = previous.get("schema") == SCHEMA
    if current and previous.get("unresolved"):
        return _kept(previous)
    if previous.get("status") not in (ANSWERS if current else (OK, FALLBACK)) or \
            (not current and previous.get("unresolved")):
        return None
    journal = previous.get("journal")
    if not isinstance(journal, dict) or not _valid_paths(journal):
        return None  # not opted in, or not a valid answer
    config = _resolve({"status": previous.get("status") if current else OK, "journal": journal})
    return {"dir": config["dir"], "shadow_dir": config["shadow_dir"], "record": config["record"],
            "summary": config["summary"]["patterns"], "branch_sample": config["branch_sample"],
            "legacy_shadow_dirs": config["legacy_shadow_dirs"]}


def _kept(entry):
    """The folders, `record`, summary patterns, branch sample and legacy shadow folders an unresolved entry keeps, or
    None. `record` None: unknown - an older kept entry has none (the schema did not change, so the
    folders are not lost); load() then asks the local files. An older one may keep no summary patterns (the
    module's own still check) and no branch sample (the default's); or no legacy shadow folders."""
    kept = entry.get("kept") if isinstance(entry, dict) else None
    if not isinstance(kept, dict) or _folder(kept.get("dir")) is None or _name(kept.get("shadow_dir")) is None:
        return None
    record = kept.get("record")
    return {"dir": kept["dir"], "shadow_dir": kept["shadow_dir"],
            "record": record if isinstance(record, bool) else None, "summary": _words(kept.get("summary")),
            "branch_sample": _text(kept.get("branch_sample")),
            "legacy_shadow_dirs": _names(kept.get("legacy_shadow_dirs")) or []}


def _build(project_root):
    """A new cache entry, written to the state dir: the runner asked once (when there is one, the project has a
    deskcheck.toml and the cache can be written), else the files read here - .deskcheck/journal.toml in deskcheck.toml's
    place where there is none (never the runner: it has no deskcheck.toml to read there). Nothing resolving it ->
    "unresolved", with the last good paths of this root kept."""
    root = str(project_root)
    path = cache_path(root)
    key = _root_key(root)
    runner = find_runner(root)
    found = _stamps(root, runner)
    entry = {"schema": SCHEMA, "project_root": key, "stamps": found,
             "status": "no-project", "journal": None, "unresolved": False, "kept": None}
    journal_file = None
    # Branch on the stamps the entry carries, so the build reads the file the stamp watches (a folder named
    # deskcheck.toml counts as one there too)
    if found[PROJECT_FILE] is None:
        journal_file = _journal_file(root)
        if found[JOURNAL_FILE] is None:
            # Neither deskcheck.toml nor .deskcheck/journal.toml - not opted in, and nothing written for it (a stale
            # entry of its own goes)
            try:
                os.remove(path)
            except OSError:
                pass
            return entry
    if journal_file is not None:  # The files alone, as without a runner; the status names the project file read
        entry["status"], entry["journal"] = _fallback(root, journal_file)
        resolved = entry["status"] == JOURNAL_FILE_STATUS
    elif runner is None or not _can_write(path):
        entry["status"], entry["journal"] = _fallback(root)
        resolved = entry["status"] == FALLBACK
    else:
        entry["status"], entry["journal"] = _ask(runner, root)
        resolved = entry["status"] == OK
        if entry["status"] == FAILED:  # The files' resolution, paths and record (the status stays failed)
            fallback_status, entry["journal"] = _fallback(root)
            resolved = fallback_status == FALLBACK
    resolved = resolved and _valid_paths(entry["journal"])  # the runner's answer and the files' alike
    if not resolved:
        entry["journal"] = None
        entry["unresolved"], entry["kept"] = True, _last_good(path, key)
    if _write(path, entry):
        _UNSAVED.pop(_root_key(root), None)
    else:
        _UNSAVED[_root_key(root)] = entry
    return entry


def _write(path, entry):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(entry, fh, sort_keys=True, default=str)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            os.remove(tmp)  # a failed replace must not leave config-*.json.<pid>.tmp behind
        except OSError:
            pass
        return False


def _read(path):
    for attempt in range(3):  # a writer may be replacing the file: Windows refuses the read for a moment
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except FileNotFoundError:
            return None
        except ValueError:
            return None
        except OSError:
            if attempt < 2:
                import time
                time.sleep(0.02)
    return None


def _fresh(entry, project_root, current=None):
    return (isinstance(entry, dict) and entry.get("schema") == SCHEMA
            and entry.get("project_root") == _root_key(project_root)
            and entry.get("stamps") == (current if current is not None else stamps(project_root)))


def ensure(project_root, retry_failed=False):
    """The cache entry for `project_root`, rebuilt only when it is missing, unreadable, of another schema or root, or any
    stamp differs - a toml file, the runner's path, mtime or size, or "no runner" turned into a runner.
    `retry_failed` (SessionStart only) also counts an entry whose runner call failed as stale: one more spawn per
    session while it keeps failing, a good cache once it works. A "fallback" or "no runner" entry is never retried this
    way - its stamp already notices a runner variable set later. An entry this process could not write is reused while fresh."""
    root = str(project_root)
    key = _root_key(root)
    if _MEMO is not None and key in _MEMO and not retry_failed:
        return _MEMO[key]
    entry, current = _read(cache_path(root)), stamps(root)
    if not _fresh(entry, root, current):
        entry = _UNSAVED.get(key)
        if not _fresh(entry, root, current):
            entry = None
    if entry is None or (retry_failed and entry.get("status") == FAILED):
        entry = _build(root)
    if _MEMO is not None:
        _MEMO[key] = entry
    return entry


def load(project_root):
    """The effective settings for `project_root` (see defaults()), from ensure(). A kept `record` that is unknown (an
    older entry) is what the local files say (wants_record)."""
    config = _resolve(ensure(project_root))
    if config["record"] is None:
        config["record"] = wants_record(project_root)
    return config


def resolved(journal):
    """The effective settings (see defaults()) of a `journal` object as `deskcheck config --resolved --json` prints it,
    checked as the hooks check a runner's answer: invalid paths are no settings - `paths_known` false. For a
    caller that holds the object itself, such as a project's tests reading its own deskcheck.toml."""
    if not _valid_paths(journal):
        return _resolve({"unresolved": True, "kept": None})
    return _resolve({"status": OK, "journal": journal})


def peek(project_root):
    """The settings of the cache when it is fresh, else None: no build, no runner, no tomllib (the fast path's read)."""
    root = str(project_root)
    key = _root_key(root)
    if _MEMO is not None and key in _MEMO:
        return _resolve(_MEMO[key])
    entry = _read(cache_path(root))
    if not _fresh(entry, root):
        return None
    if _MEMO is not None:
        _MEMO[key] = entry
    return _resolve(entry)


# -- checking the answer -------------------------------------------------------------------------------------------
def _text(value):
    return value if isinstance(value, str) and value.strip() else None


def _relative(value):
    """A path inside the project: not rooted, no drive, no `..`."""
    text = _text(value)
    if text is None:
        return None
    parts = text.replace("\\", "/").split("/")
    if text.replace("\\", "/").startswith("/") or ":" in text or ".." in parts:
        return None
    return text


def _folder(value):
    """A folder inside the project (`dir`): a relative path with at least one name that is not `.`."""
    text = _relative(value)
    if text is None or not [p for p in text.replace("\\", "/").split("/") if p and p != "."]:
        return None
    return text


def _name(value):
    """A single folder name (it is created under the git common dir)."""
    text = _text(value)
    if text is None or text in (".", "..") or any(c in text for c in "/\\:"):
        return None
    return text


def _names(value):
    """A list of single folder names (`legacy_shadow_dirs`), duplicates dropped; [] for none; None when it is not a list
    or holds anything but such a name (then the resolution fails, like an invalid `shadow_dir`)."""
    if value is None:
        return []
    if not isinstance(value, list) or any(_name(v) is None for v in value):
        return None
    return list(dict.fromkeys(value))


def _words(value):
    return [w for w in value if isinstance(w, str) and w.strip()] if isinstance(value, list) else []


def _added(base, extra):
    out = list(base)
    out += [w for w in dict.fromkeys(extra) if w not in out]
    return out


def _resolve(entry):
    config = defaults()
    if isinstance(entry, dict) and entry.get("unresolved"):  # The last good paths, or none at all
        kept = _kept(entry)
        if kept is None:
            config["paths_known"] = False
        else:  # kept from an opted-in entry, its `record`, summary patterns and sample,
            # and its legacy shadow folders
            config["dir"], config["shadow_dir"], config["opted_in"] = kept["dir"], kept["shadow_dir"], True
            config["record"], config["summary"]["patterns"] = kept["record"], kept["summary"]
            config["branch_sample"] = kept["branch_sample"] or config["branch_sample"]
            config["legacy_shadow_dirs"] = kept["legacy_shadow_dirs"]
        return config
    status = entry.get("status") if isinstance(entry, dict) else None
    journal = entry.get("journal") if status in ANSWERS else None
    if not isinstance(journal, dict):
        return config  # not opted in
    config["opted_in"] = True
    config["record"] = journal.get("record") is True  # a failed call's journal is the files' resolution
    config["auto_start"] = journal.get("auto_start") is True
    skip = journal.get("auto_start_skip")
    config["auto_start_skip"] = _words([skip] if isinstance(skip, str) else skip)  # one prefix: a string will do
    for key, check in (("dir", _folder), ("skill_map", _relative), ("ownership_doc", _relative),
                       ("shadow_dir", _name), ("default_branch", _text), ("branch_sample", _text),
                       ("regression_suite", _text), ("main_app", _text)):
        value = check(journal.get(key))
        if value is not None:
            config[key] = value
    facts = journal.get("facts") if isinstance(journal.get("facts"), dict) else {}
    for key in ("build", "unit_test"):
        config["facts"][key] = _added(config["facts"][key], _words(facts.get(key)))
    summary = journal.get("summary") if isinstance(journal.get("summary"), dict) else {}
    config["summary"]["patterns"] = _added([], _words(summary.get("patterns")))
    config["legacy_shadow_dirs"] = _names(journal.get("legacy_shadow_dirs")) or []  # checked: _valid_paths
    return config


def dir_parts(folder):
    """A `dir` value as its names: `docs/ai/journal/.` -> ("docs", "ai", "journal")."""
    return tuple(p for p in folder.replace("\\", "/").split("/") if p and p != ".")


def journal_parts(config):
    """The configured Journal folder as its names (`docs/ai/journal` -> ("docs", "ai", "journal")); None when
    the paths are unknown or the checkout has not opted in: no Journal there."""
    if not config.get("paths_known", True) or not config.get("opted_in", False):
        return None
    return dir_parts(config["dir"])


def wants_record(project_root):
    """Whether this machine's LOCAL files ask to record the Journal of `project_root` - asked only where the settings
    did not resolve, so a machine that records hears that they cannot be read, and a machine
    which has no `record` key hears nothing. The machine's deskcheck.local.toml, then the project root's (it
    lays over the machine's); the project file is not read - `record` is never its key. No local file: False. A local
    file that cannot be parsed (or no tomllib to parse it) asks only when its raw text shows a `[journal` table header
    and a `record` key line: then nobody can tell its value, so the hooks say so; another machine's own
    project-root file holding the fleet or SQL settings is no such sign."""
    paths = [p for p in (machine_file(), os.path.join(str(project_root), LOCAL_FILE)) if p and os.path.isfile(p)]
    if not paths:
        return False
    try:
        import tomllib
    except ImportError:
        return any(_names_record(path) for path in paths)
    record = None
    for path in paths:
        try:
            table = _table(_toml(path, tomllib))
        except (OSError, ValueError):  # tomllib.TOMLDecodeError and a bad UTF-8 byte are ValueErrors
            if _names_record(path):
                return True
            continue
        if table is not None and LOCAL_ONLY in table:
            record = table[LOCAL_ONLY]
    return record is True


def _names_record(path):
    """The raw text of a local file shows a `[journal` table header and a `record` key line (typos
    tolerated)."""
    import re
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8-sig", "replace")
    except OSError:
        return False
    return bool(re.search(r"(?m)^\s*\[\s*journal\b", text)) and bool(re.search(r"(?m)^\s*record\s*=", text))
