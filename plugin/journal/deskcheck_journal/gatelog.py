"""The gate's own run log (`[journal] gate_log`), read for the Autonomy report and never written.

A project's gate appends one JSON object per run to the file: `v` 1, `head` (the full commit it tested), `dirty` (a
tracked file differed from it), `full` (every step was selected), `completed` (it reached its end) and `exit`. Other
fields are ignored, but for the steps under `steps` that were skipped or whose `notCovered` is set, which the report's
notes name.

Only a run that is full, completed and on a clean tree says anything about a commit; the last such run of the commit
decides, but for a later one of another commit with the same files. A later line that cannot be read, or a red run that
names no commit git can compare, may be such a one: UNKNOWN. Everything else - no log, a log that cannot be
read, no such run - is UNKNOWN with its reason, never a PASS.
Whether the code is still that commit's is asked of git, never of the Journal's Events (verdict()).
Contract: journal/README.md, "The gate's run log". Stdlib only.
"""
import json
import os
import re

from . import helper, ownrepo, pathgate  # stdlib only

LIMIT = 64 << 20  # a line is a few kB: a larger file is no run log
FORMAT = 1
PASS, FAIL, UNKNOWN = "PASS", "FAIL", "UNKNOWN"
NAMED = re.compile(r"[0-9a-f]{7,64}\Z")  # --head: a commit's hash, never a branch, which moves on
SHORT = 12
ALL_SUBMODULES = "--ignore-submodules=none"  # a submodule the project's settings hide from git's diffs is code too


def location(root, setting):
    """The file `[journal] gate_log` names for the checkout `root`, or None when the user has no %LOCALAPPDATA%: the one
    folder outside the project a log may be in (journal_config._log_file)."""
    rest = pathgate.below_local_appdata(setting)
    if rest is not None:
        return pathgate.in_local_appdata(rest)
    return os.path.join(str(root), *setting.replace("\\", "/").split("/"))


def parse(data):
    """([run], number of lines that are no run of this format) from the log's bytes, in the file's order; None keeps the
    place of such a line, a line cut by a writer that was killed, say."""
    runs, bad = [], 0
    for line in data.decode("utf-8-sig", "replace").split("\n"):
        if not line.strip():
            continue
        try:
            run = json.loads(line)
        except (ValueError, RecursionError):  # RecursionError: a line nested too deep
            run = None
        if not isinstance(run, dict) or run.get("v") != FORMAT:
            bad += 1
            run = None
        runs.append(run)
    return runs, bad


def counts(run):
    """The run says something about its commit: every step, to its end, on a clean tree, with an exit code. `dirty` null
    (git did not say) is not clean."""
    code = run.get("exit")
    return run.get("full") is True and run.get("completed") is True and run.get("dirty") is False \
        and isinstance(code, int) and not isinstance(code, bool)


def _not_covered(run):
    steps = run.get("steps")
    return [str(s.get("name")) for s in (steps if isinstance(steps, list) else [])
            if isinstance(s, dict) and (s.get("notCovered") or s.get("status") == "skipped")]


def judge(runs, head, same=lambda commit: False):
    """{"value", "reason", "left"} of the commit `head`: the last run of it that counts(), and what the lines after it
    change. `left`: the steps of the deciding run that were skipped or left something out.
    `same(commit)`: whether git shows that `commit` has the files of `head`, None when it does not tell."""
    short = head[:SHORT]
    mine = [r for r in runs if r is not None and r.get("head") == head]
    counted = [r for r in mine if counts(r)]
    if not counted:
        why = "only partial, stopped or uncommitted ones" if mine else "none"
        return {"value": UNKNOWN, "left": [],
                "reason": "the gate log has no full run of %s on a clean tree (%s)" % (short, why)}
    at = next(i for i, r in enumerate(runs) if r is counted[-1])
    return _last_on_the_files(runs[at], runs[at + 1:], short, same)


def _last_on_the_files(own, later, short, same):
    """The verdict of `own`, the last run of `short`, and the lines after it. The red runs, `own` among them, and the lines
    that cannot be read (None) are taken newest first: a red run on the same files is a FAIL that names its commit, one git
    cannot place and a line that cannot be read are UNKNOWN, unless a green run after it is shown to be on the same files or,
    for the red run, an older red one is a FAIL whatever it holds; a red run on other files is passed over. git is asked
    about a green run only when a line before it could decide."""
    was_green = own["exit"] == 0

    def place(run):
        head = run.get("head")
        return same(head) if isinstance(head, str) and helper.FULL_HASH.match(head) else None

    def unknown(run):
        if run is None:
            why = "a line of the gate log after the last run of %s cannot be read" % short
        elif isinstance(run.get("head"), str) and helper.FULL_HASH.match(run["head"]):
            why = "git does not tell whether %s has the files of %s, and a gate %s was red" \
                % (run["head"][:SHORT], short, "after the green one" if was_green else "before it")
        else:
            why = "a gate after the last run of %s names no commit by its full hash, and one was red" % short
        return {"value": UNKNOWN, "left": [], "reason": why}

    def passed(run, more=""):
        return {"value": PASS, "left": _not_covered(run), "reason": "gate PASS at %s%s" % (run["head"][:SHORT], more)}
    greens, doubt = [], None  # doubt: the answer of the newest red run git cannot place
    for run in reversed([own] + later):
        if run is not None and not counts(run):
            continue
        if run is not None and run["exit"] == 0:
            greens.append(run)
            continue
        found = True if run is own else None if run is None else place(run)
        if found is False:
            continue
        unplaced = None
        for green in greens:
            placed = place(green)
            if placed is True:
                return doubt or (passed(own) if was_green else passed(
                    green, ", later than the red run of %s and on the same files" % short))
            if placed is None:
                unplaced = unplaced or green
        if run is None or unplaced is not None:  # an unplaced green run may have lifted the red one
            return doubt or unknown(run if found is None else unplaced)
        if found is None:
            doubt = doubt or unknown(run)
            continue
        more = "" if run is own else ", later than the last run of %s and on the same files" % short
        return {"value": FAIL, "left": _not_covered(run),
                "reason": "gate FAIL at %s (exit %d)%s" % (run["head"][:SHORT], run["exit"], more)}
    return doubt or passed(own)


def _commit(root, name):
    found = ownrepo.git_out(root, "rev-parse", "--verify", "--quiet", "--end-of-options", name + "^{commit}")
    found = (found or "").strip()
    return found if helper.FULL_HASH.match(found) else None


def _outside(folder):
    """The pathspec of every file but the Journal's own folder (`folder`, repo-relative), which changes after each
    commit."""
    return ["--", ".", ":(exclude,literal)" + folder]


def _last_change(root, sha, folder):
    """(hash, time) of the last commit up to `sha` that changes a file outside the Journal's folder, or None."""
    words = (ownrepo.git_out(root, "log", "--no-show-signature", ALL_SUBMODULES, "-1", "--format=%H %cI", sha,
                             *_outside(folder)) or "").split()
    return tuple(words) if len(words) == 2 else None


def _holds(root, sha, journal):
    """The lines of the Journal the commit `sha` holds; none when git finds none."""
    text = ownrepo.git_out(root, "cat-file", "blob", "%s:%s" % (sha, journal)) or ""
    return [w.rstrip("\r") for w in text.split("\n") if w.strip()]


def _differing(root, one, other, folder):
    """The files outside the Journal's folder that differ between two commits, None when git does not tell."""
    names = ownrepo.git_out(root, "diff-tree", "-r", ALL_SUBMODULES, "--name-only", "-z", one, other, *_outside(folder))
    return None if names is None else [n for n in names.split("\0") if n]


def _moved(root, sha, tip, folder):
    """Why the commit `sha` does not have the files of the branch's tip and of the disk, or None when git shows that it
    does: nothing outside the Journal's folder differs between the two commits, and no tracked file is changed."""
    short = sha[:SHORT]
    names = _differing(root, sha, tip, folder)
    if names is None:
        return "git does not tell whether %s has the files of the tip %s" % (short, tip[:SHORT])
    if names:
        return "%s differs between %s and the tip %s" % (names[0], short, tip[:SHORT])
    names = ownrepo.git_out(root, "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=no",
                            "--ignore-submodules=untracked", *_outside(folder))
    if names is None:
        return "git does not tell whether the working tree is %s" % short
    return "%s is changed and not committed" % names.split("\0")[0][3:] if names else None


def not_own(branch):
    """Why a Journal read outside the checkout `branch` is checked out in decides nothing."""
    return "this is not the checkout of %s: the Journal read here is a copy and may end before a later record" % branch


def verdict(root, setting, branch, journal, folder, lines, own, head=None):
    """judge()'s answer for a branch's Journal (`journal`: its repo-relative name in `folder`, `lines`: what it holds
    now), plus `bad`, the unreadable lines of the log. The commit is `head` when the caller names one by its hash, else
    the branch's tip. `own`: `root` is the checkout the branch is checked out in; anywhere else the Journal is a copy,
    and the answer is UNKNOWN. The commit must have the tip's files and hold this Journal, and the Journal read must
    begin with what both hold; anything git does not show is UNKNOWN.

    `setting` None: the project names no gate log (`log` false). Only the placing above is done, and `placed` is true
    when git showed all of it: the report's final build then stands in the gate's place.

    For the records the report judges beside it: `changed`, (hash, time) of the last commit that changes the code, and
    `whole`, true when the Journal read goes on after what the tip holds - only such a read shows that a record is
    missing. An answer without `whole` is not whole."""
    seen = {"log": setting is not None}

    def unknown(reason, bad=0):
        return dict(seen, value=UNKNOWN, reason=reason, left=[], bad=bad)
    if not own:
        return unknown(not_own(branch))
    if head is not None and not NAMED.match(head):
        return unknown("--head takes the hash of the gated commit, not '%s'" % head[:40])
    tip = _commit(root, "refs/heads/%s" % branch)
    if tip is None:
        return unknown("git finds no commit of the branch")
    sha = tip if head is None else _commit(root, head)
    if sha is None:
        return unknown("git finds no commit %s here" % head[:SHORT])
    read = [w.rstrip("\r") for w in lines if w.strip()]
    for one in dict.fromkeys((sha, tip)):
        held = _holds(root, one, journal)
        if not held:
            return unknown("git finds no Journal of this branch in %s" % one[:SHORT])
        if read[:len(held)] != held:
            return unknown("the Journal read does not begin with what %s holds" % one[:SHORT])
    changed = _last_change(root, tip, folder)
    if changed is None:
        return unknown("git does not tell the last change of the code")
    seen["changed"] = changed
    seen["whole"] = len(read) > len(held)  # the tip's copy, the last one compared
    moved = _moved(root, sha, tip, folder)
    if moved:
        return unknown(moved)
    if setting is None:
        return dict(unknown("the project names no gate log"), placed=True)
    where = location(root, setting)
    if where is None:
        return unknown("the gate log cannot be found: no %s" % pathgate.LOCAL_APPDATA)
    try:
        runs, bad = parse(pathgate.read_bytes(where, LIMIT))
    except FileNotFoundError:
        return unknown("there is no gate log on this machine")
    except (OSError, ValueError):  # a path the gate refuses, a file held or over the limit
        return unknown("the gate log cannot be read")
    asked = {}

    def same(commit):
        if commit not in asked:
            names = _differing(root, sha, commit, folder)
            asked[commit] = None if names is None else not names
        return asked[commit]
    found = judge(runs, sha, same)
    if found["value"] == UNKNOWN and head is None and not any(r and r.get("head") == sha and counts(r) for r in runs):
        found["reason"] += "; a gated commit with the tip's files can be named with --head"
    return dict(seen, **found, bad=bad)


def unread():
    """The answer where the project's settings cannot be read: whether it names a gate log is not known, so neither the
    log nor the final build is judged."""
    return {"value": UNKNOWN, "left": [], "bad": 0,
            "reason": "the project's [journal] settings cannot be read, so its gate is not known"}


def refused():
    """The answer where the project sets `gate_log` and its value cannot be used: the final build does not take the
    gate's place, or a red gate would be hidden by a spelling mistake."""
    return {"value": UNKNOWN, "left": [], "bad": 0,
            "reason": "[journal] gate_log is set and cannot be used: it must name a file inside the project or below %s/"
                      % pathgate.LOCAL_APPDATA}
