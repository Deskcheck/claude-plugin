#!/usr/bin/env python
"""Claude Code PreToolUse hook (Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell|Monitor): a Journal is
append-only.

The Journal folder is the project's `[journal] dir` and the shadow folder its `shadow_dir` (read
through journal_config by cli() and set with configure()); the rows below take .deskcheck/journal as the example -
"the Journal folder" is the configured folder, "docs/" the folders above it.

deny:  a file tool on <Journal folder>/*.jsonl; a shell segment (shell) that
       - redirects onto such a path (>, >>, >|, 2>, &>),
       - has a writer as its program with the Journal as an argument (tee, sed -i, Out-File,
         Set-Content, Add-Content, Clear-Content, New-Item),
       - copies or moves onto it or into the Journal folder (cp, copy, xcopy, robocopy,
         Copy-Item, mv, Move-Item: the destination counts - `-t DIR`, -Destination, robocopy's
         second operand, the current folder for a one-operand copy / Copy-Item / xcopy; a
         robocopy, a recursive xcopy, or a recursive cp / Copy-Item that lands the Journal
         folder, into a folder above it in docs/ counts too),
       - moves or deletes it, or moves or deletes the Journal folder, a folder above it in
         docs/, the root, or a glob matching one (mv, Rename-Item, robocopy /MOV(E), rm, del,
         Remove-Item, rmdir: `rm -rf .deskcheck/*`; only a PowerShell Remove-Item's -Include /
         -Filter narrows it away, and only when every pattern is `*.<ext>` with a literal
         extension other than `.jsonl`; `.exe` names count), `del /s` (`/s/q`
         too) of a pattern that can match a Journal from a folder above it,
       - deletes what an earlier lister named: `Get-ChildItem X | Remove-Item`,
         `ls X | xargs rm`, `$f = Get-ChildItem X; $f | Remove-Item` (`$f=`, `Remove-Item
         $f` too), a deleter whose only paths are `$_` / a variable set from it (a property
         of one too) / `{}` / xargs' `-I` placeholder (PowerShell's common parameters'
         values, by unique prefix, are not paths; in bash, and for a native
         `cp.exe`, `-pv` is two letters); xargs' own words are paths; a recursive
         lister's wildcard (`-Recurse:$true`, `-Depth N` recursive too) names its folder when
         the pattern can name a Journal; a filter stage (`Where-Object`, `grep`,
         `Select-String`) passes on everything the lister named - only a lister narrowed so
         it cannot name a Journal passes; any separator but a pipe ends the
         chain, except a `;` or a new line inside the script block the pipe opened;
         `git diff`, `git ls-files` (not of deleted / untracked / ignored files only)
         and `git status` name the Journal unless their own pathspecs cannot (`git diff`'s
         after `--` only), and a `git checkout` / `restore` / `rm` (not `--cached`)
         with no pathspec of its own - checkout's tree-ish is not one - takes what they fed
         it (`git diff --name-only | xargs git checkout --`); under xargs a deleter or
         rollback takes its input whatever words of its own it has; `find X -delete` or
         `-exec rm` (unless every `-o` branch holds, ANDed at its top level and before the
         action, a `-name` that cannot match a Journal or a folder above it, `-empty`, or
         such a group; `!` / `-not` before one undoes it; `-L -H -P` skipped),
         and the literal paths of `-exec rm X`. A pattern "can match" when it ends in
         `.jsonl` or matches a Journal on disk, the sample Journal or those folders' names,
       - rolls it back through git (checkout, restore without --staged / -S only, stash, rm,
         mv; short-option clusters read with the subcommand's own value letters; `:/x`,
         `:/:x` and `:(top)x` start at the root; a glob pathspec is matched, `*` crossing
         `/`, against the Journal folder, the folders above it and the Journals on disk;
         under `:(glob)` only `**` crosses it; exclusions alone are the whole
         tree, also after checkout's tree-ish; an exclusion keeps the Journal out when, case-sensitively unless `:(icase)`, it
         names the Journal folder, a folder above it or this branch's Journal (every
         Journal on a detached HEAD, and for `git rm` / `mv`); a glob
         exclusion only when it matches the Journal's path (`:!**/journal` does not); `git rm` / `mv` of `*` or `.`
         always (not a `git mv` destination `.`, nor `git rm -r --cached .`),
       - rolls back the whole tree while a Journal has changes git has not committed: `git
         stash` without a path, `reset --hard`, `restore` / `checkout` of `.` or `:/`,
         `checkout -f`, `switch --discard-changes`, `clean -f` (an untracked Journal). `clean -x`
         / `-X` and `stash --all` / `-a` also take a git-ignored Journal, so they ask about
         one too. Only these ask git for the Journal's status, so no other command pays for it;
         in a repository other than this checkout's own the answer is read from git's files
         (gitfiles: git is not run there), and a repository those files cannot answer for makes
         the guard ask (`ask`, not `deny`) unless another rule refuses the command.
       Every path is made absolute from the payload's `cwd`, following a `cd` / `Set-Location`
       / `pushd` earlier in the command (and `cd -`, `popd`, `Pop-Location`; one inside a
       subshell or a wrapper's line ends with it, and a sibling one starts from its parent's
       cwd) and a `git -C`;
       Git Bash's `/d/...` is a drive path, `\\\\?\\`, `\\\\.\\` and `FileSystem::` are
       dropped; `~`, `$HOME`, `$CLAUDE_PROJECT_DIR`, `$PWD`, `$(pwd)`, `%CD%` and
       their `${...}` / `$env:` / `%...%` forms are expanded, and bash's `{a,b}`.
       `start` opens the command it launches, a quoted title skipped. The folder
       rules are anchored at a checkout - the repo the payload's cwd is in (then
       CLAUDE_PROJECT_DIR), or any folder on the path holding a `.git` (a nested worktree, a
       sibling reached through `../`) - so `rm -rf build/docs` and `/tmp/docs` pass.
       The reason tells the Agent to record a new Event.
allow: everything else - git add of a Journal (it goes into every commit), reads, a writer
       word only mentioned (`rg "sed -i" <Journal>`), and the helper (HELPER, the module's own
       cli.py), the only writer.

The guard catches mistakes, not a deliberate way around it: `python -c` or .NET
writing the file, `$(rm x)`, a glued `cmd /cdel`, `cmd /r`, a trailing dot, Start-Process
-ArgumentList, `%CD%` after a `cd` in one cmd line, 8.3 names and UNC admin shares pass. A
write that adds or drops lines in the middle shows up as the report's integrity warning; a cut-off
tail does not, which is why the rollbacks above are refused. The guard acts only where this machine
records the Journal the call concerns (`[journal] record`).
The answer is JSON on stdout, exit 0 (a PreToolUse decision); an internal
failure prints one line to stderr and makes no decision.
Contract: journal/README.md.
"""
import fnmatch
import json
import os
import posixpath
import re
import subprocess
import sys

from . import HOOKS, ROOT
from . import config as journal_config  # stdlib only
from . import shell  # stdlib only, like this file

if HOOKS not in sys.path:  # the fast path: the hook's filter and its payload (run through it, it is loaded already)
    sys.path.insert(0, HOOKS)
import fastpath  # noqa: E402

# The helper, from the module's own folder: its command line beside the package. Its file name is
# fastpath.HELPER_FILE - the fast path's word for it too - so a renamed helper keeps the refusals naming it and
# borrows_owner's refusal.
HELPER = os.path.join(ROOT, fastpath.HELPER_FILE)


_ENV = object()  # helper_shown's default project: the hook's CLAUDE_PROJECT_DIR


def _inside(path, folder):
    """Is `path` the folder `folder` or below it (case as the file system compares it)?"""
    path, folder = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def helper_shown(helper=None, project=_ENV):
    """The helper's path (HELPER) as a refusal names it: relative to the checkout that holds it - the nearest folder
    above it with a `.git` - else absolute; `/` separators, in double quotes when it holds a space. A helper outside
    the project (`project`, by default the hook's CLAUDE_PROJECT_DIR; None: none known) is named whole: the plugin
    installed in Claude Code's plugin cache, itself a git clone, would otherwise read as a path the project does not
    hold."""
    helper = os.path.abspath(helper or HELPER)
    if project is _ENV:
        project = os.environ.get("CLAUDE_PROJECT_DIR") or None
    folder, shown = os.path.dirname(helper), helper
    inside = not project or _inside(helper, project)  # outside the project: whole
    while inside:
        if os.path.exists(os.path.join(folder, ".git")):
            shown = os.path.relpath(helper, folder)
            break
        parent = os.path.dirname(folder)
        if parent == folder:
            break
        folder = parent
    shown = shown.replace("\\", "/")
    return '"%s"' % shown if any(c.isspace() for c in shown) else shown


HELPER_SHOWN = helper_shown()
REASON_TEXT = ("[guard.journal_write_refused] The Journal is append-only and keeps every Event as "
               "recorded. Record a new Event instead: "
               "python {helper} record <type> --agent <agent> --summary ... "
               "A whole-tree rollback (stash, reset --hard, checkout ., clean) is refused while the Journal "
               "has changes git has not committed - it has them after every commit - and clean -x or "
               "stash --all also while it is git-ignored: keep the Journal out with "
               "':!{dir}', e.g. git stash push -u -m <tag> -- . ':!{dir}' "
               "or git restore -- . ':!{dir}'.")
# A GUI verdict arrives through the gate's run record (the helper's import-runs), a build or test run
# through the facts hook; the Agent records neither.
OWNER_REASON = ("[guard.verdict_owner_refused] A GUI verdict arrives through the gate's run record and a build or "
                "test run through the facts hook; neither is recorded by hand. Run the gate or the build; for the "
                "Developer's own IDE build: python {helper} record build --agent <agent> --outside-agent true "
                "...").format(helper=HELPER_SHOWN)
# A whole-tree rollback in another repository whose Journal state its git files cannot give (gitfiles.Unreadable):
# the guard runs no git there, so it asks the developer instead of deciding.
UNKNOWN_REASON_TEXT = ("[guard.journal_state_unknown] The command rolls back files in the repository {repo}, and "
                       "whether a Journal there has changes git has not committed could not be read from its files "
                       "({why}); the guard runs no git in another repository before the permission decision. Check "
                       "`git -C {repo} status -- {dir}` before you allow it.")
COMMIT_REASON_TEXT = ("[guard.commit_skips_journal] A commit that names paths commits those only, and "
                      "the Journal goes into every commit: add {dir}/<branch>.jsonl "
                      "(e.g. {dir}/{sample}) to its paths.")
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")  # Monitor runs its command in the Bash tool's shell
# The Journal's place, set by configure() from the [journal] config. Two sets:
# - this checkout's own folder (the primary one): JOURNAL_DIR (repo-relative, as configured), FOLDERS it and the folders
#   above it as written and OWN_ANCESTORS in lower case - what a git exclusion or a commit's paths must name to keep the
#   Journal out or in, and what REASON and COMMIT_REASON name;
# - every folder guarded (the cwd repo's, CLAUDE_PROJECT_DIR's and the module's default, so a command run from
#   another repository still cannot reach the project's Journal): DIRS, JOURNAL a Journal or a glob that can match one
#   in any of them, SHADOW the Journal's shadow copy under the git common dir (a forged shadow would be restored
#   over the Journal, so it is guarded like one; older folder names too, which the backstop's
#   migration reads), ANCESTORS each folder and the folders above it in lower case, LEAVES the folders themselves,
#   NAMES their names in lower case.
# Paths are repo-relative: a path under the root is made relative to it first.
# And the sample Journals: SAMPLE the file name the helper gives a Journal of this checkout's `[journal]
# branch_sample` - the example COMMIT_REASON names - and SAMPLE_JOURNAL it in lower case (a git lister's path when no
# Journal is on disk); SAMPLE_JOURNALS, in lower case, those of every checkout the call concerns and of the module's
# default - the names a file-name pattern is matched against besides the Journals on disk (_may_name).
JOURNAL_DIR = JOURNAL = SHADOW = REASON = COMMIT_REASON = SAMPLE = SAMPLE_JOURNAL = None
SAMPLE_JOURNALS = ()
DIRS = FOLDERS = OWN_ANCESTORS = ANCESTORS = LEAVES = NAMES = ()


def _parts(folder):
    return tuple(p for p in folder.replace("\\", "/").split("/") if p and p != ".")


def _unique(items):
    seen, out = set(), []
    for item in items:
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def _journal_name(branch):
    """The file name the helper gives the Journal of `branch` (helper.file_name + .jsonl)."""
    return branch.replace("/", "__") + ".jsonl"


def configure(journal_dir, shadow_dir, legacy=(), also=(), sample=None, samples=()):
    """Point the rules at this checkout's Journal folder (`.deskcheck/journal`) and shadow folder name
    (`deskcheck-journal`); `legacy` = legacy shadow folder names (`[journal] legacy_shadow_dirs`, guarded like the
    shadow folder: the backstop's migration reads them); `also` = more (folder, shadow folder) pairs guarded the
    same way; `sample` = this checkout's `[journal] branch_sample` (None: the module's default), `samples` = those of
    the other checkouts the call concerns - a name pattern is matched against all of them and the module's default."""
    global JOURNAL_DIR, JOURNAL, SHADOW, REASON, COMMIT_REASON, DIRS, FOLDERS, OWN_ANCESTORS, ANCESTORS, LEAVES, NAMES
    global SAMPLE, SAMPLE_JOURNAL, SAMPLE_JOURNALS
    own = _parts(journal_dir)
    JOURNAL_DIR = "/".join(own)
    FOLDERS = tuple("/".join(own[:k]) for k in range(1, len(own) + 1))
    OWN_ANCESTORS = tuple(f.lower() for f in FOLDERS)
    DIRS = tuple(_unique([JOURNAL_DIR] + ["/".join(_parts(d)) for d, _ in also]))
    shadows = _unique([shadow_dir] + [s for _, s in also] + list(legacy))
    JOURNAL = re.compile(r"(?:^|/)(?:" + "|".join("/+".join(re.escape(p) for p in _parts(d)) for d in DIRS)
                         + r")/+[^/]*(?:\.jsonl|\*)$", re.IGNORECASE)
    SHADOW = re.compile(r"(?:^|/)(?:" + "|".join(re.escape(n) for n in shadows) + r")/+[^/]*(?:\.jsonl|\*)$",
                        re.IGNORECASE)
    ANCESTORS = tuple(_unique(["/".join(_parts(d)[:k]).lower() for d in DIRS for k in range(1, len(_parts(d)) + 1)]))
    LEAVES = tuple(d.lower() for d in DIRS)
    NAMES = tuple(_unique([p.lower() for d in DIRS for p in _parts(d)]))
    default = journal_config.defaults()["branch_sample"]
    SAMPLE = _journal_name(sample or default)
    SAMPLE_JOURNAL = SAMPLE.lower()
    SAMPLE_JOURNALS = tuple(_unique([SAMPLE_JOURNAL] + [_journal_name(s).lower() for s in samples if s]
                                    + [_journal_name(default).lower()]))
    REASON = REASON_TEXT.format(dir=JOURNAL_DIR, helper=HELPER_SHOWN)
    COMMIT_REASON = COMMIT_REASON_TEXT.format(dir=JOURNAL_DIR, sample=SAMPLE)


def projects_for(payload):
    """-> (configs, unknown) for the checkouts a hook call concerns - the payload cwd's repository (config_root), then
    CLAUDE_PROJECT_DIR's: `configs` those that hold a Journal folder, resolved and opted in;
    `unknown` the roots whose settings cannot be read at all (no good entry before them)."""
    journal_config.remember()
    configs, unknown = [], []
    for root in (config_root(payload), os.environ.get("CLAUDE_PROJECT_DIR")):
        if root:
            config = journal_config.load(root)
            if journal_config.journal_parts(config) is not None:
                configs.append(config)
            elif not config["paths_known"]:
                unknown.append(root)
    return configs, unknown


def records(configs, unknown=()):
    """The guard acts only where this machine records a Journal the call concerns - `[journal] record` of
    one of `configs`, or, for a checkout whose settings cannot be read at all, its local files asking to record
    (journal_config.wants_record): there the default folders stay guarded."""
    return any(config["record"] is True for config in configs) or \
        any(journal_config.wants_record(root) for root in unknown)


def configure_for(payload, configs=None):
    """configure() for a hook call: this checkout's [journal] config (the payload cwd's repository, see
    config_root) is the own folder; CLAUDE_PROJECT_DIR's and the module's default folders are guarded too. A config
    whose paths are unknown, or a checkout that has not opted in, adds nothing - the first that
    has a Journal folder is the own one, and with none the defaults are. The own one's branch_sample is the sample the
    commit refusal names; a name pattern is matched against every config's; every config's
    legacy_shadow_dirs are guarded like its shadow folder. `configs`:
    projects_for(payload)[0], read already."""
    configs = projects_for(payload)[0] if configs is None else configs
    pairs = [(config["dir"], config["shadow_dir"]) for config in configs]
    defaults = journal_config.defaults()
    pairs.append((defaults["dir"], defaults["shadow_dir"]))
    configure(pairs[0][0], pairs[0][1], legacy=[n for config in configs for n in config["legacy_shadow_dirs"]],
              also=pairs[1:], sample=(configs[0] if configs else defaults)["branch_sample"],
              samples=[config["branch_sample"] for config in configs])


configure(journal_config.defaults()["dir"], journal_config.defaults()["shadow_dir"])
ABSOLUTE = re.compile(r"^(?:[A-Za-z]:|/|~)")
GLOB = re.compile(r"[*?[]")
WRITERS = ("tee", "tee.exe", "out-file", "set-content", "sc", "add-content", "ac",
           "clear-content", "clc", "new-item", "ni", "truncate")
COPIERS = ("cp", "copy", "copy-item", "cpi", "xcopy", "robocopy")
MOVERS = ("mv", "move", "move-item", "mi", "ren", "rename", "rename-item", "rni")
DELETERS = ("rm", "del", "erase", "rd", "rmdir", "remove-item", "ri", "unlink")
WINDOWS_TOOLS = ("copy", "xcopy", "robocopy", "move", "del", "erase", "rd", "rmdir", "ren",
                 "rename")
WINDOWS_OPTION = re.compile(r"^/[A-Za-z0-9]+(?::.*)?$")
CMD_DELETERS = ("del", "erase", "rd", "rmdir")
CMD_CLUSTER = re.compile(r"(?:/[A-Za-z])+")  # `del /s/q`: cmd's builtins take glued switches
GIT_ROLLBACKS = ("checkout", "restore", "stash", "rm", "mv")
ONE_OPERAND_COPIERS = ("copy", "copy-item", "cpi", "xcopy")
PS_PATTERNS = ("-include", "-exclude", "-filter")
GIT_VALUE_LETTERS = {"stash": "m", "restore": "s", "checkout": "bB", "switch": "cC", "clean": "e"}
LISTERS = ("get-childitem", "gci", "ls", "dir", "get-item", "gi")
GIT_LISTERS = ("diff", "ls-files", "status")  # they name changed files, the Journal among them
# A file item's property read off a parenthesised lister (the lexer drops the parentheses).
PROPERTY = re.compile(r"\.(?:FullName|Name|BaseName|PSPath|Path)", re.IGNORECASE)
# The properties of a file item that name a path: `$f.FullName` is `$f`, `$repo.zip` is not.
PATH_PROPERTIES = ("fullname", "name", "basename", "pspath", "path", "directoryname",
                   "directory", "parent", "psparentpath", "pschildname", "providerpath")
# String methods that keep the path they are called on: `$f.FullName.Trim()` is `$f` (the lexer
# drops the parentheses).
PATH_METHODS = ("trim", "trimstart", "trimend", "tostring", "tolower", "toupper",
                "tolowerinvariant", "toupperinvariant", "normalize")
# A module-qualified cmdlet (`Microsoft.PowerShell.Management\Remove-Item`) - not a native program's path.
MODULE_CMDLET = re.compile(r"[a-z][\w.]*\\[a-z]+-[a-z]+", re.IGNORECASE)
# git ls-files' options that take the next word, which is not a pathspec.
LS_FILES_VALUES = ("-x", "-X", "--exclude", "--exclude-from", "--exclude-per-directory",
                   "--with-tree", "--format")
XARGS_VALUES = ("-I", "-n", "-L", "-P", "-d", "-s", "-E", "-a", "--max-args", "--max-lines",
                "--max-procs", "--delimiter", "--arg-file", "--max-chars", "--process-slot-var")
REMOVE_ITEM = ("remove-item", "ri", "rm")
# PowerShell's common parameters (and Remove-Item's -Credential / -Stream, Get-ChildItem's -Depth), by name: True
# when it takes a value, which is not a path. PowerShell accepts a unique prefix (`-ErrorA`); bash's `-pv` is two
# letters, not a parameter.
PS_PARAMETERS = {"erroraction": True, "warningaction": True, "informationaction": True,
                 "progressaction": True, "errorvariable": True, "warningvariable": True,
                 "informationvariable": True, "outvariable": True, "outbuffer": True,
                 "pipelinevariable": True, "credential": True, "stream": True, "depth": True,
                 "verbose": False, "debug": False, "whatif": False, "confirm": False}
PS_VALUE_ALIASES = ("-ea", "-wa", "-infa", "-proga", "-ev", "-wv", "-iv", "-ov", "-ob", "-pv")
# find's tests and actions that take one value, and those that take words up to `;` / `+`.
FIND_VALUES = ("-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename", "-regex",
               "-iregex", "-type", "-xtype", "-newer", "-size", "-mtime", "-mmin", "-atime",
               "-amin", "-ctime", "-cmin", "-perm", "-user", "-group", "-uid", "-gid", "-links",
               "-inum", "-samefile", "-lname", "-ilname", "-maxdepth", "-mindepth", "-fstype",
               "-used", "-printf", "-fprint", "-fprintf", "-fls", "-regextype", "-context")
FIND_RUNS = ("-exec", "-execdir", "-ok", "-okdir")
FIND_NESTING = 32


def is_journal(path):
    path = (path or "").replace("\\", "/")
    if path:  # `/./`, `/../`, a stream (`::$DATA`), Windows' trailing dot
        folder, _, name = path.rpartition("/")
        name = name.split(":", 1)[0] if not re.fullmatch(r"[A-Za-z]:", name[:2]) else name
        path = posixpath.normpath((folder + "/" if folder else "") + name.rstrip(". "))
    return bool(path) and bool(JOURNAL.search(path) or SHADOW.search(path))


def _plain(path):
    """A path without a PowerShell provider (`FileSystem::`) or a Win32 device prefix (`\\\\?\\`,
    `\\\\.\\`), forward slashes."""
    path = re.sub(r"^(?:Microsoft\.PowerShell\.Core[\\/])?FileSystem::", "", path,
                  flags=re.IGNORECASE)
    return re.sub(r"^//[?.]/", "", path.replace("\\", "/"))


def _drive(path):
    """Git Bash's `/d/...` as the drive-letter path it names, forward slashes."""
    path = _plain(path)
    m = re.match(r"^/([A-Za-z])(?=/|$)", path)
    return m.group(1).upper() + ":" + (path[2:] or "/") if m else path


def _path(cwd, word):
    """A path word as the guard compares it: joined onto `cwd` (absolute once the payload gave
    one), drive form, normalised."""
    path = _drive(shell.resolve(cwd, _plain(word)))
    return posixpath.normpath(path) if path else "."


def _tails(path, checkout):
    """The forms of a path the folder rules compare: the rest of it below every folder on it that
    is a checkout ('.' for the checkout itself). A relative path starts at the root, which is
    one (a nested worktree, a sibling reached through `../`; the Journal folder's first name (`.deskcheck` of
    `.deskcheck/journal`) outside a checkout is not)."""
    path = re.sub(r"/+", "/", path)
    path = path.rstrip("/") or path
    parts = [] if path == "." else path.split("/")
    first = 1 if ABSOLUTE.match(path) else 0
    tails = []
    for k in range(first, len(parts) + 1):
        folder = "/".join(parts[:k])
        if first and k == 1:
            folder += "/"  # `Q:/`, `/`
        if checkout(folder):
            tails.append("/".join(parts[k:]) or ".")
    return tails


def is_telemetry(path, checkout):
    """A Journal folder itself (any guarded one)."""
    return any(t.lower() in LEAVES for t in _tails(path, checkout))


def reaches(path, checkout):
    """The Journal folder, a folder above it (docs/), the root ('.'), or a glob that matches
    one of them (`.deskcheck/*`, `*` at the root): deleting or moving it takes the Journal."""
    for tail in _tails(path, checkout):
        low = tail.lower()
        if low in ANCESTORS or low == "." or \
                (GLOB.search(low) and any(fnmatch.fnmatchcase(a, low) for a in ANCESTORS)):
            return True
    return False


def _ps_value_option(word):
    """A PowerShell common parameter that takes a value (`-ErrorAction`, `-ea`, `-ErrorA`), not
    glued to it (`-ea:0`)."""
    low = word.lower()
    if ":" in low or not low.startswith("-"):
        return False
    if low in PS_VALUE_ALIASES:
        return True
    hits = [n for n in PS_PARAMETERS if n.startswith(low[1:])] if len(low) > 3 else []
    return len(hits) == 1 and PS_PARAMETERS[hits[0]]


def _ps_switch(word, name, shortest=1):
    """A PowerShell switch `-name` (by a prefix longer than `shortest`, the dash counted) on:
    `-Recurse`, `-r`, `-Recurse:$true` - not `-Recurse:$false`."""
    flag, _, value = word.lower().partition(":")
    return len(flag) > shortest and name.startswith(flag) and value not in ("$false", "0")


def _operands(argv, program="", dialect="bash"):
    """The words after the program that are not options (`-x`, `--x`, and `/x` for a Windows
    tool; a PowerShell `-Name` is an option, the value after it an operand - except the pattern
    after -Include / -Exclude / -Filter, and a common parameter's value in PowerShell - not for
    a native program, `cp.exe` or a path, which reads its own options)."""
    first = (argv[0] if argv else "").lower()
    native = first.endswith(".exe") or (("/" in first or "\\" in first) and
                                        not MODULE_CMDLET.fullmatch(first))
    out, k = [], 1
    while k < len(argv):
        word = argv[k]
        if word.lower() in PS_PATTERNS or (dialect == "powershell" and not native and
                                           _ps_value_option(word)):
            k += 2
            continue
        if not (word.startswith("-") and len(word) > 1) and \
                not (program in WINDOWS_TOOLS and WINDOWS_OPTION.match(word)) and \
                not (program in CMD_DELETERS and CMD_CLUSTER.fullmatch(word)):
            out.append(word)
        k += 1
    return out


def _switches(argv):
    """The letters of a cmd deleter's switches, glued ones read (`/s/q` is `/s /q`)."""
    return {w[1:].lower() for w in argv[1:] if WINDOWS_OPTION.match(w)} | \
        {c.lower() for w in argv[1:] if CMD_CLUSTER.fullmatch(w) for c in w[1::2]}


def _copy_parts(program, argv, dialect="bash"):
    """(sources, destination) of a copy or move; the destination is None when there is none. A
    `-t DIR` / `--target-directory=DIR` and a PowerShell -Destination name it; `copy`,
    `Copy-Item` and `xcopy` with one operand copy into the current folder."""
    words, destination, k = [argv[0]], None, 1
    while k < len(argv):
        word, low = argv[k], argv[k].lower()
        if program in ("cp", "mv") and low.startswith("--target-directory="):
            destination = word.split("=", 1)[1]
        elif k + 1 < len(argv) and (low == "-destination" or (program in ("cp", "mv") and (
                low == "--target-directory" or re.fullmatch(r"-[a-zA-Z]*t", word)))):
            destination = argv[k + 1]
            k += 1
        else:
            words.append(word)
        k += 1
    operands = _operands(words, program, dialect)
    if destination is not None:
        return operands, destination
    if program == "robocopy":  # robocopy <source> <destination> [<file>...]
        return operands[:1], (operands[1] if len(operands) > 1 else None)
    if len(operands) == 1 and program in ONE_OPERAND_COPIERS:
        return operands, "."
    if len(operands) > 1:
        return operands[:-1], operands[-1]
    return operands, None


def _recursive(program, argv):
    if program in ("cp",):
        return any(re.fullmatch(r"-[a-zA-Z]*[rRa][a-zA-Z]*", w) or w in ("--recursive",
                                                                          "--archive")
                   for w in argv[1:])
    if program in ("copy-item", "cpi"):
        return any(_ps_switch(w, "-recurse") for w in argv[1:])
    return program == "xcopy" and any(w.lower() in ("/e", "/s") for w in argv[1:])


def _contents(word):
    """`backup/.` (or `backup\\.`): a folder's contents, which a recursive copy spreads into the
    destination itself."""
    word = word.replace("\\", "/").rstrip("/")
    return word in (".", "") or word.endswith("/.")


def _refuses_copy(program, argv, cwd, checkout, dialect="bash"):
    """A copy or move onto a Journal or into the Journal folder; a recursive copy that lands the
    Journal folder, or a folder's contents, into a folder above it; a move of the folder
    or a folder above it, robocopy /MOV(E) of one among them."""
    words, destination = _copy_parts(program, argv, dialect)
    sources = [_path(cwd, w) for w in words]
    options = [w.lower() for w in argv[1:]]
    if program in MOVERS or (program == "robocopy" and ({"/mov", "/move"} & set(options))):
        if any(is_journal(p) or reaches(p, checkout) for p in sources):
            return True
    if destination is None:
        return False
    target = _path(cwd, destination)
    if is_journal(target) or is_telemetry(target, checkout):
        return True
    if program in ("robocopy", "xcopy"):  # they copy a folder's contents
        return reaches(target, checkout) and (program == "robocopy" or _recursive(program, argv))
    if _recursive(program, argv) and reaches(target, checkout):
        for word, source in zip(words, sources):
            name = source.rstrip("/").rsplit("/", 1)[-1]
            if _contents(word) or GLOB.search(name) or \
                    reaches(posixpath.normpath(posixpath.join(target, name)), checkout):
                return True
    return False


def _narrowed(segment, program, argv, programs=REMOVE_ITEM):
    """True when a PowerShell Remove-Item's (or a lister's) -Include / -Filter keeps the
    Journal out: every pattern is `*.<ext>` with a literal extension other than `.jsonl`.
    Any other pattern may name the Journal or a folder above it; cmd's `del` / `rd` and
    bash's `rm` take `-include` as one more path."""
    if segment.dialect != "powershell" or program not in programs:
        return False
    patterns = [p.strip().lower() for k, w in enumerate(argv[1:-1], 1)
                if w.lower() in ("-include", "-filter") for p in argv[k + 1].split(",")]
    return bool(patterns) and all(re.fullmatch(r"\*\.[^*?\[\]/\\.]+", p) and p != "*.jsonl"
                                  for p in patterns)


def _bare(program):
    """A program name without `.exe` (`rm.exe`, `robocopy.exe`)."""
    return program[:-4] if program.endswith(".exe") else program


def _may_name(pattern, known):
    """Whether a file-name pattern (`-name`, `del /s`) can match a Journal or one of the
    folders above it: any `*.jsonl`, or a pattern that matches the name of a Journal on disk,
    of a sample Journal (SAMPLE_JOURNALS: every concerned checkout's `[journal] branch_sample` and the module's
    `x-1-y`) or of one of those folders (`build*`, `*.tmp` cannot)."""
    pattern = pattern.lower()
    names = [j.rsplit("/", 1)[-1].lower() for j in known()] + list(SAMPLE_JOURNALS) + list(NAMES)
    return pattern.endswith(".jsonl") or any(fnmatch.fnmatchcase(n, pattern) for n in names)


def _find_starts(argv, known):
    """The start folders of a `find` that can delete a Journal or a folder above it ('.' when
    none is given; `-L` / `-H` / `-P` before them skipped), else []. Only a plain
    `-name` / `-iname` that cannot match one, or `-empty`, narrows it away: after `!`, `-not`,
    `-o` it narrows nothing."""
    k = 1
    while k < len(argv) and (argv[k] in ("-L", "-H", "-P") or argv[k].startswith("-O")):
        k += 1
    if k < len(argv) and argv[k] == "-D":
        k += 2
    starts = []
    for word in argv[k:]:
        if word.startswith(("-", "(", "!", ")")):
            break
        starts.append(word)
    if _find_harmless(argv[k + len(starts):], known):
        return []
    return starts or ["."]


def _find_harmless(expr, known, nesting=0):
    """Whether a `find` expression selects no Journal and no folder above one: every `-o` / `,`
    branch holds, ANDed at its top level, a plain `-name` / `-iname` that cannot match one,
    `-empty` (an empty file or folder is never a Journal or holds one), or a group that is
    harmless itself. `!` / `-not` before one undoes it. Groups nested deeper than
    FIND_NESTING are not read: not harmless."""
    if nesting > FIND_NESTING:
        return False
    branches, current, depth = [], [], 0
    for word in expr:
        depth += (word == "(") - (word == ")")
        if depth == 0 and word in ("-o", "-or", ","):
            branches.append(current)
            current = []
        else:
            current.append(word)
    return all(_find_branch_harmless(b, known, nesting) for b in branches + [current])


def _find_branch_harmless(words, known, nesting=0):
    k, negated = 0, False
    while k < len(words):
        word = words[k]
        if word in ("!", "-not"):
            negated, k = not negated, k + 1
            continue
        if word == "(":
            j, depth = k + 1, 1
            while j < len(words) and depth:
                depth += (words[j] == "(") - (words[j] == ")")
                j += 1
            if not negated and _find_harmless(words[k + 1:j - 1], known, nesting + 1):
                return True
            k, negated = j, False
            continue
        if not negated and (word == "-empty" or (
                word in ("-name", "-iname") and k + 1 < len(words) and
                not _may_name(words[k + 1], known))):
            return True
        if word == "-delete" or (word in FIND_RUNS and k + 1 < len(words) and _bare(
                shell.program_name(words[k + 1:k + 2])) in DELETERS):
            return False  # it runs on all that reached it: `find . -delete -name x`
        if word in FIND_RUNS:  # `-exec rm {} ;`: its words up to `;` / `+`
            k += 1
            while k < len(words) and words[k] not in (";", "+"):
                k += 1
        elif word in FIND_VALUES:
            k += 1
        k, negated = k + 1, False
    return False


def _find_runs(argv):
    """(action, its words up to `;` / `+`) of every `-exec` / `-execdir` / `-ok` / `-okdir`, in
    one pass: an action's words are not read again."""
    out, k = [], 0
    while k < len(argv):
        if argv[k] in FIND_RUNS:
            j = k + 1
            while j < len(argv) and argv[j] not in (";", "+"):
                j += 1
            out.append((argv[k], argv[k + 1:j]))
            k = j
        k += 1
    return out


def _find_run_paths(argv, cwd):
    """The literal paths an `-exec` / `-ok` deleter names besides `{}` (`find . -exec rm -rf X
    \\;` deletes X); `-execdir` runs in each file's folder, so its paths are not read."""
    out = []
    for action, run in _find_runs(argv):
        program = _bare(shell.program_name(run))
        if action in ("-exec", "-ok") and program in DELETERS:
            out += [_path(cwd, w) for w in _operands(run, program) if "{}" not in w]
    return out


def _find_deletes(argv):
    """`find ... -delete`, or `-exec` / `-execdir` / `-ok` a deleter."""
    return "-delete" in argv or any(_bare(shell.program_name(run)) in DELETERS
                                    for _, run in _find_runs(argv))


def _git_lister_pathspecs(sub, args):
    """The pathspec words of a git lister: `git diff`'s after `--` only (before it they may be
    commits), every operand of `ls-files` / `status` (option values off)."""
    if sub == "diff":
        return args[args.index("--") + 1:] if "--" in args else []
    out, k = [], 0
    while k < len(args):
        word = args[k]
        if word == "--":
            return out + args[k + 1:]
        if word in LS_FILES_VALUES:
            k += 1
        elif not word.startswith("-"):
            out.append(word)
        k += 1
    return out


def _listed(segment, cwd, known, root="", checkout=lambda folder: False):
    """The paths a lister names (`Get-ChildItem`, `ls`, `dir`, `find`; its folder when none):
    what a deleter fed by its pipe deletes. [] for anything else, and for a
    PowerShell lister whose -Filter / -Include cannot name a Journal or a folder above it
    (`-Filter *.tmp`, `-Filter build`), or a git lister whose own pathspecs cannot
    (`git ls-files -- '*.obj'`). A recursive lister's wildcard (`gci -Recurse
    *.jsonl`) is its pattern in every folder below, so it names that folder when the pattern
    can name a Journal."""
    program, argv = _bare(segment.launched_program), segment.launched
    if program == "find":
        return [_path(cwd, w) for w in _find_starts(argv, known)]
    if program == "git":  # the Journal is always a changed file
        sub, args, where = _git_subcommand(argv, cwd)
        chosen = set(_short_flags(args)) | {a for a in args if a.startswith("--")}
        if sub == "ls-files" and chosen & {"d", "o", "k", "--deleted", "--others",
                                           "--killed"} and \
                not chosen & {"m", "c", "s", "--modified", "--cached", "--stage"}:
            return []  # deleted, untracked or killed files: not the Journal
        if sub not in GIT_LISTERS:
            return []
        specs = [_pathspec(w, where, root) for w in _git_lister_pathspecs(sub, args)]
        included = [s for s in specs if not s[2]]
        if included and not any(_matches(p, g, checkout, known, wild=w) or
                                "." in _tails(p, checkout) for p, g, _, _, w in included):
            return []  # narrowed: `git diff --name-only -- docs`
        return [_path(where, j) for j in known()] or \
            [_path(where, d + "/" + SAMPLE_JOURNAL) for d in DIRS]
    if program not in LISTERS:
        return []
    patterns = [p.strip() for k, w in enumerate(argv[1:-1], 1)
                if w.lower() in ("-include", "-filter") for p in argv[k + 1].split(",")]
    if segment.dialect == "powershell" and patterns and \
            not any(_may_name(p, known) for p in patterns):
        return []
    recursive = (segment.dialect == "powershell" and any(
        _ps_switch(w, "-recurse") or _ps_switch(w, "-depth", 3) for w in argv[1:])) or \
        (segment.dialect == "bash" and any(re.fullmatch(r"-[a-zA-Z]*R[a-zA-Z]*", w)
                                              for w in argv[1:])) or \
        (program == "dir" and "s" in _switches(argv))
    operands = _operands(argv, program, segment.dialect)
    if segment.dialect == "powershell" and operands and PROPERTY.fullmatch(operands[-1]):
        operands = operands[:-1]  # `(Get-ChildItem X).FullName`: a property, not a path
    out = []
    for word in operands or ["."]:
        path = _path(cwd, word)
        folder, _, name = path.rpartition("/")
        if recursive and GLOB.search(name):
            if _may_name(name, known):
                out.append(folder or ".")
        else:
            out.append(path)
    return out


def _xargs(argv):
    """(placeholder, the command, replaces) of an `xargs` line: `{}`, or the `-I` one;
    `replaces` when `-I` puts the input in place of the placeholder instead of appending it."""
    k, holder, replaces = 1, "{}", False
    while k < len(argv) and argv[k].startswith("-"):
        if argv[k] == "-I" and k + 1 < len(argv):
            holder, replaces = argv[k + 1], True
        elif argv[k].startswith(("-I", "--replace=")):
            holder = argv[k].split("=", 1)[1] if "=" in argv[k] else argv[k][2:]
            replaces = True
        k += 2 if argv[k] in XARGS_VALUES else 1
    return holder, argv[k:], replaces


def _variable(word):
    """The variable a word names, a path property read off it (`$f.FullName` is `$f`;
    `$repo.zip` is a word of its own)."""
    low = word.lower()
    m = re.fullmatch(r"(\$[\w:]+)((?:\.\w+)*)", low)
    if m and all(p in PATH_PROPERTIES or p in PATH_METHODS for p in m.group(2).split(".")[1:]):
        return m.group(1)
    return low


def _fed(segment, placeholders=()):
    """(program, argv) of a deleter whose paths come from a pipe: none of its own, or only
    `$_` / `$PSItem` / a variable set from one (`$p = $_.FullName`; `$p.FullName`) / xargs' placeholder;
    `xargs rm` is opened and always fed, whatever words of its own it has; option
    values are not paths (`-ErrorAction SilentlyContinue`), nor checkout's tree-ish.
    `git rm --cached` leaves the files on disk. Else None."""
    program, argv, holder = _bare(segment.launched_program), segment.launched, "{}"
    xargs, replaces = program == "xargs", False
    if xargs:
        holder, argv, replaces = _xargs(argv)
        program = _bare(shell.program_name(argv))
    if program == "git":  # `git diff --name-only | xargs git checkout --`
        sub, args, _ = _git_subcommand(argv, "")
        flags = _short_flags(args, GIT_VALUE_LETTERS.get(sub, ""))
        if sub not in ("checkout", "restore", "rm") or (
                sub == "restore" and ("--staged" in args or "S" in flags) and
                not ("--worktree" in args or "W" in flags)) or \
                (sub == "rm" and "--cached" in args):
            return None
        words = _pathspecs(sub, args)
        words = words[_tree_ish(sub, args, words):]
    elif program in DELETERS:
        words = _operands(argv, program, segment.dialect)
    else:
        return None
    if xargs:  # `-I{}` feeds only where its placeholder stands
        return None if replaces and not any(holder in w for w in argv) else (program, argv)
    own = [w for w in words
           if not (w.lower().startswith(("$_", "$psitem")) or (holder and holder in w) or
                   _variable(w) in placeholders)]
    return None if own else (program, argv)


def _assignment(words):
    """(variable, value words) of `$f = X` or `$f=X`, else (None, [])."""
    if len(words) > 2 and words[0].startswith("$") and words[1] == "=":
        return words[0].lower(), words[2:]
    m = re.match(r"^(\$[\w:]+)=(.*)$", words[0]) if words else None
    if m:
        return m.group(1).lower(), ([m.group(2)] if m.group(2) else []) + list(words[1:])
    return None, []


def _refuses_segment(segment, cwd, checkout, journal_dirty, root="", known=lambda: [],
                     branch=lambda: None):
    for op, target in segment.redirects:
        if ">" in op and is_journal(_path(cwd, target)):
            return True
    program, argv = _bare(segment.launched_program), segment.launched  # `start X` does X
    if program == "xargs":  # its own words are paths too (`xargs rm -rf X`)
        argv = _xargs(argv)[1]
        program = _bare(shell.program_name(argv))
    paths = [_path(cwd, w) for w in _operands(argv, program, segment.dialect)]
    if program == "find" and _find_deletes(argv):  # `find X -delete` deletes X's files
        return any(is_journal(p) or reaches(p, checkout)
                   for p in [_path(cwd, w) for w in _find_starts(argv, known)] +
                   _find_run_paths(argv, cwd))
    if program in ("del", "erase") and "s" in _switches(argv):
        for path in paths:  # `del /s *.jsonl`: the pattern in every folder below
            folder, _, pattern = path.rpartition("/")
            if reaches(folder or ".", checkout) and _may_name(pattern, known):
                return True
    journals = [p for p in paths if is_journal(p)]
    if program in WRITERS and journals:
        return True
    if program == "sed" and journals and any(re.match(r"^-[a-zA-Z]*i|^--in-place", w)
                                             for w in argv[1:]):
        return True
    if program in COPIERS or program in MOVERS:
        return _refuses_copy(program, argv, cwd, checkout, segment.dialect)
    if program in DELETERS and not _narrowed(segment, program, argv) and \
            (journals or any(reaches(p, checkout) for p in paths)):
        return True
    if program in ("git", "git.exe"):
        return _refuses_git(argv, cwd, checkout, journal_dirty, root, known, branch)
    return False


def _wildmatch(name, pattern, unreadable):
    """git's `:(glob)` match: `*` and `?` stay inside one folder, `**/`, `/**` and `/**/`
    cross folders."""
    out, i, n = [], 0, len(pattern)
    while i < n:
        c = pattern[i]
        if pattern.startswith("**", i) and (i == 0 or pattern[i - 1] == "/") and \
                (i + 2 == n or pattern[i + 2] == "/"):
            if i + 2 == n:
                out.append(".*")
            elif not out or out[-1] != "(?:.*/)?":  # `**/**/` is `**/`: linear
                out.append("(?:.*/)?")
            i += 3
            continue
        if c == "*":
            while i < n and pattern[i] == "*":
                i += 1
            out.append("[^/]*")
            continue
        j = pattern.find("]", i + 2) if c == "[" else -1
        if c == "?":
            out.append("[^/]")
        elif j > 0:
            body = pattern[i + 1:j]
            body = "^" + body[1:] if body[:1] in ("!", "^") else body
            out.append("[" + body.replace("\\", "\\\\") + "]")
            i = j
        else:
            out.append(re.escape(c))
        i += 1
    try:
        return re.fullmatch("".join(out), name, re.DOTALL) is not None
    except re.error:  # `[z-a]`: the answer that refuses (a match, or no cover)
        return unreadable


def _glob_hit(name, pattern, wild, unreadable=True):
    return _wildmatch(name, pattern, unreadable) if wild else \
        fnmatch.fnmatchcase(name, pattern)


def _pathspec(word, where, root):
    """(path, is_glob, is_exclusion, is_icase, is_glob_magic) of a git pathspec (an exclusion:
    `:!x`, `:^x`, `:(exclude)x`). `:/x` and `:(top)x` start at the root; git's `*` matches `/`
    too, so a pathspec with a glob (not `:(literal)`) is a pattern - under `:(glob)` it
    does not."""
    magic, excluded = "", False
    m = re.match(r"^:(?:\((?P<long>[^)]*)\)|(?P<short>[/!^]*):?)", word) \
        if word.startswith(":") else None  # short magic may end in `:` - `:/:x`, `::x`
    if m:
        magic = (m.group("long") or "").lower()
        short = m.group("short") or ""
        excluded = "!" in short or "^" in short or "exclude" in magic
        word, where = word[m.end():], (root if ("/" in short or "top" in magic) else where)
    magic = {m.strip() for m in magic.split(",")}
    return (_path(where, word or "."), bool(GLOB.search(word)) and "literal" not in magic,
            excluded, "icase" in magic, "glob" in magic)


def _covers(path, glob, icase, checkout, journals, wild=False):
    """Whether an exclusion keeps the Journals out as git reads it: it names the Journal
    folder, a folder above it or every one of them - case-sensitively unless `:(icase)`.
    git matches a glob against file paths only, so a glob counts when it matches every Journal
    (`:!**/Journal` does not), under `:(glob)` with `*` inside one folder."""
    names = FOLDERS
    for tail in _tails(path, checkout):
        tail = tail.lower() if icase else tail

        def hit(name):
            name = name.lower() if icase else name
            return _glob_hit(name, tail, wild, unreadable=False) if glob else name == tail
        if (not glob and any(hit(n) for n in names)) or \
                (journals and all(hit(j) for j in journals)):
            return True
    return False


def _matches(path, glob, checkout, known, star=True, wild=False):
    """Whether a pathspec names a Journal, the Journal folder or a folder above it; a glob is
    matched against them (a bare `*` only when `star`; `:(glob)`)."""
    if is_journal(path) or _is_folder(path, checkout):
        return True
    return glob and any(_glob_hit(c, tail.lower(), wild) for tail in _tails(path, checkout)
                        if star or tail != "*"
                        for c in ANCESTORS + tuple(j.lower() for j in known()))


def _tree_ish(sub, args, words):
    """How many of checkout's leading pathspec words are a tree-ish: those before `--`, else
    the first of two or more (`git checkout HEAD -- ':!docs'`)."""
    if sub != "checkout":
        return 0
    if "--" in args:
        return len(_pathspecs(sub, args[:args.index("--")]))
    return 1 if len(words) > 1 else 0


def _refuses_git(argv, cwd, checkout, journal_dirty, root="", known=lambda: [],
                 branch=lambda: None):
    sub, args, where = _git_subcommand(argv, cwd)
    words = _pathspecs(sub, args)
    specs = [_pathspec(w, where, root) for w in words]
    excluded = [(p, g, i, w) for p, g, x, i, w in specs if x]
    specs = [(p, g, w) for p, g, x, i, w in specs if not x]
    paths = [p for p, _, x, _, _ in (_pathspec(w, where, root)
                                     for w in words[_tree_ish(sub, args, words):]) if not x]
    if words and not paths:  # exclusions alone: everything but them
        specs.append((_path(where, "."), False, False))
    if excluded:  # `:!.deskcheck/journal` keeps this branch's Journal out; with no
        # branch, every Journal; `git rm` / `mv` take the others too
        journals = [branch()] if branch() and sub not in ("rm", "mv") else list(known())
        if any(_covers(p, g, i, checkout, journals, w) for p, g, i, w in excluded):
            return False
    targets = [path for path, _, _ in specs]
    flags = _short_flags(args, GIT_VALUE_LETTERS.get(sub, ""))
    if sub == "restore" and ("--staged" in args or "S" in flags) and \
            not ("--worktree" in args or "W" in flags):
        return False  # unstaging leaves the file as it is
    if sub in GIT_ROLLBACKS:
        # a bare `*` is the whole tree: a whole-tree rollback; `git rm` / `mv` of it or of the root takes the
        # Journal, clean or not - not `git rm -r --cached .`, the idiom that re-reads .gitignore (the files stay on
        # disk)
        whole = sub == "mv" or (sub == "rm" and "--cached" not in args)
        sources = targets[:-1] if sub == "mv" else targets  # `git mv x .`
        if any(_matches(p, g, checkout, known, star=whole, wild=w) for p, g, w in specs) or \
                (whole and any("." in _tails(p, checkout) for p in sources)):
            return True
    if sub == "clean":  # Clean deletes untracked files only
        if "-n" in args or "--dry-run" in args or "n" in flags or \
                (targets and not any(reaches(p, checkout) or is_journal(p) for p in targets)):
            return False
        if _whole_tree(sub, args, targets, checkout):
            # -x and -X delete git-ignored files too: a Journal in an ignored folder with them
            return _asks_dirty(journal_dirty, where, untracked=True, ignored=bool({"x", "X"} & flags))
        return False
    if _whole_tree(sub, args, targets, checkout):
        # `stash --all` / `-a` takes git-ignored files too
        return _asks_dirty(journal_dirty, where,
                           ignored=sub == "stash" and ("--all" in args or "a" in flags))
    return False


def _asks_dirty(journal_dirty, where, untracked=False, ignored=False):
    """`journal_dirty` for `where`, with the questions it takes: `untracked` (what `git clean` deletes),
    `ignored` (also a git-ignored Journal). A caller that cannot take `untracked` is asked less (any change counts);
    one that cannot take `ignored` refuses. `clean -X` asks about an untracked Journal too, though it deletes only
    ignored files: it refuses more, never less."""
    where = where or "."
    if ignored:
        try:
            return bool(journal_dirty(where, untracked=untracked, ignored=True))
        except TypeError:
            return True  # it cannot be asked about an ignored Journal: refuse rather than miss it
    if untracked:
        try:
            return bool(journal_dirty(where, untracked=True))
        except TypeError:
            pass
    return bool(journal_dirty(where))


def _git_subcommand(argv, cwd):
    """(subcommand, its arguments, the directory `-C` leaves) of a git segment."""
    k, where = 1, cwd
    while k < len(argv):
        if argv[k] == "-C" and k + 1 < len(argv):
            where = shell.resolve(where, argv[k + 1])
            k += 2
        elif argv[k] == "-c":
            k += 2
        elif argv[k].startswith("-"):
            k += 1
        else:
            return argv[k].lower(), argv[k + 1:], where
    return None, [], where


def _short_flags(args, values=""):
    """The letters of the short options, clusters read (`-um` is `-u -m`); a cluster ends at its first value letter
    (`values`, the subcommand's own): what follows is that option's value (`clean -evenv` keeps `venv`)."""
    out = set()
    for a in args:
        if re.fullmatch(r"-[A-Za-z]+", a):
            for letter in a[1:]:
                out.add(letter)
                if letter in values:
                    break
    return out


def _is_folder(path, checkout):
    return any(t.lower() in ANCESTORS for t in _tails(path, checkout))


def _pathspecs(sub, args):
    """The pathspec words of a git subcommand (option values and stash's message off; a short
    cluster that ends in a value option takes the next word). The value letters are the
    subcommand's own: `-m` is stash's message but checkout's and restore's --merge."""
    values = GIT_VALUE_LETTERS.get(sub, "")
    if sub == "stash":
        if args and args[0] == "save":
            return []  # save's words are the message
        if args and args[0] == "push":
            args = args[1:]
        elif args and not args[0].startswith("-"):
            return []  # list, show, pop, apply, drop, branch, clear
    out, k = [], 0
    while k < len(args):
        word = args[k]
        if word == "--":
            out += args[k + 1:]
            break
        if word in ("--message", "--source", "--pathspec-from-file", "--exclude"):
            k += 2
            continue
        if re.fullmatch(r"-[A-Za-z]+", word):
            # a cluster ends at its first value letter: the next word is that option's value only when the letter
            # ends the cluster (`-sdocs` holds its value, `-ms` takes the next word)
            first = next((i for i, c in enumerate(word[1:], 1) if c in values), None)
            k += 2 if first == len(word) - 1 else 1
            continue
        if not word.startswith("-"):
            out.append(word)
        k += 1
    return out


def _whole_tree(sub, args, targets, checkout):
    """A rollback that reaches every changed file, the Journal among them."""
    everything = any({".", "*"} & set(_tails(t, checkout))
                     for t in targets)
    if sub == "stash":
        first = args[0] if args else "push"
        if first not in ("push", "save") and not first.startswith("-"):
            return False
        return not targets or everything
    if sub == "reset":
        return "--hard" in args
    if sub == "clean":
        return "f" in _short_flags(args, GIT_VALUE_LETTERS.get(sub, "")) or "--force" in args
    if sub in ("checkout", "switch") and ({"--force", "--discard-changes"} & set(args) or
                                           "f" in _short_flags(args, GIT_VALUE_LETTERS.get(sub, ""))):
        return True
    if sub in ("checkout", "restore"):
        return everything
    return False


def _gitdir_is_remote(checkout):
    """True when the checkout's `.git` file (a worktree's, a submodule's) points at a remote git dir: it is not
    followed, as reading it would contact another machine."""
    git = os.path.join(checkout, ".git")
    if not os.path.isfile(git):
        return False
    with open(git, encoding="utf-8", errors="replace") as fh:
        line = fh.read().strip()
    return line.startswith("gitdir:") and shell.remote(line[len("gitdir:"):].strip())


def _same_repository(root, folder):
    """True when `folder` lies in `root`'s repository: its nearest checkout is `root`'s, or shares its git common
    dir (another worktree of it). Read from the files, no git process; False when either cannot be read, or a git
    dir is remote."""
    if not root or shell.remote(root):
        return False
    try:
        mine, theirs = _repo_root(os.path.abspath(root)), _repo_root(os.path.abspath(folder))
        if not mine or not theirs:
            return False
        if os.path.normcase(mine) == os.path.normcase(theirs):
            return True
        if _gitdir_is_remote(mine) or _gitdir_is_remote(theirs):
            return False
        from .helper import git_common_dir  # only for another checkout
        a, b = git_common_dir(mine), git_common_dir(theirs)
        if a is None or b is None or shell.remote(str(a)) or shell.remote(str(b)):
            return False
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError):
        return False


def git_journal_dirty(root, where, untracked=False, ignored=False, unreadable=None):
    """True when a Journal in `where`'s repo has changes git has not committed (`untracked`: is
    not tracked yet - what `git clean` can delete; `ignored`: a git-ignored Journal counts as well,
    for `git clean -x` and `git stash --all`); True when git cannot say (the guard errs towards
    refusing). The hook runs before the permission decision, so git runs only in a repository of this checkout's own
    (`root`'s, or another worktree of it), and never runs a command its config names (core.fsmonitor): a folder the
    pending command names may be another repository, whose config would run as the developer even when the command
    is then denied. Another repository is answered from git's files (gitfiles), the same question without a
    process; when they cannot answer it, the repository and why are added to `unreadable` and the answer is False
    (the caller asks), or, with no `unreadable` list, True. A folder in no checkout is True; a remote folder is not
    touched at all (True)."""
    where = _drive(where)  # git -C /d/... fails outside Git Bash
    folder = where if re.match(r"^(?:[A-Za-z]:|/)", where) else os.path.join(root or ".", where)
    if shell.remote(folder):
        return True
    if not any(_same_repository(own, folder) for own in (root, os.environ.get("CLAUDE_PROJECT_DIR"))):
        theirs = _repo_root(os.path.abspath(folder))
        if not theirs:
            return True
        from . import gitfiles  # only for another repository
        try:
            return gitfiles.journal_dirty(theirs, DIRS, untracked=untracked, ignored=ignored)
        except gitfiles.Unreadable as exc:
            if unreadable is None:
                return True
            unreadable.append((theirs, str(exc)))
            return False
    # An ignored folder is listed as one `!!` line, and only when the *.jsonl pathspec meets a file in it
    # --untracked-files=normal: a `status.showUntrackedFiles = no` of the user's would hide an untracked or ignored one
    extra = ["--untracked-files=normal"] + (["--ignored"] if ignored else [])
    try:
        proc = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", folder, "status", "--porcelain"] + extra
                              + ["--"] + [":/" + d + "/*.jsonl" for d in DIRS], capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return True
    if proc.returncode != 0:
        return True
    lines = proc.stdout.decode("utf-8", "replace").splitlines()
    if untracked:
        return any(line.startswith(("??", "!!")) for line in lines)
    return bool(lines)


def disk_checkout(root):
    """`is_checkout(folder)` from the disk: the root (and a relative path's start, which is the
    root), or a folder holding a `.git` (a worktree's is a file). Asked once per folder."""
    known = {"": True, root.rstrip("/").lower(): True} if root else {"": True}

    def is_checkout(folder):
        key = folder.rstrip("/").lower() if folder.rstrip("/") else folder
        if key not in known:  # a remote folder is not probed: it names no checkout
            known[key] = bool(ABSOLUTE.match(folder)) and not shell.remote(folder) and \
                os.path.exists(os.path.join(folder, ".git"))
        return known[key]
    return is_checkout


def _expand(word, dialect, cwd, project, home):
    """The variables that name the folders the rules protect, expanded: the project
    dir, the current folder, the home folder; bash's `{a,b}` into one word each. Any other
    variable stays as written."""
    names = {"claude_project_dir": project, "pwd": cwd or ".", "cd": cwd or ".", "home": home,
             "userprofile": home}

    def value(m):
        if m.group(0).lower() == "$(pwd)":
            return cwd or "."
        return names.get((m.group("a") or m.group("b")).lower()) or m.group(0)
    word = re.sub(r"\$\(pwd\)|\$\{?(?:env:)?(?P<a>[A-Za-z_]\w*)\}?|%(?P<b>\w+)%", value, word,
                  flags=re.IGNORECASE)
    if re.match(r"^~(?=[/\\]|$)", word):
        word = home + word[1:]
    if dialect != "bash":
        return [word]
    out, todo = [], [word]  # every group, innermost first; at most 64 words
    while todo:
        w = todo.pop(0)
        m = re.match(r"^(.*?)\{([^{}]*,[^{}]*)\}(.*)$", w)
        if m and len(out) + len(todo) < 64:
            todo = [m.group(1) + part + m.group(3) for part in m.group(2).split(",")] + todo
        else:
            out.append(w)
    return out


def _expanded(segment, cwd, project, home):
    """The segment with `_expand` applied to its words and redirection targets."""
    words = []
    for w in segment.words:
        for e in _expand(w, segment.dialect, cwd, project, home):
            e = shell.Word(e)
            e.quoted = getattr(w, "quoted", False)
            words.append(e)
    segment.words = words
    segment.redirects = [(op, _expand(t, segment.dialect, cwd, project, home)[0])
                         for op, t in segment.redirects]
    return segment


def disk_journals(root):
    """The Journals in the root's Journal folders (every guarded one), repo-relative, as named on disk."""
    found = []
    for folder in DIRS:
        try:
            names = os.listdir(os.path.join(root or ".", *folder.split("/")))
        except OSError:
            continue
        found += [folder + "/" + n for n in names if n.lower().endswith(".jsonl")]
    return found


def disk_branch_journal(root):
    """This checkout's Journal, repo-relative (helper.file_name), from `.git`'s HEAD without
    a git process; None on a detached HEAD or when it cannot be read."""
    git = os.path.join(root or ".", ".git")
    try:
        if os.path.isfile(git):  # a worktree: `gitdir: <path>`
            with open(git, encoding="utf-8") as fh:
                line = fh.read().strip()
            if not line.startswith("gitdir:"):
                return None
            git = os.path.join(root or ".", line[len("gitdir:"):].strip())
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as fh:
            head = fh.read().strip()
    except OSError:
        return None
    prefix = "ref: refs/heads/"
    if not head.startswith(prefix):
        return None
    return JOURNAL_DIR + "/" + _journal_name(head[len(prefix):])  # The helper's name, written once


def refuses_command(command, cwd="", dialect="bash", root="", journal_dirty=None,
                    is_checkout=None, journals=None, project_dir=None, branch_journal=""):
    """True when the command writes the Journal (see the module docstring). `journal_dirty(dir)`
    answers the uncommitted-lines question for a whole-tree rollback; without one the Journal counts as dirty.
    `is_checkout(folder)` says where the folder rules anchor; without one, the disk does.
    `journals` (repo-relative, lower case) are what a git glob pathspec is matched against;
    without them, the root's Journal folder is listed when one is met. `project_dir` is what
    `$CLAUDE_PROJECT_DIR` names (the root when not given)."""
    ask = journal_dirty or (lambda where: True)
    root = _drive(root or "").rstrip("/")
    checkout = is_checkout or disk_checkout(root)
    listed = (lambda: journals) if journals is not None else (lambda: disk_journals(root))
    branch = (lambda: branch_journal) if branch_journal != "" else \
        (lambda: disk_branch_journal(root))
    project = _drive(project_dir or root)
    home = _drive(os.path.expanduser("~"))
    cwd = _drive(shell.resolve(root, _drive(cwd or ""))) if root else _drive(cwd or "")
    walker, variables = shell.Walker(cwd, _drive), {}
    fed, placeholders, in_block = [], set(), False
    segments = shell.split(command or "", dialect=dialect, cwd=cwd)
    for k, segment in enumerate(segments):
        cwd = walker.enter(segment)  # a subshell's `cd` ends at its `)`
        segment = _expanded(segment, cwd, project, home)
        if _refuses_segment(segment, cwd, checkout, ask, root, listed, branch):
            return True
        if fed and _fed(segment, placeholders) and \
                any(is_journal(p) or reaches(p, checkout) for p in fed):
            return True  # `Get-ChildItem X | Remove-Item`, `ls X | xargs rm`
        program, words = _bare(segment.launched_program), segment.words
        if program in DELETERS and any(  # `Remove-Item $f`
                is_journal(p) or reaches(p, checkout)
                for w in _operands(segment.launched, program, segment.dialect)
                for p in variables.get(_variable(w), [])):
            return True
        name, value_words = _assignment(words)
        if name and value_words and value_words[0].lower().startswith(("$_", "$psitem")):
            placeholders.add(name)  # `$p = $_.FullName`
        elif name:
            value = shell.Segment(segment.dialect)  # `$f = Get-ChildItem X`
            value.words = value_words
            variables[name] = _listed(value, cwd, listed, root, checkout)
        following = segments[k + 1] if k + 1 < len(segments) else None
        opens = following is not None and following.block
        piped = k > 0 and segments[k - 1].sep == "|"  # the stage a pipe feeds
        if not segment.block:
            in_block = False
        # A filter stage (Where-Object, grep, Select-String) passes on what the lister named - what it keeps is not
        # read
        here = _listed(segment, cwd, listed, root, checkout)
        if len(words) == 1 and words[0].lower() in variables:
            here = here + variables[words[0].lower()]
        fed = fed + here
        # Only a pipe, or the script block it opens (every `;` or line inside it)
        # passes items on
        if segment.sep == "|" or (segment.sep in (";", "\n") and opens and (piped or in_block)):
            in_block = in_block or opens
        else:
            fed, placeholders, in_block = [], set(), False
        cwd = walker.leave(segment)  # `cd`, `cd -`, `pushd` / `popd`; `/d/` as `D:/`
    return False


def config_root(payload):
    """The checkout whose [journal] config the guard follows: the repo of the payload's cwd, then
    CLAUDE_PROJECT_DIR, then the repo of this process's cwd (None outside any)."""
    return (_repo_root(payload.get("cwd")) or os.environ.get("CLAUDE_PROJECT_DIR")
            or _repo_root(os.getcwd()))


def _repo_root(cwd):
    """The nearest folder at or above `cwd` that holds a `.git` (a worktree's is a file)."""
    folder = cwd
    while folder:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        folder = None if parent == folder else parent
    return None


def decide(payload):
    if not fastpath.guard_may_act(payload):  # the same filter the fast path ran
        return None
    tool = payload.get("tool_name")
    data = payload.get("tool_input") or {}
    if tool in FILE_TOOLS:
        refuse = is_journal(data.get("file_path") or data.get("notebook_path") or "")
    elif tool in SHELL_TOOLS:
        # The Bash tool's cwd follows an earlier `cd`; relative paths start there. The root is the repo that cwd is
        # in (a worktree nested under the project dir is its own).
        root = (_repo_root(payload.get("cwd")) or os.environ.get("CLAUDE_PROJECT_DIR") or "")
        root = _drive(root)
        unknown = []  # (repository, why): another repository whose files cannot say
        refuse = refuses_command(data.get("command") or "", cwd=payload.get("cwd") or "",
                                 dialect=shell.dialect_of(tool), root=root,
                                 journal_dirty=lambda where, untracked=False, ignored=False:
                                 git_journal_dirty(root, where, untracked, ignored, unknown),
                                 project_dir=os.environ.get("CLAUDE_PROJECT_DIR"))
        if not refuse and borrows_owner(data.get("command") or "",
                                        shell.dialect_of(tool), cwd=payload.get("cwd") or ""):
            return _deny(OWNER_REASON)
        if not refuse and commit_skips_journal(
                data.get("command") or "", cwd=payload.get("cwd") or "",
                dialect=shell.dialect_of(tool),
                journal_dirty=lambda where: git_journal_dirty(root, where, unreadable=unknown)):
            return _deny(COMMIT_REASON)
        if not refuse and unknown:
            return _ask(UNKNOWN_REASON_TEXT.format(repo=unknown[0][0].replace("\\", "/"), why=unknown[0][1],
                                                   dir=DIRS[0]))
    else:
        refuse = False
    if not refuse:
        return None
    return _deny(reason_for(data.get("command") or data.get("file_path") or data.get("notebook_path") or ""))


def reason_for(text):
    """REASON naming the guarded folder the command or path hit: the first of DIRS the text names whole,
    else the first one whose last name it names as a path part; else this checkout's own folder."""
    low = "/" + (text or "").replace("\\", "/").lower() + "/"
    for folder in DIRS:
        if folder.lower() in low:
            return REASON_TEXT.format(dir=folder, helper=HELPER_SHOWN)
    for folder in DIRS:
        if re.search(r"[/\s'\"]" + re.escape(_parts(folder)[-1].lower()) + r"[/\s'\"]", low):
            return REASON_TEXT.format(dir=folder, helper=HELPER_SHOWN)
    return REASON


def _deny(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def _ask(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                   "permissionDecisionReason": reason}}


COMMIT_VALUES = ("-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date",
                 "--template", "--reuse-message", "--reedit-message", "--fixup", "--squash",
                 "--trailer", "--cleanup", "--pathspec-from-file")


def _commit_pathspecs(args):
    """The paths a `git commit` names (after `--`, or its positional words): it commits those
    only, not the index. A short cluster ending in a value letter takes the next word."""
    out, k = [], 0
    while k < len(args):
        word = args[k]
        if word == "--":
            return out + args[k + 1:]
        if word in COMMIT_VALUES or (re.fullmatch(r"-[A-Za-z]+", word) and word[-1] in "mFCct"):
            k += 2
            continue
        if not word.startswith("-"):
            out.append(word)
        k += 1
    return out


def commit_skips_journal(command, cwd="", dialect="bash", journal_dirty=None):
    """True when a `git commit` names paths that leave out a Journal with changes (the
    Journal staged before the commit would stay out of it)."""
    try:
        segments = shell.split(command, dialect=dialect)
    except Exception:
        return False
    for segment in segments:
        argv = list(segment.argv)
        if segment.program not in ("git", "git.exe"):
            continue
        sub, args, where = _git_subcommand(argv, cwd)
        if sub != "commit":
            continue
        paths = [p.replace("\\", "/").rstrip("/").lower() for p in _commit_pathspecs(args)]
        if not paths or any(p in (".", "*", ":/") + OWN_ANCESTORS
                            or p.startswith(OWN_ANCESTORS[-1] + "/") for p in paths):
            continue
        if journal_dirty is None or journal_dirty(where or "."):
            return True
    return False


def _is_part(word, part):
    """Does the path `word` end in the path parts `part` (`journal/cli.py`) - all of `word`, or after a `/`?"""
    return word == part or word.endswith("/" + part)


def borrows_owner(command, dialect="bash", cwd=""):
    """True when the command runs the helper (HELPER's last two path parts - the module folder and the file name,
    `journal/cli.py` in every copy of the plugin) as a verdict's owner - `--agent gui-runner` or
    `--agent hook:...`: a GUI verdict arrives through the gate's run record and a build or test
    run through the facts hook, neither through the Agent's shell tool. A word is the helper when it ends in those
    parts as written, or once joined onto the folder the command runs in - `cwd` (the payload's), then each `cd` /
    Set-Location before it - so `cd <module> && python cli.py ...` and `python ./cli.py ...` count too.
    """
    try:
        segments = shell.split(command, dialect=dialect)
    except Exception:  # an unreadable command: the other rules decide
        return False
    part = "/".join((os.path.basename(os.path.dirname(HELPER)), os.path.basename(HELPER))).lower()
    here = _drive(cwd) if cwd else ""
    for segment in segments:
        argv = list(segment.argv)
        where, here = here, _drive(shell.next_cwd(here, segment))  # the folder it runs in, the one it leaves
        if not any(_is_part(w.replace("\\", "/").lower(), part) or
                   (where and _is_part(_path(where, w).lower(), part)) for w in argv):
            continue
        for k, word in enumerate(argv[:-1]):
            if word == "--agent" and (argv[k + 1] == "gui-runner" or
                                      argv[k + 1].startswith("hook:")):
                return True
    return False


def cli():
    """The hook's entry (../hooks/guard.py): run directly, or by the fast path when the call may need the guard."""
    try:
        payload = fastpath.payload()
        journal_config.remember()  # one hook process: each config cache read once
        if not fastpath.guard_may_act(payload):  # nothing to configure for a call that skips
            sys.exit(0)
        configs, unknown = projects_for(payload)
        if not records(configs, unknown):  # no Journal here this machine records: no decision
            sys.exit(0)
        configure_for(payload, configs)  # The Journal folders and shadow folders to guard
        answer = decide(payload)
    except Exception as exc:  # never block work on the guard's own bug
        sys.stderr.write("guard: internal error, no decision (%s)\n"
                         % type(exc).__name__)
        sys.exit(0)
    if answer:
        sys.stdout.write(json.dumps(answer) + "\n")
    sys.exit(0)
