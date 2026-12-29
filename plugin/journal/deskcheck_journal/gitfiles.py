"""Whether another repository's Journal has changes git has not committed, read from git's files alone.

The guard runs before the permission decision, so it runs no git in a repository other than this checkout's own: that
repository's config could make git run a command as the developer (core.fsmonitor, a hook, a clean filter) or read a
file on another machine (include.path, an alternates file). `journal_dirty` answers the question the guard asks git
in its own repository,

    git status --porcelain --untracked-files=normal [--ignored] -- :/<dir>/*.jsonl ...

from the files: no process is started, and no path pathgate refuses (another machine, a device, a link) is opened. It reads

- the checkout's `.git` (a folder, or a file naming the git dir; a linked worktree's `commondir`),
- the repository's config, for core.ignorecase, core.excludesFile, core.sparseCheckout, core.worktree and the format
  extensions only; include.path and includeIf are never followed; with extensions.worktreeConfig the checkout's own
  config.worktree after it, for the same core keys. That file lies in the git dir, beside what is read anyway: who can
  write it can write the repository's config,
- the index (versions 2, 3 and 4),
- HEAD's commit and tree, down to each Journal folder: refs (loose and packed-refs) and objects (loose, and packs
  through their .idx version 2, offset and ref deltas),
- the ignore rules a candidate file meets, only when a .jsonl file is not in the index: the .gitignore files from the
  checkout's root down to it, the git dir's info/exclude and core.excludesFile (the repository's, else the user's
  global config: $GIT_CONFIG_GLOBAL, else $XDG_CONFIG_HOME/git/config or ~/.config/git/config and ~/.gitconfig;
  its default ~/.config/git/ignore).

"Nothing changed" is a proof: it is said only when every file and setting git takes for the answer was read and
understood, git would list nothing, and a rollback writes over no Journal line. Where that is not so the answer is a
change or Unreadable, also where git would list nothing: a tracked Journal that differs on disk though the index marks it
assume-unchanged (git status hides it, git reset --hard writes over it), an ignore rule behind a file or a setting that
was not read (an include, GIT_CONFIG_COUNT), an ignore rule with a `**` right after text (`name**/`) where the versions
of git read it to different answers, a `.git` inside a Journal folder, a variable that points git at another
repository or index. Not covered: the system config, which is not read; any other rule another git version reads
differently; what the lines on a tracked file below leave out; and a rollback to another commit that tracks a Journal
ignored here, which git writes over (git status does not list an ignored file either).

A repository it cannot read to an answer raises Unreadable, which names why: a sha256 or reftable repository, a split
or sparse index, an alternates file, replace refs, a missing object, a delta loop, a truncated or corrupt file, a path
on another machine. The guard then asks instead of deciding.

A tracked file counts as unchanged when its size and mtime match the index (and the index was written after it), or
when its content, as is or with CRLF turned into LF (an autocrlf checkout), hashes to the index's blob. A mode change
alone is not seen.

Stdlib only, Python 3.11; the guard imports it only for a folder outside this checkout's repository.
"""
import hashlib
import os
import re
import stat
import struct
import zlib

from . import ownrepo, pathgate  # stdlib only

MAX_FILE = 256 << 20  # an index, a pack object, a Journal hashed: larger is Unreadable
MAX_DEPTH = 5000  # delta chain links (git's own pack-objects stops at 4095)
MAX_FILES = 20000  # files under the Journal folders, on disk or in HEAD's tree
COMMIT, TREE, BLOB, TAG, OFS_DELTA, REF_DELTA = 1, 2, 3, 4, 6, 7
TYPES = {b"commit": COMMIT, b"tree": TREE, b"blob": BLOB, b"tag": TAG}
PER_WORKTREE = ("refs/worktree/", "refs/bisect/", "refs/rewritten/")
# The repository-format-1 extensions whose effect this reader follows or that change nothing it reads; any other
# makes it Unreadable.
KNOWN_EXTENSIONS = ("extensions.objectformat", "extensions.refstorage", "extensions.noop", "extensions.noop-v1",
                    "extensions.preciousobjects", "extensions.partialclone", "extensions.worktreeconfig")

# The variables that make git take another work tree, index or object folder than the checkout's own.
REDIRECTS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
             "GIT_ALTERNATE_OBJECT_DIRECTORIES")
ASSUME_UNCHANGED = 0x8000  # an index entry's flags
SKIP_WORKTREE, INTENT_TO_ADD = 0x4000, 0x2000  # its extended flags; git refuses an index with any other


class Unreadable(Exception):
    """The repository's files cannot be read to an answer; the message says why."""


def journal_dirty(checkout, dirs, untracked=False, ignored=False):
    """True when git would list a change of a `.jsonl` under one of `dirs` (repo-relative folders, `/`-separated) in
    the checkout whose root is `checkout`: a staged change, a tracked file changed or deleted on disk (also one whose
    change an assume-unchanged mark hides from git status), an untracked file not ignored, and with `ignored` an
    ignored one. `untracked`: only an untracked file counts (what `git clean`
    deletes) - not ignored, or with `ignored` also ignored. Raises Unreadable."""
    try:
        for name in REDIRECTS:
            if name in os.environ:
                raise Unreadable("%s is set, which points git at other files" % name)
        return _Repository(checkout).dirty([_folder(d) for d in dirs if _folder(d)], untracked, ignored)
    except Unreadable:
        raise
    except Exception as exc:  # any other error is no answer either, never "nothing changed"
        raise Unreadable("%s while reading it" % type(exc).__name__) from exc


def _folder(d):
    return "/".join(p for p in d.replace("\\", "/").split("/") if p and p != ".")


def _local(path, what, follow=True):
    """`path` as pathgate lets it through, else Unreadable (it is never opened): a path on another machine, a device
    or NT path, or one through a link (a symbolic link, a junction), which may lead to another machine."""
    try:
        return pathgate.check(path, follow=follow)
    except pathgate.Refused:
        raise Unreadable("%s is not a plain local path (another machine, a device, or a link)" % what) from None


def _read(path, what, limit=MAX_FILE):
    try:
        return pathgate.read_bytes(_local(path, what), limit)
    except pathgate.TooLarge:
        raise Unreadable("%s is too large" % what) from None


def _exists(path, what):
    """Whether the path exists; Unreadable for one pathgate refuses (not False: a refused file may well exist)."""
    return pathgate.exists(_local(path, what))


def _isdir(path, what):
    return pathgate.isdir(_local(path, what))


def _listdir(path, what):
    return pathgate.listdir(_local(path, what))


def _text(path, what):
    return _read(path, what).decode("utf-8", "surrogateescape")


# -- config --------------------------------------------------------------------------------------------------------
SECTION = re.compile(r'\[([A-Za-z0-9.-]+)(?:[ \t]+"((?:[^"\\\n]|\\[^\n])*)")?\]')


def _config(text):
    """{"section.key" or "section.subsection.key": value} of a git config file's text, the last value of a key; section
    and key names in lower case, a subsection as written. include.path and includeIf are only values here: never
    followed. A byte-order mark at the start is skipped, as git skips it."""
    text = text[1:] if text.startswith("\ufeff") else text
    out, section, i, n = {}, None, 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c in "#;":
            i = text.find("\n", i) % (n + 1)
        elif c == "[":
            m = SECTION.match(text, i)  # a "]" inside the quotes does not end it
            if not m:
                raise Unreadable("its config does not parse")
            section, i = m.group(1).lower(), m.end()
            if m.group(2) is not None:
                section += "." + re.sub(r"\\(.)", r"\1", m.group(2))
        else:
            m = re.compile(r"[A-Za-z][\w-]*").match(text, i)
            if not m or section is None:
                raise Unreadable("its config does not parse")
            key, i = m.group(0).lower(), m.end()
            while i < n and text[i] in " \t":
                i += 1
            if i >= n or text[i] in "\r\n#;":
                out[section + "." + key] = ""  # a key alone: true
                continue
            if text[i] != "=":
                raise Unreadable("its config does not parse")
            value, i = _value(text, i + 1)
            out[section + "." + key] = value
    return out


def _value(text, i):
    """A config value from text[i]: quotes, escapes, a trailing comment and line continuations; (value, end)."""
    out, quoted, n, space = [], False, len(text), ""
    while i < n and text[i] in " \t":
        i += 1
    while i < n:
        c = text[i]
        if c == "\n" and not quoted:
            break
        if c == "\r" and text[i + 1:i + 2] == "\n" and not quoted:
            break
        if c in "#;" and not quoted:
            i = text.find("\n", i) % (n + 1)
            break
        if c in " \t" and not quoted:
            space += c
            i += 1
            continue
        if out and space:
            out.append(space)
        space = ""
        if c == '"':
            quoted = not quoted
        elif c == "\\":
            nxt = text[i + 1:i + 2]
            if nxt == "\n":
                i += 1
            elif nxt == "\r" and text[i + 2:i + 3] == "\n":
                i += 2
            elif nxt in ('"', "\\"):
                out.append(nxt)
                i += 1
            elif nxt in ("n", "t", "b"):
                out.append({"n": "\n", "t": "\t", "b": "\b"}[nxt])
                i += 1
            else:
                raise Unreadable("its config does not parse")
        else:
            out.append(c)
        i += 1
    return "".join(out), i


def _switch(value, default=False):
    """A boolean setting: True or False, `default` when it is not set, None when it is not plain - an empty value (git:
    a key alone is true, `key =` is false, and _config gives "" for both) or a number other than 0 and 1."""
    if value is None:
        return default
    value = value.strip().lower()
    return True if value in ("true", "yes", "on", "1") else False if value in ("false", "no", "off", "0") else None


def _includes(config):
    return any(k.startswith(("include.", "includeif.")) for k in config)


def _first(question, items):
    """Whether `question` is True for one of `items`. One it cannot answer (Unreadable) does not hide a certain True
    of a later one; without a certain True it is raised."""
    doubt = None
    for item in items:
        try:
            if question(item):
                return True
        except Unreadable as exc:
            doubt = doubt or exc
    if doubt:
        raise doubt
    return False


def _home():
    """The home folder as git for Windows finds it: HOME, else HOMEDRIVE + HOMEPATH, else USERPROFILE."""
    home = os.environ.get("HOME")
    if not home and os.name == "nt":
        drive, path = os.environ.get("HOMEDRIVE"), os.environ.get("HOMEPATH")
        home = drive + path if drive and path else os.environ.get("USERPROFILE")
    return home or None


def _expand_user(path, what):
    if path.startswith("~/") or path == "~":
        home = _home()
        if not home:
            raise Unreadable("%s starts at a home folder there is none of" % what)
        path = os.path.join(home, path[2:])
    elif path.startswith(("~", "%(prefix)")):
        raise Unreadable("%s names a folder it cannot read" % what)
    return path  # pathgate checks it where it is read, once a relative one is joined onto the checkout


def _global_configs():
    """The user's global git config: the values of each file git reads for it, the one that wins first."""
    explicit = os.environ.get("GIT_CONFIG_GLOBAL")
    home, xdg = _home(), os.environ.get("XDG_CONFIG_HOME")
    if explicit is not None:
        files = [explicit] if explicit else []
    else:
        files = [os.path.join(xdg, "git", "config")] if xdg else \
            ([os.path.join(home, ".config", "git", "config")] if home else [])
        files += [os.path.join(home, ".gitconfig")] if home else []
    for path in reversed(files):
        try:
            yield _config(_text(path, "the global git config"))
        except (FileNotFoundError, NotADirectoryError):
            continue


def _setting(key, own):
    """(value, certain) of a setting git takes from every config it reads: `own` = the repository's configs, the one
    that wins first, then the user's global ones, read only when none of those holds the key. Not certain when a file
    that wins over the value, or holds it, includes another file, the environment sets config (neither is read), or a
    global file cannot be read."""
    certain = os.environ.get("GIT_CONFIG_COUNT", "") in ("", "0") and not os.environ.get("GIT_CONFIG_PARAMETERS")

    def configs():
        yield from own
        yield from _global_configs()
    try:
        for config in configs():
            certain = certain and not _includes(config)
            if key in config:
                return config[key], certain
    except Unreadable:
        certain = False
    return None, certain


def _default_excludes():
    xdg, home = os.environ.get("XDG_CONFIG_HOME"), _home()
    if xdg:
        return os.path.join(xdg, "git", "ignore")
    return os.path.join(home, ".config", "git", "ignore") if home else None


# -- ignore rules --------------------------------------------------------------------------------------------------
CLASSES = {"alnum": "a-zA-Z0-9", "alpha": "a-zA-Z", "blank": " \\t", "cntrl": "\\x00-\\x1f\\x7f", "digit": "0-9",
           "graph": "\\x21-\\x7e", "lower": "a-z", "print": "\\x20-\\x7e",
           "punct": re.escape("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"), "space": " \\t\\n\\r\\f\\v",
           "upper": "A-Z", "xdigit": "0-9a-fA-F"}


def _bytes(text):
    """The UTF-8 bytes of a name or a pattern, one character each: git matches bytes and folds the case of ASCII only."""
    return text.encode("utf-8", "surrogateescape").decode("latin-1")


def _lower(text):
    """git's fold: ASCII letters alone. `text` is _bytes()'."""
    return text.encode("latin-1").lower().decode("latin-1")


def wildmatch(pattern, icase=False, text_starts=False):
    """git's wildmatch with WM_PATHNAME as a compiled regex: `*`, `?` and a bracket stay inside one folder, `**/`,
    `/**/` and a trailing `/**` cross folders, a backslash quotes the next character. The text before the first wildcard
    git compares by itself: in an ignore rule of an older git (2.39.1), and in a `:(glob)` pathspec of every git, a `**`
    right after it then stands at a start (`text_starts`); in an ignore rule of a newer one (2.56.1) it does not. None for
    a pattern git never matches (an unclosed bracket, a trailing backslash). Pattern and name are _bytes()'; with `icase`
    the name comes in _lower(), and as in git a quoted character and one in a bracket are not lowered."""
    out, i, n = [], 0, len(pattern)
    start = next((k for k, c in enumerate(pattern) if c in "*?[\\"), n)
    while i < n:
        c = pattern[i]
        if c == "\\":
            if i + 1 >= n:
                return None
            out.append(re.escape(pattern[i + 1]))
            i += 2
        elif c == "*":
            j = i
            while j < n and pattern[j] == "*":
                j += 1
            at_start = i == 0 or pattern[i - 1] == "/" or text_starts and i == start
            if j - i >= 2 and at_start and (j == n or pattern[j] == "/" or pattern.startswith("\\/", j)):
                if j == n or pattern[j] == "\\":  # before a quoted slash git does not try "no folder"
                    out.append(".*")
                else:
                    if not out or out[-1] != "(?:.*/)?":  # `**/**/` is `**/`: linear
                        out.append("(?:.*/)?")
                    j += 1
            else:
                out.append("[^/]*")
            i = j
        elif c == "?":
            out.append("[^/]")
            i += 1
        elif c == "[":
            body, i = _bracket(pattern, i, icase)
            if body is None:
                return None
            out.append(body)
        else:
            out.append(re.escape(_lower(c) if icase else c))
            i += 1
    return re.compile("".join(out), re.DOTALL)


def _bracket(pattern, i, icase):
    """The regex of the bracket expression at pattern[i] and the index after it; (None, i) when it does not close. With
    `icase` a range and [:upper:] also take the small letter of a capital they hold, a single character does not."""
    j, n, negate, items = i + 1, len(pattern), False, []
    if j < n and pattern[j] in "!^":
        negate, j = True, j + 1
    first = True
    while j < n and (pattern[j] != "]" or first):
        first = False
        if pattern.startswith("[:", j):
            end = pattern.find("]", j + 2)
            if end < 0:
                return None, i
            if end > j + 2 and pattern[end - 1] == ":":
                cls = CLASSES.get(pattern[j + 2:end - 1])
                if cls is None:
                    return None, i
                items.append(cls + "a-z" if icase and cls == CLASSES["upper"] else cls)
                j = end + 1
                continue
            # no :] before the next ]: a plain [
        ch = pattern[j]
        if ch == "\\" and j + 1 < n:
            j += 1
            ch = pattern[j]
        if j + 2 < n and pattern[j + 1] == "-" and pattern[j + 2] != "]":
            hi, k = pattern[j + 2], j + 2
            if hi == "\\" and k + 1 < n:
                k += 1
                hi = pattern[k]
            items.append(re.escape(ch))  # git meets the first character by itself, also when the range runs backwards
            if ch <= hi:
                items.append(re.escape(ch) + "-" + re.escape(hi))
                if icase:
                    items += [_lower(c) for c in map(chr, range(ord(ch), ord(hi) + 1)) if "A" <= c <= "Z"]
            j = k + 1
        else:
            items.append(re.escape(ch))
            j += 1
    if j >= n:
        return None, i
    body = "".join(items)  # never empty
    return ("[^/" + body + "]" if negate else "(?!/)[" + body + "]"), j + 1


class _Pattern:
    __slots__ = ("regex", "negate", "dir_only", "anchored", "icase")


def parse_ignore(text, icase=False, text_starts=False):
    """The patterns of a .gitignore-style file, in order; `text_starts`: as wildmatch takes it."""
    out = []
    if text.startswith("\ufeff"):
        text = text[1:]
    for line in text.split("\n"):
        if line.endswith("\r"):
            line = line[:-1]
        if not line or line.startswith("#"):
            continue
        while line.endswith(" ") and not line.endswith("\\ "):
            line = line[:-1]
        p = _Pattern()
        p.negate = line.startswith("!")
        if p.negate:
            line = line[1:]
        p.dir_only = line.endswith("/")
        if p.dir_only:
            line = line[:-1]
        p.anchored = "/" in line
        if line.startswith("/"):
            line = line[1:]
        if not line:
            continue
        p.regex, p.icase = wildmatch(_bytes(line), icase, text_starts), icase
        if p.regex is not None:
            out.append(p)
    return out


def _decide(patterns, rel, is_dir):
    """True (ignored) / False (negated) by the last pattern that matches `rel` (relative to the patterns' folder),
    else None."""
    rel = _bytes(rel)
    lower = _lower(rel)
    for p in reversed(patterns):
        if p.dir_only and not is_dir:
            continue
        name = lower if p.icase else rel
        if p.regex.fullmatch(name if p.anchored else name.rsplit("/", 1)[-1]):
            return not p.negate
    return None


class _Ignores:
    """git's ignore answer for a path of the checkout: .gitignore files from the deepest folder above the path up to the
    root, then info/exclude, then core.excludesFile; inside each, the last matching pattern wins; a path in an
    ignored folder is ignored."""

    def __init__(self, checkout, common, configs, icase, hidden, text_starts):
        """`configs`: the repository's own, the one that wins first; `hidden`: the .gitignore paths (lower case) the index
        marks skip-worktree, which git reads from the index when they are not on disk; `text_starts`: as wildmatch."""
        self.checkout, self.icase, self.hidden, self.files = checkout, icase, hidden, {}
        self.text_starts = text_starts
        self.exclude = self._linked(os.path.join(common, "info", "exclude"), "its info/exclude")
        excludes, certain = _setting("core.excludesfile", configs)
        what = "its core.excludesFile" if any("core.excludesfile" in c for c in configs) else \
            "the global core.excludesFile"
        self.user = [], None
        if excludes is None:
            path = _default_excludes()
            if path:
                try:
                    self.user = self._linked(_local(path, "the global excludes file"), "the global excludes file")
                except Unreadable as exc:
                    self.user = [], str(exc)
        elif excludes:
            path = _expand_user(excludes, what)
            path = path if os.path.isabs(path) else os.path.join(checkout, path)
            self.user = self._linked(path, what)
        if not certain:
            self.user = self.user[0], "core.excludesFile may be set where this reader does not look (an included " \
                "file, the environment, a global config it cannot read)"

    def _patterns(self, path, what):
        """The file's patterns; None when there is an entry that is no regular file, [] when there is none."""
        try:
            if not stat.S_ISREG(pathgate.lstat(_local(path, what, follow=False)).st_mode):
                return None
            return parse_ignore(_text(path, what), self.icase, self.text_starts)
        except (FileNotFoundError, NotADirectoryError):
            return []

    def _linked(self, path, what):
        """(patterns, why they may not be git's or None) of info/exclude or the user's file: git follows a link there."""
        patterns = self._patterns(path, what)
        return (patterns, None) if patterns is not None else ([], "%s is not a regular file" % what)

    def _gitignore(self, folder):
        """The same of a folder's .gitignore, where git follows no link; one the index marks skip-worktree and that is
        not on disk git reads from the index, this reader does not."""
        if folder not in self.files:
            rel = folder + "/.gitignore" if folder else ".gitignore"
            path = os.path.join(self.checkout, *rel.split("/"))
            patterns, doubt = self._patterns(path, "a .gitignore"), None
            if not patterns and rel.lower() in self.hidden:
                doubt = "a .gitignore the index marks skip-worktree is not on disk"
            self.files[folder] = patterns or [], doubt
        return self.files[folder]

    def _sources(self, rel):
        parts = rel.split("/")
        for k in range(len(parts) - 1, -1, -1):
            folder = "/".join(parts[:k])
            yield self._gitignore(folder), rel[len(folder) + 1:] if folder else rel
        yield self.exclude, rel
        yield self.user, rel

    def _match(self, rel, is_dir):
        """True (ignored) / False (taken back) / None. An "ignored" behind a source that was not read as git reads it is
        Unreadable; a "not ignored" stands, since it can only make the guard refuse."""
        doubt = None
        for (patterns, why), name in self._sources(rel):
            doubt = doubt or why
            hit = _decide(patterns, name, is_dir)
            if hit and doubt:
                raise Unreadable(doubt)
            if hit is not None:
                return hit
        return None

    def ignored(self, rel):
        parts = rel.split("/")
        for k in range(1, len(parts)):
            if self._match("/".join(parts[:k]), True):
                return True
        return bool(self._match(rel, False))


# -- the index -----------------------------------------------------------------------------------------------------
class _Entry:
    __slots__ = ("path", "mode", "oid", "size", "msec", "mnsec", "stage", "unchanged", "skipped")


def _varint(data, pos):
    """git's offset varint (index v4 prefix length, OFS_DELTA distance); (value, next position)."""
    c = data[pos]
    pos += 1
    value = c & 0x7F
    while c & 0x80:
        c = data[pos]
        pos += 1
        value = ((value + 1) << 7) | (c & 0x7F)
    return value, pos


def _walk_index(path, visit, limit=MAX_FILE):
    """The one reading of an index file: its header, checksum, entries and extensions checked; `visit(data, start,
    name, flags, extended)` called for each entry in order (`start` its offset in `data`, `name` its raw path bytes).
    Unreadable for anything it cannot read to an answer: a file that is no index (no `DIRC`), a version other than 2, 3
    and 4, a truncated or corrupt one, a split or sparse index, one over `limit` bytes. FileNotFoundError when there is
    none."""
    data = _read(path, "its index", limit)
    if len(data) < 32 or data[:4] != b"DIRC":
        raise Unreadable("its index is not an index file")
    version, count = struct.unpack(">II", data[4:12])
    if version not in (2, 3, 4):
        raise Unreadable("its index is version %d" % version)
    end = len(data) - 20
    trailer = data[end:]
    if trailer != b"\0" * 20 and hashlib.sha1(data[:end]).digest() != trailer:
        raise Unreadable("its index is truncated or corrupt (checksum)")
    pos, prev = 12, b""
    for _ in range(count):
        start = pos
        if pos + 62 > end:
            raise Unreadable("its index is truncated")
        mode = struct.unpack(">I", data[pos + 24:pos + 28])[0]
        (flags,) = struct.unpack(">H", data[pos + 60:pos + 62])
        pos += 62
        extended = 0
        if flags & 0x4000:
            if version < 3:
                raise Unreadable("its index is corrupt (an extended entry in version 2)")
            (extended,), pos = struct.unpack(">H", data[pos:pos + 2]), pos + 2
        if version == 4:
            strip, pos = _varint(data, pos)
            nul = data.find(b"\0", pos, end)
            if nul < 0 or strip > len(prev):
                raise Unreadable("its index is corrupt (a path)")
            name, pos = prev[:len(prev) - strip] + data[pos:nul], nul + 1
        else:
            nul = data.find(b"\0", pos, end)
            if nul < 0:
                raise Unreadable("its index is corrupt (a path)")
            name, pos = data[pos:nul], start + ((nul - start + 8) & ~7)
        if pos > end:
            raise Unreadable("its index is truncated")
        if extended & ~(SKIP_WORKTREE | INTENT_TO_ADD):
            raise Unreadable("its index marks an entry with a flag this reader does not know")
        if mode & 0o170000 == 0o040000:
            raise Unreadable("its index is a sparse index")
        prev = name
        visit(data, start, name, flags, extended)
    while pos + 8 <= end:
        signature, (size,) = data[pos:pos + 4], struct.unpack(">I", data[pos + 4:pos + 8])
        if signature == b"link":
            raise Unreadable("its index is a split index")
        if signature == b"sdir":
            raise Unreadable("its index is a sparse index")
        if not b"A" <= signature[:1] <= b"Z":  # git too refuses one it does not know, unless it starts with a capital
            raise Unreadable("its index has an extension this reader does not know")
        pos += 8 + size
    if pos != end:
        raise Unreadable("its index is truncated or corrupt")


def read_index(gitdir):
    """(entries, the index file's mtime in ns) of the git dir's index; ([], None) when there is none (_walk_index,
    up to MAX_FILE)."""
    path = ownrepo.index_path(gitdir)
    entries = []

    def visit(data, start, name, flags, extended):
        fields = struct.unpack(">10I", data[start:start + 40])
        e = _Entry()
        e.path = name.decode("utf-8", "surrogateescape")
        e.mode, e.size, e.oid = fields[6], fields[9], data[start + 40:start + 60]
        e.msec, e.mnsec = fields[2], fields[3]
        e.stage = (flags >> 12) & 3
        e.unchanged = bool(flags & ASSUME_UNCHANGED)
        e.skipped = bool(extended & SKIP_WORKTREE)
        entries.append(e)

    try:
        _walk_index(path, visit)
        stamp = pathgate.stat_of(_local(path, "its index")).st_mtime_ns
    except FileNotFoundError:
        return [], None
    return entries, stamp


MAX_INDEX = 64 << 20  # tracks(): a larger index is not read (unknown)


def tracks(checkout, name):
    """Whether the index of the checkout whose root is `checkout` holds an entry named `name` (repo-relative,
    `/`-separated), case ignored (a Windows checkout of `Deskcheck.Local.toml` is `deskcheck.local.toml`), in any
    stage: True, False, or None when it cannot tell. Read from the files alone - the `.git` folder or file (a linked
    worktree's own index), the common config's repository format and object format, the index - no process is
    started and nothing is written. No index (a repository with nothing added yet) holds nothing: False. None for
    anything this reader cannot read to an answer: a sha256 repository, a repository format above 1, what
    _walk_index cannot read (up to MAX_INDEX), a git dir that is not there, a path pathgate refuses. Lean: only a name
    that ends like `name` is compared in full; no entry object is made."""
    try:
        return _tracks(checkout, name)
    except (Unreadable, OSError, ValueError, IndexError, KeyError, struct.error, MemoryError):
        return None


def _tracks(checkout, name):
    _dot, gitdir, common, _folder = ownrepo.git_files(_local(checkout, "the repository"), pathgate.check)
    if not _isdir(gitdir, "its git dir"):
        raise Unreadable("its git dir is not there")
    config = _config(_text(os.path.join(common, "config"), "its config"))
    if (config.get("core.repositoryformatversion", "0").strip() or "0") not in ("0", "1"):
        raise Unreadable("its repository format is not 0 or 1")
    if config.get("extensions.objectformat", "sha1").strip().lower() != "sha1":
        raise Unreadable("it names objects with another hash")
    want = name.replace("\\", "/").strip("/").casefold()
    tail = want.rpartition("/")[2].encode("utf-8").lower()  # a cheap first test on the raw bytes
    found = []

    def visit(_data, _start, raw, _flags, _extended):
        if not found and raw.lower().endswith(tail) and raw.decode("utf-8", "surrogateescape").casefold() == want:
            found.append(True)

    try:
        _walk_index(ownrepo.index_path(gitdir), visit, MAX_INDEX)
    except FileNotFoundError:
        return False
    return bool(found)


# -- objects -------------------------------------------------------------------------------------------------------
def _inflate(fh, size, what):
    d, out = zlib.decompressobj(), bytearray()
    while not d.eof:
        chunk = fh.read(16384)
        if not chunk:
            raise Unreadable("%s is truncated" % what)
        out += d.decompress(chunk)
        if len(out) > size:
            raise Unreadable("%s is larger than its header says" % what)
    if len(out) != size:
        raise Unreadable("%s is shorter than its header says" % what)
    return bytes(out)


def _size(data, pos):
    value, shift = 0, 0
    while True:
        c = data[pos]
        pos += 1
        value |= (c & 0x7F) << shift
        shift += 7
        if not c & 0x80:
            return value, pos


def apply_delta(base, delta):
    """A git delta applied to `base`."""
    src, pos = _size(delta, 0)
    dst, pos = _size(delta, pos)
    if src != len(base) or dst > MAX_FILE:
        raise Unreadable("a delta does not fit its base")
    out = bytearray()
    while pos < len(delta):
        op = delta[pos]
        pos += 1
        if op & 0x80:
            offset = size = 0
            for k in range(4):
                if op & (1 << k):
                    offset |= delta[pos] << (8 * k)
                    pos += 1
            for k in range(3):
                if op & (0x10 << k):
                    size |= delta[pos] << (8 * k)
                    pos += 1
            size = size or 0x10000
            if offset + size > len(base):
                raise Unreadable("a delta copies past its base")
            out += base[offset:offset + size]
        elif op:
            if pos + op > len(delta):
                raise Unreadable("a delta is truncated")
            out += delta[pos:pos + op]
            pos += op
        else:
            raise Unreadable("a delta holds a reserved instruction")
    if len(out) != dst:
        raise Unreadable("a delta does not give its size")
    return bytes(out)


class _Objects:
    """Reads objects by id from the objects folder: loose objects, then packs."""

    def __init__(self, common):
        self.dir = os.path.join(common, "objects")
        self.packs = None

    def _pack_list(self):
        if self.packs is None:
            folder = os.path.join(self.dir, "pack")
            try:
                names = sorted(n for n in _listdir(folder, "its pack folder") if n.endswith(".idx"))
            except (FileNotFoundError, NotADirectoryError):
                names = []
            self.packs = []
            for name in names:
                idx = os.path.join(folder, name)
                with pathgate.open_binary(_local(idx, "a pack index")) as fh:
                    head = fh.read(8 + 1024)
                if len(head) < 1032 or head[:4] != b"\xfftOc" or struct.unpack(">I", head[4:8])[0] != 2:
                    raise Unreadable("its pack index %s is not version 2" % name)
                fanout = struct.unpack(">256I", head[8:])
                self.packs.append((idx, idx[:-4] + ".pack", fanout))
        return self.packs

    def _find(self, oid):
        """(pack file, offset) of `oid`, or None."""
        for idx, pack, fanout in self._pack_list():
            lo = fanout[oid[0] - 1] if oid[0] else 0
            hi, count = fanout[oid[0]], fanout[255]
            if hi <= lo:
                continue
            with pathgate.open_binary(_local(idx, "a pack index")) as fh:
                fh.seek(8 + 1024 + lo * 20)
                ids = fh.read((hi - lo) * 20)
                a, b = 0, hi - lo
                while a < b:
                    m = (a + b) // 2
                    here = ids[m * 20:m * 20 + 20]
                    if here < oid:
                        a = m + 1
                    else:
                        b = m
                if a >= hi - lo or ids[a * 20:a * 20 + 20] != oid:
                    continue
                k = lo + a
                fh.seek(8 + 1024 + count * 24 + k * 4)
                (offset,) = struct.unpack(">I", fh.read(4))
                if offset & 0x80000000:
                    fh.seek(8 + 1024 + count * 28 + (offset & 0x7FFFFFFF) * 8)
                    (offset,) = struct.unpack(">Q", fh.read(8))
            return pack, offset
        return None

    def _loose(self, oid):
        h = oid.hex()
        path = os.path.join(self.dir, h[:2], h[2:])
        try:
            fh = pathgate.open_binary(_local(path, "an object"))
        except (FileNotFoundError, NotADirectoryError):
            return None
        with fh:
            d, out = zlib.decompressobj(), bytearray()
            while not d.eof:
                chunk = fh.read(16384)
                if not chunk:
                    raise Unreadable("object %s is truncated" % h)
                out += d.decompress(chunk)
                if len(out) > MAX_FILE + 64:
                    raise Unreadable("object %s is too large" % h)
        nul = out.find(b"\0")
        kind, _, size = bytes(out[:nul]).partition(b" ")
        if nul < 0 or kind not in TYPES or int(size) != len(out) - nul - 1:
            raise Unreadable("object %s is corrupt" % h)
        return TYPES[kind], bytes(out[nul + 1:])

    def _entry(self, pack, offset):
        """(type, data, base) of the pack entry at `offset`; base ("ofs", offset) or ("ref", id) for a delta."""
        with pathgate.open_binary(_local(pack, "a pack")) as fh:
            fh.seek(offset)
            head = fh.read(64)
            if not head:
                raise Unreadable("a pack is truncated")
            c, i = head[0], 1
            kind, size, shift = (c >> 4) & 7, c & 15, 4
            while c & 0x80:
                c = head[i]
                i += 1
                size |= (c & 0x7F) << shift
                shift += 7
            base = None
            if kind == OFS_DELTA:
                distance, i = _varint(head, i)
                if not 0 < distance <= offset:
                    raise Unreadable("a pack delta points outside its pack")
                base = ("ofs", offset - distance)
            elif kind == REF_DELTA:
                base, i = ("ref", head[i:i + 20]), i + 20
            elif kind not in (COMMIT, TREE, BLOB, TAG):
                raise Unreadable("a pack holds an unknown object type")
            if size > MAX_FILE:
                raise Unreadable("a pack object is too large")
            fh.seek(offset + i)
            return kind, _inflate(fh, size, "a pack object"), base

    def read(self, oid):
        """(type, data) of the object `oid`."""
        found = self._loose(oid)
        if found:
            return found
        where = self._find(oid)
        if where is None:
            raise Unreadable("object %s is missing" % oid.hex())
        deltas, seen = [], set()
        while True:
            if where in seen:
                raise Unreadable("a pack delta chain loops")
            seen.add(where)
            kind, data, base = self._entry(*where)
            if base is None:
                break
            deltas.append(data)
            if len(deltas) > MAX_DEPTH:
                raise Unreadable("a pack delta chain is too deep")
            if base[0] == "ofs":
                where = (where[0], base[1])
                continue
            loose = self._loose(base[1])
            if loose:
                kind, data = loose
                break
            where = self._find(base[1])
            if where is None:
                raise Unreadable("object %s is missing" % base[1].hex())
        for delta in reversed(deltas):
            data = apply_delta(data, delta)
        return kind, data


def _tree(data):
    """[(mode, name, id)] of a tree object."""
    out, pos = [], 0
    while pos < len(data):
        sp = data.index(b" ", pos)
        nul = data.index(b"\0", sp)
        if nul + 21 > len(data):
            raise Unreadable("a tree is truncated")
        out.append((int(data[pos:sp], 8), data[sp + 1:nul].decode("utf-8", "surrogateescape"),
                    data[nul + 1:nul + 21]))
        pos = nul + 21
    return out


# -- the repository ------------------------------------------------------------------------------------------------
class _Repository:

    def __init__(self, checkout):
        self.checkout = _local(checkout, "the repository")
        self.gitdir, self.common = self._dirs()
        try:
            self.config = _config(_text(os.path.join(self.common, "config"), "its config"))
        except FileNotFoundError:
            raise Unreadable("it has no config") from None
        version = self.config.get("core.repositoryformatversion", "0").strip() or "0"
        if version not in ("0", "1"):
            raise Unreadable("its repository format is version %s" % version)
        if version == "1":  # git honours extensions.* only in version 1; one this reader does not know is Unreadable
            unknown = sorted(k for k in self.config if k.startswith("extensions.") and k not in KNOWN_EXTENSIONS)
            if unknown:
                raise Unreadable("it sets %s, which this reader does not follow" % unknown[0])
        objectformat = self.config.get("extensions.objectformat", "sha1").strip().lower()
        if objectformat != "sha1":
            raise Unreadable("it names objects with %s" % objectformat)
        refstorage = self.config.get("extensions.refstorage", "files").strip().lower()
        if refstorage != "files" or _isdir(os.path.join(self.common, "reftable"), "its reftable"):
            raise Unreadable("it keeps its refs in a reftable")
        # git honours extensions.worktreeConfig in a version-0 repository too (one of the extensions it took before
        # version 1 needed them)
        own_config = _switch(self.config.get("extensions.worktreeconfig"))
        if own_config is None:
            raise Unreadable("its extensions.worktreeconfig is not plainly on or off")
        self.configs = [self.config]  # the one that wins first
        if own_config:
            # git reads no config.worktree when no format version is named
            if "core.repositoryformatversion" not in self.config:
                raise Unreadable("it sets extensions.worktreeconfig and names no format version")
            self.configs.insert(0, self._worktree_config())
            self.config = {**self.config, **self.configs[0]}
        worktree = self.config.get("core.worktree")
        # git takes the format keys and core.worktree from these two files alone, not from one they include;
        # with the extension on, it takes core.worktree in a linked worktree too, also the common config's
        if worktree is not None and (self.gitdir == self.common or own_config):
            path = _local(os.path.normpath(os.path.join(self.gitdir, worktree)), "its core.worktree")
            if not pathgate.same(path, self.checkout):  # another spelling of the checkout (8.3, case) is the checkout
                raise Unreadable("its core.worktree names another folder")
        if _exists(os.path.join(self.common, "objects", "info", "alternates"), "its alternates file"):
            raise Unreadable("it borrows objects from another repository (objects/info/alternates)")

    def _worktree_config(self):
        """The checkout's own config.worktree, whose values win over the repository's config; {} when its git dir holds no
        entry of that name (git: nothing set there). Unreadable for one that is there and cannot be read (also a link
        to nothing), and for one that names the repository's format, which only the common config does."""
        if not _isdir(self.gitdir, "its git dir"):
            raise Unreadable("its git dir is not there")
        path = os.path.join(self.gitdir, "config.worktree")
        try:
            pathgate.lstat(_local(path, "its config.worktree", follow=False))
        except FileNotFoundError:
            return {}
        own = _config(_text(path, "its config.worktree"))
        odd = sorted(k for k in own if k.startswith("extensions.") or k == "core.repositoryformatversion")
        if odd:
            raise Unreadable("its config.worktree sets %s" % odd[0])
        return own

    def _dirs(self):
        """(git dir, common git dir) of the checkout: ownrepo's one reader of `.git` and `commondir`, each path it
        reads from them through pathgate.check."""
        try:
            _dot, gitdir, common, _folder = ownrepo.git_files(self.checkout, pathgate.check)
        except pathgate.TooLarge:
            raise Unreadable("its .git file or commondir is too large") from None
        except pathgate.Refused:
            raise Unreadable("its .git file or commondir is not a plain local path (another machine, a device, or a "
                             "link)") from None
        except ownrepo.NoGitDir as exc:
            raise Unreadable(str(exc)) from None
        return gitdir, common

    def _packed_refs(self):
        try:
            text = _text(os.path.join(self.common, "packed-refs"), "its packed-refs")
        except (FileNotFoundError, NotADirectoryError):
            return {}
        out = {}
        for line in text.splitlines():
            if line and line[0] not in "#^":
                oid, _, name = line.partition(" ")
                out[name.strip()] = oid.strip()
        return out

    def _head(self):
        """HEAD's commit id, or None on an unborn branch."""
        try:
            replaced = bool(_listdir(os.path.join(self.common, "refs", "replace"), "its replace refs"))
        except (FileNotFoundError, NotADirectoryError):
            replaced = False
        if replaced or any(n.startswith("refs/replace/") for n in self._packed_refs()):
            raise Unreadable("it replaces objects (refs/replace)")
        value = _text(os.path.join(self.gitdir, "HEAD"), "its HEAD").strip()
        for _ in range(10):
            if not value.startswith("ref:"):
                if not re.fullmatch(r"[0-9a-f]{40}", value):
                    raise Unreadable("a ref holds no object id")
                return bytes.fromhex(value)
            name = value[len("ref:"):].strip()
            if not name.startswith("refs/") or ".." in name.split("/") or "\\" in name:
                raise Unreadable("HEAD names an odd ref")
            base = self.gitdir if name.startswith(PER_WORKTREE) else self.common
            path = os.path.join(base, *name.split("/"))
            try:
                value = _text(path, "a ref").strip()
                continue
            except (FileNotFoundError, NotADirectoryError):
                pass
            except (IsADirectoryError, PermissionError):
                if not _isdir(path, "a ref"):  # a folder at the name is no ref; one that is there and denied is
                    raise Unreadable("a ref cannot be read") from None
            value = self._packed_refs().get(name)
            if value is None:
                return None  # an unborn branch
        raise Unreadable("its refs point at each other")

    def head_files(self, dirs):
        """{path: (mode, id)} of the .jsonl files under `dirs` in HEAD's tree."""
        commit = self._head()
        if commit is None:
            return {}
        objects = _Objects(self.common)
        kind, data = objects.read(commit)
        m = re.match(rb"tree ([0-9a-f]{40})\n", data) if kind == COMMIT else None
        if not m:
            raise Unreadable("HEAD is not a commit")
        root, out = bytes.fromhex(m.group(1).decode()), {}
        for d in dirs:
            tree = root
            for part in d.split("/"):
                kind, data = objects.read(tree)
                if kind != TREE:
                    raise Unreadable("a tree is not a tree")
                tree = next((oid for mode, name, oid in _tree(data) if name == part and mode == 0o040000), None)
                if tree is None:
                    break
            if tree is None:
                continue
            todo = [(tree, d)]
            while todo:
                tree, prefix = todo.pop()
                kind, data = objects.read(tree)
                if kind != TREE:
                    raise Unreadable("a tree is not a tree")
                for mode, name, oid in _tree(data):
                    path = prefix + "/" + name
                    if mode == 0o040000:
                        todo.append((oid, path))
                    elif mode != 0o160000 and name.endswith(".jsonl"):
                        out[path] = (mode, oid)
                if len(out) + len(todo) > MAX_FILES:
                    raise Unreadable("its Journal folder holds too many files")
        return out

    def disk_files(self, dirs):
        """(the .jsonl files under `dirs` on disk, repo-relative; the Unreadable of what was left out, or None); a
        folder's symbolic link is not followed."""
        found, doubt = set(), None
        for d in dirs:
            todo = [(os.path.join(self.checkout, *d.split("/")), d)]
            while todo:
                folder, rel = todo.pop()
                try:
                    items = pathgate.scandir(_local(folder, "a Journal folder"))
                except (FileNotFoundError, NotADirectoryError):
                    continue
                if ownrepo.is_checkout(folder):
                    # git lists nothing of a repository nested here, but all of a folder whose .git is none
                    doubt = Unreadable("a folder under its Journal folder holds a .git")
                    continue
                for item in items:
                    path = rel + "/" + item.name
                    if stat.S_ISDIR(pathgate.lstat(_local(item.path, "a Journal folder", follow=False)).st_mode):
                        todo.append((item.path, path))
                    elif item.name.endswith(".jsonl"):
                        found.add(path)
                if len(found) + len(todo) > MAX_FILES:
                    raise Unreadable("its Journal folder holds too many files")
        return found, doubt

    def changed(self, e, stamp):
        """Whether the tracked file of index entry `e` differs on disk from the index. A flag alone never answers "no":
        a file that is there is compared."""
        path = os.path.join(self.checkout, *e.path.split("/"))
        try:
            st = pathgate.lstat(_local(path, "a Journal", follow=False))
        except (FileNotFoundError, NotADirectoryError):
            return not (e.skipped or e.unchanged)  # left out by a sparse checkout, or hidden: nothing there to lose
        if not self._differs(e, path, st, stamp):
            return False
        if e.skipped and _switch(self.config.get("core.sparsecheckout")) is not True:
            # git drops the bit of a file that is there only in a sparse checkout, and only since 2.36
            raise Unreadable("a changed Journal is marked skip-worktree and core.sparseCheckout is not plainly on")
        return True

    def _differs(self, e, path, st, stamp):
        link = stat.S_ISLNK(st.st_mode)
        if not (link or stat.S_ISREG(st.st_mode)):
            return True
        same_time = st.st_mtime_ns // 1_000_000_000 == e.msec and \
            (e.mnsec == 0 or st.st_mtime_ns % 1_000_000_000 == e.mnsec)
        racy = stamp is None or stamp // 1_000_000_000 <= e.msec  # written in the index's own second
        if (st.st_size & 0xFFFFFFFF) == e.size and same_time and not racy:
            return False
        if st.st_size > MAX_FILE:
            raise Unreadable("a Journal is too large to hash")
        data = os.fsencode(pathgate.readlink(_local(path, "a Journal", follow=False))) if link else _read(path, "a Journal")
        if _blob_id(data) == e.oid:
            return False
        return not (b"\r\n" in data and _blob_id(data.replace(b"\r\n", b"\n")) == e.oid)

    def dirty(self, dirs, untracked, ignored):
        """journal_dirty's answer. A doubt is raised only at the end: it does not hide a change that is certain."""
        doubt = None
        prefixes = tuple(d + "/" for d in dirs)
        entries, stamp = read_index(self.gitdir)
        index, conflicted = {}, set()
        for e in entries:
            if not (e.path.startswith(prefixes) and e.path.endswith(".jsonl")):
                continue
            if e.stage:
                if not untracked:
                    return True  # a conflict
                conflicted.add(e.path)  # unmerged, not untracked: git clean leaves it
                continue
            index[e.path] = e
        if not untracked:
            if {p: (e.mode, e.oid) for p, e in index.items()} != self.head_files(dirs):
                return True
            try:
                if _first(lambda e: self.changed(e, stamp), index.values()):
                    return True
            except Unreadable as exc:
                doubt = exc
        files, left_out = self.disk_files(dirs)
        candidates = sorted(p for p in files if p not in index and p not in conflicted)
        if candidates and (ignored or self._any_listed(candidates, entries)):  # with `ignored`, ignored or not
            return True
        if doubt or left_out:
            raise doubt or left_out
        return False

    def _any_listed(self, candidates, entries):
        """Whether git lists one of the untracked files `candidates`: one that no ignore rule hides."""
        hidden = {e.path.lower() for e in entries if e.skipped and e.path.endswith(".gitignore")}
        value, certain = _setting("core.ignorecase", self.configs)
        icase = _switch(value) if certain else None
        rules = [[_Ignores(self.checkout, self.common, self.configs, case, hidden, text_starts)
                  for text_starts in (False, True)] for case in ((False, True) if icase is None else (icase,))]

        def ignored(readings, path):
            answers = {rule.ignored(path) for rule in readings}
            if len(answers) > 1:
                raise Unreadable("an ignore rule has a `**` right after text, which versions of git read differently")
            return answers == {True}

        def listed(path):
            answers = {ignored(readings, path) for readings in rules}
            if len(answers) > 1:
                raise Unreadable("its core.ignorecase is not plainly on or off")
            return answers == {False}
        return _first(listed, candidates)


def _blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).digest()
