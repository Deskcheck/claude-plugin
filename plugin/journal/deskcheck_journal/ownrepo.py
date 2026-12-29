"""The project's own repository, and the one way the hooks start a process.

"Own" is decided from the owning side, never from the candidate's own files: the project's checkout is the repository
at or above CLAUDE_PROJECT_DIR, and its git common dir is read from the project's own `.git`. A candidate checkout is
own when it is that checkout; or when its `.git` IS the common dir (the main worktree of a project kept in a linked
worktree); or when its `.git` file names `<common>/worktrees/<id>` - `id` one plain name - AND
`<common>/worktrees/<id>/gitdir`, a file of the common dir, names the candidate's `.git` back (absolute, or relative
to that folder). A folder whose `.git` names a git dir of its own making (`gitdir: evil`, evil/commondir naming the
project's), a repository nested in the project, one the session `cd`-ed into, one a command names: none is own, and
git never runs there - its config (core.fsmonitor, a filter, a config.worktree) would run as the developer. Paths of two
spellings (git writes the long, resolved form; the session may name the folder through a junction or by its 8.3 name)
are compared only by pathgate.same(): the same text, or the same folder by lstat identity. A folder reached through a
link that is not part of the project's own spelling is in no own checkout (the gate refuses the link). Without
CLAUDE_PROJECT_DIR (a hook or the helper run by hand) the checkout asked about - or the `base` a caller names - stands
for the project (the helper's command line anchors the folder it names, pathgate.anchor; this process's folder is a
root of the gate's table then).

git_files() is the one reader of a checkout's `.git` and its git dir's `commondir`, for every caller (gitfiles too),
parameterised by how a path it reads from them is admitted: pathgate.check for a repository that may be another's,
pathgate.form for the project's own.

This module is the hooks' one process launcher (subprocess is imported only when a process starts; git is git.exe in
the first absolute PATH entry that holds one, found once - never a git in the folder the process runs in, and never a
.bat, .cmd or .com):
    git()          git in an own checkout, its git dir and work tree named (git finds no other repository on its
                   way) and core.fsmonitor off
    run_config()   the Deskcheck runner's `config --resolved --json`, with an own checkout as its folder only
    plugin_git()   git in the plugin's marketplace checkout that Claude Code's own known_marketplaces.json names (the
                   user's Claude Code folder, never a payload): the stale-copy line's two tree ids

Every file is read through pathgate. Stdlib only."""
import os
import re

from . import pathgate

GIT_LIMIT = 64 << 10  # a .git file, a commondir or gitdir file, HEAD
_PLAIN_ID = re.compile(r'^[^\\/:*?"<>|\x00-\x1f]+$')


class Own:
    """An own checkout: its root, its git dir (where HEAD is) and the git common dir all worktrees share."""
    __slots__ = ("root", "gitdir", "common")

    def __init__(self, root, gitdir, common):
        self.root, self.gitdir, self.common = root, gitdir, common

    def __repr__(self):
        return "Own(%r, %r, %r)" % (self.root, self.gitdir, self.common)


def project():
    """CLAUDE_PROJECT_DIR, or None (pathgate.project_dir)."""
    return pathgate.project_dir()


DOT_GIT = ".git"  # a checkout is a folder that holds one (a worktree's is a file): the one copy of the rule


def is_checkout(folder):
    """`folder` itself holds a `.git` (a folder, or a worktree's file), asked through pathgate."""
    return bool(folder) and pathgate.exists(os.path.join(folder, DOT_GIT))


def repo_root(folder):
    """The nearest folder at or above `folder` that is a checkout (is_checkout), read through pathgate; None when there
    is none, or `folder` is not a plain local path."""
    if not folder:
        return None
    return pathgate.nearest(folder, DOT_GIT)


class NoGitDir(ValueError):
    """A `.git` file that names no git dir, or a `.git` folder that names another common dir."""


def git_files(checkout, admit, limit=GIT_LIMIT):
    """(the `.git` path, the git dir, the common git dir, True for a `.git` folder) of `checkout`, from its `.git`
    and its git dir's `commondir`, each file read through pathgate; `admit(path)` takes each path read from them
    (pathgate.check, pathgate.form) and returns it, or raises. Raises OSError (pathgate.Refused, pathgate.TooLarge,
    FileNotFoundError for no `.git`), NoGitDir for a `.git` file that names none and for a `.git` folder that holds a
    commondir: git follows it there too, to another repository's config and refs, and git itself never writes one. A
    reader of any repository's files: it never decides what is own (checkout() does, from the owning side)."""
    dot = os.path.join(checkout, DOT_GIT)
    if pathgate.isdir(dot):
        try:
            pathgate.lstat(os.path.join(dot, "commondir"))  # a link counts, and what cannot be asked for is not missing
        except FileNotFoundError:
            return dot, dot, dot, True
        raise NoGitDir("its .git folder holds a commondir")
    text = pathgate.read_text(dot, limit).strip()
    if not text.startswith("gitdir:"):
        raise NoGitDir("its .git file names no git dir")
    gitdir = text[len("gitdir:"):].strip()
    gitdir = admit(os.path.normpath(gitdir if os.path.isabs(gitdir) else os.path.join(checkout, gitdir)))
    try:
        common = pathgate.read_text(os.path.join(gitdir, "commondir"), limit).strip()
    except (FileNotFoundError, NotADirectoryError):
        return dot, gitdir, gitdir, False
    return dot, gitdir, admit(os.path.normpath(common if os.path.isabs(common) else os.path.join(gitdir, common))), \
        False


def index_path(gitdir):
    """The index file of a git dir (a linked worktree's git dir holds its own): this module's one spelling of it."""
    return os.path.join(gitdir, "index")


# What `git init`, `git add` and `git commit` leave right in a `.git` folder. A clone's names (packed-refs, FETCH_HEAD),
# `worktrees`, `modules` and the Journal's shadow folder under any name are not among them.
PLAIN_GIT = frozenset(("head", "config", "description", "hooks", "info", "objects", "refs", "logs", "index", "branches",
                       "commit_editmsg", "orig_head"))


def is_throwaway(folder, stops, limit, end):
    """True only for a plain `git init` folder seen whole: in no other checkout, its `.git` a folder with a HEAD file and
    PLAIN_GIT's names alone, and nowhere in it a `.jsonl` file, a second repository (`.git`, inside its own git folder
    too, or a HEAD outside that one), or an entry `stops(name, path, is it a folder)` names. pathgate.entries' `limit`
    (for the whole look) and `end` hold. Raises OSError / ValueError for what cannot be read, is a link, or is too large."""
    if not git_files(folder, pathgate.check)[3] or repo_root(os.path.dirname(folder)):
        return False
    todo, has_head = [(folder, "root")], False
    while todo:
        here, kind = todo.pop()
        found = pathgate.entries(here, limit, end)
        limit -= len(found)
        for name, path, is_folder in found:
            low, inner = name.lower(), kind if kind == "git" else "tree"
            if low.endswith(".jsonl") or stops(low, path, is_folder):
                return False
            if kind == "root" and low == DOT_GIT:
                inner = "git top"
            elif kind == "git top":
                if low not in PLAIN_GIT:
                    return False
                has_head, inner = has_head or (low == "head" and not is_folder), "git"
            elif low == DOT_GIT or (low == "head" and kind != "git"):
                return False
            if is_folder:
                todo.append((path, inner))
    return has_head


def git_dirs(checkout):
    """(git dir, common git dir) as the checkout's own files claim them, each through pathgate.check; None when they
    cannot be read or lead out of plain local paths."""
    try:
        return git_files(checkout, pathgate.check)[1:3]
    except (OSError, ValueError):
        return None


def _entry(root):
    """The Own entry of `root`, from its own files: the stand-in for the project (its .git, its commondir)."""
    try:
        _dot, gitdir, common, _folder = git_files(root, pathgate.form)
    except (OSError, ValueError):
        return None
    return Own(root, gitdir, common)


_PROJECT = {}  # CLAUDE_PROJECT_DIR -> its Own entry, once found


def project_checkout():
    """The Own entry of CLAUDE_PROJECT_DIR's checkout, or None (no variable, no checkout there)."""
    proj = project()
    if not proj:
        return None
    if proj in _PROJECT:
        return _PROJECT[proj]
    root = repo_root(proj)
    entry = _entry(root) if root else None
    if entry is not None:
        _PROJECT[proj] = entry
    return entry


def forget():
    """Read the project's checkout again (a test that made it after a first call)."""
    _PROJECT.clear()


def checkout(candidate, base=None):
    """The Own entry of `candidate` (a checkout's root) when it is own - the project's checkout, or another worktree
    of its repository, decided from the owning side (the module's docstring) - else None. `base`: the checkout that
    stands for the project when CLAUDE_PROJECT_DIR is not set (else `candidate` itself does). Paths of the candidate
    and of the project's files are compared by pathgate.same() only: they may be two spellings of one folder."""
    if not candidate:
        return None
    try:
        candidate = pathgate.check(candidate)
    except OSError:
        return None
    if project():
        mine = project_checkout()
    else:
        stand_in = repo_root(base) if base else candidate
        mine = _entry(stand_in) if stand_in else None
    if mine is None:
        return None
    if pathgate.same(candidate, mine.root):
        return mine
    try:
        dot, gitdir, _common, folder = git_files(candidate, pathgate.check)
    except (OSError, ValueError):
        return None
    if folder:  # a .git folder: own only as the common dir itself (the main worktree)
        return Own(candidate, dot, dot) if pathgate.same(dot, mine.common) else None
    registered = os.path.join(mine.common, "worktrees")
    name = os.path.basename(gitdir)
    if name in (".", "..") or not _PLAIN_ID.match(name) or name.endswith((".", " ")) or \
            not pathgate.same(os.path.dirname(gitdir), registered):
        return None
    folder = os.path.join(registered, name)  # the project's spelling
    try:
        back = pathgate.read_text(os.path.join(folder, "gitdir"), GIT_LIMIT).strip()
    except (OSError, ValueError):
        return None
    back = os.path.normpath(back if os.path.isabs(back) else os.path.join(folder, back))
    if os.path.basename(back).lower() != DOT_GIT or not pathgate.same(os.path.dirname(back), candidate):
        return None
    return Own(candidate, folder, mine.common)


def is_own(candidate, base=None):
    """True when `candidate` (a checkout's root) is own (checkout())."""
    return checkout(candidate, base) is not None


def head(own):
    """The text of the own checkout's HEAD file, or None."""
    return head_of(own.gitdir)


def head_of(gitdir):
    """The text of the HEAD file in the git dir `gitdir`, or None."""
    try:
        return pathgate.read_text(os.path.join(gitdir, "HEAD"), GIT_LIMIT).strip()
    except (OSError, ValueError):
        return None


HEAD_REF = "ref: refs/heads/"


def head_branch(head):
    """The branch a HEAD file's text names (`ref: refs/heads/<branch>`), or None: a detached HEAD, a reftable's
    placeholder (`refs/heads/.invalid`), no text. The one copy of the rule."""
    if not head or not head.startswith(HEAD_REF) or len(head) <= len(HEAD_REF) or head == HEAD_REF + ".invalid":
        return None
    return head[len(HEAD_REF):]


def git(where, *args, timeout=10, base=None):
    """git `args` in the own checkout `where` (a checkout's root, or its Own entry), its git dir and work tree named,
    core.fsmonitor off: the completed process. Raises PermissionError for a checkout that is not own (no process
    starts), OSError / subprocess.SubprocessError as subprocess.run does."""
    own = where if isinstance(where, Own) else checkout(where, base)
    if own is None:
        raise PermissionError("git runs only in the project's own repository: %s" % where)
    import subprocess
    return subprocess.run([git_program(), "-c", "core.fsmonitor=false", "--git-dir=" + own.gitdir,
                           "--work-tree=" + own.root] + list(args), cwd=own.root, capture_output=True, timeout=timeout)


_GIT = []  # the git program, found on PATH once


def git_program():
    """git's absolute path, found once by walking PATH by hand: only entries that are absolute plain local paths
    (pathgate.form; an empty, '.' or relative entry is skipped, so never the folder a process runs in), and only
    git.exe there (off Windows `git`, executable) - never a .bat, .cmd or .com of PATHEXT, which shutil.which takes and
    which Windows would run through cmd. FileNotFoundError when there is none."""
    if not _GIT:
        name = "git.exe" if pathgate.WINDOWS else "git"
        for entry in os.environ.get("PATH", "").split(os.pathsep):
            entry = entry.strip().strip('"')
            if not entry or not os.path.isabs(entry):
                continue
            try:
                folder = pathgate.form(entry)
            except OSError:
                continue
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate) and (pathgate.WINDOWS or os.access(candidate, os.X_OK)):
                _GIT.append(candidate)
                break
        else:
            raise FileNotFoundError("git is not on PATH")
    return _GIT[0]


def git_bytes(where, *args, timeout=10, base=None):
    """git's stdout as it is in the own checkout `where` (git()), or None when it fails, cannot start or the checkout is
    not own."""
    import subprocess
    try:
        proc = git(where, *args, timeout=timeout, base=base)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def git_out(where, *args, timeout=10, base=None):
    """git_bytes() as text (UTF-8, errors replaced), or None."""
    out = git_bytes(where, *args, timeout=timeout, base=base)
    return None if out is None else out.decode("utf-8", "replace")


def is_project_folder(root):
    """The runner may be started in `root`: the project's folder (CLAUDE_PROJECT_DIR) or an own checkout; without
    CLAUDE_PROJECT_DIR the folder asked about stands for the project (a hook or the helper run by hand). The runner is
    no git: the project's folder needs no checkout."""
    if not project():
        return True
    if pathgate.same(root, project()):
        return True
    return checkout(repo_root(root) or root) is not None


def run_config(runner, root, arguments, timeout):
    """The Deskcheck runner `runner` started with `arguments` in the own checkout `root` (stdin and stderr null, no
    window, its stdout to a temporary file - not a pipe, which a descendant of a killed runner would hold open): (its
    exit code, its stdout bytes); (None, b"") when it did not end in `timeout` seconds (it is killed). Raises
    PermissionError for a root that is not own (no process starts), OSError / ValueError as Popen does."""
    try:
        root = pathgate.check(root)
    except OSError:
        raise PermissionError("the runner runs only in the project's own folder: %s" % root) from None
    if not is_project_folder(root):
        raise PermissionError("the runner runs only in the project's own folder: %s" % root)
    import subprocess
    import tempfile
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen([runner] + list(arguments), cwd=root, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            return None, b""
        out.seek(0)
        return proc.returncode, out.read()


def plugin_git(location, *args, timeout=10):
    """git's stdout in the plugin's marketplace checkout `location` (a folder Claude Code's known_marketplaces.json
    names), or None: `location` itself must hold a `.git` folder (no walk up, no gitdir file to follow);
    git dir and work tree named, core.fsmonitor off, run from `location`."""
    dot = os.path.join(location, DOT_GIT)  # in `location` itself: no walk up to a repository above it
    if not pathgate.isdir(dot):
        return None
    root = location
    import subprocess
    try:
        proc = subprocess.run([git_program(), "-c", "core.fsmonitor=false", "--git-dir=" + dot, "--work-tree=" + root]
                              + list(args), cwd=pathgate.check(location), capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.decode("ascii", "replace") if proc.returncode == 0 else None
