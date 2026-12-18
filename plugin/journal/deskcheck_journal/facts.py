#!/usr/bin/env python
"""Claude Code hook: the tooling records the Fact events itself.

PostToolUse / PostToolUseFailure on Bash|PowerShell (not Monitor: its PostToolUse comes when the watch starts)
    a segment that runs a build word (msbuild, dotnet build, and the project's `[journal.facts] build`) -> `build`,
    a unit-test word (dotnet test, python -m unittest, pytest, and `[journal.facts] unit_test`) ->
    `unit-test`: PASS from PostToolUse, FAIL from
    PostToolUseFailure, UNKNOWN when interrupted (also a PostToolUseFailure with is_interrupt),
    launched in the background without a task id, or when the run's exit code is not the command line's (piped,
    chained, after ||, negated, in a conditional or loop body, or a failure after an earlier `&&`
    step whose output does not show the run ran). A run `start` launched without
    `/wait` is no Fact. A command that builds and runs the tests counts once under each. A
    `git commit` (on a PostToolUseFailure too: a later step may be what failed) -> `commit`
    with the newest HEAD reflog entry a commit made since the PreToolUse's HEAD - none when
    only a pull or a merge moved HEAD or the baseline is not in the reflog; HEAD
    when a rebase rewrote that commit.
    A run launched in the background with a task id records nothing yet: it waits, as a pending
    record, for the task's `<task-notification>` (background.py), which gives its one Fact.
    The GUI runner is ignored: the GUI gate's verdict arrives through the fleet run record. Every
    PostToolUse also imports the fleet's run records (helper.import_runs_if_changed).
PostToolUse on Skill / Write|Edit|MultiEdit|NotebookEdit, PreToolUse on Task|Agent, SubagentStop
    `skill-start` (the skill as invoked), `subagent-start` when the subagent is launched and
    `subagent-stop` when a stop names its type, once per agent_id (the subagent type),
    `file-edit` (repo-relative; never the Journal, never a file outside the tree).
PostToolUse on Bash|PowerShell|Monitor|Skill|Write|Edit|MultiEdit|NotebookEdit, PostToolUseFailure on
Bash|PowerShell|Monitor,
SubagentStop (the calls hooks.json sends here)
    while a background run of the session waits, its transcript is read on for the run's
    `<task-notification>` (background.resolve_from_transcript); a failed reading still lets the
    fleet's run records be imported.
PreToolUse on Bash|PowerShell|Monitor
    a `git commit` stages the branch's Journal when it has changes: the one file an Agent
    stages without having edited it; HEAD is kept in the Journal's state folder as the commit's
    baseline. No Event, no decision.

Exactly one Event per run and type; agent `hook:telemetry_facts`. Recording needs
`[journal] record` and the branch's Journal. Fails open:
exit 0, one warning per session, and the helper appends a gap with the next good record. Never a
decision, never a changed result.
Contract: journal/README.md.
"""
import os
import re
import subprocess
import sys

from . import HOOKS

if HOOKS not in sys.path:  # the fast path: the hook's filter, its payload, the words (run through it, it is loaded)
    sys.path.insert(0, HOOKS)
import fastpath  # noqa: E402
try:
    from . import shell  # stdlib only, like this file
    from . import background
    LOAD_ERROR = None
except Exception as _err:  # a half-edited module (SyntaxError): leave the gap marker
    shell = background = None
    LOAD_ERROR = _err

AGENT = "hook:telemetry_facts"
SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")  # Monitor runs its command in the Bash tool's shell
# The shell tools whose PostToolUse carries the command's outcome. Monitor's comes when the watch starts, with no exit
# code, so what its command builds or tests is never a Fact; its call still stages the Journal for a commit and gets
# the backstop.
RESULT_TOOLS = ("Bash", "PowerShell")
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# A run is a segment whose PROGRAM is the tool (shell): a tool named inside a commit
# message, a quoted argument, a heredoc or a read-only command is data.
# The tools are words: journal_config's built-in ones and the project's [journal.facts] ones, read by
# fastpath.fact_word - a program and the arguments it starts with, or `python -m <module>`.
TYPES = (("build", "build"), ("unit-test", "unit_test"))  # the Fact type, its [journal.facts] key; a build word first
# An MSBuild project or solution file among a build's arguments is its evidence (`.dproj`, `.csproj`, `.sln`, ...).
PROJECT = re.compile(r"\.(?:sln|slnx|[a-z]*proj)$", re.IGNORECASE)
PYTHON = fastpath.PYTHON
# PowerShell output stages: the PowerShell tool's exit code is $LASTEXITCODE at the end of the script, which a cmdlet
# stage or a plain string or variable after a native run leaves as the run set it (lower case; aliases included).
# ForEach-Object, Where-Object and Tee-Object are not here: a script block or a file write may run or fail anything.
TRANSPARENT = frozenset((
    "select-object", "select", "select-string", "sls", "out-string", "out-host", "out-default", "out-null",
    "format-table", "ft", "format-list", "fl", "sort-object", "sort", "measure-object", "measure",
    "write-output", "write", "echo", "write-host"))
VARIABLE = re.compile(r"^\$(?:\{[^}]*\}|[\w:?]+)$")
BRACED = re.compile(r"\$\{[^}]*\}")  # ${env:TEMP}: a variable name, not a block
# Options that stop the pipeline early (any unambiguous prefix, `-First:1` too): the run upstream is stopped and leaves
# $LASTEXITCODE -1. {cmdlet: ((option, shortest unambiguous prefix), ...)}, aliases included.
STOPS = {"select-object": (("first", 1), ("index", 3), ("wait", 1)),
         "select-string": (("quiet", 1), ("list", 3))}
STOPS.update({"select": STOPS["select-object"], "sls": STOPS["select-string"]})
SUCCESS_CHECKS = shell.SUCCESS_CHECKS if shell else ()
# What a run prints once it has started: a chained failure is the run's only when its output shows
# the run ran - `call <bad env script> && msbuild` never got there.
RAN = {"build": re.compile(r"Microsoft \(R\) Build Engine|MSBuild version|Build FAILED|"
                           r": (?:error|fatal) [A-Z]*\d+", re.IGNORECASE),
       "unit-test": re.compile(r"^Ran \d+ tests?\b|^FAILED \(|Tests Found|Tests Failed",
                               re.MULTILINE)}


def repo_relative(path, root):
    """A path from the command as a repo-relative name; its file name when it lies elsewhere."""
    path = path.strip("\"'").replace("\\", "/")
    root = (root or "").replace("\\", "/").rstrip("/")
    if root and path.lower().startswith(root.lower() + "/"):
        return path[len(root) + 1:]
    if re.match(r"^(?:[A-Za-z]:|/)", path):  # a machine path outside the tree: the file name only
        return path.rsplit("/", 1)[-1]
    return path


def built_in_facts():
    """journal_config's built-in words: what a caller that names no project's words gets."""
    from . import config as journal_config
    return journal_config.defaults()["facts"]


def python_module(argv):
    """The module of `python [options] -m <module> ...`; None for a script or `-c` code."""
    k = 1
    while k < len(argv):
        word = argv[k]
        if word == "-m":
            return argv[k + 1] if k + 1 < len(argv) else None
        if not word.startswith("-") or word == "-c":  # a script, or code: not a test run
            return None
        k += 2 if word in ("-X", "-W") else 1  # `-X utf8`: an option with a value
    return None


def _names(program):
    """The file names a word's program runs as, lower case: `Unit_Tests.exe` -> unit_tests.exe, unit_tests;
    `make` -> make, make.exe. Each holds fastpath.program_names' stem - the fast path's text for the word."""
    name, stem = fastpath.program_names(program)
    return (name, stem) if name != stem else (name, name + ".exe")


def _label(word):
    """The evidence recorded when the summary check refuses a run's own: the word with every part reduced to
    its file name - the program's, then its arguments' - or `python -m <module>`; never a path."""
    program, lead, module = fastpath.fact_word(word)
    if module is not None:
        return "python -m " + module
    return " ".join(re.split(r"[\\/]", w.strip("\"'"))[-1] for w in [program] + lead)


def run_of(segment, root, facts=None):
    """(type, evidence, fallback) when the segment runs one of the `facts` words ({"build": [...], "unit_test": [...]}:
    journal_config's settings; its built-in words when None), else None. A run that `start` launched without
    `/wait` is never seen finishing: no Fact. The evidence, repo-relative (a machine path: its file name): for
    `python -m <module>` the command; for a build the project or solution file among its arguments, else the word; for
    a unit-test run the word and that file. The fallback: the word's _label."""
    if segment.detached:
        return None
    program, argv, facts = segment.program, segment.argv, facts or built_in_facts()
    for type_, key in TYPES:
        for word in facts.get(key) or ():
            parts = fastpath.fact_word(word)
            if parts is None:
                continue
            name, lead, module = parts
            if module is not None:
                if PYTHON.match(program) and python_module(argv) == module:
                    # repo-relative: a machine path would be refused
                    return type_, " ".join(repo_relative(w, root) for w in argv)[:120], _label(word)
                continue
            if program not in _names(name) or [w.lower() for w in argv[1:1 + len(lead)]] != \
                    [w.lower() for w in lead]:
                continue
            shown = " ".join(repo_relative(w, root) for w in [name] + lead)  # the word's own path too
            project = [repo_relative(w, root) for w in argv[1 + len(lead):] if PROJECT.search(w)]
            if type_ == "build":
                return type_, project[0] if project else shown, _label(word)
            return type_, " ".join([shown] + project[:1]), _label(word)
    return None


def _stops(program, args):
    """Whether a cmdlet's options stop the pipeline early (STOPS)."""
    for arg in args:
        if not arg.startswith("-") or len(arg) < 2:
            continue
        name = arg[1:].split(":", 1)[0].lower()
        if any(len(name) >= least and option.startswith(name) for option, least in STOPS.get(program, ())):
            return True
    return False


def transparent(segment):
    """A PowerShell segment that leaves $LASTEXITCODE as it was: a TRANSPARENT cmdlet none of whose words runs anything
    (a `$(...)`, a `(...)` group, a `{...}` block, the call operator `&`) and none of whose options stops the pipeline
    early (STOPS), or a lone string (no `$(...)` in it, not after `&`) or a `$variable`. Never one in a conditional or
    loop body."""
    if segment.block or segment.detached or not segment.words:
        return False
    if any("$(" in w or "{" in BRACED.sub("", w) or getattr(w, "grouped", False) or getattr(w, "called", False)
           for w in segment.words):
        return False
    if segment.argv and segment.program in TRANSPARENT:
        return not _stops(segment.program, segment.argv[1:])
    # the words, not argv: a string such as "exit=$LASTEXITCODE" reads as a VAR=x assignment there
    if len(segment.words) != 1 or getattr(segment.words[0], "called", False):
        return False
    word = segment.words[0]
    if getattr(word, "quoted", False):
        return "$(" not in word
    return bool(VARIABLE.match(word))


def _success_checks(segments):
    """PowerShell 5.1 has no `&&`: `A; if ($?) { B }` is its `A && B`. The
    check is dropped and the separator before it becomes `&&`."""
    out = []
    for segment in segments:
        if [w.lower() for w in segment.words] in SUCCESS_CHECKS:
            if out:
                out[-1].sep = "&&"
            continue
        out.append(segment)
    return out


def classify(command, root, seen, dialect="bash", output="", cwd="", facts=None):
    """[(type, verdict, evidence)] for the runs a command performed, given the verdict the tool
    call itself had; `facts` the words (run_of). A run owns that verdict only when its exit code is the command line's:
    PASS when nothing but `&&` follows it and it is neither negated nor in a conditional or loop
    body; FAIL when it is the last command, nothing before it
    was `||`, no other run shares its `&&` chain, and - when a step comes before it in that
    chain - the failure's `output` shows the run ran. Otherwise UNKNOWN, with the reason."""
    return [run[:3] for run in _runs(command, root, seen, dialect, output, cwd, facts)]


def _runs(command, root, seen, dialect, output, cwd, facts):
    """classify()'s runs as (type, verdict, evidence, fallback): the fallback (run_of) is the evidence recorded instead
    when the summary check refuses the run's own (record_shell)."""
    facts = facts or built_in_facts()
    segments = _success_checks(shell.split(command, dialect=dialect, cwd=cwd))
    found = []
    for i, segment in enumerate(segments):
        run = run_of(segment, root, facts)
        if run is None:
            continue
        type_, evidence, fallback = run
        after = [s.sep for s in segments[i:] if s.sep]
        if dialect == "powershell" and after and all(transparent(s) for s in segments[i + 1:]) \
                and all(sep in ("|", ";", "\n") for sep in after):
            after = []  # only output stages follow: the tool's exit code is still the run's
        before = [s.sep for s in segments[:i]]
        why = None
        if segment.negated:
            why = "negated: exit code inverted"
        elif segment.block:
            why = "conditional: may not have run"
        elif "||" in before:
            why = "after ||: it may not have run"
        elif after[:1] == ["|"]:
            why = "piped: exit code not the run's"
        elif any(sep != "&&" for sep in after):
            why = "chained: exit code not the run's"
        if why is None and seen == "FAIL" and after:
            why = "chained: the failure may be a later command's"
        if why is None and seen == "FAIL":
            chain = 0
            for j in range(i - 1, -1, -1):
                if segments[j].sep != "&&":
                    break
                chain += run_of(segments[j], root, facts) is not None
            if chain:
                why = "chained: the failure may be an earlier run's"
            elif i > 0 and segments[i - 1].sep == "&&" and not RAN[type_].search(output or ""):
                why = "chained: an earlier step may have failed"
        if seen == "UNKNOWN" or why is None:
            found.append((type_, seen, evidence, fallback))
        else:
            found.append((type_, "UNKNOWN", ("%s (%s)" % (evidence, why))[:200], fallback))
    return found


def git_subcommand(segment):
    """`commit` for `git -C repo -c k=v commit -m x`; None when the program is not git."""
    argv = segment.argv
    if segment.program not in ("git", "git.exe"):
        return None, []
    k = 1
    while k < len(argv):
        if argv[k] in ("-C", "-c"):
            k += 2
        elif argv[k].startswith("-"):
            k += 1
        else:
            return argv[k].lower(), argv[k + 1:]
    return None, []


def _is_commit_segment(segment):
    sub, args = git_subcommand(segment)
    return sub == "commit" and "--dry-run" not in args and not segment.detached


def is_commit(command, dialect="bash"):
    return any(_is_commit_segment(segment) for segment in shell.split(command, dialect=dialect))


def commit_dirs(command, dialect="bash", cwd=""):
    """The directory each git commit of `command` runs in, in order: `cwd` moved by the `cd`s before it that still
    hold (the guard's walk: a subshell's `cd` ends at its `)`, `cd -` and `popd` go back), then by its own
    `git -C <dir>`s (a land line's commit runs in another checkout). After a `cd` that may not have run or
    held (in an `if` / loop / function body, a pipe, before `||`, after `!` or `then (`), every later commit is
    given `cwd`: its directory is not read, so it counts as here."""
    dirs, walker, unsure = [], shell.Walker(cwd), False
    segments = shell.split(command, dialect=dialect, cwd=cwd)
    for i, segment in enumerate(segments):
        here = cwd if unsure else walker.enter(segment)
        if _is_commit_segment(segment):
            where, argv, k = here, segment.argv, 1
            while k < len(argv) and argv[k].startswith("-"):  # git's own options only: `commit -C <rev>` is not one
                if argv[k] in ("-C", "-c") and k + 1 < len(argv):
                    if argv[k] == "-C":
                        where = shell.resolve(where, argv[k + 1])
                    k += 2
                else:
                    k += 1
            dirs.append(where)
        if not unsure and walker.leave(segment) != here:
            following = segments[i + 1] if i + 1 < len(segments) else None
            piped = i > 0 and segments[i - 1].sep == "|"
            unsure = segment.block or segment.inverted or piped or segment.sep in ("|", "||") or (
                following is not None and following.opens > 0 and following.depth > segment.depth)  # `then (`
    return dirs


def _native(path):
    """A Git Bash path (`/d/Work/x`) as Windows reads it (`d:/Work/x`); any other path unchanged."""
    m = re.match(r"^/([A-Za-z])(/|$)", path or "") if os.name == "nt" else None
    return "%s:/%s" % (m.group(1), path[3:]) if m else path


def _top(path):
    """The checkout `path` is in (git rev-parse), or None; a remote path is not touched (None: the commit counts as
    here)."""
    if shell.remote(path):
        return None
    try:
        return git(path, "rev-parse", "--show-toplevel") if os.path.isdir(path) else None
    except Exception:
        return None


def elsewhere(command, dialect, worktree):
    """Every git commit of `command` runs, provably, in a checkout other than `worktree`'s. A commit whose
    directory cannot be read (a variable, `--git-dir` / `--work-tree`, a git that does not answer) counts as here:
    a commit here without its Journal leaves the Events recorded before it out of that commit, one elsewhere with
    this Journal staged only leaves it staged."""
    cwd = str(worktree).replace("\\", "/")
    dirs = commit_dirs(command, dialect, cwd)
    if not dirs or any(d == cwd for d in dirs):
        return False
    own = _top(str(worktree))
    if not own:
        return False
    for d in dirs:
        top = _top(_native(d))
        if not top or os.path.normcase(top) == os.path.normcase(own):
            return False
    return True


def verdict(payload):
    if payload.get("hook_event_name") == "PostToolUseFailure":
        return "UNKNOWN" if payload.get("is_interrupt") else "FAIL"  # Esc is no verdict
    tool_input = payload.get("tool_input") or {}
    response = payload.get("tool_response") or payload.get("tool_output") or {}
    if not isinstance(response, dict):
        response = {}
    if tool_input.get("run_in_background") or response.get("backgroundTaskId"):
        return None  # launched, not seen: UNKNOWN / background
    if response.get("interrupted"):
        return "UNKNOWN"
    for key in ("exit_code", "exitCode", "returnCode", "code"):
        if isinstance(response.get(key), int):
            return "PASS" if response[key] == 0 else "FAIL"
    return "PASS"


def git(worktree, *args):
    proc = subprocess.run(["git", "-C", worktree] + list(args), capture_output=True, timeout=10)
    return proc.stdout.decode("utf-8", "replace").strip() if proc.returncode == 0 else None


def _state_file(prefix, key):
    from . import helper
    folder = helper.state_dir()
    folder.mkdir(parents=True, exist_ok=True)
    return folder / ("%s-%s" % (prefix, re.sub(r"[^\w-]", "_", str(key or "none"))))


def remember_head(payload, worktree):
    """PreToolUse on a git commit: HEAD before it, the baseline a new commit is measured from
    (the Journal's last commit may be older than a Developer's commit)."""
    prune_state()
    head = git(worktree, "rev-parse", "HEAD")
    if head:
        _state_file("head", payload.get("tool_use_id") or payload.get("session_id")) \
            .write_text(head, encoding="ascii")


def prune_state(max_age=86400):
    """Drop this module's state files older than a day: a denied commit leaves its head- file,
    every subagent its stopped- marker. Runs before a commit only."""
    import time
    from . import helper
    limit = time.time() - max_age
    try:
        for path in helper.state_dir().glob("*"):
            if path.name.startswith(("head-", "stopped-")) and path.stat().st_mtime < limit:
                path.unlink()
    except OSError:
        pass


def head_before(payload, worktree):
    path = _state_file("head", payload.get("tool_use_id") or payload.get("session_id"))
    try:
        head = path.read_text(encoding="ascii").strip()
        path.unlink()
        return head or None
    except OSError:
        return last_recorded_commit(worktree)  # no PreToolUse seen: the Journal's last commit


def first_stop(payload):
    """False when this subagent's stop is already recorded (a subagent can
    stop more than once); a stop without an agent_id always counts."""
    if not payload.get("agent_id"):
        return True
    try:
        with open(_state_file("stopped", payload["agent_id"]), "x"):
            return True
    except FileExistsError:
        return False


def forget_stop(payload):
    """Undo first_stop's marker: the stop it let through was not recorded."""
    if payload.get("agent_id"):
        try:
            _state_file("stopped", payload["agent_id"]).unlink()
        except OSError:
            pass


def stage_journal(worktree):
    """PreToolUse on a git commit: put the Journal into it when it has changes."""
    from . import helper
    journal = helper.Journal(worktree)
    if not journal.exists():
        return
    root, rel = str(journal.root), journal.rel  # the configured folder, any depth
    if git(root, "status", "--porcelain", "--", rel):
        git(root, "add", "--", rel)


def record_shell(payload, worktree):
    from . import helper
    command = (payload.get("tool_input") or {}).get("command") or ""
    seen = verdict(payload)
    root = helper.branch_and_root(worktree)[1]
    facts = helper.settings(root)["facts"] if root else None  # built-in + [journal.facts] words
    dialect = shell.dialect_of(payload.get("tool_name"))
    output = payload.get("error") if payload.get("hook_event_name") == "PostToolUseFailure" else ""
    refused = None
    task_id = background_task(payload) if seen is None else None
    if task_id:
        # Launched in the background: each run waits, as a pending record, for the notification that names its
        # task (background.resolve); what PASS and FAIL would record is read from the command line now.
        cwd, transcript = payload.get("cwd") or "", payload.get("transcript_path")
        passed = _runs(command, root, "PASS", dialect, "", cwd, facts)
        failed = _runs(command, root, "FAIL", dialect, "", cwd, facts)
        offset = background.launch_offset(transcript) if passed else 0
        for n, (run, fail) in enumerate(zip(passed, failed)):
            background.remember(worktree, task_id, run[0], run[2], transcript, index=n, offset=offset,
                                outcomes={"PASS": [run[1], run[2]], "FAIL": [fail[1], fail[2]]}, fallback=run[3])
        record_commits(payload, worktree, command, dialect)
        return
    for type_, verdict_, evidence, fallback in _runs(command, root, seen or "UNKNOWN", dialect, output,
                                                     payload.get("cwd") or "", facts):
        evidence = background.UNRESOLVED if seen is None else evidence
        try:
            helper.record(type_, AGENT, worktree=worktree, verdict=verdict_, evidence=evidence)
        except helper.TelemetryError as err:
            if err.code != "journal.summary_rejected":
                raise
            # A machine path the evidence still holds (`--top=<drive path>`): record the Fact with the
            # fallback instead, so neither it nor the commit after it is lost.
            try:
                helper.record(type_, AGENT, worktree=worktree, verdict=verdict_, evidence=fallback)
            except helper.TelemetryError as again:
                if again.code != "journal.summary_rejected":
                    raise
                refused = refused or again  # this Fact is lost; the commit Event is not
    record_commits(payload, worktree, command, dialect)
    if refused is not None:
        raise refused  # main()'s hook_failed: the gap marker and one warning for the lost Fact


def background_task(payload):
    """The task id of a background call (`tool_response.backgroundTaskId`), or None."""
    response = payload.get("tool_response") or payload.get("tool_output") or {}
    task = response.get("backgroundTaskId") if isinstance(response, dict) else None
    return str(task) if task else None


def record_commits(payload, worktree, command, dialect):
    """The commit Events of a `git commit` call (record_shell)."""
    from . import helper
    if not is_commit(command, dialect):
        return
    if (payload.get("tool_input") or {}).get("run_in_background"):
        head_before(payload, worktree)  # a background commit is not seen: drop its baseline
        return
    # On a PostToolUseFailure too - `git commit && git push` commits, then the push fails.
    # Another step can move HEAD (`git pull --ff-only && git commit` with nothing to
    # commit) - the commit is the newest `commit` reflog entry since the baseline, or none.
    head = git(worktree, "rev-parse", "HEAD")
    before = head_before(payload, worktree)
    if not head or head == before:
        return
    for commit in commits_since(worktree, before):  # Every commit of the call
        helper.record("commit", AGENT, worktree=worktree, commit=commit)


def commits_since(worktree, baseline, depth=200):
    """The hashes, oldest first, of the HEAD reflog entries made by a commit (`commit`,
    `commit (merge)`, ...) above the entry that left HEAD at `baseline` - every commit of the
    call, not only the newest; `commit (amend)` replaces the commit before it,
    which is no longer on the branch. Empty when there is none (a pull or a
    merge moved HEAD), and when the baseline is not met (no baseline, or older than the
    entries read). A rebase that finished above the commits rewrote them: then the commits as
    they stand, the top of HEAD's first-parent line (`git commit && git pull --rebase`). git
    logs a rebase's steps as `<the words typed> (start|pick|finish): ...` - `rebase (pick)`,
    `pull -r (pick)`, `pull (pick)` with pull.rebase=true; one stopped on a conflict has
    no `(finish)` and left HEAD on upstream's commit, so the commits keep their own hashes."""
    if not baseline:
        return []
    log = git(worktree, "reflog", "-n", str(depth), "--format=%H %gs") or ""
    entries = [line.partition(" ")[::2] for line in log.splitlines()]
    shas = [sha for sha, _ in entries]
    if baseline not in shas:
        return []
    commits, rewritten = [], False
    for sha, subject in reversed(entries[:shas.index(baseline)]):
        if subject.startswith("commit (amend)") and commits:
            commits[-1] = sha
        elif subject.startswith("commit"):
            commits.append(sha)
        elif commits and re.search(r" \(finish\): ", subject):  # the words typed may hold a
            rewritten = True  # `:` - a drive path, a URL, host:repo
    if rewritten:
        top = git(worktree, "rev-list", "--first-parent", "-n", str(len(commits)), entries[0][0])
        commits = list(reversed((top or "").split())) or commits
    return commits


def last_recorded_commit(worktree):
    """The hash of the Journal's last commit or feature-start Event: a `git commit` that left HEAD
    there made no commit (nothing to commit, chained after `;`)."""
    import json
    from . import helper
    path = helper.journal_path(worktree)
    try:
        lines = path.read_bytes().decode("utf-8", "replace").split("\n")
    except (OSError, AttributeError):
        return None
    for line in reversed(lines):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") in ("commit", "feature-start"):
            return event.get("commit")
    return None


def record_edit(tool_input, worktree):
    """A file tool's target as a repo-relative `file-edit`; never the Journal, never a file
    outside the working tree (its path would be a machine path)."""
    from . import helper
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    root = helper.branch_and_root(worktree)[1]
    if not path or not root:
        return
    try:
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace("\\", "/")
    except ValueError:  # another drive
        return
    folder = "/".join(helper.journal_dir(root) or ())  # the configured Journal folder
    if rel.startswith("../") or rel == ".." or \
            re.match(r"^" + re.escape(folder) + r"/[^/]*\.jsonl$", rel, re.IGNORECASE):
        return
    helper.record("file-edit", AGENT, worktree=worktree, file=rel)


def auto_start(event, tool, tool_input, worktree):
    """[journal] auto_start: a branch still without a Journal (made after the session started, say) gets it at its first file change - in
    the checkout that holds the file, which may be another worktree than the session's - or before a commit."""
    from . import helper
    if event == "PostToolUse" and tool in FILE_TOOLS:
        path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not isinstance(path, str) or not path:
            return
        path = os.path.join(worktree, path) if not os.path.isabs(path) else path
        checkout = fastpath.checkout_of(os.path.dirname(path))
        if checkout:  # a file outside every checkout (a scratch folder) starts nothing
            helper.auto_start(AGENT, checkout, edited=path)
    elif event == "PreToolUse" and tool in SHELL_TOOLS and is_commit(tool_input.get("command"),
                                                                       shell.dialect_of(tool)):
        helper.auto_start(AGENT, worktree)


def main(payload):
    if not fastpath.facts_may_act(payload):  # the same filter the fast path ran
        return
    from . import helper
    event, tool = payload.get("hook_event_name"), payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    worktree = payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        if tool in SHELL_TOOLS + FILE_TOOLS:
            helper.backstop(worktree, tool)  # A Journal the tool lost comes back first
            auto_start(event, tool, tool_input, worktree)
    except Exception as err:
        helper.hook_failed(err, payload.get("session_id"), worktree, event)
        return
    if not helper.recording_on(worktree):
        return
    try:
        if event == "PreToolUse" and tool in SHELL_TOOLS:
            dialect = shell.dialect_of(tool)
            if is_commit(tool_input.get("command"), dialect):
                if tool in RESULT_TOOLS:  # a Monitor commit records no `commit` Event: no PostToolUse reads it
                    remember_head(payload, worktree)
                # Only a commit made in this checkout takes its Journal: staged here for a commit that ran
                # in another one (a land line's worktree), it stayed staged and rode the next `git switch` into
                # the next branch's first commit.
                if not elsewhere(tool_input.get("command"), dialect, worktree):
                    stage_journal(worktree)
        elif event in ("PostToolUse", "PostToolUseFailure") and tool in RESULT_TOOLS:
            record_shell(payload, worktree)
        elif event == "PostToolUse" and tool == "Skill" and tool_input.get("skill"):
            # Recorded as invoked, plugin prefix included (sdd:implement), with its role from
            # the checkout's skill map ([journal] skill_map, else the neutral one).
            from . import skills
            skill = tool_input["skill"]
            helper.record("skill-start", AGENT, worktree=worktree, skill=skill,
                             role=skills.role_of(skill, helper.branch_and_root(worktree)[1]))
        elif event == "PreToolUse" and tool in ("Task", "Agent"):
            # PreToolUse, not PostToolUse: a foreground subagent has already stopped by then.
            helper.record("subagent-start", AGENT, worktree=worktree,
                             subagent=tool_input.get("subagent_type") or "general-purpose")
        elif event == "SubagentStop" and payload.get("agent_type") and first_stop(payload):
            # A real subagent's stop names its type; a SubagentStop without one is not a
            # subagent the Agent started and records nothing.
            try:
                helper.record("subagent-stop", AGENT, worktree=worktree,
                                 subagent=payload["agent_type"])
            except Exception:  # Not recorded, so its next stop counts
                forget_stop(payload)
                raise
        elif event == "PostToolUse" and tool in FILE_TOOLS:
            record_edit(tool_input, worktree)
    except Exception as err:
        helper.hook_failed(err, payload.get("session_id"), worktree, event)
        return
    failed = False
    if event in ("PostToolUse", "PostToolUseFailure", "SubagentStop"):
        try:  # a background run's notification in the transcript gives its Fact; one scandir when none waits
            if background.pending(worktree):
                background.resolve_from_transcript(worktree, payload.get("transcript_path"))
        except Exception as err:
            helper.hook_failed(err, payload.get("session_id"), worktree, event)
            failed = True
    if event == "PostToolUse":
        # The GUI fleet's run records join the Journal; silent, one scandir when unchanged.
        helper.import_runs_if_changed(worktree)
    if not failed:
        helper.pending_warning(payload.get("session_id"), event)  # a SubagentStop's failure


def cli():
    """The hook's entry (../hooks/facts.py): run directly, or by the fast path when the call may record a Fact."""
    try:
        from . import helper
        helper.remember_branch()  # one process, one branch: ask git once
        payload = fastpath.payload()
        # Only where this machine records the checkout's Journal ([journal] record)
        if helper.record_enabled(payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()):
            if LOAD_ERROR is None:
                main(payload)
            elif helper.recording_on(payload.get("cwd") or os.getcwd()):
                helper.hook_failed(LOAD_ERROR, payload.get("session_id"), payload.get("cwd"),
                                      payload.get("hook_event_name"))
    except Exception as exc:  # never block a tool or change its result
        sys.stderr.buffer.write(("[telemetry] hook failed: %s — work continues\n"
                                 % type(exc).__name__).encode("utf-8"))
    sys.exit(0)
