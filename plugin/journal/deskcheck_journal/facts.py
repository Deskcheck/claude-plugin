#!/usr/bin/env python
"""Claude Code hook: the tooling records the Fact events itself.

PostToolUse / PostToolUseFailure on Bash|PowerShell (not Monitor: its PostToolUse comes when the watch starts)
    a segment that runs a build word (msbuild, dotnet build, and the project's `[journal.facts] build`) -> `build`,
    a unit-test word (dotnet test, python -m unittest, pytest, and `[journal.facts] unit_test`) ->
    `unit-test`: PASS from PostToolUse, FAIL from
    PostToolUseFailure, UNKNOWN when interrupted (also a PostToolUseFailure with is_interrupt),
    in the background (launched there, or moved there after its timeout: is_background) without a task id, or
    when the run's exit code is not the command line's (piped, chained, after ||, negated, in a conditional or loop
    body, or a failure after an earlier `&&` step whose output does not show the run ran). A run `start` launched
    without `/wait` is no Fact. A command that builds and runs the tests counts once under each. A
    `git commit` (on a PostToolUseFailure too: a later step may be what failed) -> `commit`
    with the newest HEAD reflog entry a commit made since the PreToolUse's HEAD - none when
    only a pull or a merge moved HEAD or the baseline is not in the reflog; HEAD
    when a rebase rewrote that commit. A `git commit` in the background waits as a pending record too, with that HEAD:
    its commits are read from git when its task or the session ends, or a day later. A commit the Journal already has is
    not recorded again.
    A run in the background (launched there, or moved there after its timeout) with a task id records nothing
    yet: it waits, as a pending record, for the task's `<task-notification>` (background.py), which gives its one
    Fact.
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
import sys

from . import HOOKS
from . import call as calls  # stdlib only: the payload's one reading
from . import ownrepo, pathgate  # stdlib only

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
# The events whose call settles background runs whose notification is in the transcript (main, runs_elsewhere).
SETTLES = ("PostToolUse", "PostToolUseFailure", "SubagentStop")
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


GIT_PROGRAMS = ("git", "git.exe")  # the program names read as git (git_subcommand, _git_dir)


def git_subcommand(segment):
    """`commit` for `git -C repo -c k=v commit -m x`; None when the program is not git."""
    argv = segment.argv
    if segment.program not in GIT_PROGRAMS:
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


NAMED = re.compile(r"\$(?:\{(\w+)\}|(\w+)(?![\w:]))")  # `$W`, `${W}`; not `$env:W`, `${W%/*}`
LED = re.compile(NAMED.pattern + r"((?:[\\/].*)?)", re.DOTALL)  # `$W`, `$W/sub`: one variable leads the word
NAME = re.compile(r"[A-Za-z_]\w*")
GLOB = re.compile(r"[*?\[\]{}]|(?:^|[:=])~")
LONGEST_VALUE = 4096  # characters; no folder is longer, and `B=$A$A; C=$B$B; ...` doubles at each step
LONGEST_COMMAND = 16384  # characters; each assignment and each use reads the whole text
# An expansion that may set a variable (`$((W=1))`, `$[W=1]`, `${W:=x}`), or a redirection's `{W}`; not `${W}`, `${W:0:9}`
SETS = re.compile(r"\$\(\(|\$\[|\$\{(?!\w+(?::\d+){0,2}\})|^\{\w+\}$")
HEREDOC = re.compile(r"<<-?[ \t]*[A-Za-z_]")  # its word is not quoted: the shell expands the body, which the lexer drops
# Bash's own words (`compgen -b; compgen -k`): no other program can write a variable of the shell.
BASH_WORDS = frozenset((
    ". : [ alias bg bind break builtin caller cd command compgen complete compopt continue declare dirs disown echo "
    "enable eval exec exit export false fc fg getopts hash help history jobs kill let local logout mapfile popd printf "
    "pushd pwd read readarray readonly return set shift shopt source suspend test times trap true type typeset ulimit "
    "umask unalias unset wait if then else elif fi case esac for select while until do done in function time { } ! [[ ]] "
    "coproc").split())
# The programs that write no variable whatever their words are. Bash: of its own words, since every other program counts
# too; _Values._keeps knows some forms of a few more. PowerShell: these only, for a script or a cmdlet may write one.
KEEPS = {"bash": frozenset("cd pushd popd echo pwd test [ true false : exit fi done".split()),
         "powershell": frozenset("cd chdir sl set-location pushd push-location popd pop-location git dotnet python py "
                                 "pytest npm npx node msbuild".split())}
LOCATION_OPTIONS = ("-path", "-literalpath", "-erroraction", "-ea", "-passthru")  # not -OutVariable
PROGRAM = re.compile(r"[\w.:/\\~@%+ -]+")  # nothing the shell expands or reads as its own syntax
# Names the shell itself reads or writes
SHELL_NAMES = {
    "bash": re.compile(r"_|IFS|PWD|OLDPWD|DIRSTACK|PIPESTATUS|LINENO|SECONDS|S?RANDOM|FUNCNAME|GROUPS|HISTCMD|LINES|"
                       r"COLUMNS|EPOCH\w*|BASH\w*|E?UID|PPID|SHELLOPTS|REPLY"),
    "powershell": re.compile(r"null|true|false|home|pwd|pid|host|error|args|input|_|this|matches|ofs|foreach|switch|"
                             r"event|sender|profile|lastexitcode|stacktrace|shellid|myinvocation|executioncontext|"
                             r"nestedpromptlevel|consolefilename|is(?:windows|linux|macos|coreclr)|ps\w*|\w*preference",
                             re.IGNORECASE)}


def _own_shell(command, dialect, cwd):
    """For each segment of shell.split(command): it runs in the command's own shell (a bash subshell too), not in one
    that a wrapper starts (`bash -c`, `powershell -Command`), which has its own variables."""
    own = []
    for segment in shell.split(command, depth=shell.MAX_DEPTH, dialect=dialect, cwd=cwd):  # no wrapper opened
        inner, inner_dialect = shell._inner(segment, cwd)
        opened = len(shell.split(inner, 1, inner_dialect, cwd)) if inner else 0
        own += [False] * opened or [True]
    return own


class _Values:
    """The variables a command sets itself, for the folder words after them (_walk). A value is known from a plain
    assignment at the top of the command's own shell, and only while every segment after it is one that cannot write a
    variable of the shell (_keeps); the first other segment ends the reading for the rest of the command. A `$W` that is
    not known stays in its folder, which is not read (UNREAD)."""

    def __init__(self, command, dialect):
        self.command, self.powershell, self.known = command, dialect == "powershell", {}
        self.keeps, self.owned = KEEPS[dialect], SHELL_NAMES[dialect]
        self.lost = len(command) > LONGEST_COMMAND or bool(HEREDOC.search(command) and SETS.search(command)) or (
            self.powershell and "<#" in command)  # a comment, whose lines the lexer reads as commands

    def _put(self, text):
        r"""`text` with the value of the variable that leads it, or None: no known one does, or the command also writes
        that variable quoted or escaped (`'$W'`, `\$W`, `$'W'`), which the lexer does not tell from `$W`. A value with
        a blank: nor does it tell `"$W/x"` from `$W"/x"`, two words, so each `$W` must follow a `"`."""
        led = LED.fullmatch(text)
        name = led and (led.group(1) or led.group(2))
        value = led and self.known.get(name.lower() if self.powershell else name)
        if not value or re.search(r"(?:['\\`]\$\{?|\$['\"]+)%s(?!\w)" % name, self.command, re.IGNORECASE):
            return None
        if not self.powershell and re.search(r"\s", value) and re.search(r'(?<!")\$\{?%s(?!\w)' % name, self.command):
            return None
        return value + led.group(3)

    def fill(self, segment):
        """Puts the known values into the folder words of a `cd` or a `git -C`; True when one was put. No other word
        changes, so which segments are runs and commits stays as _runs and commit_subjects read them. Not in a body,
        which may run again after a later assignment."""
        words, first = segment.words, len(segment.words) - len(segment.argv) + 1
        if self.lost or segment.block:
            return False
        if segment.program in shell.CD + shell.PUSHES:
            folders = range(first, len(words))
        elif segment.program in GIT_PROGRAMS:
            folders = [k for k in range(first + 1, len(words)) if words[k - 1] == "-C"]
        else:
            return False
        filled = False
        for k in folders:
            value = self._put(words[k])
            if value:
                words[k], filled = words[k].like(value), True
        return filled

    def follow(self, segment, first):
        """Learns the assignments of `segment`, or forgets what it may write. `first`: it starts its `&&` / `||` list."""
        if self.lost:
            return
        if self._runs_more(segment):
            self.lost = True
            return
        assigned = self._assignments(segment)
        if assigned is None:
            for word in segment.words[:len(segment.words) - len(segment.argv)]:  # `W=x program`, `W=(a b)`
                self.known.pop(word.split("=", 1)[0], None)
            written = self._written(segment)
            self.lost = written is None
            for name in [name for name in self.known if any(name in word for word in written or ())]:
                del self.known[name]
            return
        sure = first and segment.sep in (";", "\n", "") and not (
            segment.depth or segment.level or segment.block or segment.negated or segment.redirects)
        for name, value in assigned:
            self.lost = self.lost or bool(self.owned.fullmatch(name))
            if value and "$" in value:
                value = self._put(value)
            if sure and value and len(value) <= LONGEST_VALUE and not UNREAD.search(value) and not GLOB.search(value):
                self.known[name] = value
            else:
                self.known.pop(name, None)

    def _runs_more(self, segment):
        """A word of the segment, an assignment's value too, runs or expands something that may write a variable."""
        if not self.powershell:  # the lexer splits a command in backticks as if it stood outside them
            return any("`" in word or SETS.search(word) for word in segment.words)
        _, _, value = shell._assigned(segment.words) or ("", "", [])
        if not value or re.sub(r"\.exe$", "", value[0].lower()) in self.keeps - set(shell.CD + shell.PUSHES + shell.POPS):
            return False  # `$b = git branch`
        return len(value) > 1 or "$(" in value[0] or not (value[0].string or re.fullmatch(r"\$?\w+", value[0]))

    def _assignments(self, segment):
        """[(name, value or None)] when the segment is nothing but assignments, else None."""
        words = segment.words
        if not self.powershell:
            exported = words[:1] == ["export"]
            words = words[1:] if exported else words
            if not words or not all(map(shell.ASSIGNMENT.match, words)):
                return None
            pairs = [tuple(word.split("=", 1)) for word in words]
            if exported and len(pairs) > 1:  # its words are expanded before the first is set: `export A=x B=$A`
                pairs = [(name, None if "$" in value else value) for name, value in pairs]
            return pairs
        targets, operator, rest = shell._assigned(words) or ("", "", [])
        target = re.fullmatch(r"\$\{?(\w+)\}?", targets)
        if not target:
            return None
        # One quoted string and nothing else (`'x'.Trim()`): the lexer's words do not tell, the text itself must say so
        name = target.group(1).lower()
        written = re.findall(r"\$\{?%s\}?\s*(?:\?\?|[-+*/%%])?=(?!=)" % name, self.command, re.IGNORECASE)
        shape = re.search(r"\$\{?%s\}?[ \t]*=[ \t]*(['\"])([^'\"`$\r\n]*)\1[ \t]*(?:;|\r?\n|$)" % name, self.command,
                          re.IGNORECASE)
        plain = shape and len(written) == 1 and not operator and len(rest) == 1 and rest[0].string and \
            rest[0] == shape.group(2)
        return [(name, shape.group(2) if plain else None)]

    def _written(self, segment):
        """The words that may name a variable the segment writes (`for NAME in`, `read NAME`; none for most); None: it may
        write any."""
        argv = segment.argv
        if segment.opens > 1 or any(SETS.search(target) for _, target in segment.redirects):  # `((W = 5))`
            return None
        if not argv:  # redirections alone (`done < list`), a keyword alone (`else`)
            return () if all(word in shell.KEYWORDS + shell.LEADERS for word in segment.words) else None
        if self.powershell:
            return () if self._powershell_keeps(segment) else None
        program, rest = argv[0], argv[1:]
        if NAMED.search(program):  # `"$J" record x`: a program the command named itself
            program = NAMED.sub(lambda m: self.known.get(m.group(1) or m.group(2), "$"), program)
            if not argv[0].quoted:  # its value's other words are arguments: `x="read W"; $x`
                program, *more = program.split() or ["$"]
                rest = more + rest
        if program in ("test", "["):  # `-v 'a[x]'` evaluates x
            keeps = not any("[" in word for word in rest)
        elif program == "printf":  # `-v NAME`
            keeps = not rest or not rest[0].startswith("-")
        elif program == "set":  # `-k` makes `cmd W=x` an assignment
            keeps = all(re.fullmatch(r"[-+][euxo]+|pipefail|errexit|nounset|xtrace", word) for word in rest)
        elif program == "export":
            keeps = all(map(NAME.fullmatch, rest))
        elif program == "for" and len(rest) > 1 and rest[1] == "in":
            return rest[:1] if NAME.fullmatch(rest[0]) else None
        elif program == "read":
            return rest if all(re.fullmatch(r"-?\w+", word) for word in rest) else None
        else:  # one that starts with `-`: an option of `command -p read W`, not the program
            keeps = program in self.keeps or bool(PROGRAM.fullmatch(program)) and not program.startswith("-") and \
                program.replace("\\", "") not in BASH_WORDS
        return () if keeps else None

    def _powershell_keeps(self, segment):
        if [word.lower() for word in segment.words] in shell.SUCCESS_CHECKS:  # `if ($?) {`
            return True
        name = re.sub(r"\.exe$", "", segment.argv[0].lower())
        return name in self.keeps and (name not in shell.CD + shell.PUSHES + shell.POPS or all(
            not word.startswith("-") or word.lower() in LOCATION_OPTIONS for word in segment.argv[1:]))


def _or_exits(segments, i):
    """`cd <dir> || exit [N]` and then `;`, a newline or the end: what follows runs only when segment `i` held, for the
    `exit` ends the shell both are in - not from a subshell, a pipe or a group (its pipe may come later). After an `||`
    of its own the segment itself may not have run."""
    segment, exits = segments[i], segments[i + 1] if i + 1 < len(segments) else None
    return exits is not None and segment.sep == "||" and exits.words[:1] == ["exit"] and len(exits.words) <= 2 and \
        exits.sep in (";", "\n", "") and exits.depth == segment.depth and not (
            segment.level or segment.negated or exits.level or exits.opens or exits.redirects) and \
        not (i and segments[i - 1].sep == "||")


def _walk(command, dialect, cwd):
    """(segment, directory, unsure) for each segment of `command`: `cwd` moved by the `cd`s before it that still hold
    (the guard's walk: a subshell's `cd` ends at its `)`, `cd -` and `popd` go back), a variable the command sets
    itself read (_Values). After a `cd` that may not have run or held (in an `if` / loop / function body, a pipe,
    before `||` unless an `exit` follows it (_or_exits), after `!` or `then (`), every later segment is unsure and
    given `cwd`: its directory is not read. A `cd "$W"` holds for less: not in a group or the background, and after an
    `&&` or in front of one only as far as its list tells (`chains`)."""
    walker, unsure = shell.Walker(cwd), False
    segments = shell.split(command, dialect=dialect, cwd=cwd)
    own = _own_shell(command, dialect, cwd) if "$" in command else [False] * len(segments)
    values = _Values(command, dialect)
    chains = []  # of each filled `cd` in front of `&&`, until its list ends: (its depth, it was the first of the list)
    for i, segment in enumerate(segments):
        before = segments[i - 1].sep if i else ";"
        starts = before in (";", "\n")
        while chains:
            depth, first = chains[-1]
            if segment.depth >= depth:  # else its subshell has ended, and the move with it
                if before in ("&&", "|"):
                    break
                # The list has ended (in the background it moved a subshell only), or an `||` skips some of it
                unsure = unsure or not (first and starts and segment.depth == depth and not segment.level)
            chains.pop()
        filled = own[i] and values.fill(segment)
        if own[i]:
            values.follow(segment, starts)
        here = cwd if unsure else walker.enter(segment)
        yield segment, here, unsure
        if unsure:
            continue
        moved = walker.leave(segment) != here
        if walker.unread:  # a move cd_word cannot read: where every later segment runs is not known
            unsure = True
        elif moved:
            following = segments[i + 1] if i + 1 < len(segments) else None
            unsure = segment.block or segment.inverted or before == "|" or segment.sep == "|" or (
                segment.sep == "||" and not _or_exits(segments, i)) or (
                following is not None and following.opens > 0 and following.depth > segment.depth)  # `then (`
            if filled and not unsure:
                first = starts or segment.opens > 0
                unsure = bool(segment.level) or segment.sep == "&" or not (first or before == "&&")
                if not unsure and segment.sep == "&&":
                    chains.append((segment.depth, first))
                elif not first and segment.sep != "||":
                    unsure = True  # after `&&` it may not have run, and its list ends here


def _native(path):
    """A Git Bash path (`/d/Work/x`) as Windows reads it (`D:/Work/x`, shell.bash_drive); any other path unchanged."""
    return shell.bash_drive(path) if os.name == "nt" and path else path


def _git_dir(segment, here):
    """The directory a git segment runs in: `here` moved by its own `git -C <dir>`s (git's own options only:
    `commit -C <rev>` is not one); `here` for any other program."""
    argv, k = segment.argv, 1
    if segment.program not in GIT_PROGRAMS:
        return here
    while k < len(argv) and argv[k].startswith("-"):
        if argv[k] in ("-C", "-c") and k + 1 < len(argv):
            if argv[k] == "-C":
                here = shell.resolve(here, argv[k + 1])
            k += 2
        else:
            k += 1
    return here


def commit_dirs(command, dialect="bash", cwd=""):
    """The directory each git commit of `command` runs in, in order (_walk, then the commit's own `git -C <dir>`s: a
    land line's commit runs in another checkout). A commit after an unsure `cd` is given `cwd` moved by its own
    `-C` only: its directory is not read, so it counts as here."""
    return [_git_dir(segment, here) for segment, here, _ in _walk(command, dialect, cwd) if _is_commit_segment(segment)]


# A folder word the hook cannot read: a variable _walk did not fill in, an expansion, a command's output, a home folder
# (`~`, not a short name's `~1`).
UNREAD = re.compile(r"[$%`]|^~")


def call_folders(this):
    """The folders the call's Facts happen in, or None: a file tool's file's folder; for a shell call the folder of
    each segment that gives a Fact - a commit, or a run of a word (words: a project's own words count
    only in its session's own checkout) - after the `cd`s before it (_walk) and its own `git -C`, from the call's
    folder. Other segments (`| tail`, `echo`, `export`) do not count. None when such a segment's folder is unsure or
    names a folder the hook cannot read (UNREAD); None for any other tool."""
    if this.tool in FILE_TOOLS:
        return {os.path.dirname(this.file_abs)} if this.file_abs else None
    if this.tool not in SHELL_TOOLS or not this.command:
        return None
    cwd, facts, folders = this.folder.replace("\\", "/"), words(this), set()
    for segment, here, unsure in _walk(this.command, shell.dialect_of(this.tool), cwd):
        if not _is_commit_segment(segment) and run_of(segment, cwd, facts) is None:
            continue
        folder = _git_dir(segment, here)
        if unsure or UNREAD.search(folder[len(cwd):] if folder.startswith(cwd) else folder):
            return None
        folders.add(folder)
    return folders


def call_checkout(this):
    """The one checkout the call's Facts happen in (call_folders: each an existing folder, all in the same
    checkout), or None: no such folder, a folder that does not exist, is remote or outside every checkout (pathgate
    refuses it, repo_root finds none), or two checkouts. It may be a foreign repository: worktree_of asks
    ownrepo."""
    roots = []
    for folder in call_folders(this) or ():
        native = _native(folder)
        root = ownrepo.repo_root(native) if pathgate.isdir(native) else None
        if not root:
            return None
        roots.append(root)
    if not roots or not all(pathgate.same(root, roots[0]) for root in roots):
        return None
    return roots[0]


def words(this, root=None):
    """The build and test words that make a Fact in checkout `root`: the built-in words and the project's own
    [journal.facts] words when `root` is the checkout of the session's own folder (the Call's record); the built-in
    words only in any other checkout, and while `root` is not known yet (call_folders looks for it). The fast
    path's fact_words reads the session's own checkout too, so the two agree."""
    from . import helper
    if root and this.record_root and pathgate.same(this.record_root, str(root)):
        return helper.settings(root)["facts"]
    return built_in_facts()


def worktree_of(this):
    """The own checkout whose Journal the call's Facts go to: the session's own checkout (the Call's record), unless
    this machine records nothing there right now - no Journal, not enabled - and the call works, provably, in another
    own checkout that this machine records (a session started in the project's base checkout that edits or commits in
    one of its worktrees). A Journal there is still needed: auto_start starts it, or the call records nothing, as
    before. None when the session's own folder is in no own checkout: nothing is recorded, whatever the call names (a
    session started in another repository records nothing there). A failure while reading the call leaves its
    marker and keeps the session's checkout."""
    from . import helper
    record = this.record_root
    if record is None or shell is None or helper.recording_on(record):  # shell None: the module did not load
        return record
    other = None
    try:
        other = call_checkout(this)
        if not other or pathgate.same(other, record):
            return record
        own = ownrepo.checkout(other, base=record)
        return own.root if own is not None and helper.record_enabled(own.root) else record
    except Exception as err:
        helper.hook_failed(err, this.session_id, other or record, this.event)
        return record


def runs_elsewhere(this, worktree):
    """The Facts of this session's background runs that belong to another own checkout than `worktree` (a call that
    moved into a recording worktree started them) and whose notification is in the session's transcript: read there,
    where this machine records."""
    from . import helper
    for other in background.elsewhere(worktree, this.transcript):
        try:
            if ownrepo.is_own(other, base=worktree) and helper.record_enabled(other) and helper.recording_on(other):
                background.resolve_from_transcript(other, this.transcript)
        except Exception as err:
            helper.hook_failed(err, this.session_id, other, this.event)


def _top(path):
    """The checkout `path` is in, read from the files (ownrepo.repo_root: no git, which would run in a repository
    that may not be the project's), or None; a path pathgate refuses is not touched (None: the commit counts as
    here)."""
    return ownrepo.repo_root(path)


def commits_elsewhere(command, dialect, folder, here):
    """For each git commit of `command`, in order: it runs, provably, in a checkout other than `here` (the record's
    root). The command's directories (-C, cd) are walked from `folder`, the call's own folder - not from `here`, which
    is the root of the checkout the folder lies in - and each commit's checkout is compared with `here` by
    pathgate.same() (two spellings of one folder are one). A commit whose directory cannot be read (a variable whose
    value is not certain, a folder that does not exist, `--git-dir` / `--work-tree`, a git that does not answer)
    counts as here: a commit here without its Journal leaves the Events recorded before it out of that commit, one
    elsewhere with this Journal staged only leaves it staged."""
    tops = [None if UNREAD.search(d) or not pathgate.isdir(_native(d)) else _top(_native(d))
            for d in commit_dirs(command, dialect, str(folder).replace("\\", "/"))]
    return [bool(top) and not pathgate.same(top, here) for top in tops]


def elsewhere(command, dialect, folder, here):
    """Every git commit of `command` runs, provably, in another checkout (commits_elsewhere); False without one."""
    away = commits_elsewhere(command, dialect, folder, here)
    return bool(away) and all(away)


BACKGROUND_KEYS = ("backgroundTaskId", "backgroundOutputPath", "timedOutAfterMs")


def _response(payload):
    response = payload.get("tool_response") or payload.get("tool_output") or {}
    return response if isinstance(response, dict) else {}


def is_background(payload):
    """The call runs on in the background, so its end is not seen now: launched there (`run_in_background`), or moved
    there after its timeout. Measured on Claude Code 2.1.354: a command moved to the background carries
    backgroundTaskId, backgroundOutputPath and timedOutAfterMs - any one of them means background. The one place
    that decides it: verdict() and record_commits() both ask here."""
    if (payload.get("tool_input") or {}).get("run_in_background"):
        return True
    response = _response(payload)
    return any(response.get(key) for key in BACKGROUND_KEYS)


def verdict(payload):
    """PASS, FAIL, UNKNOWN, or None for a command that runs on in the background (is_background; its notification
    brings the verdict). Measured on Claude Code 2.1.354: a successful Bash call's tool_response has no exit
    code and a failed one arrives as PostToolUseFailure."""
    if payload.get("hook_event_name") == "PostToolUseFailure":
        return "UNKNOWN" if payload.get("is_interrupt") else "FAIL"  # Esc is no verdict
    if is_background(payload):
        return None  # launched, not seen: UNKNOWN / background
    response = _response(payload)
    if response.get("interrupted"):
        return "UNKNOWN"
    for key in ("exit_code", "exitCode", "returnCode", "code"):
        if isinstance(response.get(key), int):
            return "PASS" if response[key] == 0 else "FAIL"
    # A PostToolUse with no exit code is a success: that is every success on 2.1.354. Limit, unproven: the
    # 2.1.352 "empty success" variant (Bedrock, Vertex or Foundry, or telemetry off) was not reproduced, so a
    # failure that arrives there as an empty PostToolUse would still be recorded PASS.
    return "PASS"


def git(worktree, *args, timeout=10):
    """git's stdout in the own checkout `worktree` (ownrepo.git_out), stripped, or None when it fails or the checkout
    is not own."""
    out = ownrepo.git_out(worktree, *args, timeout=timeout)
    return out.strip() if out is not None else None


def _worktree(payload):
    """The own checkout the hook records in - the Call's record: the repository of the call's folder when it is own -
    or None (nothing is recorded: never a repository only because the session went into it, whose
    deskcheck.local.toml would decide what runs there)."""
    return calls.of(payload).record_root


STATE_LIMIT = 4096  # a state file: one commit hash


def _state_file(prefix, key):
    from . import helper
    return os.path.join(str(helper.state_dir()), "%s-%s" % (prefix, re.sub(r"[^\w-]", "_", str(key or "none"))))


def remember_head(payload, worktree):
    """PreToolUse on a git commit: HEAD before it, the baseline a new commit is measured from
    (the Journal's last commit may be older than a Developer's commit). One that cannot be kept is no failure:
    head_before then answers from the Journal."""
    prune_state()
    head = git(worktree, "rev-parse", "HEAD")
    if head:
        try:
            pathgate.write_text(_state_file("head", payload.get("tool_use_id") or payload.get("session_id")), head,
                                encoding="ascii")
        except OSError:
            pass


def prune_state(max_age=86400):
    """Drop this module's state files older than a day: a denied commit leaves its head- file,
    every subagent its stopped- marker. Runs before a commit only."""
    import time
    from . import helper
    limit = time.time() - max_age
    try:
        for entry in pathgate.scandir(str(helper.state_dir())):
            if entry.name.startswith(("head-", "stopped-")) and pathgate.stat_of(entry.path).st_mtime < limit:
                pathgate.remove(entry.path)
    except OSError:
        pass


def head_before(payload, worktree):
    path = _state_file("head", payload.get("tool_use_id") or payload.get("session_id"))
    try:
        head = pathgate.read_text(path, STATE_LIMIT, encoding="ascii").strip()
        pathgate.remove(path)
        return head or None
    except (OSError, ValueError):
        return last_recorded_commit(worktree)  # no PreToolUse seen: the Journal's last commit


def first_stop(payload):
    """False when this subagent's stop is already recorded (a subagent can
    stop more than once); a stop without an agent_id always counts, and so does one whose marker cannot be kept (a stop
    recorded twice, never one lost)."""
    if not payload.get("agent_id"):
        return True
    try:
        return pathgate.create_new(_state_file("stopped", payload["agent_id"]))
    except OSError:
        return True


def forget_stop(payload):
    """Undo first_stop's marker: the stop it let through was not recorded."""
    if payload.get("agent_id"):
        try:
            pathgate.remove(_state_file("stopped", payload["agent_id"]))
        except OSError:
            pass


def stage_journal(worktree):
    """PreToolUse on a git commit: put the Journal into it when it has changes."""
    from . import helper
    journal = helper.Journal(worktree)
    if journal.path is None or not pathgate.isfile(str(journal.path)):
        return
    root, rel = str(journal.root), journal.rel  # the configured folder, any depth
    if git(root, "status", "--porcelain", "--", rel):
        git(root, "add", "--", rel)


def record_shell(payload, worktree):
    from . import helper
    this = calls.of(payload)
    command = this.command
    seen = verdict(payload)
    root = helper.branch_and_root(worktree)[1]
    facts = words(this, root)
    dialect = shell.dialect_of(payload.get("tool_name"))
    output = payload.get("error") if payload.get("hook_event_name") == "PostToolUseFailure" else ""
    refused = None
    task_id = background_task(payload) if seen is None else None
    if task_id:
        # Launched in the background: each run waits, as a pending record, for the notification that names its
        # task (background.resolve); what PASS and FAIL would record is read from the command line now.
        cwd, transcript = this.cwd, this.transcript
        passed = _runs(command, root, "PASS", dialect, "", cwd, facts)
        failed = _runs(command, root, "FAIL", dialect, "", cwd, facts)
        offset = background.launch_offset(transcript) if passed else 0
        for n, (run, fail) in enumerate(zip(passed, failed)):
            background.remember(worktree, task_id, run[0], run[2], transcript, index=n, offset=offset,
                                outcomes={"PASS": [run[1], run[2]], "FAIL": [fail[1], fail[2]]}, fallback=run[3],
                                origin=this.origin)
        record_commits(payload, worktree, command, dialect, index=len(passed))
        return
    for type_, verdict_, evidence, fallback in _runs(command, root, seen or "UNKNOWN", dialect, output,
                                                     this.cwd, facts):
        evidence = background.UNRESOLVED if seen is None else evidence
        try:
            helper.record(type_, AGENT, worktree=worktree, origin=this.origin, verdict=verdict_, evidence=evidence)
        except helper.TelemetryError as err:
            if err.code != "journal.summary_rejected":
                raise
            # A machine path the evidence still holds (`--top=<drive path>`): record the Fact with the
            # fallback instead, so neither it nor the commit after it is lost.
            try:
                helper.record(type_, AGENT, worktree=worktree, origin=this.origin, verdict=verdict_,
                              evidence=fallback)
            except helper.TelemetryError as again:
                if again.code != "journal.summary_rejected":
                    raise
                refused = refused or again  # this Fact is lost; the commit Event is not
    record_commits(payload, worktree, command, dialect)
    if refused is not None:
        raise refused  # main()'s hook_failed: the gap marker and one warning for the lost Fact


def background_task(payload):
    """The task id of a background call (`tool_response.backgroundTaskId`), or None: a call is_background() calls
    background without one is recorded UNKNOWN `background` at once, with no pending record; only its commits wait
    (record_commits)."""
    task = _response(payload).get("backgroundTaskId")
    return str(task) if task else None


def record_commits(payload, worktree, command, dialect, index=0):
    """The commit Events of a `git commit` call (record_shell); of one in the background a pending record, the
    `index`-th of its task: its commits are read from git when it ends (background.remember_commit)."""
    from . import helper
    if not is_commit(command, dialect):
        return
    if is_background(payload):
        before, this = head_before(payload, worktree), calls.of(payload)
        away = commits_elsewhere(command, dialect, this.folder, worktree) if before else []
        if before and not (away and all(away)):  # there, its commits are not here
            task = background_task(payload) or payload.get("tool_use_id") or payload.get("session_id")
            background.remember_commit(worktree, task, before, commit_subjects(command, dialect, away),
                                       this.transcript, index=index, offset=background.launch_offset(this.transcript),
                                       origin=this.origin)
        return
    # On a PostToolUseFailure too - `git commit && git push` commits, then the push fails.
    # Another step can move HEAD (`git pull --ff-only && git commit` with nothing to
    # commit) - the commit is the newest `commit` reflog entry since the baseline, or none.
    head = git(worktree, "rev-parse", "HEAD")
    before = head_before(payload, worktree)
    if not head or head == before:
        return
    try:
        commits = commits_of(worktree, before)
    except helper.TelemetryError as err:
        helper.Journal(worktree).fail(err)  # the baseline is used up, no later call reads these commits: a gap
        raise
    for commit in commits:  # Every commit of the call
        record_commit(worktree, commit, calls.of(payload).origin)


def record_commit(worktree, commit, origin):
    """One `commit` Event, unless the Journal has it: asked again under its lock, for another hook may have recorded it
    since commits_of read the Journal."""
    from . import helper
    helper.record("commit", AGENT, worktree=worktree, origin=origin, commit=commit,
                  unless=lambda: commit in recorded_commits(worktree))


# `git commit` options that leave the subject to `-m`; those that take a value as the next word.
PLAIN_OPTIONS = frozenset((
    "--all", "--amend", "--allow-empty", "--include", "--no-edit", "--no-gpg-sign", "--no-signoff", "--no-verify",
    "--only", "--quiet", "--reset-author", "--signoff", "--verbose"))
VALUE_OPTIONS = frozenset(("--author", "--date", "--trailer"))
MESSAGE = re.compile(r"-[ainoqsv]*m(.*)", re.DOTALL)  # -m x, -mx, -am x
# `-m "$(cat <<'EOF' ...)"`: a quoted delimiter makes the text literal
LITERAL_HEREDOC = re.compile(r"\$\(\s*cat[ \t]+<<(-)?[ \t]*(['\"])([\w.-]+)\2[ \t]*\r?\n(.*?)\r?\n(?(1)\t*)\3"
                             r"\r?\n?\s*\)", re.DOTALL)
# What makes a message another text than the one read, by dialect: an expansion; an escape the word no longer shows is
# looked for in the whole command (PowerShell's backtick); `"`: Windows PowerShell drops it from a native program's
# argument.
CHANGED = {"bash": re.compile(r"[$`]"), "powershell": re.compile(r"[$`\"]"), "cmd": re.compile(r"[$`%^]")}


def commit_subjects(command, dialect="bash", away=()):
    """The subject each `git commit` of `command` is given by its first `-m`, or None when one of them cannot be read
    from the command line: no `-m`, a file, an editor, another commit's message, a variable, an expression, a
    PowerShell escape anywhere in the command, an unknown option. A reading, not a proof: the shell may have made
    another text of it, so commits_of has git confirm it. `away` (commits_elsewhere): the commits made in another
    checkout, left out, since no commit here can confirm their subjects."""
    segments = [segment for segment in shell.split(command, dialect=dialect) if _is_commit_segment(segment)]
    if len(away) == len(segments):
        segments = [segment for segment, gone in zip(segments, away) if not gone]
    found = [None if segment.dialect == "powershell" and "`" in command else
             _subject(git_subcommand(segment)[1], segment.dialect) for segment in segments]
    return found if all(found) else None


def _subject(args, dialect):
    message, words = None, iter(args)
    for word in words:
        if word == "--":
            break
        given = MESSAGE.fullmatch(word)
        if given or word == "--message" or word.startswith("--message="):
            text = given.group(1) if given else word.partition("=")[2]
            text = text or next(words, "")
            if getattr(text, "grouped", False):  # a PowerShell `(...)`: its value is not known
                return None
            message = text if message is None else message
        elif word in VALUE_OPTIONS:
            next(words, None)
        elif word.startswith("-") and not (word in PLAIN_OPTIONS or word.startswith("-S") or
                                           re.fullmatch(r"-[ainoqsv]+", word) or
                                           word.partition("=")[0] in VALUE_OPTIONS):
            return None
    literal = LITERAL_HEREDOC.fullmatch(message or "") if dialect == "bash" else None
    if literal:
        message = literal.group(4)
    elif not message or CHANGED[dialect].search(message):
        return None
    return _joined(re.split(r"\n[^\S\n]*\n", message.strip())[0])


def _joined(text):
    """A subject as compared: git's %s joins the lines of the message's first paragraph with blanks."""
    return " ".join(text.split())


def commits_of(worktree, baseline, subjects=None, timeout=10):
    """commits_since, without the commits the Journal already has. With `subjects` (commit_subjects) only a commit whose
    subject holds one of them: while a background call ran, the Developer or another session may have committed here. It
    holds, not equals: a commit hook may have put a ticket number in. A subject no commit since the baseline holds was
    misread, or its commit failed or was rewritten: then every commit counts, for a wrong reading must never cost the
    call's own commit. One the command line does not show - a script of the call commits too - is taken for someone
    else's while every subject read is confirmed. `timeout`: the seconds each git read may take."""
    commits = commits_since(worktree, baseline, timeout=timeout)
    if not commits:
        return commits
    if subjects:
        # split, not splitlines: a subject may hold U+2028 and the like, git ends a line with \n only
        lines = _answered(git(worktree, "log", "--no-walk", "--format=%H %s", *commits, timeout=timeout)).split("\n")
        made = {sha: _joined(subject) for sha, _, subject in (line.partition(" ") for line in lines)}
        holding = [{commit for commit in commits if wanted in made.get(commit, "")} for wanted in subjects]
        if all(holding):
            commits = [commit for commit in commits if any(commit in held for held in holding)]
    # Last: the commit that confirms a subject may be one the Journal has.
    known = recorded_commits(worktree)
    return [commit for commit in commits if commit not in known]


def recorded_commits(worktree):
    """The hashes the Journal's `commit` Events hold."""
    return {event.get("commit") for event in _journal_events(worktree) if event.get("type") == "commit"}


def _answered(out):
    """git's output; raises when git failed or did not answer: the commits are then not known, which is not "none"."""
    from . import helper
    if out is None:
        raise helper.TelemetryError("journal.unreadable", "git did not answer: the call's commits are not known")
    return out


def commits_since(worktree, baseline, depth=200, timeout=10):
    """The hashes, oldest first, of the HEAD reflog entries made by a commit (`commit`,
    `commit (merge)`, ...) above the entry that left HEAD at `baseline` - every commit of the
    call, not only the newest; `commit (amend)` replaces the commit HEAD was on,
    which is no longer on the branch. Empty when there is none (a pull or a
    merge moved HEAD), and when the baseline is not met (no baseline, or older than the
    entries read). A rebase that finished above the commits of its branch rewrote them: then the commits as
    it left them, the top of the first-parent line of the hash it finished on (`git commit && git pull
    --rebase`; HEAD may be on another branch by now), and those made after it. A rebase or an amend of
    another branch, after a switch, leaves them as they are; a switch that stays on the commit (`git switch -c`)
    takes them along to the new branch (_reflog_commits). git
    logs a rebase's steps as `<the words typed> (start|pick|finish): ...` - `rebase (pick)`,
    `pull -r (pick)`, `pull (pick)` with pull.rebase=true; one stopped on a conflict has
    no `(finish)` and left HEAD on upstream's commit, so the commits keep their own hashes.
    Raises when git does not answer (_answered)."""
    if not baseline:
        return []
    log = _answered(git(worktree, "reflog", "-n", str(depth), "--format=%H %gs", timeout=timeout))
    entries = [line.partition(" ")[::2] for line in log.split("\n")]  # a subject may hold U+2028
    shas = [sha for sha, _ in entries]
    if baseline not in shas:
        return []
    commits = []
    for sha, count in _reflog_commits(list(reversed(entries)), len(entries) - shas.index(baseline)):
        commits += reversed(_answered(git(worktree, "rev-list", "--first-parent", "-n", str(count), sha,
                                          timeout=timeout)).split()) if count else [sha]
    return commits


# What the HEAD reflog says of the branch HEAD is on.
SWITCHED = re.compile(r"checkout: moving from (\S+) to (.+)")
RENAMED = re.compile(r"Branch: renamed refs/heads/(\S+) to refs/heads/(\S+)")
FINISHED = re.compile(r" \(finish\): (?:returning to refs/heads/(\S+))?")  # the words typed may hold a `:`


def _reflog_commits(entries, first):
    """[(hash, count)] of the commits made from the entry `first` on, of the reflog's `entries` (hash, subject), oldest
    first: a commit as it was made (count 0), or the hash a rebase left the `count` commits before it on. The older
    entries only tell the branch HEAD was on."""
    found, branch, head, rebasing = [], None, None, False  # found: [the branch it is on, hash, count]
    for n, (sha, subject) in enumerate(entries):
        if subject.startswith("commit"):
            amend = subject.startswith("commit (amend)")
            amended = [commit for commit in found if amend and commit[1] == head]
            if amended:
                amended[0][1] = sha
            elif n >= first and not (amend and rebasing and found):  # there it amends what the rebase picked
                found.append([branch, sha, 0])
            head = sha
            continue
        switched = SWITCHED.match(subject) or RENAMED.match(subject)
        finished = FINISHED.search(subject)
        if branch is None and (switched or finished):  # the first entry that names it
            branch = (switched or finished).group(1)
            for commit in found:
                commit[0] = branch
        if switched:
            for commit in found:
                if commit[0] == branch and sha == head:  # `git switch -c`, a rename: the commit is on the new one
                    commit[0] = switched.group(2)
            branch = switched.group(2)
        elif finished:
            branch = finished.group(1) or branch  # `git rebase <upstream> <branch>` switched to it
            rewritten = [commit for commit in found if commit[0] == branch]
            if rewritten:
                found = [commit for commit in found if commit[0] != branch]
                found.append([branch, sha, sum(max(count, 1) for _, _, count in rewritten)])
        rebasing = " (start): " in subject or rebasing and not (switched or finished or " (abort): " in subject)
        head = sha
    return [(sha, count) for _, sha, count in found]


def last_recorded_commit(worktree):
    """The hash of the Journal's last commit or feature-start Event: a `git commit` that left HEAD
    there made no commit (nothing to commit, chained after `;`)."""
    for event in _journal_events(worktree):
        if event.get("type") in ("commit", "feature-start"):
            return event.get("commit")
    return None


def _journal_events(worktree):
    """The Events of the branch's Journal, newest first; a line that cannot be read is left out."""
    import json
    from . import helper
    data = helper.journal_bytes(worktree) or b""
    for line in reversed(data.decode("utf-8", "replace").split("\n")):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def record_edit(this, worktree):
    """A file tool's target (the Call's file_path) as a repo-relative `file-edit`; never the Journal, never a file
    outside the working tree (its path would be a machine path)."""
    from . import helper
    root = helper.branch_and_root(worktree)[1]
    if not this.file_abs or not root:
        return
    rel = pathgate.relative(this.file_abs, root)  # across spellings by identity; a link no root names: None
    if not rel:  # outside the checkout (or the checkout itself)
        return
    rel = rel.replace("\\", "/")
    folder = "/".join(helper.journal_dir(root) or ())  # the configured Journal folder
    if re.match(r"^" + re.escape(folder) + r"/[^/]*\.jsonl$", rel, re.IGNORECASE):
        return
    helper.record("file-edit", AGENT, worktree=worktree, origin=this.origin, file=rel)


def auto_start(this, worktree):
    """[journal] auto_start: a branch still without a Journal (made after the session started, say) gets it at its first
    file change - in the checkout that holds the file when it is own (another worktree of the project's repository
    than the session's, say; a file in another repository, or outside every checkout, starts nothing) - or before a
    commit."""
    from . import helper
    event, tool, tool_input = this.event, this.tool, this.tool_input
    if event == "PostToolUse" and tool in FILE_TOOLS:
        if not this.file_abs:
            return
        own = ownrepo.checkout(this.file_checkout(), base=worktree)
        if own is not None:
            helper.auto_start(AGENT, own.root, edited=this.file_abs)
    elif event == "PreToolUse" and tool in SHELL_TOOLS and is_commit(tool_input.get("command"),
                                                                       shell.dialect_of(tool)):
        helper.auto_start(AGENT, worktree)


def main(payload, record_root=None):
    if not fastpath.facts_may_act(payload):  # the same filter the fast path ran
        return
    from . import helper
    this = calls.of(payload)
    event, tool, tool_input = this.event, this.tool, this.tool_input
    record_root = record_root or _worktree(payload)  # worktree_of's choice, when cli asked
    if record_root is None:  # the call's folder is in no own checkout: nothing is recorded, no git runs
        return
    try:
        if tool in SHELL_TOOLS + FILE_TOOLS:
            helper.backstop(record_root, tool)  # A Journal the tool lost comes back first
            auto_start(this, record_root)
    except Exception as err:
        helper.hook_failed(err, payload.get("session_id"), record_root, event)
        return
    if not helper.recording_on(record_root):
        return
    try:
        if event == "PreToolUse" and tool in SHELL_TOOLS:
            dialect = shell.dialect_of(tool)
            if is_commit(tool_input.get("command"), dialect):
                if tool in RESULT_TOOLS:  # a Monitor commit records no `commit` Event: no PostToolUse reads it
                    remember_head(payload, record_root)
                # Only a commit made in this checkout takes its Journal: staged here for a commit that ran
                # in another one (a land line's worktree), it stayed staged and rode the next `git switch` into
                # the next branch's first commit.
                if not elsewhere(tool_input.get("command"), dialect, this.folder, record_root):
                    stage_journal(record_root)
        elif event in ("PostToolUse", "PostToolUseFailure") and tool in RESULT_TOOLS:
            record_shell(payload, record_root)
        elif event == "PostToolUse" and tool == "Skill" and tool_input.get("skill"):
            # Recorded as invoked, plugin prefix included (sdd:implement), with its role from
            # the checkout's skill map ([journal] skill_map, else the neutral one).
            from . import skills
            skill = tool_input["skill"]
            helper.record("skill-start", AGENT, worktree=record_root, origin=this.origin, skill=skill,
                             role=skills.role_of(skill, helper.branch_and_root(record_root)[1]))
        elif event == "PreToolUse" and tool in ("Task", "Agent"):
            # PreToolUse, not PostToolUse: a foreground subagent has already stopped by then.
            helper.record("subagent-start", AGENT, worktree=record_root, origin=this.origin,
                             subagent=tool_input.get("subagent_type") or "general-purpose")
        elif event == "SubagentStop" and payload.get("agent_type") and first_stop(payload):
            # A real subagent's stop names its type; a SubagentStop without one is not a
            # subagent the Agent started and records nothing.
            try:
                helper.record("subagent-stop", AGENT, worktree=record_root, origin=this.origin,
                                 subagent=payload["agent_type"])
            except Exception:  # Not recorded, so its next stop counts
                forget_stop(payload)
                raise
        elif event == "PostToolUse" and tool in FILE_TOOLS:
            record_edit(this, record_root)
    except Exception as err:
        helper.hook_failed(err, payload.get("session_id"), record_root, event)
        return
    failed = False
    if event in SETTLES:
        try:  # a background run's notification in the transcript gives its Fact; one scandir when none waits
            if background.pending(record_root):
                background.resolve_from_transcript(record_root, this.transcript)
        except Exception as err:
            helper.hook_failed(err, payload.get("session_id"), record_root, event)
            failed = True
    if event == "PostToolUse":
        # The GUI fleet's run records join the Journal; silent, one scandir when unchanged.
        helper.import_runs_if_changed(record_root)
    if not failed:
        helper.pending_warning(payload.get("session_id"), event)  # a SubagentStop's failure


def cli():
    """The hook's entry (../hooks/facts.py): run directly, or by the fast path when the call may record a Fact."""
    try:
        from . import helper
        helper.remember_branch()  # one process, one branch: ask git once
        payload = fastpath.payload()
        this = calls.of(payload)
        worktree = worktree_of(this)  # the session's own checkout, or the own one the call works in; None: no record
        # Only in an own checkout, where this machine records its Journal ([journal] record)
        if worktree is not None and helper.record_enabled(worktree):
            if LOAD_ERROR is None:
                main(payload, worktree)
            elif helper.recording_on(worktree):
                helper.hook_failed(LOAD_ERROR, payload.get("session_id"), worktree,
                                      payload.get("hook_event_name"))
        if LOAD_ERROR is None and worktree is not None and this.event in SETTLES:
            runs_elsewhere(this, worktree)  # the session's runs in another own checkout
    except Exception as exc:  # never block a tool or change its result
        sys.stderr.buffer.write(("[telemetry] hook failed: %s — work continues\n"
                                 % type(exc).__name__).encode("utf-8"))
    sys.exit(0)
