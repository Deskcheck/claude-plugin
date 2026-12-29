"""Fast path for the Journal's guard and facts hooks: decide from the command text alone whether a hook can act.

Shell commands run thousands of times a day; importing the Journal module and asking git costs 70-120 ms
each time. A command that cannot be a build, test or commit (facts) or cannot touch the Journal
(guard) exits here, after reading stdin, before any heavy import. Stdlib only (io, json, re).

Run as the hook command - `python -S <module>/hooks/fastpath.py guard.py` (or `facts.py`) - it imports the
hook (deskcheck_journal.guard / .facts) only when the call may need it: imported, the hook loads from its cached
.pyc, while a script run directly is compiled again every time (~16 ms for the guard). -S skips site (~10 ms): the
hooks are stdlib only.

Both filters are deliberately wide: a false "may act" costs only the old slow path, a false
"skip" loses a Fact or lets a Journal write through. The hooks call the same filters first in
their own decide()/main(), so every existing deny and Fact test proves the filter is a superset.

The guard's text test names the Journal folders and shadow folders the guard protects: those of the cwd's checkout
and of CLAUDE_PROJECT_DIR, read by journal_config.peek() from the config cache - one small JSON file, a few
stat()s and one look at the machine's file, no runner - and always the module's default ones. With no fresh cache the
default words alone decide, so a skipped call costs no more than a plain call. A folder's word is the last of its names (journal_config.dir_parts:
`docs/ai/journal/.` gives `journal`). The legacy shadow folder names are the `[journal] legacy_shadow_dirs` of the
same caches: with no fresh cache, none.

The facts test's words are the module's built-in build and test words (FACT_WORDS, no read) and the project's own
`[journal.facts]` words, from the same fresh config cache of the cwd's checkout - one JSON read the guard's words
then share; with no fresh cache the built-in words alone decide, and with no folder to keep one in (no_state) every
shell call of an own checkout goes to the hook. fact_text() is the text a command running a word
holds, so every configured program reaches the facts hook.

In guard mode the host rule (`../../hostrule`, the package deskcheck_hostrule) answers first,
through its own pre-filter (host_answer), and its answer is merged with the guard's (merge): one PreToolUse process
for both; an answer that asks is printed first and its question then recorded in the Journal (host_question). In facts
mode a PostToolUse or PostToolUseFailure call that has the host rule's exception marker, or may be a host action on a
machine with a readiness record, goes to the rule first (host_exception), which records the allowed exception in the
Journal.
"""
import io
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the module's folder: the package deskcheck_journal
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
HOSTRULE = os.path.join(os.path.dirname(ROOT), "hostrule")  # the package deskcheck_hostrule

SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")  # Monitor runs its command in the Bash tool's shell
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# The helper - the Journal's one writer - its command line in the module's folder. One constant:
# the guard takes the helper's path from it (guard.HELPER: its refusals name the helper, and it refuses a verdict
# recorded by hand through it), and the fast path its word for the guard, so a renamed helper keeps both.
HELPER_FILE = "cli.py"
# Always words of the guard's: a Journal's extension, and the helper's file name (a command that runs the helper names
# no Journal folder). The file name alone, not its last two path parts: the helper run from its own folder is a bare
# `cli.py`, which only the guard can resolve against the command's folder; another program's cli.py costs one guard
# import, no git call and no process.
ALWAYS = ("jsonl", HELPER_FILE.lower())
# An 8.3 name holds no word of a long name: a file tool on a file named by one (`X-1-Y~1.JSO`, the short form of a
# `.jsonl`) and a command that names one (`LOGBOO~1`) go to the guard, which names the path by its long names through
# the gate. The call's folder is not read for one: a temp or projects folder spelled by 8.3 names is in every path.
SHORT_FILE = re.compile(r"~[0-9]+\.jso$")
ABSOLUTE_PATH = re.compile(r"^(?:[a-z]:|[\\/])")  # a lower-case path with a drive, or from a root
SHORT_NAME = re.compile(r"~[0-9]")
WORD = re.compile(r"[a-z0-9_][a-z0-9_.-]*")

# The facts hook: the text of journal_config's built-in build and unit-test words (BUILD_WORDS, UNIT_TEST_WORDS) - a
# project's [journal.facts] words are added from its config cache (fact_words).
FACT_WORDS = ("msbuild", "dotnet", "unittest", "pytest")
# A [journal.facts] word is a program - its file name, an extension of EXTENSIONS it may be run without - and the
# arguments it must start with (`dotnet build`); `python -m <module>` is that module run by any PYTHON (the facts hook).
EXTENSIONS = (".exe", ".bat", ".cmd")
PYTHON = re.compile(r"^(?:python[\d.]*|py)(?:\.exe)?$")

# The guard: every program it reads as a writer, copier, mover, deleter, rollback or chain.
GUARD_PROGRAMS = frozenset((
    # writers
    "tee", "tee-object", "out-file", "set-content", "sc", "add-content", "ac", "clear-content", "clc",
    "new-item", "ni", "truncate", "sed", "awk", "perl", "dd", "install", "ln",
    # copiers / movers / deleters
    "cp", "copy", "copy-item", "cpi", "xcopy", "robocopy", "mv", "move", "move-item", "mi",
    "ren", "rename", "rename-item", "rni", "rm", "del", "erase", "rd", "rmdir", "remove-item",
    "ri", "unlink", "find", "xargs",
    # git rollbacks and commits that name paths
    "checkout", "restore", "stash", "reset", "switch", "clean", "commit",
    # wrappers that can hide any of the above
    "cmd", "start", "powershell", "pwsh", "bash", "sh", "invoke-expression", "iex",
    "start-process",
))
HARMLESS_REDIRECT = re.compile(
    r"\d?>>?\s*(?:/dev/null|\$null|nul\b)|\d?>&\d|\d?>\s*&1", re.IGNORECASE)

_STDIN = None
_HOOK = False  # launch() ran: a hook process, whose config cache reads journal_config remembers


_PARSED = []  # [(the stdin text, its parsed payload)]: one dict per process, so one Call (deskcheck_journal.call)


def payload():
    """The hook payload, read and parsed once: the hook's own reader takes the same dict from here."""
    global _STDIN
    if _STDIN is None:
        _STDIN = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
    if not _PARSED or _PARSED[0][0] is not _STDIN:
        _PARSED[:] = [(_STDIN, json.loads(_STDIN))]
    return _PARSED[0][1]


def call(data):
    """The hook call's one reading of the payload (deskcheck_journal.call): its cwd, file path and transcript as text,
    its subject repository and the own checkout it records in, found on first use."""
    from deskcheck_journal import call as calls
    return calls.of(data)


def _words(text):
    return set(w[:-4] if w.endswith(".exe") else w for w in WORD.findall(text.lower()))


def fact_word(word):
    """A [journal.facts] word as (program, arguments, module): `dotnet build` -> ("dotnet", ["build"], None),
    `python -m unittest` -> (None, [], "unittest") - that module, run by any Python. As written; None for an empty word."""
    tokens = str(word).split()
    if not tokens:
        return None
    if len(tokens) == 3 and tokens[1] == "-m" and PYTHON.match(tokens[0].lower()):
        return None, [], tokens[2]
    return tokens[0], tokens[1:], None


def program_names(program):
    """(name, stem) of a word's program, lower case: its file name, and that name without an extension of EXTENSIONS
    (the name itself without one) - `bin\\Unit_Tests.exe` -> ("unit_tests.exe", "unit_tests"). The facts hook runs a
    word only as a file name that holds the stem, so the stem as text is the fast path's superset (fact_text)."""
    name = re.split(r"[\\/]", program)[-1].lower()
    stem, ext = os.path.splitext(name)
    return name, stem if ext in EXTENSIONS else name


def fact_text(word):
    """The text a command that runs `word` holds, lower case: its program's stem (program_names), or the module of
    `python -m <module>`; '' for an empty word."""
    parts = fact_word(word)
    if parts is None:
        return ""
    program, _, module = parts
    return module.lower() if module is not None else program_names(program)[1]


def fact_words(data):
    """FACT_WORDS and the text of every [journal.facts] word of the call's checkout, from a fresh config cache
    (journal_config.peek: one small JSON file, a few stat()s and one look at the machine's file, no runner; in a hook
    process the guard's words reuse the read); FACT_WORDS alone without one."""
    words = set(FACT_WORDS)
    try:
        from deskcheck_journal import config as journal_config
        if _HOOK:
            journal_config.remember()
        root = _checkout(data)
        config = journal_config.peek(root) if root else None
        if config is not None:
            words.update(fact_text(w) for key in ("build", "unit_test") for w in config["facts"][key])
    except Exception:
        pass
    words.discard("")
    return words


def facts_may_act(data):
    """False only for a shell call that cannot be a build, test run or commit, nor lose the
    Journal: after a command the guard would look at, the backstop restores it at once. Any
    other loss is restored by the next prompt or Stop (the timing hook)."""
    if data.get("tool_name") not in SHELL_TOOLS:
        return True
    command = call(data).command.lower()
    if "commit" in command:
        return True
    if data.get("hook_event_name") == "PreToolUse":
        return False  # Pre only stages the Journal for a commit
    if any(word in command for word in FACT_WORDS):  # the built-in words: no read
        return True
    return any(word in command for word in fact_words(data)) or guard_may_act(data) or no_state(data) \
        or background_waits(data)


def no_state(data):
    """The Journal's state is kept nowhere (pathgate.NO_FOLDER): there is then never a config cache, so the project's own
    [journal.facts] words are not known here, and the facts hook must read the call itself. Only for a call of an own
    checkout: no other one records."""
    try:
        if call(data).record_root is None:
            return False
        from deskcheck_journal import config as journal_config
        from deskcheck_journal import pathgate
        return journal_config.state_dir(make=False) == pathgate.NO_FOLDER
    except Exception:
        return True


def background_waits(data):
    """A background run of the call's own checkout (the Call's record: the checkout the facts hook records in, under
    whose key background.remember wrote it), or one this session started in another own checkout, waits for its
    notification (a pending record in the state folder): the facts hook reads the transcript on. None without an own
    checkout; one scandir of the folder, named and not made; True when it cannot be read for another reason than its
    absence."""
    try:
        root = call(data).record_root
        if root is None:
            return False
        from deskcheck_journal import config as journal_config
        from deskcheck_journal import pathgate
        prefixes = tuple(PENDING + k + "-" for k in pending_keys(root))
        transcript, session = call(data).transcript, None
        for e in pathgate.scandir(journal_config.state_dir(make=False)):
            name = e.name
            if not name.startswith(PENDING) or not name.endswith(PENDING_EXT):
                continue
            if name.startswith(prefixes):
                return True
            if transcript and session is None:
                session = session_key(transcript)  # hashed only once a record of another checkout is there
            if session_record(name, session):
                return True
        return False
    except FileNotFoundError:
        return False
    except Exception:
        return True


def _checkout(data):
    """The checkout the call is about - the Call's subject: the repository at or above its folder, through pathgate,
    own or not - or None."""
    return call(data).subject_root


# A background run's pending record (deskcheck_journal.background) in the state folder:
# bg-<key>-<session>-<task>-<n>.json, the key is pending_key's of the run's checkout and the session session_key's of
# its transcript, so a hook finds its own worktree's records, and its session's, by name alone.
PENDING = "bg-"
PENDING_EXT = ".json"


def session_key(transcript):
    """The session part of a pending record's name: eight hex digits of its transcript path's hash - of the path's text
    as Claude Code names it, normalised by case only (background.py names its records by this one: a changed hash
    would orphan the records of a session that has started)."""
    import hashlib
    path = os.path.normcase(transcript) if transcript else ""
    return hashlib.sha1(path.encode("utf-8", "replace")).hexdigest()[:8]


def session_record(name, session):
    """A pending record's file name (bg-<key>-<session>-...) is the session's `session` key's."""
    start = len(PENDING) + 9  # the prefix, the eight digits of the key and its dash
    return bool(session) and name.startswith(PENDING) and name[start:start + 9] == session + "-"


def pending_key(folder):
    """The pending records' key of the checkout that holds `folder` (ownrepo.repo_root, through pathgate; the folder
    itself outside one): pathgate.key() - the same for every spelling of the checkout. Records of two worktrees never
    share a key by more than chance, and every record names its worktree in full as well."""
    return pending_keys(folder)[0]


def pending_keys(folder):
    """(pending_key, the key a release before pathgate.key() named the records by: the CRC-32 of the checkout's text)
    - one value when the two are the same. A record named the old way is still found, and renamed when it is read."""
    from deskcheck_journal import ownrepo, pathgate
    import zlib
    root = ownrepo.repo_root(folder) or folder
    new = pathgate.key(root)
    old = "%08x" % (zlib.crc32(pathgate.text_key(root).encode("utf-8", "replace")) & 0xFFFFFFFF)
    return (new,) if old == new else (new, old)


def journal_words(data):
    """The words that make a call one the guard must see, lower case: the own name of each Journal
    folder the guard protects and of its shadow folder - the cwd checkout's and CLAUDE_PROJECT_DIR's
    from a fresh config cache, the module's defaults always - the legacy shadow names those caches
    name (`[journal] legacy_shadow_dirs`), and ALWAYS. None only when the module cannot be read
    (then any call may concern a Journal)."""
    try:
        from deskcheck_journal import config as journal_config
        if _HOOK:
            journal_config.remember()
        default = journal_config.defaults()  # never opted in: its own parts, not journal_parts()
        names = [journal_config.dir_parts(default["dir"])[-1], default["shadow_dir"]]
        from deskcheck_journal import pathgate
        for root in (_checkout(data), pathgate.project_dir()):
            config = journal_config.peek(root) if root else None
            parts = journal_config.journal_parts(config) if config is not None else None
            if parts:  # a Journal's place: resolved and opted in
                names += [parts[-1], config["shadow_dir"]] + config["legacy_shadow_dirs"]
        return {w.lower() for w in names} | set(ALWAYS)
    except Exception:
        return None


def _runs_folder():
    """The last name of the fleet's runs folder (deskcheck_journal.config.RUNS_DIR: .deskcheck/runs -> runs), lower
    case; "" (every path) when the module cannot be read."""
    try:
        from deskcheck_journal import config as journal_config
        return journal_config.RUNS_DIR[-1].lower()
    except Exception:
        return ""


def guard_may_act(data):
    """False only for a call that cannot write, move, delete or roll back a Journal."""
    tool = data.get("tool_name")
    this = call(data)
    if tool not in SHELL_TOOLS:
        if tool not in FILE_TOOLS:
            return True
        path = this.file_path.lower()
        # The fleet's run records (guard.is_run_record): a `.json` (an 8.3 `.jso` too; a stream or trailing dots and
        # blanks dropped) whose path - joined to the call's folder when it is relative - names the runs folder or an
        # 8.3 name on the way, which may be the runs folder's or .deskcheck's. Any other file under .deskcheck, and a
        # folder spelled by 8.3 names alone (a temp folder) with any other file, does not pass for that
        name = re.split(r"[\\/]", path)[-1].split(":", 1)[0].rstrip(". ")
        if name.endswith((".json", ".jso")):
            where = path if ABSOLUTE_PATH.match(path) else this.cwd.lower() + "/" + path
            if _runs_folder() in where or "~" in where:
                return True
        words = journal_words(data)
        return words is None or SHORT_FILE.search(path) is not None or any(w in path for w in words)
    command = this.command
    if ">" in HARMLESS_REDIRECT.sub("", command):
        return True
    if not _words(command).isdisjoint(GUARD_PROGRAMS):
        return True
    words = journal_words(data)
    if words is None:
        return True
    low, cwd = command.lower(), this.cwd.lower()
    return SHORT_NAME.search(low) is not None or any(w in low or w in cwd for w in words)


def host_answer(data):
    """The host rule's answer for a PreToolUse call, or None. Its pre-filter - the package's
    __init__, stdlib only, with the application names of the session's app.json - runs first; deskcheck_hostrule.hook
    is imported only on a match, or when the app-name cache cannot answer. The rule's own failures are its A4; one
    that escapes it (the package missing or broken) is the same warning where this machine has a readiness record,
    and no decision elsewhere."""
    try:
        if HOSTRULE not in sys.path:
            sys.path.insert(0, HOSTRULE)
        import deskcheck_hostrule as rule
        if not _may_be_host_action(rule, data):
            return None
        from deskcheck_hostrule import hook
        return hook.decide(data)
    except Exception as err:
        return _host_rule_broken(data, err)


def _may_be_host_action(rule, data):
    """The host rule's pre-filter: False only for a call the rule would not judge. An application-name cache that cannot
    answer leaves the call to the rule."""
    if data.get("tool_name") not in SHELL_TOOLS + FILE_TOOLS:
        return False
    names = rule.app_names_cached(data)
    return names is None or rule.may_concern(rule.call_text(data), names)


STARTED = time.monotonic()  # launch() sets it again: a test runs more than one hook in a process
# Seconds after STARTED; hooks.json gives the hook 10, counted from the shell's start: 3 s are left for that and Python's.
# Claude Code drops the answer of a hook it stops at that limit, also one already printed, and the call then runs without
# the prompt (measured, 2.1.358). No variable changes them; the tests' own launcher does (patient_hook.py).
QUESTION_BUDGET = 4  # later than this, the question is not recorded: a gap says so
QUESTION_END = 7  # a recording still at work then is given up with the process


def host_question(data, out):
    """After the merged answer `out` is printed: when it asks, the host rule records the question it asked (a guard's
    refusal shows no prompt, so it leaves none). Never raises, prints nothing and ends in time: a second JSON document
    on stdout, or a hook stopped at its limit, and Claude Code drops the ask."""
    real = sys.stdout
    try:
        if ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecision") != "ask":
            return
        real.flush()  # out before the Journal's lock is waited for
        import threading
        used = time.monotonic() - STARTED
        end = threading.Timer(max(QUESTION_END - used, 0), os._exit, (0,))
        end.daemon = True
        end.start()
        sys.stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        try:
            from deskcheck_hostrule import hook
            hook.record_question(data, late=used > QUESTION_BUDGET)
        finally:
            end.cancel()
    except Exception:
        pass
    finally:
        sys.stdout = real


def _host_rule_broken(data, err):
    """The host rule's A4 warning (deskcheck_hostrule.answer.cannot_run, written out here as the package may be the
    broken part) for a shell or file call on a machine with a readiness record; None elsewhere."""
    if data.get("tool_name") not in SHELL_TOOLS + FILE_TOOLS:
        return None
    try:
        from deskcheck_journal import pathgate
        if not pathgate.has_readiness_record():
            return None
    except Exception:
        return None
    why = "%s while loading the host rule" % type(err).__name__
    return {"systemMessage": "Deskcheck host rule is not enforced on this machine: %s." % why,
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "additionalContext": "Deskcheck host rule is not enforced for this call: %s. Host GUI actions are "
                                     "not refused; run GUI work in the fleet VM anyway when this machine has one."
                                     % why}}


def host_exception(data):
    """PostToolUse or PostToolUseFailure: the host rule records an exception the test author allowed. Its pre-filter is
    whether the call's marker file or its spare copy is there (every ask writes both, so either one left will do):
    the folders are named, never made (marker_path without make), and each look goes through pathgate (the link walk
    and the root table's lstats). Without one the call can have its question in the Journal only on a machine with a
    readiness record (elsewhere the rule asks about nothing) and when the PreToolUse pre-filter says it may be a host
    action. deskcheck_hostrule.hook is imported only on a match. Never raises."""
    try:
        if HOSTRULE not in sys.path:
            sys.path.insert(0, HOSTRULE)
        import deskcheck_hostrule as rule
        from deskcheck_journal import pathgate
        markers = (rule.marker_path(data, make=False), rule.marker_path(data, spare=True, make=False))
        if not any(p and pathgate.exists(p) for p in markers):
            if not pathgate.has_readiness_record() or not _may_be_host_action(rule, data):
                return
        from deskcheck_hostrule import hook
        hook.record_exception(data)
    except Exception:
        pass


DECISIONS = {None: 0, "ask": 1, "deny": 2}


def merge(host, guard):
    """One answer from the host rule's and the Journal guard's: the stricter decision wins - deny over ask over none -
    and the reasons of the answers that decide are joined, host rule first; so are both messages and both contexts,
    one per line."""
    if not host or not guard:
        return host or guard
    out = dict(host)
    inner = dict(host.get("hookSpecificOutput") or {})
    pair = (host.get("hookSpecificOutput") or {}, guard.get("hookSpecificOutput") or {})
    message = "\n".join(m for m in (host.get("systemMessage"), guard.get("systemMessage")) if m)
    if message:
        out["systemMessage"] = message
    context = "\n".join(h["additionalContext"] for h in pair if h.get("additionalContext"))
    if context:
        inner["additionalContext"] = context
    decision = max((h.get("permissionDecision") for h in pair), key=lambda d: DECISIONS.get(d, 0))
    if decision:
        inner["permissionDecision"] = decision
        inner["permissionDecisionReason"] = " ".join(
            h["permissionDecisionReason"] for h in pair if h.get("permissionDecision") and h.get("permissionDecisionReason"))
    out["hookSpecificOutput"] = inner
    return out


def _run_hook(module):
    """The hook's cli() run in this process; its stdout JSON, or None for no output."""
    real, sys.stdout = sys.stdout, io.StringIO()
    try:
        __import__(module, fromlist=("cli",)).cli()
    except SystemExit:
        pass
    finally:
        text, sys.stdout = sys.stdout.getvalue().strip(), real
    return json.loads(text) if text else None


def launch(argv):
    """Run the hook named in argv[1] unless its filter says the call cannot concern it. In guard mode the host rule
    answers first, and its answer is merged with the guard's."""
    global _HOOK, STARTED
    _HOOK, STARTED = True, time.monotonic()
    host = None
    try:
        module, check = HOOKS[argv[1]]
        data = payload()
        call(data)  # the payload's one reading, before any pre-filter
        if argv[1] == "guard.py" and data.get("hook_event_name", "PreToolUse") == "PreToolUse":
            host = host_answer(data)
        elif argv[1] == "facts.py" and data.get("hook_event_name") in ("PostToolUse", "PostToolUseFailure"):
            host_exception(data)
        if not check(data):
            if host:
                sys.stdout.write(json.dumps(host) + "\n")
                host_question(data, host)
            return 0
    except Exception:  # an unknown hook or an unreadable payload: fail open, nothing recorded
        if len(argv) < 2 or argv[1] not in HOOKS:
            return 0
    sys.modules.setdefault("fastpath", sys.modules[__name__])  # one payload cache: the hook imports `fastpath`
    if host is None:
        __import__(module, fromlist=("cli",)).cli()
        return 0
    try:
        guard = _run_hook(module)
    except Exception:  # a guard that raises or prints no JSON: the host rule's answer still stands
        guard = None
    out = merge(host, guard)
    sys.stdout.write(json.dumps(out) + "\n")
    host_question(data, out)
    return 0


HOOKS = {"guard.py": ("deskcheck_journal.guard", guard_may_act),
         "facts.py": ("deskcheck_journal.facts", facts_may_act)}


if __name__ == "__main__":
    sys.exit(launch(sys.argv))
