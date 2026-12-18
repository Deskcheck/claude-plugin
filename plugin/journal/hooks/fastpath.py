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
and of CLAUDE_PROJECT_DIR, read by journal_config.peek() from the config cache - one small JSON file and a few
stat()s, no runner - and always the module's default ones. With no fresh cache the default words alone decide, so a
skipped call costs no more than a plain call. A folder's word is the last of its names (journal_config.dir_parts:
`docs/ai/journal/.` gives `journal`). The legacy shadow folder names are the `[journal] legacy_shadow_dirs` of the
same caches: with no fresh cache, none.

The facts test's words are the module's built-in build and test words (FACT_WORDS, no read) and the project's own
`[journal.facts]` words, from the same fresh config cache of the cwd's checkout - one JSON read the guard's words
then share; with no fresh cache the built-in words alone decide. fact_text() is the text a command running a word
holds, so every configured program reaches the facts hook.

In guard mode the host rule (`../../hostrule`, the package deskcheck_hostrule) answers first,
through its own pre-filter (host_answer), and its answer is merged with the guard's (merge): one PreToolUse process
for both. In facts mode a PostToolUse or PostToolUseFailure call first hands the host rule's exception marker, when
the call has one, to the rule (host_exception), which records the allowed exception in the Journal.
"""
import io
import json
import os
import re
import sys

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
    "tee", "out-file", "set-content", "sc", "add-content", "ac", "clear-content", "clc",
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


def payload():
    """The hook payload, read once: the hook's own reader takes it from here."""
    global _STDIN
    if _STDIN is None:
        _STDIN = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
    return json.loads(_STDIN)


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
    (journal_config.peek: one small JSON file and a few stat()s, no runner; in a hook process the guard's words reuse
    the read); FACT_WORDS alone without one."""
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
    command = ((data.get("tool_input") or {}).get("command") or "").lower()
    if "commit" in command:
        return True
    if data.get("hook_event_name") == "PreToolUse":
        return False  # Pre only stages the Journal for a commit
    if any(word in command for word in FACT_WORDS):  # the built-in words: no read
        return True
    return any(word in command for word in fact_words(data)) or guard_may_act(data) or background_waits(data)


def background_waits(data):
    """A background run of the call's worktree waits for its notification (a pending record in the state folder):
    the facts hook reads the transcript on. One scandir; True when the folder cannot be read for another reason
    than its absence."""
    try:
        from deskcheck_journal import config as journal_config
        prefix = PENDING + pending_key(data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) + "-"
        with os.scandir(journal_config.state_dir()) as entries:
            return any(e.name.startswith(prefix) and e.name.endswith(PENDING_EXT) for e in entries)
    except FileNotFoundError:
        return False
    except Exception:
        return True


def _checkout(data):
    """The checkout the call runs in - the folder at or above the payload's cwd that holds a .git,
    as the hooks find it - or None."""
    return checkout_of(data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def checkout_of(folder):
    """The folder at or above `folder` that holds a .git, or None."""
    folder = os.path.abspath(folder)
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


# A background run's pending record (deskcheck_journal.background) in the state folder:
# bg-<key>-<session>-<task>-<n>.json, the key is pending_key's of the run's checkout, so a hook finds its own
# worktree's records by name alone.
PENDING = "bg-"
PENDING_EXT = ".json"


def pending_key(folder):
    """The pending records' key of the checkout that holds `folder` (the folder itself outside one): eight hex digits
    of its normalised path's CRC-32. Records of two worktrees never share a key by more than chance, and every record
    names its worktree in full as well."""
    import zlib
    root = os.path.normcase(checkout_of(folder) or os.path.abspath(folder))
    return "%08x" % (zlib.crc32(root.encode("utf-8", "replace")) & 0xFFFFFFFF)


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
        for root in (_checkout(data), os.environ.get("CLAUDE_PROJECT_DIR")):
            config = journal_config.peek(root) if root else None
            parts = journal_config.journal_parts(config) if config is not None else None
            if parts:  # a Journal's place: resolved and opted in
                names += [parts[-1], config["shadow_dir"]] + config["legacy_shadow_dirs"]
        return {w.lower() for w in names} | set(ALWAYS)
    except Exception:
        return None


def guard_may_act(data):
    """False only for a call that cannot write, move, delete or roll back a Journal."""
    tool = data.get("tool_name")
    tool_input = data.get("tool_input") or {}
    if tool not in SHELL_TOOLS:
        if tool not in FILE_TOOLS:
            return True
        path = (tool_input.get("file_path") or tool_input.get("notebook_path") or "").lower()
        words = journal_words(data)
        return words is None or any(w in path for w in words)
    command = tool_input.get("command") or ""
    if ">" in HARMLESS_REDIRECT.sub("", command):
        return True
    if not _words(command).isdisjoint(GUARD_PROGRAMS):
        return True
    words = journal_words(data)
    if words is None:
        return True
    low, cwd = command.lower(), (data.get("cwd") or "").lower()
    return any(w in low or w in cwd for w in words)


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
        if data.get("tool_name") not in SHELL_TOOLS + FILE_TOOLS:
            return None
        names = rule.app_names_cached(data)
        if names is not None and not rule.may_concern(rule.call_text(data), names):
            return None
        from deskcheck_hostrule import hook
        return hook.decide(data)
    except Exception as err:
        return _host_rule_broken(data, err)


# The readiness record's path (deskcheck_hostrule.record.RECORD_PATH), for a host rule that cannot be imported.
RECORD_PATH = r"%ProgramData%\Deskcheck\fleet-readiness.json"


def _host_rule_broken(data, err):
    """The host rule's A4 warning (deskcheck_hostrule.answer.cannot_run, written out here as the package may be the
    broken part) for a shell or file call on a machine with a readiness record; None elsewhere."""
    if data.get("tool_name") not in SHELL_TOOLS + FILE_TOOLS:
        return None
    if not os.path.lexists(os.path.expandvars(RECORD_PATH)):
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
    the call's marker file, one stat(); deskcheck_hostrule.hook is imported only when it exists. Never raises."""
    try:
        if HOSTRULE not in sys.path:
            sys.path.insert(0, HOSTRULE)
        import deskcheck_hostrule as rule
        path = rule.marker_path(data)
        if path is None or not os.path.exists(path):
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
    global _HOOK
    _HOOK = True
    host = None
    try:
        module, check = HOOKS[argv[1]]
        data = payload()
        if argv[1] == "guard.py" and data.get("hook_event_name", "PreToolUse") == "PreToolUse":
            host = host_answer(data)
        elif argv[1] == "facts.py" and data.get("hook_event_name") in ("PostToolUse", "PostToolUseFailure"):
            host_exception(data)
        if not check(data):
            if host:
                sys.stdout.write(json.dumps(host) + "\n")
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
    return 0


HOOKS = {"guard.py": ("deskcheck_journal.guard", guard_may_act),
         "facts.py": ("deskcheck_journal.facts", facts_may_act)}


if __name__ == "__main__":
    sys.exit(launch(sys.argv))
