"""Whether another repository's Journal has changes git has not committed, read from git's files alone.

The guard runs before the permission decision, so it runs no git in a repository other than this checkout's own: that
repository's config could make git run a command as the developer (core.fsmonitor, a hook, a clean filter) or read a
file on another machine (include.path, an alternates file). `journal_dirty` answers the question the guard asks git
in its own repository,

    git status --porcelain --untracked-files=normal [--ignored] -- :/<dir>/*.jsonl ...

from the files: no process is started, and no path that starts with two separators (shell.remote: a UNC or device
path) is opened. It reads

- the checkout's `.git` (a folder, or a file naming the git dir; a linked worktree's `commondir`),
- the repository's config, for core.ignorecase, core.excludesFile, core.worktree and the format extensions only;
  include.path and includeIf are never followed,
- the index (versions 2, 3 and 4),
- HEAD's commit and tree, down to each Journal folder: refs (loose and packed-refs) and objects (loose, and packs
  through their .idx version 2, offset and ref deltas),
- the ignore rules a candidate file meets, only when a .jsonl file is not in the index: the .gitignore files from the
  checkout's root down to it, the git dir's info/exclude and core.excludesFile (the repository's, else the user's
  global config: $GIT_CONFIG_GLOBAL, else $XDG_CONFIG_HOME/git/config or ~/.config/git/config and ~/.gitconfig;
  its default ~/.config/git/ignore). The system config is not read.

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

from . import shell  # stdlib only

MAX_FILE = 256 << 20  # an index, a pack object, a Journal hashed: larger is Unreadable
MAX_DEPTH = 5000  # delta chain links (git's own pack-objects stops at 4095)
MAX_FILES = 20000  # files under the Journal folders, on disk or in HEAD's tree
COMMIT, TREE, BLOB, TAG, OFS_DELTA, REF_DELTA = 1, 2, 3, 4, 6, 7
TYPES = {b"commit": COMMIT, b"tree": TREE, b"blob": BLOB, b"tag": TAG}
PER_WORKTREE = ("refs/worktree/", "refs/bisect/", "refs/rewritten/")


class Unreadable(Exception):
    """The repository's files cannot be read to an answer; the message says why."""


def journal_dirty(checkout, dirs, untracked=False, ignored=False):
    """True when git would list a change of a `.jsonl` under one of `dirs` (repo-relative folders, `/`-separated) in
    the checkout whose root is `checkout`: a staged change, a tracked file changed or deleted on disk, an untracked
    file not ignored, and with `ignored` an ignored one. `untracked`: only an untracked file counts (what `git clean`
    deletes) - not ignored, or with `ignored` also ignored. Raises Unreadable."""
    try:
        return _Repository(checkout).dirty([_folder(d) for d in dirs if _folder(d)], untracked, ignored)
    except Unreadable:
        raise
    except (OSError, ValueError, IndexError, KeyError, struct.error, zlib.error, re.error, MemoryError) as exc:
        raise Unreadable("%s while reading it" % type(exc).__name__) from exc


def _folder(d):
    return "/".join(p for p in d.replace("\\", "/").split("/") if p and p != ".")


def _local(path, what):
    """`path`, unless it names another machine (Unreadable: it is never opened)."""
    if shell.remote(str(path)):
        raise Unreadable("%s names another machine" % what)
    return path


def _read(path, what, limit=MAX_FILE):
    with open(_local(path, what), "rb") as fh:
        if os.fstat(fh.fileno()).st_size > limit:  # read(limit + 1) would allocate the limit first
            raise Unreadable("%s is too large" % what)
        data = fh.read()
    if len(data) > limit:
        raise Unreadable("%s is too large" % what)
    return data


def _text(path, what):
    return _read(path, what).decode("utf-8", "surrogateescape")


# -- config --------------------------------------------------------------------------------------------------------
def _config(text):
    """{"section.key" or "section.subsection.key": value} of a git config file's text, the last value of a key; section
    and key names in lower case, a subsection as written. include.path and includeIf are only values here: never
    followed."""
    out, section, i, n = {}, None, 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c in "#;":
            i = text.find("\n", i) % (n + 1)
        elif c == "[":
            end = text.find("]", i)
            if end < 0:
                raise Unreadable("its config does not parse")
            head = text[i + 1:end].strip()
            m = re.match(r'^([\w.-]+)\s+"((?:[^"\\]|\\.)*)"$', head)
            if m:
                section = m.group(1).lower() + "." + re.sub(r"\\(.)", r"\1", m.group(2))
            else:
                name, _, sub = head.partition(".")
                section = name.lower() + ("." + sub.lower() if sub else "")
            i = end + 1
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


def _true(value):
    return value is not None and value.strip().lower() in ("", "true", "yes", "on", "1")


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
    return _local(path, what)


def _global_config():
    """The user's global git config, read from each file git reads for it (the later wins)."""
    explicit = os.environ.get("GIT_CONFIG_GLOBAL")
    home, xdg = _home(), os.environ.get("XDG_CONFIG_HOME")
    if explicit is not None:
        files = [explicit] if explicit else []
    else:
        files = [os.path.join(xdg, "git", "config")] if xdg else \
            ([os.path.join(home, ".config", "git", "config")] if home else [])
        files += [os.path.join(home, ".gitconfig")] if home else []
    out = {}
    for path in files:
        try:
            out.update(_config(_text(path, "the global git config")))
        except (FileNotFoundError, NotADirectoryError):
            continue
    return out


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


def wildmatch(pattern, icase=False):
    """git's wildmatch with WM_PATHNAME as a compiled regex: `*`, `?` and a bracket stay inside one folder, `**/`,
    `/**/` and a trailing `/**` cross folders, a backslash quotes the next character. None for a pattern git never
    matches (an unclosed bracket, a trailing backslash)."""
    out, i, n = [], 0, len(pattern)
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
            if j - i >= 2 and (i == 0 or pattern[i - 1] == "/") and (j == n or pattern[j] == "/"):
                if j == n:
                    out.append(".*")
                else:
                    out.append("(?:.*/)?")
                    j += 1
            else:
                out.append("[^/]*")
            i = j
        elif c == "?":
            out.append("[^/]")
            i += 1
        elif c == "[":
            body, i = _bracket(pattern, i)
            if body is None:
                return None
            out.append(body)
        else:
            out.append(re.escape(c))
            i += 1
    try:
        return re.compile("".join(out), re.DOTALL | (re.IGNORECASE if icase else 0))
    except re.error:
        return None


def _bracket(pattern, i):
    """The regex of the bracket expression at pattern[i] and the index after it; (None, i) when it does not close."""
    j, n, negate, items = i + 1, len(pattern), False, []
    if j < n and pattern[j] in "!^":
        negate, j = True, j + 1
    first = True
    while j < n and (pattern[j] != "]" or first):
        first = False
        if pattern.startswith("[:", j):
            end = pattern.find(":]", j + 2)
            cls = CLASSES.get(pattern[j + 2:end]) if end > 0 else None
            if cls is None:
                return None, i
            items.append(cls)
            j = end + 2
            continue
        ch = pattern[j]
        if ch == "\\" and j + 1 < n:
            j += 1
            ch = pattern[j]
        if j + 2 < n and pattern[j + 1] == "-" and pattern[j + 2] != "]":
            hi, k = pattern[j + 2], j + 2
            if hi == "\\" and k + 1 < n:
                k += 1
                hi = pattern[k]
            items.append(re.escape(ch) + "-" + re.escape(hi))
            j = k + 1
        else:
            items.append(re.escape(ch))
            j += 1
    if j >= n:
        return None, i
    body = "".join(items)
    return ("[^/" + body + "]" if negate else "(?!/)[" + body + "]"), j + 1


class _Pattern:
    __slots__ = ("regex", "negate", "dir_only", "anchored")


def parse_ignore(text, icase=False):
    """The patterns of a .gitignore-style file, in order."""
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
        p.regex = wildmatch(line, icase)
        if p.regex is not None:
            out.append(p)
    return out


def _decide(patterns, rel, is_dir):
    """True (ignored) / False (negated) by the last pattern that matches `rel` (relative to the patterns' folder),
    else None."""
    base = rel.rsplit("/", 1)[-1]
    for p in reversed(patterns):
        if p.dir_only and not is_dir:
            continue
        if p.regex.fullmatch(rel if p.anchored else base):
            return not p.negate
    return None


class _Ignores:
    """git's ignore answer for a path of the checkout: .gitignore files from the deepest folder above the path up to the
    root, then info/exclude, then core.excludesFile; inside each, the last matching pattern wins; a path in an
    ignored folder is ignored."""

    def __init__(self, checkout, common, config, icase):
        self.checkout, self.icase, self.files = checkout, icase, {}
        self.exclude = self._patterns(os.path.join(common, "info", "exclude"), "its info/exclude")
        excludes = config.get("core.excludesfile")
        if excludes is None:
            excludes = _global_config().get("core.excludesfile")
            what = "the global core.excludesFile"
        else:
            what = "its core.excludesFile"
        if excludes is None:
            path = _default_excludes()
            self.user = self._patterns(_local(path, "the global excludes file"), "the global excludes file") \
                if path else []
        elif excludes:
            path = _expand_user(excludes, what)
            path = path if os.path.isabs(path) else os.path.join(checkout, path)
            self.user = self._patterns(path, what)
        else:
            self.user = []

    def _patterns(self, path, what):
        try:
            st = os.lstat(_local(path, what))
            if not stat.S_ISREG(st.st_mode):  # git does not follow a symbolic link to an ignore file
                return []
            return parse_ignore(_text(path, what), self.icase)
        except (FileNotFoundError, NotADirectoryError):
            return []

    def _gitignore(self, folder):
        if folder not in self.files:
            path = os.path.join(self.checkout, *folder.split("/"), ".gitignore") if folder else \
                os.path.join(self.checkout, ".gitignore")
            self.files[folder] = self._patterns(path, "a .gitignore")
        return self.files[folder]

    def _match(self, rel, is_dir):
        parts = rel.split("/")
        for k in range(len(parts) - 1, -1, -1):
            folder = "/".join(parts[:k])
            hit = _decide(self._gitignore(folder), rel[len(folder) + 1:] if folder else rel, is_dir)
            if hit is not None:
                return hit
        for patterns in (self.exclude, self.user):
            hit = _decide(patterns, rel, is_dir)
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
    __slots__ = ("path", "mode", "oid", "size", "msec", "mnsec", "stage", "unchanged")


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


def read_index(gitdir):
    """(entries, the index file's mtime in ns) of the git dir's index; ([], None) when there is none."""
    path = os.path.join(gitdir, "index")
    try:
        data = _read(path, "its index")
        stamp = os.stat(path).st_mtime_ns
    except FileNotFoundError:
        return [], None
    if len(data) < 32 or data[:4] != b"DIRC":
        raise Unreadable("its index is not an index file")
    version, count = struct.unpack(">II", data[4:12])
    if version not in (2, 3, 4):
        raise Unreadable("its index is version %d" % version)
    end = len(data) - 20
    trailer = data[end:]
    if trailer != b"\0" * 20 and hashlib.sha1(data[:end]).digest() != trailer:
        raise Unreadable("its index is truncated or corrupt (checksum)")
    pos, prev, entries = 12, b"", []
    for _ in range(count):
        start = pos
        if pos + 62 > end:
            raise Unreadable("its index is truncated")
        fields = struct.unpack(">10I", data[pos:pos + 40])
        oid, (flags,) = data[pos + 40:pos + 60], struct.unpack(">H", data[pos + 60:pos + 62])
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
        prev = name
        e = _Entry()
        e.path = name.decode("utf-8", "surrogateescape")
        e.mode, e.size, e.oid = fields[6], fields[9], oid
        e.msec, e.mnsec = fields[2], fields[3]
        e.stage = (flags >> 12) & 3
        e.unchanged = bool(flags & 0x8000 or extended & 0x4000)  # assume-unchanged, skip-worktree
        if e.mode & 0o170000 == 0o040000:
            raise Unreadable("its index is a sparse index")
        entries.append(e)
    while pos + 8 <= end:
        signature, (size,) = data[pos:pos + 4], struct.unpack(">I", data[pos + 4:pos + 8])
        if signature == b"link":
            raise Unreadable("its index is a split index")
        if signature == b"sdir":
            raise Unreadable("its index is a sparse index")
        pos += 8 + size
    if pos != end:
        raise Unreadable("its index is truncated or corrupt")
    return entries, stamp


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
                names = sorted(n for n in os.listdir(folder) if n.endswith(".idx"))
            except (FileNotFoundError, NotADirectoryError):
                names = []
            self.packs = []
            for name in names:
                idx = os.path.join(folder, name)
                with open(idx, "rb") as fh:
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
            with open(idx, "rb") as fh:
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
            fh = open(path, "rb")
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
        with open(pack, "rb") as fh:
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
        objectformat = self.config.get("extensions.objectformat", "sha1").strip().lower()
        if objectformat != "sha1":
            raise Unreadable("it names objects with %s" % objectformat)
        refstorage = self.config.get("extensions.refstorage", "files").strip().lower()
        if refstorage != "files" or os.path.isdir(os.path.join(self.common, "reftable")):
            raise Unreadable("it keeps its refs in a reftable")
        worktree = self.config.get("core.worktree")
        if worktree is not None and self.gitdir == self.common:
            path = os.path.join(self.gitdir, _local(worktree, "its core.worktree"))
            if os.path.normcase(os.path.normpath(path)) != os.path.normcase(os.path.normpath(self.checkout)):
                raise Unreadable("its core.worktree names another folder")
        if os.path.exists(os.path.join(self.common, "objects", "info", "alternates")):
            raise Unreadable("it borrows objects from another repository (objects/info/alternates)")
        self.icase = _true(self.config.get("core.ignorecase", "false"))

    def _dirs(self):
        """(git dir, common git dir) of the checkout."""
        dot = os.path.join(self.checkout, ".git")
        if os.path.isdir(dot):
            return dot, dot
        text = _text(dot, "its .git file").strip()
        if not text.startswith("gitdir:"):
            raise Unreadable("its .git file names no git dir")
        gitdir = _local(text[len("gitdir:"):].strip(), "its .git file")
        gitdir = os.path.normpath(gitdir if os.path.isabs(gitdir) else os.path.join(self.checkout, gitdir))
        try:
            common = _text(os.path.join(gitdir, "commondir"), "its commondir").strip()
        except (FileNotFoundError, NotADirectoryError):
            return gitdir, gitdir
        common = _local(common, "its commondir")
        return gitdir, os.path.normpath(common if os.path.isabs(common) else os.path.join(gitdir, common))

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
            replaced = bool(os.listdir(os.path.join(self.common, "refs", "replace")))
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
            try:
                value = _text(os.path.join(base, *name.split("/")), "a ref").strip()
                continue
            except (FileNotFoundError, NotADirectoryError, IsADirectoryError, PermissionError):
                pass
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
        """The .jsonl files under `dirs` on disk, repo-relative; a folder's symbolic link is not followed."""
        found = set()
        for d in dirs:
            todo = [(os.path.join(self.checkout, *d.split("/")), d)]
            while todo:
                folder, rel = todo.pop()
                try:
                    with os.scandir(folder) as it:
                        items = list(it)
                except (FileNotFoundError, NotADirectoryError):
                    continue
                for item in items:
                    path = rel + "/" + item.name
                    if item.is_dir(follow_symlinks=False):
                        if item.name != ".git":
                            todo.append((item.path, path))
                    elif item.name.endswith(".jsonl"):
                        found.add(path)
                if len(found) + len(todo) > MAX_FILES:
                    raise Unreadable("its Journal folder holds too many files")
        return found

    def changed(self, e, stamp):
        """Whether the tracked file of index entry `e` differs on disk from the index."""
        if e.unchanged:
            return False
        path = os.path.join(self.checkout, *e.path.split("/"))
        try:
            st = os.lstat(path)
        except (FileNotFoundError, NotADirectoryError):
            return True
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
        data = os.fsencode(os.readlink(path)) if link else _read(path, "a Journal")
        if _blob_id(data) == e.oid:
            return False
        return not (b"\r\n" in data and _blob_id(data.replace(b"\r\n", b"\n")) == e.oid)

    def dirty(self, dirs, untracked, ignored):
        prefixes = tuple(d + "/" for d in dirs)
        entries, stamp = read_index(self.gitdir)
        index = {}
        for e in entries:
            if not (e.path.startswith(prefixes) and e.path.endswith(".jsonl")):
                continue
            if e.stage:
                if not untracked:
                    return True  # a conflict
                continue
            index[e.path] = e
        if not untracked:
            if {p: (e.mode, e.oid) for p, e in index.items()} != self.head_files(dirs):
                return True
            if any(self.changed(e, stamp) for e in index.values()):
                return True
        candidates = sorted(p for p in self.disk_files(dirs) if p not in index)
        if not candidates:
            return False
        if ignored:
            return True  # ignored or not, it counts
        rules = _Ignores(self.checkout, self.common, self.config, self.icase)
        return any(not rules.ignored(p) for p in candidates)


def _blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).digest()
