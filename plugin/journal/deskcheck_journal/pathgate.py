"""The one gate between a hook and a file: every file call of the hooks on a path they did not make themselves is made
here, by the rule of the gate's own root table.

The hooks run before the permission decision. A path they take from a pending command, from the payload or from the
files of a repository that is not the project's own may name another machine: a UNC path (`\\\\host\\share`), a
device or NT path (`\\\\?\\`, `\\\\.\\`, `\\??\\UNC\\`), or a plain-looking drive path through a junction or a symbolic
link that leads to one. Opening any of them can send the developer's credentials to that machine. So:

- a path is let through only as a plain local path: a drive path (off Windows, a path from the root) with no NT or
  device prefix, no Windows device name (CON, NUL, COM1, ...) and no character Windows does not allow in a name;
  it is normalised by its text (no realpath, no resolve: those follow links; real() alone does, for a folder
  check() has let through), and the OS is given that form only;
- each of its folders is then asked with lstat, from the drive's root down: a link (a symbolic link, a junction -
  any reparse point that names another path) is refused; the last part too, unless the call does not follow it
  (lstat). A part that does not exist ends the walk: the read itself then fails as the OS says;
- the gate's root table (roots()) names the folders whose own parts are not asked - a project kept under a junction
  is the developer's own choice - and where a hook may write. The parts a path shares with a root (the folders from
  the drive's root down to where the two part) are not asked either, wherever the path goes after them: a temp folder
  or a projects folder spelled through a junction is the developer's spelling, for every path below it. One rule, the
  same for every caller:
    own      the project's own checkout (CLAUDE_PROJECT_DIR, its checkout root) and its git common dir - without
             CLAUDE_PROJECT_DIR (a hook or the helper run by hand) this process's folder and the folder that stands
             for the project (anchor()): read, write
    state    the hooks' state folders, by name (the Journal's - DESKCHECK_JOURNAL_STATE_DIR, else deskcheck-journal in
             the temp folder - and the host rule's deskcheck-hostrule there; either one in the user's own cache folder
             instead (CACHE_FOLDERS) while the temp folder's is not private_folder(); and the host rule's spare markers,
             SPARE_FOLDER in the user's cache folder; NO_FOLDER for one that is private in neither):
             read, write
    config   the plugin's own folder, this machine's %ProgramData%\\Deskcheck and the user's Claude Code folder
             (CLAUDE_CONFIG_DIR, else ~/.claude): read
  every other path is read only, as a plain drive path with no link on the way, and never a process or a process's
  folder (ownrepo starts the hooks' only processes, in the own checkout).

Below a root the parts are still asked: a link inside the project is refused here (the Journal's writer, helper,
follows it in its own checkout - a stated limit). A refused path raises Refused, an OSError, so a caller's
`except OSError` takes it as a path it cannot read.

Two spellings of one folder (a junction, an 8.3 name, the resolved path) are one folder only by the gate: same() says
whether two paths are one folder, relative() names a path's place inside a folder (by the text first, else by the
identity of the folder's ancestors), and key() names a state file kept for a folder (its identity, so every spelling
finds one file). A path relation by text outside this module is a test failure unless the test names it with its
reason. The environment variables the table is built from - CLAUDE_PROJECT_DIR, CLAUDE_CONFIG_DIR, the Journal's
state folder override, %ProgramData%, the temp and the user's cache folder - are read here and nowhere else
(project_dir(), claude_config(), journal_state_dir(), hostrule_state_dir(), hostrule_spare_dir(), machine_dir(),
readiness_record()); a relative state folder is made absolute on this process's folder once.

Stdlib only; the host rule imports it from the Journal's folder."""
import ntpath
import os
import posixpath
import re
import stat
import time

WINDOWS = os.name == "nt"
ADMINISTRATORS = "S-1-5-32-544"  # the built-in group's SID, the same on every machine
# Who a state folder made here is given to, beside the user (_make_own): SYSTEM and Administrators.
MADE_FOR_SIDS = ("S-1-5-18", ADMINISTRATORS)
# Who may stand in the access list of a folder that is private to its user, beside the user: those, and "whoever owns
# it" (CREATOR OWNER, OWNER RIGHTS).
PRIVATE_SIDS = MADE_FOR_SIDS + ("S-1-3-0", "S-1-3-4")
NAME_SURROGATE = 0x20000000  # the reparse tag bit of a link: a symbolic link, a junction (a mount point)
# Windows' device names, a name's part before its first dot (trailing spaces dropped): on some Windows versions CON.txt is
# the console too.
# The same list as the runner's CaseFile.IsDeviceName and the fleet's Test-GuiFleetPlainLeafName: change the three
# together.
DEVICES = re.compile(r"^(?:con|prn|aux|nul|conin\$|conout\$|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3])$",
                     re.IGNORECASE)
BAD_CHARS = re.compile(r'[<>:"|?*\x00-\x1f]')

OWN, STATE, CONFIG = "own", "state", "config"
WRITABLE = (OWN, STATE)
# The state folders, by name, in the temp folder (the Journal's may be moved by DESKCHECK_JOURNAL_STATE_DIR).
JOURNAL_STATE_ENV = "DESKCHECK_JOURNAL_STATE_DIR"
STATE_FOLDERS = ("deskcheck-journal", "deskcheck-hostrule")
# Their names in the user's cache folder, which holds no state folder by a name of STATE_FOLDERS: one that is there may
# be an older version's, with the rights of the folder above it, and would be refused (private_folder).
CACHE_FOLDERS = {"deskcheck-journal": "deskcheck-journal-state", "deskcheck-hostrule": "deskcheck-hostrule-state"}
# The spare copy of every host rule exception marker (each ask writes both), in the user's cache folder: losing the
# state folder (a temp folder wiped, the call's own delete) loses no marker (deskcheck_hostrule.marker_path). Like
# CACHE_FOLDERS' it holds the state folder's name, which the host rule's pre-filter looks for (TRIGGER_TEXT).
SPARE_FOLDER = "deskcheck-hostrule-spare"
LOCAL_APPDATA = "%LOCALAPPDATA%"  # as a setting may begin (below_local_appdata)
MACHINE_FOLDER = "Deskcheck"  # in %ProgramData%: the machine's Journal settings and the fleet readiness record
READINESS_RECORD = "fleet-readiness.json"
# The plugin's own folder: skills/claude in a checkout, <plugins>/cache/<market>/<plugin>/<version> when installed.
PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# The state folder where neither the temp folder's nor the user's cache folder's may be used (own_folder): a name below
# this file, so no folder can ever be there and every read, write and mkdir in it fails with an OSError.
NO_FOLDER = os.path.join(os.path.abspath(__file__), "no-state-folder")
# What the root table is computed from: it is computed again when one of these changes.
_ENV_KEYS = ("CLAUDE_PROJECT_DIR", JOURNAL_STATE_ENV, "TMPDIR", "TEMP", "TMP", "ProgramData", "CLAUDE_CONFIG_DIR",
             "HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_CACHE_HOME")
_ROOTS = {}  # (env, this process's folder without a project, the anchors) -> [(folder key, kind)]
_BUILDING = []  # the table is being computed: the project's own files are read with the partial table
_ANCHORS = []  # without CLAUDE_PROJECT_DIR: the folders that stand for the project (anchor())


class Refused(OSError):
    """The path is not a plain local path, or leads through a link, or is no place a hook may write: it is never
    opened."""


class TooLarge(Refused):
    """The file is over the reader's limit."""


def _text(path):
    if isinstance(path, bytes):
        path = os.fsdecode(path)
    return os.fspath(path) if path is not None else ""


def _normal(path):
    """`path` as a plain local path, normalised by its text, or Refused."""
    p = _text(path)
    if not p or "\0" in p:
        raise Refused("no path")
    if re.match(r"^[\\/]{2}|^[\\/]\?\?[\\/]", p):  # UNC, \\?\, \\.\, //?/, \??\ (NT): another machine or a device
        raise Refused("not a plain local path: %s" % p)
    if not WINDOWS:
        if not p.startswith("/"):
            raise Refused("not an absolute path: %s" % p)
        return posixpath.normpath(p)
    if not re.match(r"^[A-Za-z]:[\\/]", p):
        raise Refused("not an absolute drive path: %s" % p)
    full = ntpath.normpath(p)
    for part in full[3:].split("\\") if len(full) > 3 else []:
        if BAD_CHARS.search(part) or part.endswith((".", " ")) or DEVICES.match(part.split(".")[0].rstrip(" ")):
            raise Refused("not a plain local path: %s" % p)
    return full


def form(path):
    """`path` as a plain local path by its spelling alone (Refused otherwise); nothing is asked of the OS."""
    return _normal(path)


def _key(path):
    return os.path.normcase(path).rstrip("\\/")


# -- the root table ----------------------------------------------------------------------------------------------
def temp_dir():
    """The temp folder as tempfile finds it, without importing tempfile (~20 ms, more than a skipped hook costs): the
    first of TEMP, TMP - and TMPDIR before them off Windows - that names a folder. Windows never reads TMPDIR: Git
    Bash hands a hook TMPDIR=/tmp, which a Windows Python reads as \\tmp on the current drive, a folder any user may
    create. Where none names a folder: on Windows the user's own AppData\\Local\\Temp (the first folder tempfile
    tries after the variables) while it is a folder, else the user's cache folder (cache_dir) - never
    tempfile.gettempdir(), which reads TMPDIR on Windows too and goes on to shared folders (C:\\TEMP, \\tmp); off
    Windows tempfile.gettempdir()."""
    for name in ("TEMP", "TMP") if WINDOWS else ("TMPDIR", "TEMP", "TMP"):
        value = os.environ.get(name)
        if value and os.path.isdir(value):
            return os.path.abspath(value)
    if WINDOWS:
        own = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp")
        return os.path.abspath(own) if os.path.isdir(own) else cache_dir()
    import tempfile
    return tempfile.gettempdir()


def cache_dir():
    """The user's own cache folder: %LOCALAPPDATA% on Windows, else $XDG_CACHE_HOME, else ~/.cache."""
    base = os.environ.get("LOCALAPPDATA") if WINDOWS else None
    return base or os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")


def below_local_appdata(setting):
    """What follows `%LOCALAPPDATA%/` in a setting's text (any case, either slash), "" for the variable alone; None for
    a setting that does not begin with it."""
    head, _, rest = setting.replace("\\", "/").partition("/")
    return rest if head.upper() == LOCAL_APPDATA else None


def in_local_appdata(rest):
    """The path of `rest` (below_local_appdata) under %LOCALAPPDATA%, or None where that is not set."""
    base = os.environ.get("LOCALAPPDATA")
    return os.path.join(base, *rest.split("/")) if base else None


def private_folder(path, make=True):
    """True when `path` is a folder fit to hold the user's state: made here for this user alone (_make_own) when it is
    missing, then a real folder - not a link or a junction - owned by this user. On POSIX a folder of this user's with a bit
    for the group or others is changed to mode 0700 and kept (_made_private). On Windows one rule holds for every place,
    the user's own profile too (a program may have let another account into its Temp): the owner is this user or
    Administrators (_owned: an elevated process's folders are theirs, and an administrator reaches any folder), the
    access list lets nobody else in (_open_to_others), and this process may list and write the folder (_shut_out). What
    cannot be read - the owner, the list, this user's SID, all of them in a Python without ctypes - makes a folder not
    fit. Such a folder is passed over, never changed: what others put into an open one would stay there.
    A folder that is there is checked, whatever the error of making it; one this user may not even look at (another
    user's in C:\\Windows\\Temp) is not fit, nor is one that can be neither made nor found (an unwritable temp folder, or
    another user took the folder away between the two calls and can put it back). `path` is a plain
    local path (_normal), else not fit. Without `make` (a reader) nothing is made or changed: None for a missing
    folder, and for one of this user's that would need its mode changed - neither is settled until a writer's call. A
    missing one that no writer could make, for want of the user's SID (user_known), is not fit for a reader either."""
    try:
        path = _normal(path)
    except Refused:
        return False
    if make and not os.path.lexists(path):
        try:
            _make_own(path)
        except OSError:  # there by now, or not to be made: lstat tells (a folder being deleted gives "access denied")
            pass
    try:
        info = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False if make or not user_known() else None
    except OSError:
        return False
    if not stat.S_ISDIR(info.st_mode) or is_link(info) or getattr(info, "st_file_attributes", 0) & 0x400:
        return False  # a file, a link, any reparse point
    if WINDOWS:
        try:
            return _owned(path) and not _open_to_others(path) and not _shut_out(path)
        except ImportError:  # no ctypes: nothing of it can be read
            return False
    if info.st_uid != os.geteuid():
        return False
    if info.st_mode & 0o077:
        return _made_private(path) if make else None
    return True


def _make_own(path):
    """Makes the folder at `path` for this user alone; an OSError when it cannot. POSIX: mode 0700. Windows: an access
    list of its own, there from the start, with nothing inherited: SYSTEM, Administrators and this user by SID.
    os.mkdir(path, 0o700) does not serve there: Python before 3.11.10 and 3.12.4 ignores the mode, so the folder takes
    the rights of the one above it (in C:\\Temp every signed-in user's), and a later one names the folder's owner instead
    of the user - Administrators for a folder an elevated process makes, which shuts out the user's other processes.
    Where the user's SID is not to be had nothing is made (_known_user): private_folder would refuse the folder."""
    if not WINDOWS:
        os.mkdir(path, 0o700)
        return
    user = _known_user()
    import ctypes
    from ctypes import wintypes

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("descriptor", ctypes.c_void_p), ("inherit", wintypes.BOOL)]
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    descriptor = ctypes.c_void_p()
    # P: protected, nothing inherited; OICI: for the files and folders made inside too; FA: full control
    rules = "D:P" + "".join("(A;OICI;FA;;;%s)" % sid for sid in MADE_FOR_SIDS + (user,))
    if not advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(  # 1: SDDL_REVISION_1
            wintypes.LPCWSTR(rules), 1, ctypes.byref(descriptor), None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        attributes = SecurityAttributes(ctypes.sizeof(SecurityAttributes), descriptor, False)
        if not kernel32.CreateDirectoryW(wintypes.LPCWSTR(path), ctypes.byref(attributes)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel32.LocalFree(descriptor)


def user_known():
    """False where this user's SID cannot be read (Windows), so no state folder is made or used; True off Windows."""
    if WINDOWS:
        try:
            _known_user()
        except OSError:
            return False
    return True


def _known_user():
    """This user's SID (Windows); an OSError when it cannot be read, also in a Python without ctypes."""
    try:
        user = user_sid()
    except ImportError:
        user = None
    if user is None:
        raise OSError("the user's SID cannot be read")
    return user


def _shut_out(path):
    """True when this process may not list the folder at `path` and make files and folders in it (Windows): one an
    elevated session made with a Python that gives it to its owner alone (_make_own) is closed to the user's other
    sessions, and their writes would fail. Asked without a change to the folder, so a reader and a writer get one answer.
    The rights are asked of the access list, not by opening the folder: a process whose backup and restore privileges
    are switched on (an elevated one started from Git Bash) opens every folder, and still makes no file in a closed one."""
    try:
        with os.scandir(path):
            pass
    except OSError:
        return True
    return not _granted(path, 7)  # FILE_LIST_DIRECTORY | FILE_ADD_FILE | FILE_ADD_SUBDIRECTORY


def _granted(path, wanted):
    """True when the access list of the folder at `path` gives this process every right of `wanted` (Windows), its
    privileges not counted; False when the list cannot be read. An ImportError in a Python without ctypes."""
    import ctypes
    from ctypes import wintypes
    advapi32, kernel32 = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    advapi32.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    advapi32.DuplicateToken.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.POINTER(wintypes.HANDLE))
    advapi32.AccessCheck.argtypes = (ctypes.c_void_p, wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p,
                                     ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
                                     ctypes.POINTER(wintypes.BOOL))
    descriptor, token, asking = ctypes.c_void_p(), wintypes.HANDLE(), wintypes.HANDLE()
    # SE_FILE_OBJECT = 1; OWNER | GROUP | DACL_SECURITY_INFORMATION = 7: AccessCheck needs all three
    if advapi32.GetNamedSecurityInfoW(wintypes.LPCWSTR(path), 1, 7, None, None, None, None, ctypes.byref(descriptor)):
        return False
    try:
        # TOKEN_DUPLICATE | TOKEN_QUERY = 10; AccessCheck takes an impersonation token, SecurityIdentification = 1
        if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), 10, ctypes.byref(token)) \
                or not advapi32.DuplicateToken(token, 1, ctypes.byref(asking)):
            return False
        # a file's GENERIC_MAPPING: FILE_GENERIC_READ, FILE_GENERIC_WRITE, FILE_GENERIC_EXECUTE, FILE_ALL_ACCESS
        mapping = (wintypes.DWORD * 4)(0x120089, 0x120116, 0x1200A0, 0x1F01FF)
        privileges, size = (wintypes.DWORD * 64)(), wintypes.DWORD(256)
        given, allowed = wintypes.DWORD(), wintypes.BOOL()
        return bool(advapi32.AccessCheck(descriptor, asking, wanted, mapping, privileges, ctypes.byref(size),
                                         ctypes.byref(given), ctypes.byref(allowed)) and allowed.value)
    finally:
        for handle in (asking, token):
            if handle.value:
                kernel32.CloseHandle(handle)
        kernel32.LocalFree(descriptor)


def _open_to_others(path):
    """True when the access list of the folder at `path` allows anything to anyone but this user and PRIVATE_SIDS
    (Windows), to the files and folders made in it too; also when there is no list (everyone may do everything), when
    it cannot be read, and for an entry of a kind not known here. What an entry denies is not weighed. An ImportError
    in a Python without ctypes."""
    import ctypes
    from ctypes import wintypes
    user = user_sid()
    if user is None:
        return True
    advapi32, kernel32 = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    dacl, descriptor = ctypes.c_void_p(), ctypes.c_void_p()
    # SE_FILE_OBJECT = 1, DACL_SECURITY_INFORMATION = 4
    if advapi32.GetNamedSecurityInfoW(wintypes.LPCWSTR(path), 1, 4, None, None, ctypes.byref(dacl), None,
                                      ctypes.byref(descriptor)):
        return True
    try:
        if not dacl.value:
            return True
        count = ctypes.c_ushort.from_address(dacl.value + 4).value  # ACL.AceCount
        for index in range(count):
            ace = ctypes.c_void_p()
            if not advapi32.GetAce(dacl, index, ctypes.byref(ace)):
                return True
            kind = ctypes.c_ubyte.from_address(ace.value).value  # ACE_HEADER.AceType
            if kind == 1:  # ACCESS_DENIED_ACE_TYPE
                continue
            # ACCESS_ALLOWED_ACE_TYPE: a header and a mask of 4 bytes each, then the SID
            if kind != 0 or _sid_text(ctypes.c_void_p(ace.value + 8)) not in (user,) + PRIVATE_SIDS:
                return True
        return False
    finally:
        kernel32.LocalFree(descriptor)


def _owned(path):
    """True when the folder at `path` belongs to this user or to Administrators (Windows); False when that cannot be
    read, also in a Python without ctypes."""
    try:
        owner = _owner(path)
        return owner is not None and (owner == ADMINISTRATORS or owner == user_sid())
    except (ImportError, OSError):
        return False


def _made_private(path):
    """True when the folder at `path` - not a link, owned by this user - is now mode 0700: opened without following a
    link (a link put in its place since the lstat fails to open), checked again, then changed."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return False
    try:
        if os.fstat(fd).st_uid != os.geteuid():
            return False
        os.fchmod(fd, 0o700)
        return True
    except OSError:
        return False
    finally:
        os.close(fd)


def own_folder(name, make=True):
    """Folder `name` in the user's own cache folder (cache_dir()), checked as the temp folder's is (private_folder,
    once per process): where the temp folder's is not private to the user. NO_FOLDER when this one is not either (a
    link, another user's, one that cannot be made): there is no third place, and a caller meets the OSError of a folder
    that cannot be written. The cache folder itself is made where it is missing, and may be reached through a link (the
    user's own choice); a check that failed before it was made (temp_dir() is the cache folder where Windows has no
    temp folder) is asked again. On Windows it is not made either where the user's SID cannot be read (_known_user).
    Without `make` nothing is made; a folder that is missing is named."""
    folder = os.path.join(cache_dir(), name)
    if make and not _CHECKED.get(folder):
        try:
            above = os.path.dirname(_normal(folder))
            if not os.path.isdir(above):
                if WINDOWS:
                    _known_user()
                os.makedirs(above, exist_ok=True)
                _CHECKED.pop(folder, None)
        except OSError:  # private_folder then cannot make its folder there
            pass
    return NO_FOLDER if _fit(folder, make) is False else folder


_CHECKED = {}  # a state folder -> private (used) or not, once per process; None: not settled by a reader's look


def _fit(folder, make):
    """private_folder(folder, make), asked once per process (_CHECKED); None, from a reader's look only, is asked again
    by the first writer's call."""
    if _CHECKED.get(folder) is None and (make or folder not in _CHECKED):
        _CHECKED[folder] = private_folder(folder, make)
    return _CHECKED[folder]


def _state_folder(name, make=True):
    """Folder `name` in the temp folder while it is private_folder(), else CACHE_FOLDERS' in the user's own cache folder
    (own_folder; NO_FOLDER when that is not private either): another user who reached the temp folder's first must not
    read or forge the state there."""
    return state_folder_choice(name, make)[1]


def state_folder_choice(name, make=True):
    """(the temp folder's `name`, the folder used) of state folder `name` (STATE_FOLDERS): the two differ when the
    temp folder's is not private to the user and the user's cache folder's is used instead, or NO_FOLDER. Checked once
    per process (_fit); the session-start check names a folder passed over from this, not from a check of its own. Without
    `make` (a reader: the root table, a quick look for a file) a temp folder's that is not there yet is named, not
    made or checked - it holds nothing to read; _CHECKED keeps None for it, and the first writer's call makes and
    checks it - and a folder in the cache folder is named, not made. Where the cache folder stands in for the temp
    folder (temp_dir()) both are its own, by the name it has there."""
    temp, own = temp_dir(), CACHE_FOLDERS[name]
    if temp == cache_dir():
        return os.path.join(temp, own), own_folder(own, make)
    default = os.path.join(temp, name)
    # the cache folder's is made on a writer's call, also after a reader's call chose it
    return default, own_folder(own, make) if _fit(default, make) is False else default


def journal_state_dir(make=True):
    """The Journal's state folder: DESKCHECK_JOURNAL_STATE_DIR (made absolute on this process's folder once, here: a
    relative value names the same folder for every reader of this process), else deskcheck-journal in the temp
    folder while it is private to the user, else CACHE_FOLDERS' in the user's cache folder, else NO_FOLDER
    (_state_folder; `make` as there). The override is the user's word and is not checked."""
    folder = os.environ.get(JOURNAL_STATE_ENV)
    return os.path.abspath(str(folder)) if folder else _state_folder(STATE_FOLDERS[0], make)


def journal_state_overridden():
    """True when DESKCHECK_JOURNAL_STATE_DIR names the Journal's state folder (no temp-folder rule applies to it)."""
    return bool(os.environ.get(JOURNAL_STATE_ENV))


def hostrule_state_dir(make=True):
    """The host rule's state folder: deskcheck-hostrule in the temp folder while it is private to the user, else
    CACHE_FOLDERS' in the user's cache folder, else NO_FOLDER (_state_folder, `make` as there; no override)."""
    return _state_folder(STATE_FOLDERS[1], make)


def hostrule_spare_dir(make=True):
    """The folder of the host rule's spare markers: SPARE_FOLDER in the user's cache folder, checked and
    made like the other own folders (own_folder), or NO_FOLDER: a marker then has no spare copy."""
    return own_folder(SPARE_FOLDER, make)


def claude_config():
    """The user's Claude Code folder: CLAUDE_CONFIG_DIR, else ~/.claude."""
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def plugin_dir():
    """The plugin's own folder (PLUGIN)."""
    return PLUGIN


def project_dir():
    """CLAUDE_PROJECT_DIR as Claude Code gives it, or None: the one reader of the variable."""
    return os.environ.get("CLAUDE_PROJECT_DIR") or None


def machine_dir():
    """This machine's Deskcheck folder, %ProgramData%\\Deskcheck, or None where there is no ProgramData."""
    base = os.environ.get("ProgramData")
    return os.path.join(base, MACHINE_FOLDER) if base else None


def rules_file():
    """Setup's record-rules.json (the record step's Set-DeskcheckFleetRecord.ps1 and SetupCommon.ps1 read it): the
    one source of the owners trusted in the machine folder."""
    return os.path.join(PLUGIN, "setup", "record-rules.json")


RULES_LIMIT = 64 * 1024


def trusted_owners(path=None):
    """The owners an unelevated agent is not (Administrators, SYSTEM): `trusted_owners` of setup's record-rules.json
    (rules_file(); UTF-8, a byte-order mark allowed). None for a file that is missing or cannot be read, or a list that
    is empty or no list of non-blank strings (setup's Get-RecordRules refuses it too): no owner is trusted on a guess.
    The one reader for the host rule's session start and the Journal's machine file (machine_distrust)."""
    import json
    try:
        owners = json.loads(read_text(path or rules_file(), RULES_LIMIT, encoding="utf-8-sig",
                                      errors="strict")).get("trusted_owners")
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(owners, list) or not owners or not all(isinstance(o, str) and o.strip() for o in owners):
        return None
    return frozenset(owners)


class MachineLook:
    """What one look at the machine file (machine_look) gave: `why` it is not trusted (machine_distrust's kinds) or
    None; `mtime`, None where there is no file, or none the look could tell; `data`, its bytes, only of a trusted file
    and only when asked for; `error`, the OSError that kept a trusted file's bytes from being read, or a trusted folder
    another process has open for a rename from being held (`mtime` None then)."""
    __slots__ = ("why", "mtime", "data", "error")

    def __init__(self, why=None, mtime=None, data=None, error=None):
        self.why, self.mtime, self.data, self.error = why, mtime, data, error


def machine_look(path, limit=None):
    """The one reader of a file in the machine folder, %ProgramData%\\Deskcheck: a MachineLook, with the file's bytes
    when `limit` (the most it may hold) is given. The folder is opened first and judged on its own handle; while that
    handle is open nobody can rename or delete the folder. The file is then opened once, and its attributes, owner,
    place, mtime and bytes all come from that one handle, so whatever happens to the names meanwhile, no byte is read
    of a file that was not judged. A folder or file that is not there is no file, and is trusted: nothing of it is
    read. A folder that is not trusted is looked into no further. A folder that is not there is asked about by its name
    alone: the open needs ctypes, whose import costs a hook process about 13 ms."""
    if not WINDOWS:
        return _plain_look(path, limit)
    try:
        folder, error = check(os.path.dirname(path), follow=False), None
        lstat(folder)
        try:
            held = _hold(folder, "folder")
        except OSError as failed:
            if getattr(failed, "winerror", None) != 32:  # ERROR_SHARING_VIOLATION
                raise
            error, held = failed, _hold(folder, "facts")  # in use for a rename: still judged, not looked into
    except FileNotFoundError:
        return MachineLook()
    except (ImportError, OSError, ValueError):  # no ctypes, a link before it (check()), one that does not open
        return MachineLook("unreadable")
    try:
        why = machine_distrust(held, folder)
        if why or error is not None:
            return MachineLook(why, error=None if why else error)
        return _file_look(os.path.join(folder, os.path.basename(path)), held, limit)
    finally:
        os.close(held)


def _file_look(path, folder, limit):
    """machine_look() of the file at `path` in the trusted folder held open as `folder`: a file that is no longer in its
    place at the end (deleted or replaced meanwhile) is looked at once more."""
    look, in_place = _one_look(path, folder, limit)
    return look if in_place else _one_look(path, folder, limit)[0]


def _one_look(path, folder, limit):
    """(the MachineLook of one open of the file, whether the file was in its place at the end)."""
    error = None
    try:
        try:
            held = _hold(path, "facts" if limit is None else "file")
        except FileNotFoundError:
            raise
        except OSError as failed:  # its bytes cannot be read (another process locks it): still judged
            if limit is None:
                raise
            error, held = failed, _hold(path, "facts")
    except FileNotFoundError:
        return MachineLook(), True
    except OSError:
        return MachineLook("unreadable"), True
    try:
        why, data = machine_distrust(held, path), None
        try:
            mtime = _held_stat(held, path).st_mtime_ns  # before the bytes: a write during the read is a newer mtime
            if why is None and not _held_in(held, folder):  # the folder became a junction in place, after its own check
                return MachineLook("link", mtime), False
        except OSError:
            return MachineLook("unreadable"), False
        if why is None and limit is not None and error is None:
            try:
                data = _held_read(held, limit, path)
            except OSError as failed:
                error = failed
        return MachineLook(why, mtime, data, None if why else error), True
    finally:
        os.close(held)


def _plain_look(path, limit):
    """machine_look() off Windows, where there is no %ProgramData% and no owner to ask: the file, if there is one."""
    try:
        mtime = stat_of(path).st_mtime_ns
    except (OSError, ValueError):
        return MachineLook()
    if limit is None:
        return MachineLook(None, mtime)
    try:
        return MachineLook(None, mtime, read_bytes(path, limit))
    except OSError as failed:
        return MachineLook(None, mtime, None, failed)


def machine_distrust(held, path):
    """Why a folder or file of the machine folder, open as the descriptor `held` (_hold; `path` names it), is not to be
    trusted, or None. The rule's other copies are setup's Get-MachinePathDistrust (lib/MachinePathTrust.ps1) and the
    runner's MachineFileTrust.cs; its table, tests/fixtures/machine-trust.tsv in Deskcheck's source, marks where
    those two still differ. %ProgramData% lets every account create a file there, and its creator owns it, so a
    path is trusted when it does not exist (machine_look), or when it is no reparse point (a junction or a link) and
    its owner is one of record-rules.json's trusted_owners or the account that runs. The kind: "link", "unreadable"
    (the path, its owner, or record-rules.json), "no-owner" (it has none) or "owner" (another account's)."""
    try:
        if _held_stat(held, path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return "link"
        sid = _held_owner(held, path)
    except (ImportError, OSError):
        return "unreadable"
    if sid is None:
        return "no-owner"
    try:
        if sid == user_sid():  # the account that runs, before the rules file: it needs no list
            return None
    except (ImportError, OSError):
        pass
    trusted = trusted_owners()
    if trusted is None:
        return "unreadable"
    return None if sid in trusted else "owner"


def readiness_record():
    """The fleet readiness record's path on this machine (in machine_dir()), or None where there is no ProgramData."""
    folder = machine_dir()
    return os.path.join(folder, READINESS_RECORD) if folder else None


def has_readiness_record(path=None):
    """This machine has a fleet readiness record: the one test of it, for the host rule, its warning when it cannot run
    and the look for a used exception. `path`: the record's own when the caller already has it."""
    path = path or readiness_record()
    return bool(path) and lexists(path)


def roots():
    """The gate's root table: [(folder, kind)] - kind OWN, STATE or CONFIG (see the module's docstring). Computed once
    per set of the variables it comes from (the project's checkout read through ownrepo; without CLAUDE_PROJECT_DIR
    this process's folder and the anchors)."""
    project = project_dir()
    here = None if project else _here()
    # a relative override is made absolute here; either may be in the user's cache folder (_state_folder); the table
    # only names the state folders, never makes one (a writer's own call makes and checks it)
    state = (journal_state_dir(make=False), hostrule_state_dir(make=False))
    cache = (tuple(os.environ.get(k) for k in _ENV_KEYS), here, None if project else tuple(_ANCHORS), state)
    table = _ROOTS.get(cache)
    if table is not None:
        return table
    table = []

    def add(folder, kind):
        try:
            entry = (_key(_normal(folder)), kind)
        except Refused:  # no folder (None), or not a plain local path
            return
        if _is_drive_root(entry[0]):  # never the whole drive (a hook run in C:\ without a project)
            return
        if entry not in table:
            table.append(entry)
    if project:
        add(project, OWN)
    else:
        for folder in ([here] if here else []) + list(_ANCHORS):
            add(folder, OWN)
    # every row of a state or config folder is one named function of this module, the one its owner calls too
    add(journal_state_dir(make=False), STATE)
    add(hostrule_state_dir(make=False), STATE)
    add(hostrule_spare_dir(make=False), STATE)
    add(plugin_dir(), CONFIG)
    add(machine_dir(), CONFIG)  # None (no ProgramData) adds nothing
    add(claude_config(), CONFIG)
    if _BUILDING:  # the project's own files, read while the table is computed: the partial table answers
        return table
    if project:
        _BUILDING.append(True)
        try:
            from . import ownrepo
            own = ownrepo.project_checkout()
        except Exception:
            own = None
        finally:
            _BUILDING.pop()
        if own is not None:
            add(own.root, OWN)
            add(own.common, OWN)
    _ROOTS[cache] = table  # kept also when the project has no checkout: forget() after a test makes one
    return table


def _is_drive_root(key):
    """True for a root key that names a whole drive (`c:`) or, off Windows, the root (an empty key)."""
    return not key or (WINDOWS and len(key) == 2 and key[1] == ":")


def _here():
    try:
        return os.getcwd()
    except OSError:
        return None


def anchor(folder):
    """Without CLAUDE_PROJECT_DIR (the helper run by hand), `folder` stands for the project: a root of the table, its
    own spelling (a junction on its way) the developer's. With CLAUDE_PROJECT_DIR it changes nothing."""
    if project_dir() or not folder:
        return
    try:
        key = _normal(folder)
    except Refused:
        return
    if key not in _ANCHORS:
        _ANCHORS.append(key)


def forget():
    """Compute the root table again at the next call, with no anchor (a test that changed the project's files)."""
    _ROOTS.clear()
    del _ANCHORS[:]


def _root_of(full):
    """(length, kind) of the longest root `full` lies in; (0, None) for none."""
    best = (0, None)
    key = _key(full)
    for folder, kind in roots():
        if (key == folder or key.startswith(folder + os.sep)) and len(folder) > best[0]:
            best = (len(folder), kind)
    return best


def _shared(full):
    """The length of the longest run of whole parts, from the drive's root, that `full` shares with a root of the
    table (the root itself when `full` lies in it): those parts are not asked."""
    sep = "\\" if WINDOWS else "/"
    key = _key(full).split(sep)
    best = 0
    for folder, _ in roots():
        parts, n = folder.split(sep), 0
        while n < min(len(key), len(parts)) and key[n] == parts[n]:
            n += 1
        if n:
            best = max(best, len(sep.join(key[:n])))
    return best


def is_link(st):
    """True for an lstat result of a symbolic link or a junction (any reparse point that names another path)."""
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_reparse_tag", 0) & NAME_SURROGATE)


def _links(full, skip, follow):
    """lstat each part of `full` longer than `skip` characters (the root it lies in); Refused at a link (the last part
    only when `follow`)."""
    sep = "\\" if WINDOWS else "/"
    root_len = 3 if WINDOWS else 1
    i = max(skip, root_len - 1)
    while i < len(full):
        j = full.find(sep, i + 1)
        j = len(full) if j < 0 else j
        part = full[:j]
        last = j >= len(full)
        if len(part) > skip:
            try:
                st = os.lstat(part)
            except (FileNotFoundError, NotADirectoryError):
                return
            if is_link(st) and (follow or not last):
                raise Refused("leads through a link: %s" % part)
        i = j


def check(path, follow=True):
    """`path` as a plain local path the OS may be given (Refused otherwise). `follow`: the call follows the last part
    (open, listdir, stat); lstat does not."""
    full = _normal(path)
    _links(full, _shared(full), follow)
    return full


def same(a, b):
    """True when `a` and `b` are one file or folder: both let through by check(), and the same text (normalised), or
    the same file by lstat (the volume's serial and a non-zero file id) - a junction's spelling, an 8.3 name and the
    resolved path of one folder are the same. A root of the table whose last part is a link (CLAUDE_PROJECT_DIR naming
    a junction itself) is the developer's spelling: its last part is followed (os.stat), so it is the same as the
    folder it leads to. Any other link at the end is not followed. False for a path check() refuses or one that is not
    there."""
    try:
        a, b = check(a, follow=False), check(b, follow=False)
    except (OSError, ValueError):
        return False
    if _key(a) == _key(b):
        return True
    ia = identity(a)
    return ia is not None and ia == identity(b)


def relative(path, container):
    """`path` relative to the folder `container` (os.sep between its parts; "" for the folder itself), or None when it
    does not lie in it. Within one spelling by the text; across spellings (a junction, an 8.3 name, the resolved path)
    when one of the path's folders is `container` by identity (same()). A path named through a link that no root of
    the table names is refused by the gate, so it lies in no folder (a stated limit: the gate follows no link)."""
    try:
        p, c = _normal(path), _normal(container)
    except Refused:
        return None
    kp, kc = os.path.normcase(p), _key(c)
    if kp == kc:
        return ""
    if kp.startswith(kc + os.sep):
        return _long_tail(c, p[len(kc) + 1:].split(os.sep))
    want = identity(c)
    if want is None:
        return None
    tail, above = [], p
    while True:
        parent = os.path.dirname(above)
        if parent == above:
            return None
        tail.insert(0, os.path.basename(above))
        above = parent
        if identity(above) == want:
            return _long_tail(c, tail)


def within(path, folder):
    """True when `path` is `folder` itself or lies in it, in any spelling: `path` or a folder above it is same() as it.
    It lists no folder, so its cost is the depth of the path alone."""
    try:
        here = _normal(path)
    except Refused:
        return False
    while not same(here, folder):
        parent = os.path.dirname(here)
        if parent == here:
            return False
        here = parent
    return True


def _long_tail(folder, parts):
    """`parts` below `folder`, os.sep between them, each by its long name: on Windows a part with a `~` (the form of a
    generated 8.3 name) that the folder holds under no such name is the entry that is the same file (by identity),
    each folder listed through the gate. A part that is not there keeps its text."""
    out = []
    for part in parts:
        name = part
        if WINDOWS and "~" in part:
            try:
                names = listdir(folder)
            except OSError:
                names = None
            if names is not None and os.path.normcase(part) not in {os.path.normcase(n) for n in names}:
                want = identity(os.path.join(folder, part))
                name = next((n for n in names if want is not None and identity(os.path.join(folder, n)) == want),
                            part)
        out.append(name)
        folder = os.path.join(folder, name)
    return os.sep.join(out)


def key(folder):
    """The key of a file or folder for a state file's name: eight hex digits of a CRC-32 of its identity (the volume's
    serial and file id: every spelling of one folder has the same key), of its normalised text where the volume gives
    no file id or the folder is not there."""
    ident = identity(folder)
    import zlib
    return "%08x" % (zlib.crc32(("%d:%d" % ident if ident else text_key(folder)).encode("utf-8", "replace"))
                     & 0xFFFFFFFF)


def text_key(path):
    """The normalised text of `path` (letter case as the file system compares it, no trailing separator): what the
    state files were keyed by before key() - read only to find a file named the old way."""
    try:
        return _key(_normal(path))
    except Refused:
        return os.path.normcase(_text(path)).rstrip("\\/")


def identity(path):
    """(volume serial, file id) of `path` as same() compares it (a root of the table that is itself a link: the folder
    it leads to), or None for a path check() refuses, one that is not there, or a volume that gives no file id."""
    try:
        st = _identity(check(path, follow=False))
    except (OSError, ValueError):
        return None
    return (st.st_dev, st.st_ino) if st.st_ino else None


def _identity(full):
    """lstat of `full`; os.stat when it is a link and itself a root of the table (its last part the developer's)."""
    st = os.lstat(full)
    if is_link(st) and any(_key(full) == folder for folder, _ in roots()):
        st = os.stat(full)
    return st


def local(path):
    """True when check() lets `path` through."""
    try:
        check(path)
        return True
    except OSError:
        return False


def kind_of(path):
    """The kind of the root `path` lies in (OWN, STATE, CONFIG), or None; Refused for a path that is not plain."""
    return _root_of(_normal(path))[1]


def real(folder):
    """The folder `folder` leads to, as a path with no link on it, or None: check() refuses `folder` - so the only links
    followed here are those of the root table, the developer's own spelling, which every read below them follows
    anyway -, it is not there, or it leads to no plain local path (a share)."""
    try:
        return check(os.path.realpath(check(folder), strict=True))
    except (OSError, ValueError):
        return None


def _writable(path, follow=True):
    full = check(path, follow)
    if _root_of(full)[1] not in WRITABLE:
        raise Refused("no place a hook writes: %s" % full)
    return full


# -- reads ------------------------------------------------------------------------------------------------------
def read_bytes(path, limit):
    """The file's bytes; TooLarge over `limit` bytes."""
    with open(check(path), "rb") as fh:
        if os.fstat(fh.fileno()).st_size > limit:  # read(limit + 1) would allocate the limit first
            raise TooLarge("over %d bytes: %s" % (limit, path))
        data = fh.read(limit + 1)
    if len(data) > limit:
        raise TooLarge("over %d bytes: %s" % (limit, path))
    return data


def read_text(path, limit, encoding="utf-8", errors="replace"):
    return read_bytes(path, limit).decode(encoding, errors)


def open_binary(path):
    """The file opened for reading bytes (seek as needed); the caller closes it."""
    return open(check(path), "rb")


def readlink(path):
    """The text a link at the path's end holds (the link is not followed)."""
    return os.readlink(check(path, follow=False))


def listdir(path):
    return os.listdir(check(path))


def scandir(path):
    """The folder's entries, as a list (the scan is closed)."""
    with os.scandir(check(path)) as it:
        return list(it)


def entries(path, limit, end):
    """[(name, path, is it a folder)] of the folder, whole: TooLarge over `limit` entries or once time.monotonic() is
    past `end` (asked for the folder, an empty one too, and at every entry), Refused for an entry that is no ordinary
    file or folder (any reparse point too). What an entry is comes with the listing on Windows, so an entry costs no call of its own there."""
    out = []
    if time.monotonic() > end:
        raise TooLarge("no time left to look at: %s" % path)
    with os.scandir(check(path)) as it:
        for entry in it:
            st = entry.stat(follow_symlinks=False)
            folder = stat.S_ISDIR(st.st_mode)
            if len(out) >= limit or time.monotonic() > end:
                raise TooLarge("more than can be looked at: %s" % path)
            if not (folder or stat.S_ISREG(st.st_mode)) or is_link(st) or getattr(st, "st_file_attributes", 0) & 0x400:
                raise Refused("no ordinary file or folder: %s" % entry.path)
            out.append((entry.name, entry.path, folder))
    return out


def lstat(path):
    """os.lstat of the path itself (a link at its end is not followed; a link before it is refused)."""
    return os.lstat(check(path, follow=False))


def stat_of(path):
    return os.stat(check(path))


def exists(path):
    try:
        os.stat(check(path))
        return True
    except (OSError, ValueError):
        return False


def lexists(path):
    """The path itself exists (a link at its end counts, and is not followed)."""
    try:
        os.lstat(check(path, follow=False))
        return True
    except (OSError, ValueError):
        return False


def isfile(path):
    try:
        return stat.S_ISREG(os.stat(check(path)).st_mode)
    except (OSError, ValueError):
        return False


def isdir(path):
    try:
        return stat.S_ISDIR(os.stat(check(path)).st_mode)
    except (OSError, ValueError):
        return False


def nearest(folder, name, want_file=False):
    """The nearest folder at or above `folder` that holds `name` (a file when `want_file`, else anything), or None;
    None too for a folder check() refuses. Each folder on the way is asked through the gate."""
    try:
        folder = check(folder)
    except OSError:
        return None
    while folder:
        path = os.path.join(folder, name)
        if isfile(path) if want_file else exists(path):
            return folder
        parent = os.path.dirname(folder)
        folder = None if parent == folder else parent
    return None


def owner_sid(path):
    """read_owner(), with None also for a path check() refuses and for an owner that cannot be read."""
    try:
        return read_owner(path)
    except OSError:
        return None


def read_owner(path):
    """The string SID of the owner of a file or folder; None off Windows or when it has no owner. An OSError for a path
    check() refuses or an owner that cannot be read."""
    return _owner(check(path)) if os.name == "nt" else None


def _owner(path):
    """read_owner() of a path the caller has checked: the root table's own state folders are asked with it while the
    table is computed, when check() cannot answer yet."""
    import ctypes
    from ctypes import wintypes
    sid, descriptor = ctypes.c_void_p(), ctypes.c_void_p()
    # SE_FILE_OBJECT = 1, OWNER_SECURITY_INFORMATION = 1
    error = ctypes.WinDLL("advapi32").GetNamedSecurityInfoW(wintypes.LPCWSTR(path), 1, 1, ctypes.byref(sid), None, None,
                                                            None, ctypes.byref(descriptor))
    return _owner_text(error, sid, descriptor, path)


def _owner_text(error, sid, descriptor, path):
    """The string SID of an owner the security API gave in `descriptor` (freed here); None when it names none."""
    import ctypes
    if error:
        raise ctypes.WinError(error)
    try:
        if not sid:  # a NULL pointer: the descriptor names no owner
            return None
        text = _sid_text(sid)
    finally:
        ctypes.WinDLL("kernel32").LocalFree(descriptor)
    if text is None:
        raise OSError("the owner of %s cannot be read" % path)
    return text


# -- a machine path held open (machine_look; Windows) ------------------------------------------------------------
# kind: (access, share, flags) of CreateFileW. READ_CONTROL (0x20000) reads the owner, FILE_READ_ATTRIBUTES (0x80) the
# facts; FILE_FLAG_OPEN_REPARSE_POINT (0x00200000) opens a link itself, never where it leads; a folder opens only with
# FILE_FLAG_BACKUP_SEMANTICS (0x02000000).
_HOLDS = {
    # FILE_LIST_DIRECTORY (1) makes the open count for sharing, and no FILE_SHARE_DELETE: no rename, no delete
    "folder": (0x1 | 0x80 | 0x20000, 3, 0x02200000),
    "file": (0x80000000, 7, 0x00200000),  # GENERIC_READ: the bytes, the owner and the facts
    "facts": (0x80 | 0x20000, 7, 0x02200000),  # no bytes: also opens a file another process locks
}
_HOLD_TRIES = 3


def _hold(path, kind):
    """A descriptor (os.close it) of the file or folder at `path`, a path check() gave, opened as _HOLDS says. A sharing
    violation is asked again for a moment: another process has it open for a rename or an exclusive write."""
    import ctypes
    import msvcrt
    import time
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                     wintypes.DWORD, wintypes.HANDLE)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    access, share, flags = _HOLDS[kind]
    for left in reversed(range(_HOLD_TRIES)):
        handle = kernel32.CreateFileW(path, access, share, None, 3, flags, None)  # OPEN_EXISTING = 3
        if handle not in (None, wintypes.HANDLE(-1).value):
            break
        error = ctypes.get_last_error()
        if error != 32 or not left:  # ERROR_SHARING_VIOLATION
            raise ctypes.WinError(error)
        time.sleep(0.02)
    try:
        return msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except OSError:
        kernel32.CloseHandle(handle)
        raise


def _held_stat(held, path):
    """os.fstat of a held descriptor (`path` names it, for a test's stand-in)."""
    return os.fstat(held)


def _held_owner(held, path):
    """The string SID of the owner of a held file or folder, or None when it has none; an OSError when it cannot be
    read."""
    import ctypes
    import msvcrt
    from ctypes import wintypes
    advapi32 = ctypes.WinDLL("advapi32")
    advapi32.GetSecurityInfo.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.DWORD) + (ctypes.c_void_p,) * 5
    sid, descriptor = ctypes.c_void_p(), ctypes.c_void_p()
    # SE_FILE_OBJECT = 1, OWNER_SECURITY_INFORMATION = 1
    error = advapi32.GetSecurityInfo(msvcrt.get_osfhandle(held), 1, 1, ctypes.byref(sid), None, None, None,
                                     ctypes.byref(descriptor))
    return _owner_text(error, sid, descriptor, path)


def _held_in(held, folder):
    """True when the held file lies in the held folder itself: a folder whose owner lets others write to it can be
    turned into a junction in place, between its own check and the file's open. An OSError when a place cannot be
    read, as of a file deleted since."""
    return os.path.dirname(_held_place(held)) == _held_place(folder)


def _held_place(held):
    """The full path a held file or folder has now, by its volume's NT name."""
    import ctypes
    import msvcrt
    from ctypes import wintypes
    final = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
    final.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD)
    text = ctypes.create_unicode_buffer(32768)  # the longest path Windows has
    size = final(msvcrt.get_osfhandle(held), text, len(text), 2)  # VOLUME_NAME_NT: needs no drive letter
    if not 0 < size < len(text):
        raise ctypes.WinError(ctypes.get_last_error())
    return text.value


def _held_read(held, limit, path):
    """The bytes of a held file; TooLarge over `limit` bytes."""
    if os.fstat(held).st_size > limit:
        raise TooLarge("over %d bytes: %s" % (limit, path))
    parts, left = [], limit + 1
    while left:
        part = os.read(held, left)
        if not part:
            break
        parts.append(part)
        left -= len(part)
    if not left:
        raise TooLarge("over %d bytes: %s" % (limit, path))
    return b"".join(parts)


def _sid_text(sid):
    """The string form of the SID a ctypes pointer names, or None."""
    import ctypes
    from ctypes import wintypes
    text = wintypes.LPWSTR()
    if not ctypes.WinDLL("advapi32").ConvertSidToStringSidW(sid, ctypes.byref(text)):
        return None
    try:
        return text.value
    finally:
        ctypes.WinDLL("kernel32").LocalFree(text)


def user_sid():
    """The string SID of the user this process runs as; None off Windows or when it cannot be read."""
    if not WINDOWS:
        return None
    import ctypes
    from ctypes import wintypes
    advapi32, kernel32 = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    advapi32.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    advapi32.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                             ctypes.POINTER(wintypes.DWORD))
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), 8, ctypes.byref(token)):  # TOKEN_QUERY = 8
        return None
    try:
        # a TOKEN_USER: a pointer to the SID, its attributes, then the SID itself (68 bytes at most)
        data, size = (ctypes.c_void_p * 32)(), wintypes.DWORD()
        if not advapi32.GetTokenInformation(token, 1, data, ctypes.sizeof(data), ctypes.byref(size)):  # TokenUser = 1
            return None
        return _sid_text(ctypes.c_void_p(data[0]))
    finally:
        kernel32.CloseHandle(token)


def elevated():
    """True when this process runs with an administrator's full token (it can delete what Administrators can)."""
    if not WINDOWS:
        return False
    import ctypes
    try:
        return bool(ctypes.WinDLL("shell32").IsUserAnAdmin())
    except (OSError, AttributeError):
        return False


def can_delete(path):
    """True when this unelevated process could delete (or, for a folder, rename) `path`: it opens with DELETE access
    (granted by the file's own access list, or by its folder's delete-child right), which deletes nothing; a sharing
    violation also counts, the access check having passed. False off Windows, when elevated (an administrator's token
    may delete it by design), for a path check() refuses (never opened) or when the open fails otherwise."""
    if not WINDOWS or elevated():
        return False
    try:
        path = check(path, follow=False)
    except OSError:
        return False
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                     wintypes.DWORD, wintypes.HANDLE)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    # DELETE = 0x10000; FILE_SHARE_READ | WRITE | DELETE = 7; OPEN_EXISTING = 3; a folder opens only with
    # FILE_FLAG_BACKUP_SEMANTICS (0x02000000), which grants nothing more to a token without the backup privilege
    # (the record's folder, which an agent could rename)
    flags = 0x02000000 if os.path.isdir(path) else 0
    handle = kernel32.CreateFileW(path, 0x10000, 7, None, 3, flags, None)
    if handle in (None, wintypes.HANDLE(-1).value):
        # ERROR_SHARING_VIOLATION (32): the access check passed, another process holds it open without share-delete
        return ctypes.get_last_error() == 32
    kernel32.CloseHandle(handle)
    return True


# -- writes: only under an OWN or a STATE root -------------------------------------------------------------------
def makedirs(path):
    os.makedirs(_writable(path), exist_ok=True)


def write_text(path, text, encoding="utf-8", newline="\n"):
    """The file written whole (its folder made); Refused outside the places a hook writes."""
    full = _writable(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding=encoding, newline=newline) as fh:
        fh.write(text)


def create_new(path, text=""):
    """The file made only when it is not there yet: True when this call made it, False when it existed."""
    full = _writable(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    try:
        fd = os.open(full, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    try:
        if text:
            os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)
    return True


def replace(source, target):
    os.replace(_writable(source), _writable(target))


def remove(path):
    os.remove(_writable(path, follow=False))


def remove_tree(path):
    """A folder and what it holds, links inside it not followed; errors ignored (shutil.rmtree's)."""
    import shutil
    shutil.rmtree(_writable(path, follow=False), ignore_errors=True)
