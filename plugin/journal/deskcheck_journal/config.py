#!/usr/bin/env python
"""The Journal's configuration, as the hooks read it.

The Journal's settings are the `[journal]` tables of `deskcheck.toml` (project) and `deskcheck.local.toml` (this machine's
`%ProgramData%\\Deskcheck\\` file, then the project root's). A checkout with no deskcheck.toml (one the Runner does not
test, such as the Deskcheck repository itself) has its project table in `.deskcheck/journal.toml` at its root instead:
read like deskcheck.toml's [journal] table (`record` dropped, the local files laid over it), always here and never by
the runner, which has no deskcheck.toml to read there (status "journal-file"); where a deskcheck.toml exists that file
is ignored, by the stamp too. The hooks never ask the Deskcheck runner on an ordinary call:
the resolved `journal` object is cached in the state dir as `config-v<SCHEMA>-<pathgate.key() of the project
root>.json` (one file for every spelling of the folder, one per schema), together with a stamp of what it was built
from - the mtimes of those three files (and of .deskcheck/journal.toml where there is no deskcheck.toml; for the
machine's file also why it is not trusted, where it is not), the runner's
identity (its pathgate.key(), mtime, size; None when no runner was found) and, where the project root has a
deskcheck.local.toml, the repository index's mtime and size.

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
                           DESKCHECK_JOURNAL_STATE_DIR, else <temp>\\deskcheck-journal while that folder is
                           private to the user, else deskcheck-journal-state in the user's cache folder

`record` - whether this machine records the Journal of the checkout - decides whether the hooks act at all: the timing
and facts hooks record, the backstop restores and the guard refuses only where it is true. A project-root
deskcheck.local.toml's `record` counts only when the repository's index holds no entry of that name (case ignored):
the repository does not bring it. An index that cannot be read makes `record_unknown` true, and so does a machine file
that has to decide and names a `record` nobody can tell (UNTOLD): nothing records, and the guard guards as where
`record` is true.

    wants_record(root)     where the settings did NOT resolve: whether the local files ask to record (a machine that
                           records hears that its settings cannot be read; a machine that does not record, with no
                           local file or no `record` key, hears nothing). Also where an older kept entry holds no
                           `record`: unknown, so the local files decide

A rebuild asks the runner once (`deskcheck config --resolved --json`). With no runner the module reads
the three files itself (stdlib tomllib) and resolves them as the Runner does - key by key in the order deskcheck.toml,
the machine's deskcheck.local.toml, the project root's (subtables merged, anything else replaced), `record` dropped
from the project file, a journal object only when the PROJECT has a [journal] table, and the Runner's refusal
of a secret (a key named like a password, token or secret, or a string holding a written credential - holds_credential
- in any of the files; nothing of it reaches the cache); status "fallback". A test holds that resolver to the built Runner. A failed runner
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

Stdlib only, and cheap: a call is a few stat()s (and, where the project root has a deskcheck.local.toml, a read of a
linked worktree's `.git` file for the index's stamp), one small JSON file and, where this machine has a
%ProgramData%\\Deskcheck folder, one look at the machine's file: its folder and the file opened, their owners read
(pathgate.machine_look; about 15 ms of a hook's own process, most of it the import of ctypes). tomllib is imported only
to read the files.
Every file is read and written through pathgate (a project file of another repository is read as a plain local path
with no link on the way; the cache only in the state folder), and the one process it starts is the runner, through
ownrepo.run_config with an own checkout as its folder (for another repository the files answer). Whether the
repository tracks a project-root deskcheck.local.toml that sets `record` is read from its index file
(gitfiles.tracks), never from git, so every caller gets one answer (a rebuild, or wants_record() where the settings
did not resolve: once per process for each version of the file and the index). A hook process calls remember() first:
each root's entry is then read once per process, however many hooks' parts ask.
"""
import json
import math
import os
import sys

from . import pathgate  # stdlib only

SCHEMA = 4  # 2: `unresolved` and `kept`; 3: opt-in and path checks; 4: the index's stamp and `tracked` (the
# repository's index decides whether a project-root local file's `record` counts). The schema is part of the cache
# file's NAME (cache_path), so code of another schema - an older installed plugin
# beside a newer one - never reads or writes this code's entry: an entry the older code wrote with the stamps of its
# day would otherwise stay fresh here. The journal-file status and its stamp key need no new schema: only a root
# without deskcheck.toml has them, and such a root had no entry before
RUNNER_ENV = "DESKCHECK_JOURNAL_RUNNER"
# The GUI fleet's run records, <checkout>/.deskcheck/runs/<run-id>.json: helper.import_runs reads them, the guard
# refuses the file tools on them, the fast path lets such a call through to the guard - this one name for all three
RUNS_DIR = (".deskcheck", "runs")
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

# What the Runner refuses as a secret (its SecretKeys): a key containing one of these, or a string value holding a
# written credential, anywhere in the project file or a local file. holds_credential is a copy of SecretKeys' one
# rule: three forms, each capturing its value - a secret name, also inside a longer one and with more name after it where
# that still names the credential (SECRET_KEY, password_hash: _MORE_NAME), then '=' (not '='
# followed by more '=' or '>' and a blank; a quoted value when blanks alone follow its closing quote to the next ';' or
# the end, else everything to the next ';' outside a quoted string); a JSON member with such a name and a quoted value;
# a URL's user:password@ (an empty user too; an empty password holds none) - and one predicate: a value that is only a
# {database.<name>} placeholder holds none. A bare ':' is no separator. The patterns use only what .NET and Python read
# alike (no \s, \w, \b or (?i)) and are built as SecretKeys builds them; both suites pin their text to the "rule" rows
# of tests/fixtures/credential-rule.tsv and run its cases, and skills/tests/journal/test_config.py RunnerParity runs
# both copies on the same files. Change both together.
SECRET_FRAGMENTS = ("password", "passwd", "pwd", "token", "secret")
# Every character either engine's \s takes (SecretKeys.Blank).
BLANK = r"[\t-\r\x1C-\x20\x85\xA0\u1680\u2000-\u200A\u2028\u2029\u202F\u205F\u3000]"


def _letters(word):
    """A name's letters as classes in place of (?i), with U+017F (long s) and U+212A (Kelvin sign), as SecretKeys."""
    return "".join(r"[Ss\u017F]" if c == "s" else r"[Kk\u212A]" if c == "k" else "[" + c.upper() + c + "]"
                   for c in word)


_NAME_ALONE = "(" + "|".join(_letters(f) for f in SECRET_FRAGMENTS) + ")"
# An assembly's PublicKeyToken= is a public value, not a token.
_NAME = "(?<!" + _letters("publickey") + ")" + _NAME_ALONE
# What may follow a name and still name the credential itself (SecretKeys.MoreName): a number (PASSWORD_2), up to
# two words of a closed list, each with a number after it or not (SECRET_KEY_2, SECRET_KEY_B64), and the login
# or user of the Runner's own secret variables (DESKCHECK_DB_PASSWORD_<LOGIN>, DESKCHECK_SIGNIN_PASSWORD_<USER>).
_MORE_NUMBER = r"(?:[_\-]?[0-9]+)?"
_MORE_NAME = ("(?:" + _MORE_NUMBER + r"(?:[_\-]?(?:(?:" + _letters("access") + r"[_\-]?)?" + _letters("key") + r"(?:[_\-]?"
              + _letters("base") + ")?|" + "|".join(_letters(w) for w in ("hash", "value", "string", "base64", "b64"))
              + ")" + _MORE_NUMBER + "){0,2}|(?:(?<=" + _letters("deskcheck_db_password") + ")|(?<=" + _letters("deskcheck_signin_password")
              + "))_[A-Za-z0-9_]+)")
_QUOTED = r"""(?:"(?:[^"]|"")*"|'(?:[^']|'')*')"""
ASSIGNMENT = (_NAME + _MORE_NAME + "(" + BLANK + "*=(?!(?:=+|>)" + BLANK + ")" + BLANK + "*)(?P<v>" + _QUOTED
              + "(?=" + BLANK + "*(?:;|$))|(?:" + _QUOTED + "|[^;])*)")
JSON_MEMBER = _NAME + _MORE_NAME + '("' + BLANK + "*:" + BLANK + r'*)"(?P<v>(?:[^"\\]|\\.)*)"'
# A search starts only where a run of a scheme's characters starts: at every letter of a long run it cost time growing
# with the square of the run's length.
USER_INFO = r"(?<![A-Za-z0-9+.\-])[0-9+.\-]*([A-Za-z][A-Za-z0-9+.\-]*://[^ \t\r\n\f\v/@:]*:)(?P<v>[^ \t\r\n\f\v/?#]+)@"
_TOKEN = r"\{database\.[a-z_]+\}"  # the Runner's NoDatabase.PlaceholderPrefix namespace
PLACEHOLDER = ("^" + BLANK + '*(?:"' + BLANK + "*" + _TOKEN + BLANK + "*\"|'" + BLANK + "*" + _TOKEN + BLANK
               + "*'|" + _TOKEN + ")" + BLANK + "*$")
CREDENTIAL_FORMS = (ASSIGNMENT, JSON_MEMBER, USER_INFO)


def is_secret_key(key):
    """SecretKeys.IsSecretKey: a key named like a password, token or secret, also inside a longer name."""
    import re
    return re.search(_NAME_ALONE, key) is not None


def is_placeholder(value):
    """True when a form's value is only a placeholder: without its quotes and the blanks around it, exactly one
    {database.<name>} (SecretKeys.IsPlaceholder)."""
    import re
    return re.search(PLACEHOLDER, value) is not None


def holds_credential(text):
    """SecretKeys.HoldsCredential: some form matches with a value that is not a placeholder."""
    import re  # here, not at the top: most hook calls never read a file (re caches the compiled forms)
    return any(not is_placeholder(m.group("v")) for form in CREDENTIAL_FORMS
               for m in re.finditer(form, text))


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
    every build counts; `gate_log` None means no gate run log; `skill_map` None means the module's own neutral map;
    `summary.patterns` are the extra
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
        "gate_log": None,
        "gate_log_refused": False,  # true: the project sets `gate_log`, and its value cannot be used (_log_file)
        "settings_read": False,  # true: these are the project's [journal] settings as read; false: defaults, or kept paths
        "skill_map": None,
        "ownership_doc": None,
        "auto_start": False,  # true: the hooks start a branch's Journal themselves; only a boolean true counts
        "auto_start_skip": [],  # branch name prefixes auto_start leaves alone (a land line: "land/")
        "facts": {"build": list(BUILD_WORDS), "unit_test": list(UNIT_TEST_WORDS)},
        "summary": {"patterns": []},
        "legacy_shadow_dirs": [],
        "record_unknown": False,  # true: the project root's deskcheck.local.toml sets `record`, and the repository's
        # index cannot be read to tell whether the repository brings that file, or the machine's file has to decide and
        # its `record` cannot be told - nothing records, the guard guards
        "paths_known": True,  # false: the resolution failed with no good entry before it - no folder to use
        "opted_in": False,  # true: the project has a [journal] table of its own (deskcheck.toml, else
        # .deskcheck/journal.toml, or the root's deskcheck.local.toml beside either); false - no Journal here
    }


def state_dir(make=True):
    """The Journal's one state folder: the config cache, the helper's failure markers, session files and memos.
    DESKCHECK_JOURNAL_STATE_DIR, else deskcheck-journal in the temp folder while it is private to the user, else
    deskcheck-journal-state in the user's own cache folder: pathgate.journal_state_dir(), the same function the gate's
    root table takes it from.
    A shared temp folder another user reached first would let them read or forge the cache and the markers; such a
    folder is never used, and the host rule's session-start check names it once a session. The rule itself
    (temp_dir, private_folder, own_folder) is pathgate's, one copy for the Journal and the host rule. Without `make` (a
    reader: the fast path's peek, a look for a pending record) the folder is named, not made."""
    return pathgate.journal_state_dir(make)


FILE_LIMIT = 1 << 20  # a toml file, a cache entry


def _own(project_root):
    """The runner may be asked for `project_root`: the project's folder or an own checkout (ownrepo.is_project_folder;
    without CLAUDE_PROJECT_DIR the root stands for the project)."""
    from . import ownrepo
    return ownrepo.is_project_folder(str(project_root))


def _root_key(project_root):
    """The cache's key of the project's folder: pathgate.key() - one for every spelling of the folder (a junction, an
    8.3 name, the long path), so every session of the project reads one entry."""
    return pathgate.key(str(project_root))


def cache_path(project_root, make=True):
    """config-v<SCHEMA>-<pathgate.key() of the root>.json in the state folder: one file for every spelling of the
    folder, and none that code of another schema reads. `make`: as state_dir."""
    return os.path.join(state_dir(make), "config-v%d-%s.json" % (SCHEMA, _root_key(project_root)))


def machine_file():
    """The machine-wide local file, %ProgramData%\\Deskcheck\\deskcheck.local.toml; None where there is no ProgramData."""
    base = pathgate.machine_dir()
    return os.path.join(base, LOCAL_FILE) if base else None


def machine_look(limit=FILE_LIMIT):
    """pathgate.machine_look of machine_file(): the file judged and read in one look. A file it refuses, or one in a
    folder it refuses (another account's, a link, an owner that cannot be read), counts as no file - its [journal]
    table, `record` too, is not read, as the Runner does not load it (MachineFileTrust.cs)."""
    path = machine_file()
    return pathgate.machine_look(path, limit) if path else pathgate.MachineLook()


def _machine_stamp(look):
    """The cache's entry of the machine file: its mtime, and for one that is not trusted also why, so a file whose
    owner is set right (icacls /setowner, the mtime unchanged) rebuilds the entry. A folder in use, whose file nobody
    could look at, has a stamp of its own: None is the stamp of no file."""
    if look.why is not None:
        return "%s untrusted %s" % (look.mtime, look.why)
    return "in use" if look.mtime is None and look.error is not None else look.mtime


def _mtime(path):
    try:
        return pathgate.stat_of(path).st_mtime_ns if path else None
    except OSError:
        return None


def find_runner(project_root):
    """The runner to ask, or None: DESKCHECK_JOURNAL_RUNNER when it is an absolute path to a file (a relative one would
    resolve against the hook's current folder, often the project). A deskcheck.exe in the project's tree
    (a built or vendored Deskcheck) is never started: the repository decides what lies there, so a hook that ran it would
    run the repository's program at session start. The files answer without a runner, as the Runner does."""
    explicit = os.environ.get(RUNNER_ENV)
    if explicit and os.path.isabs(explicit) and pathgate.isfile(explicit):
        return explicit
    return None


def _stamps(project_root, runner):
    """The stamps of now, all but the machine file's (MACHINE: None), which is asked only for a checkout that opts in
    (_project_file)."""
    stamp = None
    if runner:
        try:
            stat = pathgate.stat_of(runner)
            stamp = {"path": pathgate.key(runner), "mtime": stat.st_mtime_ns, "size": stat.st_size}
        except OSError:
            stamp = None
    project = _mtime(os.path.join(project_root, PROJECT_FILE))
    local = _mtime(os.path.join(project_root, LOCAL_FILE))
    found = {PROJECT_FILE: project,
             LOCAL_FILE: local,
             MACHINE: None,
             "runner": stamp,
             "tomllib": _has_tomllib(),  # an entry of a Python that could not parse the files is not a newer one's
             # where there is a project-root local file: the index decides whether it counts (_tracked_state), so a
             # `git add` or `git rm --cached` of the unchanged file rebuilds the entry
             INDEX: _index_stamp(project_root) if local is not None else None}
    if project is None:  # .deskcheck/journal.toml counts only without a deskcheck.toml; with one, the stamp of before
        found[JOURNAL_FILE] = _mtime(_journal_file(project_root))
    return found


def _project_file(found):
    """Whether the stamps name a project file, deskcheck.toml or .deskcheck/journal.toml: without one the checkout has
    not opted in, whatever the machine's file says."""
    return found[PROJECT_FILE] is not None or found[JOURNAL_FILE] is not None


def _has_tomllib():
    """Whether this Python brings tomllib (3.11 on), by its version: no import on an ordinary call."""
    return sys.version_info >= (3, 11)


INDEX = "index"  # the stamp key of the repository's index (a key of the stamp, not a path part)


def _repository(project_root):
    """(the root of the checkout that holds `project_root`, the project root as it is spelled there); (None, None): no
    checkout. The folder the project root leads to (pathgate.real) is asked first, as git does: through a junction to a
    folder below a repository's root the folders above the written path are not that repository's. The written path is
    asked where that folder is no plain local path (a mapped drive). (a checkout, None): only the written path lies in
    it, the folder it leads to is in none - git has no answer there, so nobody can tell whose the file is."""
    from . import ownrepo
    root = pathgate.real(project_root) or str(project_root)
    repo = ownrepo.repo_root(root)
    return (repo, root) if repo else (ownrepo.repo_root(str(project_root)), None)


def _index_stamp(project_root):
    """{"mtime", "size"} of the index of the checkout holding `project_root` (_repository; a linked worktree's
    own index), or None: no checkout, no index, a path pathgate refuses. A few stat()s and a read of a `.git` file."""
    from . import ownrepo
    repo, _root = _repository(project_root)
    dirs = ownrepo.git_dirs(repo) if repo else None
    if not dirs:
        return None
    try:
        info = pathgate.stat_of(ownrepo.index_path(dirs[0]))
    except OSError:
        return None
    return {"mtime": info.st_mtime_ns, "size": info.st_size}


def _journal_file(project_root):
    return os.path.join(str(project_root), *JOURNAL_FILE.split("/"))


def stamps(project_root):
    """What the cache is built from: the mtimes (ns) of the three toml files (None for a file that is not there) - and,
    only where there is no deskcheck.toml, of .deskcheck/journal.toml - the
    runner's identity - path, mtime, size - or None when no runner is found (setting the runner variable later changes
    the stamp), whether this Python has tomllib, and, where the project root has a deskcheck.local.toml, the repository index's mtime and size.
    The machine file's also says why it is not trusted (_machine_stamp), and is None in a checkout with no project file."""
    found = _stamps(str(project_root), find_runner(project_root))
    if _project_file(found):
        found[MACHINE] = _machine_stamp(machine_look(None))
    return found


def seconds_of(text, default):
    """The seconds `text`, an environment variable's value, names, or `default` (only a positive finite number
    counts). The caller reads the variable itself: the scan for a name read in two modules sees it there."""
    try:
        seconds = float(text)
    except ValueError:
        return default
    return seconds if math.isfinite(seconds) and seconds > 0 else default


def _runner_timeout():
    """RUNNER_TIMEOUT, or the seconds TEST_RUNNER_TIMEOUT_VARIABLE names."""
    return seconds_of(os.environ.get(TEST_RUNNER_TIMEOUT_VARIABLE, ""), RUNNER_TIMEOUT)


def _ask(runner, project_root):
    """(status, journal object or None) from one `config --resolved --json` call (ownrepo.run_config: only with an own
    checkout as its folder). Never raises. The runner's output goes to a temporary file, not a pipe: a pipe is held open
    by every descendant of the runner, so a hung runner we kill - or one that leaves a child behind - could keep this
    call waiting for the child. With a file the call returns about when the runner exits or _runner_timeout() expires;
    the temporary file is deleted when it is closed."""
    from . import ownrepo
    try:
        code, text = ownrepo.run_config(runner, str(project_root), ARGUMENTS, _runner_timeout())
    except (OSError, ValueError):  # PermissionError: not an own checkout
        return FAILED, None
    if code != 0:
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
        data = pathgate.read_bytes(path, FILE_LIMIT)
    except (FileNotFoundError, NotADirectoryError):
        return None
    return _parsed(data, tomllib)


def _machine_toml(look, tomllib):
    """_toml() of the machine file, from the bytes of `look` (machine_look): None for no file or one not trusted."""
    if look.error is not None:
        raise look.error
    return None if look.data is None else _parsed(look.data, tomllib)


def _parsed(data, tomllib):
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


def _holds_secret(value):
    """The Runner's refusal: a key is_secret_key finds, or a string (also inside a list) matching
    holds_credential, at any depth."""
    if isinstance(value, dict):
        return any(is_secret_key(str(k)) or _holds_secret(v)
                   for k, v in value.items())
    if isinstance(value, list):
        return any(_holds_secret(v) for v in value)
    return isinstance(value, str) and holds_credential(value)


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


def _fallback(project_root, project_file=None, machine=None):
    """(status, journal object or None) without the runner: the [journal] tables of deskcheck.toml (its `record`
    dropped), the machine's deskcheck.local.toml and the project root's, merged as the Runner merges them; a journal object
    only when deskcheck.toml or the project root's file has a [journal] table (the project opts in). `project_file`
    (.deskcheck/journal.toml, where there is no deskcheck.toml) takes deskcheck.toml's place, and an answer's status is
    then "journal-file"; `machine`: the look at the machine file the caller's stamp is of. Never raises: no tomllib is
    "no-runner", a file that cannot be read or parsed, or one holding a secret, is "failed"."""
    try:
        import tomllib
    except ImportError:
        return "no-runner", None
    root = str(project_root)
    answered = JOURNAL_FILE_STATUS if project_file else FALLBACK
    try:
        documents = [_toml(project_file or os.path.join(root, PROJECT_FILE), tomllib),
                     _machine_toml(machine or machine_look(), tomllib), _toml(os.path.join(root, LOCAL_FILE), tomllib)]
    except (OSError, ValueError):  # tomllib.TOMLDecodeError and a bad UTF-8 byte are ValueErrors
        return FAILED, None
    if any(_holds_secret(d) for d in documents if d is not None):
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
        pathgate.write_text(tmp, "")
        pathgate.remove(tmp)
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


def _last_good(path, key, machine):
    """{"dir", "shadow_dir", "record", "summary", "branch_sample", "legacy_shadow_dirs"} of the entry the cache held for
    this root before - resolved and opted in, or itself keeping some - or None (`record`,
    `summary` - the [journal.summary] patterns - `branch_sample` and `legacy_shadow_dirs`, each only once the schema had it).
    An entry of an older schema counts only as a runner's or the files' answer with a [journal] object and valid paths:
    its failed or kept states may hold the defaults. None too for an entry built from a machine file as trusted (its
    stamp a plain mtime) that `machine`, the look of now, does not trust: it may be another account's (code before
    this rule asked for no owner)."""
    previous = _UNSAVED.get(key) or _read(path)
    if not isinstance(previous, dict) or previous.get("root_key") != key:
        return None
    before = previous.get("stamps")
    if machine.why is not None and isinstance(before, dict) and isinstance(before.get(MACHINE), int):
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
    entry = {"schema": SCHEMA, "root_key": key, "stamps": found,
             "status": "no-project", "journal": None, "unresolved": False, "kept": None}
    journal_file = None
    # Branch on the stamps the entry carries, so the build reads the file the stamp watches (a folder named
    # deskcheck.toml counts as one there too)
    if not _project_file(found):
        # Neither deskcheck.toml nor .deskcheck/journal.toml - not opted in, and nothing written for it (a stale
        # entry of its own goes)
        try:
            pathgate.remove(path)
        except OSError:
            pass
        return entry
    if found[PROJECT_FILE] is None:
        journal_file = _journal_file(root)
    # One look: where the files answer, the stamp is of the bytes the settings come from (a runner reads the file itself)
    machine = machine_look()
    found[MACHINE] = _machine_stamp(machine)
    if journal_file is not None:  # The files alone, as without a runner; the status names the project file read
        entry["status"], entry["journal"] = _fallback(root, journal_file, machine)
        resolved = entry["status"] == JOURNAL_FILE_STATUS
    elif runner is None or not _own(root) or not _can_write(path):  # another repository: the files answer
        entry["status"], entry["journal"] = _fallback(root, machine=machine)
        resolved = entry["status"] == FALLBACK
    else:
        entry["status"], entry["journal"] = _ask(runner, root)
        resolved = entry["status"] == OK
        if entry["status"] == FAILED:  # The files' resolution, paths and record (the status stays failed)
            fallback_status, entry["journal"] = _fallback(root, machine=machine)
            resolved = fallback_status == FALLBACK
    tracked = UNTRACKED
    if isinstance(entry["journal"], dict):
        # record_rule: the file counted is the resolution's `record`, set aside the machine's alone (read only where
        # the index's answer needs it)
        tracked = _tracked_state(root)
        aside = _machine_alone(machine) if tracked != UNTRACKED else None
        tracked, record, _ = record_rule(tracked, entry["journal"].get(LOCAL_ONLY) is True, aside)
    if tracked != UNTRACKED:
        # The entry keeps `record` only where it is true (_resolve reads anything else as false); unknown_state keeps none -
        # nothing records, and _resolve's record_unknown lets the guard guard. Stored like any entry: the index's
        # stamp rebuilds it when git writes one
        entry["journal"] = dict(entry["journal"])
        entry["journal"].pop(LOCAL_ONLY, None)
        if record:
            entry["journal"][LOCAL_ONLY] = True
    entry["tracked"] = tracked
    resolved = resolved and _valid_paths(entry["journal"])  # the runner's answer and the files' alike
    if not resolved:
        entry["journal"] = None
        entry["unresolved"], entry["kept"] = True, _last_good(path, key, machine)
    if _write(path, entry):
        _UNSAVED.pop(_root_key(root), None)
    else:
        _UNSAVED[_root_key(root)] = entry
    return entry


def _write(path, entry):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        pathgate.write_text(tmp, json.dumps(entry, sort_keys=True, default=str))
        pathgate.replace(tmp, path)
        return True
    except OSError:
        try:
            pathgate.remove(tmp)  # a failed replace must not leave config-*.json.<pid>.tmp behind
        except OSError:
            pass
        return False


def _read(path):
    for attempt in range(3):  # a writer may be replacing the file: Windows refuses the read for a moment
        try:
            return json.loads(pathgate.read_text(path, FILE_LIMIT, errors="strict"))
        except (FileNotFoundError, pathgate.Refused):
            return None
        except ValueError:
            return None
        except OSError:
            if attempt < 2:
                import time
                time.sleep(0.02)
    return None


_TRACKED = {}  # (project root, the local file's mtime and size, the index's stamp) -> _tracked_state's answer
TRACKED, UNTRACKED, UNKNOWN = "tracked", "untracked", "unknown"
AGREED = "agreed"  # an entry's: the index could not be read, but the file's `record` and the machine's agree
MACHINE_UNTOLD = "machine-untold"  # an entry's: the repository tracks the file, and the machine's is UNTOLD


def record_rule(tracked, counted, aside):
    """The one rule for which `record` counts, by _tracked_state's answer about the project root's deskcheck.local.toml:
    (state, record, unknown). `counted` is the local files' `record` with that file counted, `aside` with it set aside
    (the machine's alone, _machine_alone). UNTRACKED: the file is this machine's - `counted`. TRACKED: the
    repository brings it - `aside`. UNKNOWN (its index cannot be read): where both readings agree that answer is
    known whatever the index holds (state AGREED), else the state stays UNKNOWN. An UNTOLD `aside` answers neither
    (TRACKED becomes MACHINE_UNTOLD). `unknown` true: nothing records and the guard guards (unknown_state). Asked by
    a rebuild (_build) and by the local files' reading where the settings did not resolve (_local_record)."""
    if tracked == UNTRACKED:
        return UNTRACKED, counted, False
    if aside is UNTOLD:
        return (MACHINE_UNTOLD if tracked == TRACKED else UNKNOWN), None, True
    if tracked == TRACKED:
        return TRACKED, aside, False
    return (AGREED, counted, False) if counted == aside else (UNKNOWN, None, True)


def index_answer(state):
    """_tracked_state's answer behind a state record_rule gave: AGREED is an index that could not be read (UNKNOWN),
    MACHINE_UNTOLD one that holds the file (TRACKED)."""
    return {AGREED: UNKNOWN, MACHINE_UNTOLD: TRACKED}.get(state, state)


def unknown_state(state):
    """Whether record_rule knew no `record` in this state."""
    return state in (UNKNOWN, MACHINE_UNTOLD)


def _tracked_state(project_root):
    """Whether the repository brought the project root's `record` setting: TRACKED, UNTRACKED or UNKNOWN.

    The fleet has the same rule for host paths (Get-DeskcheckFleetConfig.ps1, Get-GuiFleetLocalFileTracked): two copies
    on purpose, a hook starts no process and the fleet needs no Python. A change of one is a change
    of both: tests/fixtures/tracked-local-file.tsv holds the cases both suites run. This copy finds no
    repository on a path the path gate refuses (UNC, a junction that is not the project's own spelling), and it folds
    case with casefold (a sharp s is ss).

    TRACKED when the project root's deskcheck.local.toml has a [journal] `record` in its parsed table (any TOML
    spelling: a quoted key, a dotted key, an inline table), or cannot be parsed, and the repository's index holds an
    entry of that name, case ignored (gitfiles.tracks: the index file read, no git process, the same answer for every
    caller - the repository's own session, another project's call into it, a session on a parent folder): a file the
    repository brings is not this machine's decision, so a clone cannot switch recording on - or off - with it.
    UNKNOWN when such a file's repository has an index this reader cannot read (a split or sparse index, a sha256
    repository, a corrupt or too large index), or lies in one by the written path only (_repository): nothing records,
    the guard guards. Anything else - no such `record`,
    no repository, an index without that entry (or no index yet) - is UNTRACKED. Asked by a rebuild and by
    wants_record() (every hook call where the settings did not resolve): the answer is kept for the process per root,
    the file's mtime and size and the index's mtime and size, so the index is read once per process until one of
    them changes; the index's stamp is in the cache's stamp too (stamps()), so a `git add` or `git rm --cached` of the
    unchanged file is seen by the next call, in this process or the next."""
    path = os.path.join(str(project_root), LOCAL_FILE)
    try:
        info = pathgate.stat_of(path)
    except OSError:
        return UNTRACKED
    if not pathgate.isfile(path):
        return UNTRACKED
    index = _index_stamp(project_root)
    key = (_root_key(project_root), info.st_mtime_ns, info.st_size,
           (index["mtime"], index["size"]) if index else None)
    if key not in _TRACKED:
        _TRACKED[key] = _ask_tracked(project_root, path)
    return _TRACKED[key]


def _ask_tracked(project_root, path):
    """_tracked_state's answer, read from the file and the repository's index (gitfiles.tracks)."""
    if _file_record(path) is None:  # UNTOLD, UNREADABLE: nobody can tell what it holds, so ask the index all the same
        return UNTRACKED
    from . import gitfiles
    repo, root = _repository(project_root)
    if repo and root is None:
        return UNKNOWN  # the written path lies in a repository, the folder it leads to in none
    name = pathgate.relative(os.path.join(root, LOCAL_FILE), repo) if repo else None
    if name is None:
        return UNTRACKED  # no repository
    found = gitfiles.tracks(repo, name.replace(os.sep, "/"))
    return UNKNOWN if found is None else TRACKED if found else UNTRACKED


# _file_record's answers for a file that is there and cannot be read or parsed: its text shows a [journal] `record`,
# whose value nobody can tell, or it shows none
UNTOLD, UNREADABLE = object(), object()


def _file_record(path):
    """The one reader of a local file's [journal] `record`: its value; None - no file, or no such key; UNTOLD or
    UNREADABLE - a file that cannot be read or parsed (or no tomllib to parse it)."""
    if not path or not pathgate.isfile(path):
        return None
    try:
        data = pathgate.read_bytes(path, FILE_LIMIT)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return UNREADABLE
    return _record_in(data)


def _record_in(data):
    """_file_record() of a file's bytes."""
    try:
        import tomllib
        table = _table(_parsed(data, tomllib))
    except (ImportError, ValueError):  # tomllib.TOMLDecodeError and a bad UTF-8 byte are ValueErrors
        return UNTOLD if _names_record(data) else UNREADABLE
    return table.get(LOCAL_ONLY) if table is not None else None


def machine_record(machine=None):
    """The machine file's [journal] `record`, as _file_record reads a file; None for one that is not trusted.
    `machine`: the look the caller has already taken (machine_look)."""
    look = machine or machine_look()
    if look.error is not None:
        return UNREADABLE
    return None if look.data is None else _record_in(look.data)


def _machine_alone(machine=None):
    """The local files' `record` with the project root's file set aside (record_rule's `aside`): whether the machine's
    file says true, or UNTOLD."""
    record = machine_record(machine)
    return record if record is UNTOLD else record is True


def _fresh(entry, project_root, current=None):
    return (isinstance(entry, dict) and entry.get("schema") == SCHEMA
            and entry.get("root_key") == _root_key(project_root)
            and entry.get("stamps") == (current if current is not None else stamps(project_root)))


def _restamped(entry, project_root, current):
    """The entry with the index's stamp of `current`, written back, when that stamp is all that changed and the project
    root's file is as tracked as the entry says (_tracked_state; an index that still cannot be read for an "agreed"
    entry too): a `git add` of another file asks the runner nothing. Else None (the entry is rebuilt)."""
    if not (isinstance(entry, dict) and entry.get("schema") == SCHEMA and
            entry.get("root_key") == _root_key(project_root) and isinstance(entry.get("stamps"), dict)):
        return None
    old = entry["stamps"]
    if old.get(INDEX) == current.get(INDEX) or dict(old, **{INDEX: current.get(INDEX)}) != current:
        return None
    tracked = _tracked_state(project_root) if isinstance(entry.get("journal"), dict) else UNTRACKED
    if tracked != index_answer(entry.get("tracked", UNTRACKED)):
        return None
    entry = dict(entry, stamps=current)
    if _write(cache_path(project_root), entry):
        _UNSAVED.pop(_root_key(project_root), None)
    else:
        _UNSAVED[_root_key(project_root)] = entry
    return entry


def ensure(project_root, retry_failed=False):
    """The cache entry for `project_root`, rebuilt only when it is missing, unreadable, of another schema or root, or
    any stamp differs - a toml file, the runner's path, mtime or size, or "no runner" turned into a runner; a new index
    stamp that leaves the project root's file as tracked as before only restamps the entry (_restamped). `retry_failed`
    (SessionStart only) also counts an entry whose runner call failed as stale: one more spawn per session while it
    keeps failing, a good cache once it works. A "fallback" or "no runner" entry is never retried this way - its stamp
    already notices a runner variable set later. An entry this process could not write is reused while fresh."""
    root = str(project_root)
    key = _root_key(root)
    if _MEMO is not None and key in _MEMO and not retry_failed:
        return _MEMO[key]
    entry, current = _read(cache_path(root)), stamps(root)
    if not _fresh(entry, root, current):
        entry = _restamped(entry, root, current) or _UNSAVED.get(key)
        if not _fresh(entry, root, current):
            entry = None
    if entry is None or (retry_failed and entry.get("status") == FAILED):
        entry = _build(root)
    if _MEMO is not None:
        _MEMO[key] = entry
    return entry


def load(project_root):
    """The effective settings for `project_root` (see defaults()), from ensure(). A kept `record` that is unknown (an
    older entry) is what the local files say (_local_record); where record_rule knows no answer, nothing records and
    `record_unknown` is true."""
    config = _resolve(ensure(project_root))
    if config["record"] is None:
        record, unknown = _local_record(project_root)
        config["record"], config["record_unknown"] = record and not unknown, unknown
    return config


def resolved(journal):
    """The effective settings (see defaults()) of a `journal` object as `deskcheck config --resolved --json` prints it,
    checked as the hooks check a runner's answer: invalid paths are no settings - `paths_known` false. For a
    caller that holds the object itself, such as a project's tests reading its own deskcheck.toml."""
    if not _valid_paths(journal):
        return _resolve({"unresolved": True, "kept": None})
    return _resolve({"status": OK, "journal": journal})


def peek(project_root):
    """The settings of the cache when it is fresh, else None: no build, no runner, no tomllib, and no state folder made
    (the fast path's read)."""
    root = str(project_root)
    key = _root_key(root)
    if _MEMO is not None and key in _MEMO:
        return _resolve(_MEMO[key])
    entry = _read(cache_path(root, make=False))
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


def _log_file(value):
    """A file the report reads (`gate_log`): a path inside the project, or one below `%LOCALAPPDATA%/` by the same rule.
    Nothing else outside the project: the key is the project's, and the machine is the reader's."""
    text = _text(value)
    if text is None:
        return None
    rest = pathgate.below_local_appdata(text)
    if rest is not None:
        return text if _folder(rest) else None
    return _folder(text)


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
            if unknown_state(entry.get("tracked")) and config["record"] is not None:  # the kept record is not this file's
                config["record"], config["record_unknown"] = False, True
        return config
    status = entry.get("status") if isinstance(entry, dict) else None
    journal = entry.get("journal") if status in ANSWERS else None
    if not isinstance(journal, dict):
        return config  # not opted in
    config["opted_in"] = config["settings_read"] = True
    config["record"] = journal.get("record") is True  # a failed call's journal is the files' resolution
    config["record_unknown"] = unknown_state(entry.get("tracked"))
    config["auto_start"] = journal.get("auto_start") is True
    skip = journal.get("auto_start_skip")
    config["auto_start_skip"] = _words([skip] if isinstance(skip, str) else skip)  # one prefix: a string will do
    for key, check in (("dir", _folder), ("skill_map", _relative), ("ownership_doc", _relative),
                       ("gate_log", _log_file),
                       ("shadow_dir", _name), ("default_branch", _text), ("branch_sample", _text),
                       ("regression_suite", _text), ("main_app", _text)):
        value = check(journal.get(key))
        if value is not None:
            config[key] = value
    config["gate_log_refused"] = journal.get("gate_log") is not None and config["gate_log"] is None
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
    lays over the machine's; one the repository tracks does not count); the project file is not read - `record` is
    never its key. No local file: False. A local file that cannot be parsed (or no tomllib to parse it) asks only when
    its raw text shows a `[journal` table header and a `record` key line: then nobody can tell its value, so the hooks
    say so; another machine's own project-root file holding the fleet or SQL settings is no such sign. A project-root
    file that leaves the answer unknown (record_rule) asks too: the guard guards there."""
    record, unknown = _local_record(project_root)
    return record or unknown


def record_unknown(project_root):
    """Where the settings did NOT resolve: whether the local files leave `record` unknown (_local_record) - the project
    root's file sets it, and its repository's index cannot be read and the two readings differ, or the machine's file
    has to answer and nobody can tell its `record`."""
    return _local_record(project_root)[1]


def _local_record(project_root):
    """(record, unknown) of the local files (wants_record), by record_rule: the project root's file counted where it is
    this machine's, set aside where the repository tracks it; `unknown` when its repository's index cannot be read
    and the two readings differ, or when the machine's file has to answer and is UNTOLD - then `record` is False."""
    state = _tracked_state(project_root)
    counted = _counted(project_root) if state != TRACKED else None
    aside = _machine_alone() if state != UNTRACKED else None
    _, record, unknown = record_rule(state, counted, aside)
    return record is True, unknown


def _counted(project_root):
    """Whether the local files, the project root's laid over the machine's, ask to record: a file that is UNTOLD asks."""
    records = [machine_record(), _file_record(os.path.join(str(project_root), LOCAL_FILE))]
    if UNTOLD in records:
        return True
    told = [record for record in records if record is not None and record is not UNREADABLE]
    return bool(told) and told[-1] is True


def _names_record(data):
    """The raw text of a local file shows a `[journal` table header and a `record` key line (typos
    tolerated)."""
    import re
    text = data.decode("utf-8-sig", "replace")
    return bool(re.search(r"(?m)^\s*\[\s*journal\b", text)) and bool(re.search(r"(?m)^\s*record\s*=", text))
