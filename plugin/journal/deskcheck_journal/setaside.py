"""`cli.py set-aside`: the leftover Events of a landed branch are copied to <shadow folder>/kept/, then the worktree's
Journal file goes back to its commit and the branch's backup copies go (README, "After a branch landed"). Everything is
checked before the first write, and nothing is removed before its copy was read back."""
import contextlib
import hashlib
import json
import os
from datetime import datetime

from . import helper, ownrepo

KEPT = "kept"  # below the shadow folder: the guard protects the .jsonl files of the shadow folder itself only
GIT_SECONDS = 60


def _git(root, *args):
    """git's stdout as bytes in the own checkout `root`, or None when it fails or cannot start."""
    return ownrepo.git_bytes(root, *args, timeout=GIT_SECONDS, base=root)


def _text(data):
    return (data or b"").decode("utf-8", "replace").strip()


def _refuse(code, message, **details):
    return helper.TelemetryError(code, message, details)


def _failed(what, exc=None):
    details = {"os_error": exc.strerror or str(exc)} if exc is not None else {}
    return _refuse("journal.write_failed", what, **details)


def _same_branch(one, other):
    """Upper and lower case do not count: on Windows git writes a branch's name into HEAD as it was typed."""
    return one.lower() == other.lower()


def _checked_out(root, branch):
    """The worktrees of the repository that have `branch` checked out."""
    listed = _git(root, "worktree", "list", "--porcelain")
    if listed is None:
        raise _refuse("journal.unreadable", "git cannot list the worktrees")
    found, folder = [], None
    for line in _text(listed).splitlines():
        if line.startswith("worktree "):
            folder = line[len("worktree "):]
        elif line.startswith("branch ") and _same_branch(line[len("branch "):], "refs/heads/" + branch):
            found.append(folder)
    return found


def _tip(root, branch):
    """The commit of the local branch, or None when there is none; a git that fails is no deleted branch."""
    listed = _git(root, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads")
    if listed is None:
        raise _refuse("journal.unreadable", "git cannot say whether branch %s exists" % branch)
    tips = {name[len("refs/heads/"):]: sha for sha, _, name in
            (line.partition(" ") for line in _text(listed).splitlines())}
    if branch not in tips:
        for name in tips:
            if _same_branch(name, branch):
                raise _refuse("journal.usage", "the branch is spelled %s" % name)
    return tips.get(branch)


def _landed_ref(root):
    ref = helper.landing_ref(root)
    if ref is None:
        raise _refuse("journal.not_landed", "there is no branch %s here or on origin: set [journal] default_branch"
                      % helper.default_branch(root))
    return ref


def _held(root, commit, rel):
    """The Journal as `commit` holds it, or None when it holds none; a git that fails is no missing Journal."""
    listed = _git(root, "--literal-pathspecs", "ls-tree", "--name-only", commit, "--", rel)
    data = _git(root, "show", "%s:%s" % (commit, rel)) if listed else listed
    if data is None:
        raise _refuse("journal.unreadable", "git cannot read the Journal in %s" % commit, path=rel)
    return helper.plain(data) or None


def _on_remotes(root, branch):
    """The remote-tracking refs of `branch`, as the last fetch left them."""
    listed = _git(root, "for-each-ref", "--format=%(refname:lstrip=3) %(refname)", "refs/remotes")
    if listed is None:
        raise _refuse("journal.unreadable", "git cannot say whether a remote has branch %s" % branch)
    return [ref for name, _, ref in (line.partition(" ") for line in _text(listed).splitlines())
            if _same_branch(name, branch)]


def _proof(root, rel, branch, tip, head, onto):
    """What lets the branch at `tip` go; raises journal.not_landed on evidence against its landing in `onto`, never on
    missing evidence: a Journal is optional. Only the Journal is looked at: whether the code landed is the question of
    who deletes the branch."""
    if tip != head:
        raise _refuse("journal.not_landed", "branch %s is not at --head: it has other commits" % branch, tip=tip)
    if _git(root, "merge-base", "--is-ancestor", head, onto) is not None:
        return "--head is an ancestor of %s" % onto
    reviewed = _held(root, head, rel)
    if reviewed is None:
        return "--head holds no Journal: there is nothing to compare with %s" % onto
    if not (_held(root, onto, rel) or b"").startswith(reviewed):
        raise _refuse("journal.not_landed", "%s does not hold every Event of the Journal in --head (git fetch first)"
                      % onto, path=rel)
    return "the Journal of --head is in %s" % onto


def _proof_of_gone(root, rel, branch, contents, onto):
    """The same for a branch that is gone here: every leftover continues its Journal in `onto` or is an earlier state of
    it; without one there, no remote has the branch, so nobody goes on with it."""
    landed = _held(root, onto, rel)
    if landed is None:
        refs = _on_remotes(root, branch)
        if refs:
            raise _refuse("journal.not_landed", "the branch is gone here only, and %s holds no Journal of it: a remote "
                          "still has it (git fetch --prune first)" % onto, refs=refs)
        return "the branch is gone here and on every remote"
    for data in map(helper.plain, contents):
        if not (data.startswith(landed) or landed.startswith(data)):
            raise _refuse("journal.not_landed", "the branch is gone and a leftover does not continue its Journal in %s"
                          % onto, path=rel)
    return "the branch is gone and its Journal is in %s" % onto


def _read(path):
    """The file's bytes, or None when there is none."""
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _refuse("journal.unreadable", "%s cannot be read" % path.name, os_error=exc.strerror or str(exc)) from None


def _status(journal):
    """git's status line of the worktree's Journal file, b"" for one that is as HEAD holds it."""
    line = _git(journal.root, "--literal-pathspecs", "status", "--porcelain", "--ignored", "--untracked-files=all",
                "--", journal.rel)
    if line is None:
        raise _refuse("journal.unreadable", "git cannot say whether the Journal is changed", path=journal.rel)
    return line


def _leftovers(journal):
    """({backup copy: its bytes}, git's status line of the worktree's file, the file's bytes, its staged bytes): None for
    what is not there or, in the worktree, is as HEAD holds it."""
    copies = {path: _read(path) for path in (journal.shadow,) + journal.legacy}
    copies = {path: data for path, data in copies.items() if data is not None}
    status = _status(journal)
    if not status:
        return copies, status, None, None
    staged = None
    if status[:2] in (b"M ", b"MM", b"MD", b"MT", b"A ", b"AM", b"AD", b"AT"):  # a conflict has no staged state
        staged = _git(journal.root, "show", ":" + journal.rel)
        if staged is None:
            raise _refuse("journal.unreadable", "git cannot read the staged state of the Journal", path=journal.rel)
    return copies, status, _read(journal.path), staged


def _check_branch(branch, contents, gone):
    """a/b and a__b share a file name: a first Event that names another branch is another branch's Journal. Of a branch
    that is gone it also gives the spelling: Windows finds the backup copy by any, git the landed Journal by one."""
    for data in contents:
        try:
            first = json.loads(helper.plain(data).split(b"\n", 1)[0])
        except ValueError:
            continue
        named = first.get("branch") if isinstance(first, dict) and first.get("type") == "feature-start" else None
        if named is not None and not _same_branch(str(named), branch):
            raise _refuse("journal.other_branch", "the leftover is the Journal of branch %s" % named)
        if gone and named not in (None, branch):
            raise _refuse("journal.usage", "the branch is spelled %s" % named)


def _to_keep(contents):
    """Each content once, without those another one begins with."""
    found = []
    for data in sorted(set(contents), key=len, reverse=True):
        if data and not any(other.startswith(data) for other in found):
            found.append(data)
    return found


def _keep(journal, data):
    """One copy under a free name in <shadow folder>/kept/, read back; -> its path."""
    folder = journal.shadow.parent / KEPT
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for n in range(1000):
            path = folder / ("%s.%s%s.jsonl" % (journal.shadow.stem, stamp, "-%d" % n if n else ""))
            try:
                fh = open(path, "xb")
            except FileExistsError:
                continue
            whole = False
            try:
                with fh:
                    fh.write(data)
                    fh.flush()
                    os.fsync(fh.fileno())
                written = path.read_bytes()
                whole = written == data
            finally:
                if not whole:  # a cut file under a copy's name would pass for a copy
                    with contextlib.suppress(OSError):
                        path.unlink()
            if not whole:
                raise _failed("the copy %s does not hold what was written; nothing was removed" % path.name)
            return path
    except OSError as exc:
        raise _failed("the copy cannot be written; nothing was removed", exc) from None
    raise _failed("no free name for the copy; nothing was removed")


def _put_back(journal):
    """The worktree's Journal file as HEAD holds it, staged state included; one git does not know is deleted."""
    if _status(journal)[:2] in (b"??", b"!!"):
        try:
            journal.path.unlink()
        except OSError as exc:
            raise _failed("the untracked Journal cannot be deleted; its copy is kept", exc) from None
        return
    held = _git(journal.root, "--literal-pathspecs", "ls-tree", "--name-only", "HEAD", "--", journal.rel)
    if held is None:
        raise _failed("git cannot say whether HEAD holds the Journal; its copy is kept")
    if not held:  # added, or in conflict: git restore leaves a conflict on a file its source does not hold
        if _git(journal.root, "--literal-pathspecs", "rm", "-q", "-f", "--", journal.rel) is None:
            raise _failed("git rm of the added Journal failed; its copy is kept")
    elif _git(journal.root, "--literal-pathspecs", "restore", "--source=HEAD", "--staged", "--worktree", "--",
              journal.rel) is None:
        raise _failed("git restore of the Journal failed; its copy is kept")


def _remove(path):
    try:
        path.unlink()
    except OSError as exc:
        raise _failed("the backup copy cannot be deleted; its copy is kept", exc) from None


def _nothing(root, rel, branch, tip):
    """The answer when nothing is left over: a branch nobody recorded, or a second call. It needs no proof."""
    ref = None if tip else helper.landing_ref(root)
    known = tip or (ref and _held(root, ref, rel))
    return {"branch": branch, "proof": None, "restored": False, "removed": 0, "kept": [],
            "note": None if known else "no branch here and no landed Journal has this name: if you expected a "
                                          "leftover, check the name"}


def set_aside(branch, head=None, worktree=None):
    """-> {"branch", "proof", "kept": [{"path", "sha256"}], "restored", "removed", "note"}, `proof` None when nothing is
    left over, `note` None or what to check; raises TelemetryError, with the copies already made in its details."""
    if not branch:
        raise _refuse("journal.usage", "set-aside needs --branch")
    if head is not None and not helper.FULL_HASH.match(head):
        raise _refuse("journal.usage", "--head takes a commit's full SHA")
    root = helper.branch_and_root(worktree)[1]
    if root and _git(root, "check-ref-format", "refs/heads/" + branch) is None:  # before the name becomes a path
        raise _refuse("journal.usage", "%r is no branch name" % branch)
    journal = helper.Journal(worktree, branch)
    if journal.root is None or journal.path is None or journal.shadow is None:
        raise _refuse("journal.recording_off", "no Journal folder is known here",
                      reason=journal.blocked_reason() or "no_config", branch=branch)
    used = _checked_out(root, branch)
    if used:
        raise _refuse("journal.branch_in_use", "branch %s is checked out: leave it first (git switch --detach)" % branch,
                      worktrees=used)
    tip = _tip(root, branch)
    if tip and not head:
        raise _refuse("journal.usage", "branch %s exists: name its reviewed commit with --head" % branch)
    if not any(_leftovers(journal)):
        return _nothing(root, journal.rel, branch, tip)
    onto = _landed_ref(root)
    proof = _proof(root, journal.rel, branch, tip, head, onto) if tip else None
    with journal.lock():
        found = _leftovers(journal)
        copies, status, file, staged = found
        contents = [data for data in list(copies.values()) + [file, staged] if data is not None]
        _check_branch(branch, contents, gone=not tip)
        proof = proof or _proof_of_gone(root, journal.rel, branch, contents, onto)
        kept = []
        try:
            for data in _to_keep(contents):
                kept.append((_keep(journal, data), data))
            if _leftovers(journal) != found:
                raise _failed("the Journal changed while it was copied; nothing was removed, run it again")
            if status:
                _put_back(journal)
            for path in copies:
                _remove(path)
        except helper.TelemetryError as exc:
            exc.details["kept"] = [str(path) for path, _ in kept]
            raise
    return {"branch": branch, "proof": proof, "restored": bool(status), "removed": len(copies), "note": None,
            "kept": [{"path": str(path), "sha256": hashlib.sha256(data).hexdigest()} for path, data in kept]}
