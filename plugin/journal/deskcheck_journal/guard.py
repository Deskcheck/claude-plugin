#!/usr/bin/env python
"""Claude Code PreToolUse hook (Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell|Monitor): a Journal is
append-only.

The Journal folder is the project's `[journal] dir` and the shadow folder its `shadow_dir` (read
through journal_config by cli() and set with configure()); the rows below take .deskcheck/journal as the example -
"the Journal folder" is the configured folder, "docs/" the folders above it.

deny:  a file tool on <Journal folder>/*.jsonl; a shell segment (shell) that
       - redirects onto such a path (>, >>, >|, 2>, &>),
       - has a writer as its program with the Journal as an argument (tee, Tee-Object, sed -i, Out-File,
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
       It also refuses to delete or move a folder that is a repository (it holds a `.git`), with one exception
       (_throwaway): a command that is nothing but `rm -rf <full path>` or `Remove-Item -Recurse -Force <full path>` of
       a small plain `git init` folder in the temp folder with no trace of a Journal, seen whole. A folder that only has
       some other repository below it is not looked through.
allow: everything else - git add of a Journal (it goes into every commit), reads, a writer
       word only mentioned (`rg "sed -i" <Journal>`), and the helper (HELPER, the module's own
       cli.py), the only writer.

A PowerShell statement is opened to its command first (shell): `$null = Remove-Item X`, `[void](git stash)`,
`return`, `if (-not (...))`, `. 'name'`; a value that starts with a string is no command, and what a variable or a
condition takes is not what the pipe around it passes on.
A PowerShell cmdlet's words are read a second time as PowerShell binds them (pstable): `-Name:value`,
`-Name: value`, each item of a list, a copy's destination beside a named -Path, New-Item's -Path and -Name joined.
That reading only adds paths to the first one. It says nothing about a command its table does not know whole, a
pipe stage with a parenthesis in it and a list that goes on in the next line: those are the first one's alone.
Both readings take the cmdlets' names from one table. The first one keeps its own grammar per word: a bare `cp` is
bash's there (its letters, two operands), only a spaced `-Destination` / `-Include` / `-Filter` is read, a colon form is not.

The guard catches mistakes, not a deliberate way around it: `python -c` or .NET
writing the file, `$(rm x)`, `foreach ($f in Get-ChildItem X) { Remove-Item $f }`, a command in a
parenthesis further inside a statement (`throw (rm x)`, `$x = 1, (rm x)`), `($f = Get-ChildItem X) | Remove-Item`,
a glued `cmd /cdel`, `cmd /r`, a trailing dot, Start-Process -ArgumentList, `%CD%` after a `cd` in one cmd line, 8.3
names and UNC admin shares pass. A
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
import sys
import time

from . import HOOKS, ROOT
from . import config as journal_config  # stdlib only
from . import pstable, shell  # stdlib only, like this file
from . import call as calls  # stdlib only: the payload's one reading
from . import ownrepo, pathgate  # stdlib only

if HOOKS not in sys.path:  # the fast path: the hook's filter and its payload (run through it, it is loaded already)
    sys.path.insert(0, HOOKS)
import fastpath  # noqa: E402

# The helper, from the module's own folder: its command line beside the package. Its file name is
# fastpath.HELPER_FILE - the fast path's word for it too - so a renamed helper keeps the refusals naming it and
# borrows_owner's refusal.
HELPER = os.path.join(ROOT, fastpath.HELPER_FILE)


_ENV = object()  # helper_shown's default project: the hook's CLAUDE_PROJECT_DIR


def helper_shown(helper=None, project=_ENV):
    """The helper's path (HELPER) as a refusal names it: relative to the checkout that holds it - the nearest folder
    above it with a `.git` - else absolute; `/` separators, in double quotes when it holds a space. A helper outside
    the project (`project`, by default the hook's CLAUDE_PROJECT_DIR; None: none known) is named whole: the plugin
    installed in Claude Code's plugin cache, itself a git clone, would otherwise read as a path the project does not
    hold."""
    helper = os.path.abspath(helper or HELPER)
    if project is _ENV:
        project = pathgate.project_dir()
    folder, shown = os.path.dirname(helper), helper
    inside = not project or pathgate.relative(helper, project) is not None  # outside the project: whole
    while inside:
        if ownrepo.is_checkout(folder):  # the plugin's own folders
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
               "or git restore -- . ':!{dir}'. "
               "Deleting a repository is refused too, except a small throwaway `git init` folder in the temp folder, by "
               "a command of its own with its full path: rm -rf '<path>', or Remove-Item -Recurse -Force '<path>'.")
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
# A file tool on <checkout>/.deskcheck/runs/<run-id>.json - import-runs records its verdict as gui-runner.
RUNS_REASON = ("[guard.run_record_refused] .deskcheck/runs/<run-id>.json is the fleet's record of a gate run, and the "
               "Journal records its verdict as the gate's own (gui-runner): only the fleet writes it. Run the gate "
               "instead (deskcheck-fleet.ps1 run ...).")
RUNS_DIR = journal_config.RUNS_DIR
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
    for root in (config_root(payload), pathgate.project_dir()):
        if root:
            config = journal_config.load(root)
            if journal_config.journal_parts(config) is not None:
                configs.append(config)
            elif not config["paths_known"]:
                unknown.append(root)
    return configs, unknown


def records(configs, unknown=()):
    """The guard acts only where this machine records a Journal the call concerns - `[journal] record` of
    one of `configs`, or `record_unknown` (a project-root deskcheck.local.toml sets `record` and the repository's
    index cannot tell whether the repository brings it, or the machine's file has to answer and its `record` cannot be
    read: the guard guards, nothing records), or, for a checkout whose
    settings cannot be read at all, its local files asking to record (journal_config.wants_record): there the default
    folders stay guarded."""
    return any(config["record"] is True or config.get("record_unknown") is True for config in configs) or \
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
# A cmdlet's names come from pstable (the names bash and cmd share with it are among them); beside them stand the other
# shells' programs that are no alias of a cmdlet.
WRITERS = pstable.names("tee-object", "out-file", "set-content", "add-content", "clear-content", "new-item") + \
    ("tee.exe", "truncate")
COPIERS = pstable.names("copy-item") + ("xcopy", "robocopy")
MOVERS = pstable.names("move-item", "rename-item") + ("rename",)
DELETERS = pstable.names(pstable.DELETER) + ("unlink",)
WINDOWS_TOOLS = ("copy", "xcopy", "robocopy", "move", "del", "erase", "rd", "rmdir", "ren",
                 "rename")
WINDOWS_OPTION = re.compile(r"^/[A-Za-z0-9]+(?::.*)?$")
CMD_DELETERS = ("del", "erase", "rd", "rmdir")
CMD_CLUSTER = re.compile(r"(?:/[A-Za-z])+")  # `del /s/q`: cmd's builtins take glued switches
GIT_ROLLBACKS = ("checkout", "restore", "stash", "rm", "mv")
# The first reading's: `cp` is bash's there, which needs two operands (_ps_copies reads PowerShell's).
ONE_OPERAND_COPIERS = tuple(name for name in pstable.names("copy-item") if name != "cp") + ("xcopy",)
PS_TARGETS = 32  # PowerShell binds one destination; _ps_copies reads this many items of a list there
PS_PATTERNS = ("-include", "-exclude", "-filter")
GIT_VALUE_LETTERS = {"stash": "m", "restore": "s", "checkout": "bB", "switch": "cC", "clean": "e"}
LISTERS = pstable.names(*pstable.LISTERS)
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
# Remove-Item's names that cmd has not: only with these does a pattern narrow a delete (_narrowed). `del . -Recurse
# -Include *.obj` stays refused; to let it pass would loosen the guard.
REMOVE_ITEM = tuple(name for name in pstable.names(pstable.DELETER) if name not in CMD_DELETERS)
# PowerShell's common parameters (and Remove-Item's -Credential / -Stream, Get-ChildItem's -Depth), by name: True
# when it takes a value, which is not a path. PowerShell accepts a unique prefix (`-ErrorA`); bash's `-pv` is two
# letters, not a parameter.
PS_PARAMETERS = {"credential": True, "stream": True, "depth": True,
                 **{name: kind == pstable.VALUE for name, (kind, _) in pstable.COMMON.items() if name != "usetransaction"}}
PS_VALUE_ALIASES = tuple("-" + alias for kind, aliases in pstable.COMMON.values() if kind == pstable.VALUE for alias in aliases)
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


SHORT_RECORD = re.compile(r"~[0-9]+\.jso$", re.IGNORECASE)  # a generated 8.3 name of a `.json` (or `.jsonl`)


def is_run_record(path, cwd=None):
    """A run record of the fleet: a `*.json` file right in the runs folder (RUNS_DIR) of the checkout that holds it -
    the nearest folder above it with a `.git` (ownrepo.repo_root, through pathgate) - in any case, with either
    separator, a relative path from `cwd` (the call's folder), an 8.3 name of a folder or of the file itself (its long
    name read through pathgate.relative) or `..` (the folders compared by
    pathgate.same(): the normalised text, else the folder's identity), a stream or a trailing dot as is_journal() reads
    them. A test fixture's `.deskcheck/runs` deeper in the tree is none; so is a path pathgate refuses (no plain local
    path), which is never opened."""
    path = _drive(path or "")
    if not path:
        return False
    folder, _, name = path.rpartition("/")
    name = name.split(":", 1)[0].rstrip(". ")
    short = SHORT_RECORD.search(name) is not None
    if not name.lower().endswith(".json") and not short:
        return False
    folder = folder or "."
    if cwd and not ABSOLUTE.match(folder):
        folder = posixpath.join(_drive(cwd), folder)
    try:
        folder = pathgate.form(folder)
    except OSError:
        return False
    root = _repo_root(folder)
    if not root or not pathgate.same(folder, os.path.join(root, *RUNS_DIR)):
        return False
    if short:  # the file's 8.3 name (`202610~1.JSO`): its long name, through the gate, decides
        long_name = pathgate.relative(os.path.join(folder, name), folder)
        return bool(long_name) and long_name.lower().endswith(".json")
    return True


def _plain(path):
    """A path without a PowerShell provider (`FileSystem::`) or a Win32 device prefix (`\\\\?\\`,
    `\\\\.\\`), forward slashes."""
    path = re.sub(r"^(?:Microsoft\.PowerShell\.Core[\\/])?FileSystem::", "", path,
                  flags=re.IGNORECASE)
    return re.sub(r"^//[?.]/", "", path.replace("\\", "/"))


def _drive(path):
    """Git Bash's `/d/...` as the drive-letter path it names, forward slashes."""
    return shell.bash_drive(_plain(path))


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
    hits = pstable.matches(low[1:], PS_PARAMETERS) if len(low) > 3 else []
    return len(hits) == 1 and PS_PARAMETERS[hits[0]]


def _ps_switch(word, name, shortest=1):
    """A PowerShell switch `-name` (by a prefix longer than `shortest`, the dash counted) on:
    `-Recurse`, `-r`, `-Recurse:$true` - not `-Recurse:$false`."""
    flag, _, value = word.lower().partition(":")
    return len(flag) > shortest and name.startswith(flag) and value not in ("$false", "0")


def _native(argv):
    """A program of its own (`cp.exe`, a path), not a cmdlet or an alias of one."""
    first = (argv[0] if argv else "").lower()
    return first.endswith(".exe") or (("/" in first or "\\" in first) and not MODULE_CMDLET.fullmatch(first))


def _operands(argv, program="", dialect="bash"):
    """The words after the program that are not options (`-x`, `--x`, and `/x` for a Windows
    tool; a PowerShell `-Name` is an option, the value after it an operand - except the pattern
    after -Include / -Exclude / -Filter, and a common parameter's value in PowerShell - not for
    a native program, `cp.exe` or a path, which reads its own options)."""
    native = _native(argv)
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


def _ps_bound(argv, dialect):
    """A PowerShell cmdlet's arguments as PowerShell binds them: [(kind, items)] (pstable.bind). [] in another shell,
    for a native program and for a command the table does not know whole."""
    if dialect != "powershell" or not argv or _native(argv):
        return []
    words = [w if isinstance(w, shell.Word) else shell.Word(w) for w in argv]
    return pstable.bind(_bare(shell.program_name(argv)), words) or []


def _ps_items(bound, kind):
    """The items of a bound cmdlet's arguments of one kind."""
    return [i for k, items in bound if k == kind for i in items]


def _ps_recursive(bound):
    """Whether a bound cmdlet reaches into the folders below: -Recurse (`-r`, `-s` of Get-ChildItem), not
    `-Recurse:$false`, or a -Depth other than 0."""
    return any((kind == pstable.RECURSE and [i.lower() for i in items] not in (["$false"], ["0"])) or
               (kind == pstable.DEPTH and items != ["0"]) for kind, items in bound)


def _ps_patterns(bound):
    """The -Include / -Filter patterns among a cmdlet's bound words."""
    return _ps_items(bound, pstable.PATTERN)


def _ps_paths(argv, dialect):
    """The paths a PowerShell cmdlet's words name, beside `_operands`: a colon form's value, each item of a list,
    New-Item's -Path and -Name joined, a lister's current folder when it names none. It only adds: what `_operands`
    alone refuses stays refused."""
    bound, cmdlet = _ps_bound(argv, dialect), pstable.cmdlet(_bare(shell.program_name(argv)))
    if cmdlet == pstable.DELETER and _other_files(_ps_patterns(bound)):
        return []
    paths, names = _ps_items(bound, pstable.ITEM), _ps_items(bound, pstable.NAME)
    if bound and not paths and cmdlet in pstable.LISTERS:
        paths = ["."]
    return paths + [folder + "/" + names[0] for folder in paths or ["."] if names]


def _ps_copies(program, argv, dialect):
    """[(sources, destinations, recursive)] of a PowerShell copy, move or rename, beside `_copy_parts`; a copy without
    a destination lands in the current folder."""
    bound = _ps_bound(argv, dialect)
    if any(kind == pstable.REMOTE for kind, _ in bound):
        return []  # it lands on another machine
    sources, targets = _ps_items(bound, pstable.ITEM), _ps_items(bound, pstable.DESTINATION)
    if sources and not targets and pstable.cmdlet(program) == "copy-item":
        targets = ["."]
    return [(sources, targets[:PS_TARGETS], _ps_recursive(bound))] if bound else []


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
    """Whether a copy reaches into the folders below, by the first reading: each program's own letters (cmd's `copy` has
    none; PowerShell's -Recurse on any of Copy-Item's names is _ps_recursive's)."""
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
    first = (words, [] if destination is None else [destination], _recursive(program, argv))
    return any(_refuses_parts(program, argv, sources, targets, recursive, cwd, checkout)
               for sources, targets, recursive in [first] + _ps_copies(program, argv, dialect))


def _refuses_parts(program, argv, words, destinations, recursive, cwd, checkout):
    """_refuses_copy for one reading of the command's sources, destinations and recursion."""
    sources = [_path(cwd, w) for w in words]
    options = [w.lower() for w in argv[1:]]
    if program in MOVERS or (program == "robocopy" and ({"/mov", "/move"} & set(options))):
        if any(is_journal(p) or reaches(p, checkout) for p in sources):
            return True
    return any(_lands(program, recursive, words, sources, _path(cwd, d), checkout) for d in destinations)


def _lands(program, recursive, words, sources, target, checkout):
    """Whether a copy of `sources` (the paths of `words`) to `target` writes a Journal or into its folder."""
    if is_journal(target) or is_telemetry(target, checkout):
        return True
    if program in ("robocopy", "xcopy"):  # they copy a folder's contents
        return reaches(target, checkout) and (program == "robocopy" or recursive)
    if recursive and reaches(target, checkout):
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
    return _other_files(patterns) and _other_files(patterns + _ps_patterns(_ps_bound(argv, segment.dialect)))


def _other_files(patterns):
    """True when patterns are given and each is `*.<ext>` with a literal extension other than `.jsonl`."""
    patterns = [p.lower() for p in patterns]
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
    """(the paths a lister names by the first reading, those PowerShell's binding adds): `Get-ChildItem`, `ls`, `dir`,
    `find`; its folder when none - what a deleter fed by its pipe deletes. Both [] for anything else, and for a
    PowerShell lister whose -Filter / -Include cannot name a Journal or a folder above it
    (`-Filter *.tmp`, `-Filter build`), or a git lister whose own pathspecs cannot
    (`git ls-files -- '*.obj'`). A recursive lister's wildcard (`gci -Recurse
    *.jsonl`) is its pattern in every folder below, so it names that folder when the pattern
    can name a Journal."""
    program, argv = _bare(segment.launched_program), segment.launched
    if program == "find":
        return [_path(cwd, w) for w in _find_starts(argv, known)], []
    if program == "git":  # the Journal is always a changed file
        sub, args, where = _git_subcommand(argv, cwd)
        chosen = set(_short_flags(args)) | {a for a in args if a.startswith("--")}
        if sub == "ls-files" and chosen & {"d", "o", "k", "--deleted", "--others",
                                           "--killed"} and \
                not chosen & {"m", "c", "s", "--modified", "--cached", "--stage"}:
            return [], []  # deleted, untracked or killed files: not the Journal
        if sub not in GIT_LISTERS:
            return [], []
        specs = [_pathspec(w, where, root) for w in _git_lister_pathspecs(sub, args)]
        included = [s for s in specs if not s[2]]
        if included and not any(_matches(p, g, checkout, known, wild=w) or
                                "." in _tails(p, checkout) for p, g, _, _, w in included):
            return [], []  # narrowed: `git diff --name-only -- docs`
        return ([_path(where, j) for j in known()] or
                [_path(where, d + "/" + SAMPLE_JOURNAL) for d in DIRS]), []
    if program not in LISTERS:
        return [], []
    patterns = [p.strip() for k, w in enumerate(argv[1:-1], 1)
                if w.lower() in ("-include", "-filter") for p in argv[k + 1].split(",")]
    words = _ps_bound(argv, segment.dialect)
    bound = _ps_patterns(words)  # a list's further items: `-Include *.log, *.jsonl`
    kept_out = bool(bound) and not any(_may_name(p, known) for p in bound)
    if segment.dialect == "powershell" and patterns and \
            not any(_may_name(p, known) for p in patterns + bound):
        return [], []
    recursive = (segment.dialect == "powershell" and any(
        _ps_switch(w, "-recurse") or _ps_switch(w, "-depth", 3) for w in argv[1:])) or \
        (segment.dialect == "bash" and any(re.fullmatch(r"-[a-zA-Z]*R[a-zA-Z]*", w)
                                              for w in argv[1:])) or \
        (program == "dir" and "s" in _switches(argv))
    operands = _operands(argv, program, segment.dialect)
    if segment.dialect == "powershell" and operands and PROPERTY.fullmatch(operands[-1]):
        operands = operands[:-1]  # `(Get-ChildItem X).FullName`: a property, not a path

    def named(words, deep):
        out = []
        for word in words:
            path = _path(cwd, word)
            folder, _, name = path.rpartition("/")
            if deep and GLOB.search(name):
                if _may_name(name, known):
                    out.append(folder or ".")
            else:
                out.append(path)
        return out
    # `gci -s *.jsonl`: -s is the binding's alone, the first reading takes the word as a path as before
    return named(operands or ["."], recursive), \
        [] if kept_out else named(_ps_paths(argv, segment.dialect), recursive or _ps_recursive(words))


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

    return None if any(not _placeholder(w, placeholders, holder) for w in words) else (program, argv)


def _placeholder(word, placeholders, holder="{}"):
    """Whether a word stands for the item a pipe passes on: `$_`, `$PSItem`, a variable set from one, xargs' `{}`."""
    return word.lower().startswith(("$_", "$psitem")) or bool(holder and holder in word) or \
        _variable(word) in placeholders


SINKS = ("out-null",) + pstable.names("out-file", "set-content", "add-content")  # they pass nothing on


class _Aside:
    """An open pipeline whose output goes into variables, a condition or `[void]` (shell.Segment.aside). `around`: what
    the pipe around it passes on, put back at its end; `prior`: its variables with what they keep; `item`: its value is
    the pipe's `$_`. `took`: what its listers name, by either reading. Not what is written away (SINKS), nor what git
    names in a stage's block: `gci build | Where-Object { git status }` asks git and gives the files of `build`."""
    __slots__ = ("around", "prior", "item", "took", "start", "stage")

    def __init__(self, around, prior, item):
        self.around, self.prior, self.item, self.took = around, prior, item, ([], [])
        self.start, self.stage = (0, 0), None  # where the last pipeline in it began; the level of a stage with a block

    def take(self, lists, segment, program, piped, following):
        if self.stage is not None and segment.level <= self.stage:
            self.stage = None
        if not piped:
            self.start = tuple(map(len, self.took))
        elif program in SINKS:
            for paths, start in zip(self.took, self.start):
                del paths[start:]
        if self.stage is None or program != "git":
            for added in lists:
                for paths, more in zip(self.took, added):
                    paths.extend(more)
        if self.stage is None and piped and following is not None and following.level > segment.level:
            self.stage = segment.level

    def held(self):
        """{variable: the paths it holds now}, each path once: `$f += $f` does not double them."""
        return {t: tuple(list(dict.fromkeys(old + new)) for old, new in zip(kept, self.took))
                for t, kept in self.prior.items()}


def _ps_fed(segment, placeholders=()):
    """_fed as PowerShell binds the deleter's words: it is fed when it names no path (`-Exclude *.md, *.log` and
    `-Force: $true` are values) or when one of its paths is the pipe's item (`$_.FullName, $log`); not when all its
    paths are its own (`-LiteralPath:old.txt`) or its patterns keep the Journal out. _fed's answer for a command the
    table does not know whole."""
    bound = _ps_bound(segment.launched, segment.dialect) if _bare(segment.launched_program) in DELETERS else []
    if not bound:
        return bool(_fed(segment, placeholders))
    items = _ps_items(bound, pstable.ITEM)
    return not _other_files(_ps_patterns(bound)) and \
        (not items or any(_placeholder(i, placeholders) for i in items))


def _refuses_segment(segment, cwd, checkout, journal_dirty, root="", known=lambda: [],
                     branch=lambda: None):
    for op, target in segment.redirects:
        if ">" in op and is_journal(_path(cwd, target)):
            return True
    program, argv = _bare(segment.launched_program), segment.launched  # `start X` does X
    if program == "xargs":  # its own words are paths too (`xargs rm -rf X`)
        argv = _xargs(argv)[1]
        program = _bare(shell.program_name(argv))
    paths = [_path(cwd, w) for w in _operands(argv, program, segment.dialect)] if program != "tee-object" else []
    # Tee-Object is PowerShell's alone, so only that reading is asked about it.
    if program in WRITERS or program in DELETERS:
        paths += [_path(cwd, w) for w in _ps_paths(argv, segment.dialect)]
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


def _wildmatch(name, pattern, icase):
    """git's `:(glob)` match, by the one reading of git's rule (gitfiles.wildmatch): in a pathspec every git takes a `**`
    right after text as at a start. With `icase` the pattern comes as written: git folds no character in a bracket, and
    a lowered range can run backwards. A pattern git never matches (an unclosed bracket) names the path it spells."""
    from . import gitfiles  # only for a `:(glob)` pathspec
    # as gitfiles._bytes, and half a surrogate pair in the command is no reason to give no answer
    name, pattern = (t.encode("utf-8", "surrogatepass").decode("latin-1") for t in (name, pattern))
    regex = gitfiles.wildmatch(pattern, icase, text_starts=True)
    if icase:
        name, pattern = gitfiles._lower(name), gitfiles._lower(pattern)
    return name == pattern if regex is None else regex.fullmatch(name) is not None


def _any_bracket(pattern):
    """The `:(glob)` pattern with `?` for each bracket: the Journals' names are known in lower case, so whether git finds
    one of their letters in a bracket is not known. An unclosed one stays."""
    from . import gitfiles
    out, i = "", 0
    while i < len(pattern):
        body, end = gitfiles._bracket(pattern, i, False) if pattern[i] == "[" else (None, i)
        out, i = (out + pattern[i], i + 1) if body is None else (out + "?", end)
    return out


def _glob_hit(name, pattern, wild, icase=True):
    if wild:
        return _wildmatch(name, pattern, icase)
    return fnmatch.fnmatchcase(name.lower(), pattern.lower()) if icase else fnmatch.fnmatchcase(name, pattern)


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
    path, glob = _path(where, word or "."), bool(GLOB.search(word)) and "literal" not in magic
    if excluded and glob and word.endswith("/"):
        path += "/"  # for _covers
    return path, glob, excluded, "icase" in magic, "glob" in magic


def _covers(path, glob, icase, checkout, journals, wild=False):
    """Whether an exclusion keeps the Journals out as git reads it: it names the Journal
    folder, a folder above it or every one of them - case-sensitively unless `:(icase)`.
    git matches a glob against file paths only, so a glob counts when it matches every Journal
    (`:!**/Journal` does not), under `:(glob)` with `*` inside one folder."""
    names = FOLDERS
    if glob and path.endswith("/"):  # it matches no file
        return False
    for tail in _tails(path, checkout):
        def hit(name):
            if glob:
                return _glob_hit(name, tail, wild, icase)
            return name.lower() == tail.lower() if icase else name == tail
        if (not glob and any(hit(n) for n in names)) or \
                (journals and all(hit(j) for j in journals)):
            return True
    return False


def _matches(path, glob, checkout, known, star=True, wild=False):
    """Whether a pathspec names a Journal, the Journal folder or a folder above it; a glob is
    matched against them (a bare `*` only when `star`; `:(glob)`)."""
    if is_journal(path) or _is_folder(path, checkout):
        return True
    return glob and any(_glob_hit(c, _any_bracket(tail).lower() if wild else tail, wild) for tail in _tails(path, checkout)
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


def git_journal_dirty(root, where, untracked=False, ignored=False, unreadable=None):
    """True when a Journal in `where`'s repo has changes git has not committed (`untracked`: is
    not tracked yet - what `git clean` can delete; `ignored`: a git-ignored Journal counts as well,
    for `git clean -x` and `git stash --all`); True when git cannot say (the guard errs towards
    refusing). The hook runs before the permission decision, so git runs only in the project's own repository
    (ownrepo: CLAUDE_PROJECT_DIR's checkout or another worktree of it; `root` stands for it when that is not set),
    through ownrepo.git: a folder the pending command names may be another repository, whose config would run as the
    developer even when the command is then denied. Another repository is answered from git's files (gitfiles), the
    same question without a process; when they cannot answer it, the repository and why are added to `unreadable`
    and the answer is False (the caller asks), or, with no `unreadable` list, True. A folder in no checkout, or one
    pathgate refuses (another machine, a device, a link on the way), is True: it is not touched."""
    where = _drive(where)  # git -C /d/... fails outside Git Bash
    folder = where if re.match(r"^(?:[A-Za-z]:|/)", where) else os.path.join(root or ".", where)
    if not pathgate.local(folder):
        return True
    theirs = ownrepo.repo_root(os.path.abspath(folder))
    if not theirs:
        return True
    if not ownrepo.is_own(theirs, base=root):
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
    out = ownrepo.git_out(theirs, "status", "--porcelain", *extra, "--", *[":/" + d + "/*.jsonl" for d in DIRS],
                          timeout=5, base=root)
    if out is None:  # git failed, did not start, or the checkout is not own after all
        return True
    lines = out.splitlines()
    if untracked:
        return any(line.startswith(("??", "!!")) for line in lines)
    return bool(lines)


def disk_checkout(root):
    """`is_checkout(folder)` from the disk: the root (and a relative path's start, which is the
    root), or a folder holding a `.git` (a worktree's is a file). Asked once per folder."""
    known = {"": True, root.rstrip("/").lower(): True} if root else {"": True}

    def is_checkout(folder):
        key = folder.rstrip("/").lower() if folder.rstrip("/") else folder
        if key not in known:  # a folder pathgate refuses is not probed: it names no checkout
            known[key] = bool(ABSOLUTE.match(folder)) and ownrepo.is_checkout(folder)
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
    # PowerShell's also behind a parameter's colon and in a list: `-Path:~/x`, `a,~/x`
    home_mark = r"(?:^|(?<=[:,]))~(?=[/\\]|$)" if dialect == "powershell" else r"^~(?=[/\\]|$)"
    word = re.sub(home_mark, lambda m: home, word)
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
            words.append(w.like(e) if isinstance(w, shell.Word) else shell.Word(e))
    segment.words = words
    segment.redirects = [(op, _expand(t, segment.dialect, cwd, project, home)[0])
                         for op, t in segment.redirects]
    return segment


def disk_journals(root):
    """The Journals in the root's Journal folders (every guarded one), repo-relative, as named on disk."""
    found = []
    for folder in DIRS:
        try:
            names = pathgate.listdir(os.path.abspath(os.path.join(root or ".", *folder.split("/"))))
        except OSError:
            continue
        found += [folder + "/" + n for n in names if n.lower().endswith(".jsonl")]
    return found


def disk_branch_journal(root):
    """This checkout's Journal, repo-relative (helper.file_name), from `.git`'s HEAD without
    a git process; None on a detached HEAD or when it cannot be read."""
    dirs = ownrepo.git_dirs(os.path.abspath(root or "."))
    if not dirs:
        return None
    branch = ownrepo.head_branch(ownrepo.head_of(dirs[0]))
    if branch is None:
        return None
    return JOURNAL_DIR + "/" + _journal_name(branch)  # The helper's name, written once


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
    fed, fed_bound, placeholders, in_block = [], [], set(), False  # what a pipe passes on, by either reading
    asides = []  # the open ones (_Aside), the outer one first
    segments = shell.split(command or "", dialect=dialect, cwd=cwd, statements=True)
    for k, segment in enumerate(segments):
        cwd = walker.enter(segment)  # a subshell's `cd` ends at its `)`
        segment = _expanded(segment, cwd, project, home)
        if _refuses_segment(segment, cwd, checkout, ask, root, listed, branch):
            return True
        if (fed and _fed(segment, placeholders) and
                any(is_journal(p) or reaches(p, checkout) for p in fed)) or \
                ((fed or fed_bound) and _ps_fed(segment, placeholders) and
                 any(is_journal(p) or reaches(p, checkout) for p in fed + fed_bound)):
            return True  # `Get-ChildItem X | Remove-Item`, `ls X | xargs rm`
        program, words = _bare(segment.launched_program), segment.words
        if program in DELETERS and any(  # `Remove-Item $f`
                is_journal(p) or reaches(p, checkout)
                for w in _operands(segment.launched, program, segment.dialect) +
                _ps_paths(segment.launched, segment.dialect)
                for paths in variables.get(_variable(w), ()) for p in paths):
            return True
        following = segments[k + 1] if k + 1 < len(segments) else None
        opens = following is not None and following.block
        piped = k > 0 and segments[k - 1].sep == "|"  # the stage a pipe feeds
        if not segment.block:
            in_block = False
        # A filter stage (Where-Object, grep, Select-String) passes on what the lister named - what it keeps is not
        # read
        lists = [_listed(segment, cwd, listed, root, checkout)]
        if len(words) == 1 and words[0].lower() in variables:
            lists.append(variables[words[0].lower()])
        item = bool(words) and words[0].lower().startswith(("$_", "$psitem"))  # `$p = $_.FullName`
        for n, (_, targets, adds) in enumerate(segment.aside):
            value = bool(targets) and n == len(segment.aside) - 1  # the words here are what the variables take
            prior = {t: variables.get(t, ([], [])) if adds else ([], []) for t in targets or ()}
            asides.append(_Aside((fed, fed_bound, placeholders, in_block, piped), prior, value and item))
        for first, added in lists:
            fed, fed_bound = fed + first, fed_bound + added
        if asides:
            asides[-1].take(lists, segment, program, piped, following)
            if segment.aside and not asides[-1].item:  # `$f = Get-ChildItem X`: its own pipe may name it already
                variables.update(asides[-1].held())
        for _ in range(min(segment.shut, len(asides))):
            over = asides.pop()
            fed, fed_bound, placeholders, in_block, piped = over.around
            if over.item:
                placeholders.update(over.prior)  # in place: the pipelines around it know the name too
            else:
                variables.update(over.held())
        # Only a pipe, or the script block it opens (every `;` or line inside it)
        # passes items on
        if segment.sep == "|" or (segment.sep in (";", "\n") and opens and (piped or in_block)):
            in_block = in_block or opens
        else:
            fed, fed_bound, placeholders, in_block = [], [], set(), False
        cwd = walker.leave(segment)  # `cd`, `cd -`, `pushd` / `popd`; `/d/` as `D:/`
    return False


# The delete of one folder by its full path, and nothing else in the command (_throwaway). The path is one the command's
# shell and the look read alike: a drive path on Windows (Git Bash's /c/ too, in bash alone and with no backslash in it),
# a path from the root elsewhere, of plain characters - no variable, glob, list, quote or `..`; blanks only between quotes,
# and in bash a backslash only there and only on Windows (elsewhere it is a character of a name).
_PART = r"[\w.+~%s-]*[\w+~-]"  # no part ends in a dot or a blank, so none is `.` or `..`
_PS_WORD = r"(?:[ \t]+-(?:recurse|force|confirm:\$false|erroraction[ \t]+silentlycontinue))*"


def _full_path(start, slash, blank=""):
    """The pattern of such a path: `start`, then names with `slash` between them, `blank` a character more in a name; one
    separator may end it."""
    part = _PART % blank
    return "%s%s(?:%s%s)*%s?" % (start, part, slash, part, slash)


def _word(quoted, bare):
    return r"""(?:'(?P<single>%s)'|"(?P<double>%s)"|(?P<bare>%s))""" % (quoted, quoted, bare)


def one_delete(windows):
    """{dialect: the pattern of the whole command} for that system's paths."""
    either = r"[/\\]"
    if windows:
        drive, bash_drive = r"[A-Za-z]:" + either, r"/[A-Za-z]/"
        bash = _word("(?:%s|%s)" % (_full_path(drive, either, " "), _full_path(bash_drive, "/", " ")),
                     _full_path("(?:[A-Za-z]:/|%s)" % bash_drive, "/"))
    else:
        drive, bash = either, _word(_full_path("/", "/", " "), _full_path("/", "/"))
    return {"bash": re.compile(r"rm[ \t]+(?:-rf|-fr|-r[ \t]+-f|-f[ \t]+-r)[ \t]+" + bash),
            "powershell": re.compile(
                pstable.DELETER + _PS_WORD + r"(?:[ \t]+-(?:literalpath|path))?[ \t]+" +
                _word(_full_path(drive, either, " "), _full_path(drive, either)) + _PS_WORD, re.IGNORECASE)}


ONE_DELETE = one_delete(pathgate.WINDOWS)
LOOK_SECONDS, LOOK_ENTRIES = 2.0, 5000  # the one look of _throwaway(): the hook has 10 s for everything


def _throwaway(command, dialect, root):
    """The one delete taken out of refuses_command()'s refusal of any repository: the command is ONE_DELETE of a plain
    `git init` folder (ownrepo.is_throwaway) in the temp folder that is neither the project nor `root`, nor around one of
    them, and holds no Journal folder and no Deskcheck settings. It must be seen whole within LOOK_SECONDS and
    LOOK_ENTRIES: False for whatever cannot be told, an error too."""
    end = time.monotonic() + LOOK_SECONDS
    try:
        match = ONE_DELETE[dialect].fullmatch(command.strip(" "))
        if not match:
            return False
        folder = _drive(match["single"] or match["double"] or match["bare"]).rstrip("/\\")
        temp = pathgate.temp_dir()
        if not pathgate.within(folder, temp) or pathgate.same(folder, temp) or any(
                kept and pathgate.within(kept, folder) for kept in (root, pathgate.project_dir())):
            return False
        settings = {name.lower() for name in (journal_config.PROJECT_FILE, journal_config.LOCAL_FILE)}

        def stops(name, path, is_folder):
            return name in settings or name == ".deskcheck" or (is_folder and is_journal(path + "/x.jsonl"))
        return not is_journal(folder + "/x.jsonl") and \
            ownrepo.is_throwaway(pathgate.check(folder), stops, LOOK_ENTRIES, end)
    except Exception:  # the refusal stands
        return False


def config_root(payload):
    """The checkout whose [journal] config the guard follows: the call's subject (the repo at or above its folder - the
    payload's cwd, else CLAUDE_PROJECT_DIR, else this process's - read through pathgate: its files only, no git runs
    there), else CLAUDE_PROJECT_DIR (None outside any). A Journal is guarded by the config of the checkout it is in,
    the project's own or not."""
    return calls.of(payload).subject_root or pathgate.project_dir()


def rule_root(payload):
    """The checkout the guard's rules anchor at (relative paths, the Journal folders listed, the branch's Journal):
    the call's subject, own or foreign - a command running in another repository is decided by that repository's
    Journals; with none (a folder in no repository, or one pathgate refuses), the project's checkout."""
    this = calls.of(payload)
    if this.subject_root:
        return this.subject_root
    own = ownrepo.project_checkout()
    return own.root if own is not None else (pathgate.project_dir() or "")


_repo_root = ownrepo.repo_root  # the tests' name


def decide(payload):
    if not fastpath.guard_may_act(payload):  # the same filter the fast path ran
        return None
    this = calls.of(payload)
    tool = this.tool
    command = this.command
    if tool in FILE_TOOLS:
        if is_run_record(this.file_path, this.folder):
            return _deny(RUNS_REASON)
        refuse = is_journal(this.file_path)
    elif tool in SHELL_TOOLS:
        # The Bash tool's cwd follows an earlier `cd`; relative paths start there. The root is the call's subject: the
        # repo that cwd is in, own or not (rule_root).
        root = _drive(rule_root(payload))
        unknown = []  # (repository, why): another repository whose files cannot say
        refuse = refuses_command(command, cwd=this.cwd,
                                 dialect=shell.dialect_of(tool), root=root,
                                 journal_dirty=lambda where, untracked=False, ignored=False:
                                 git_journal_dirty(root, where, untracked, ignored, unknown),
                                 project_dir=pathgate.project_dir())
        refuse = refuse and not _throwaway(command, shell.dialect_of(tool), root)
        if not refuse and borrows_owner(command, shell.dialect_of(tool), cwd=this.cwd):
            return _deny(OWNER_REASON)
        if not refuse and commit_skips_journal(
                command, cwd=this.cwd,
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
    return _deny(reason_for(command or this.file_path))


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
        segments = shell.split(command, dialect=dialect, statements=True)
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
        segments = shell.split(command, dialect=dialect, statements=True)
    except Exception:  # an unreadable command: the other rules decide
        return False
    part = "/".join((os.path.basename(os.path.dirname(HELPER)), os.path.basename(HELPER))).lower()
    here = _drive(cwd) if cwd else ""
    for segment in segments:
        argv = list(segment.words if segment.text else segment.argv)  # `$r = 'a' + (python cli.py ...)`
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
