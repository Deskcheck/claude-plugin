"""The host rule: while this machine has a fleet readiness record, an agent's host GUI action (a run, a recording, a
catalogue capture, a check, a UIA dump, starting the application under test) is not let through without the test
author (the plugin README, *The host rule*).

The Journal's `fastpath.py` launcher imports this module - stdlib only, the pre-filter may_concern() - on every
PreToolUse call, and the rest of the package (deskcheck_hostrule.hook) only after the pre-filter matched the call's
text: every other shell or file call pays the text scan and nothing more (its budget: ≤ 30 ms p50). Python 3.11,
standard library only.

The pre-filter's application names come from the session state's app.json (state.py) while it still
matches the nearest deskcheck.toml's modification time and size; app_names_cached() says None when it does not, and the
call then takes the hook's slow path, which reads the toml and writes the cache.

Every file the rule reads or writes goes through the Journal's pathgate, and the payload is read through the Journal's
Call (deskcheck_journal.call): both from the plugin's journal folder, beside this package's.
"""
import json
import os
import re
import sys

# The Journal module's folder (the packages deskcheck_journal), beside this package's in the plugin.
JOURNAL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "journal")
if JOURNAL not in sys.path:
    sys.path.insert(0, JOURNAL)
from deskcheck_journal import call as calls  # noqa: E402  (stdlib only: the payload's one reading)
from deskcheck_journal import pathgate  # noqa: E402  (stdlib only: the one gate for a file)

# The pre-filter's triggers. Short common words match only as whole words; the rest as text.
TRIGGER_WORDS = frozenset(("run", "record", "catalogue", "check", "locate", "conformance", "start", "cmd", "iex", "plugin"))
TRIGGER_TEXT = (
    # launchers and nested shells
    "start-process", "explorer", "powershell", "pwsh", "invoke-expression",
    # script extensions
    ".ps1", ".psm1", ".bat", ".cmd", ".sh",
    # scheduled tasks and shortcuts
    "schtasks", "register-scheduledtask", "createshortcut",
    # a UI Automation walk
    "automationelement", "uiautomationclient", "system.windows.automation",
    # the readiness record and its folder (a folder delete, an 8.3 spelling, ProgramData's other names)
    "fleet-readiness.json", "programdata", "progra~", "allusersprofile", "commonapplicationdata",
    # the plugin's enablement
    "settings.json", "settings.local.json", "enabledplugins",
    # a file tool's path into the host rule's own session state, which holds the exception markers (pathgate's name of
    # its folder; the names in the cache folder hold it too; a shell command is not read for it)
    pathgate.STATE_FOLDERS[1],
)
_WORD = re.compile(r"[a-z0-9_-]+")
_SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")
# The state folder's names, in the temp folder and in the user's cache folder, and the spare markers' folder's
# (pathgate.hostrule_spare_dir): the classifier reads them.
STATE_FOLDER = pathgate.STATE_FOLDERS[1]
CACHE_FOLDER = pathgate.CACHE_FOLDERS[STATE_FOLDER]
SPARE_FOLDER = pathgate.SPARE_FOLDER
TOML = "deskcheck.toml"
# The runner's overrides of `[app] exe` and `[app] process`: the environment beats deskcheck.toml, as for the runner
# (app_overrides).
APP_EXE, APP_PROCESS = "DESKCHECK_APP_EXE", "DESKCHECK_APP_PROCESS"


def state_dir(make=True):
    """The host rule's state folder: pathgate.hostrule_state_dir(), the same function the gate's root table takes it
    from (`deskcheck-hostrule` in the temp folder while it is private to the user, else CACHE_FOLDER in the user's own
    cache folder, else pathgate.NO_FOLDER; no override; without `make`, named and not made). The rule itself - temp_dir,
    private_folder, own_folder, cache_dir - is pathgate's, one copy for the Journal and the host rule."""
    return pathgate.hostrule_state_dir(make)


def session_dir(data, make=True):
    """The session's state folder, or None when the payload's session_id is no plain folder name: the session then
    keeps no state (a repeated notice, an app.json read again), never a path outside the state folder. `make`: as
    state_dir."""
    session = data.get("session_id")
    if not isinstance(session, str) or not _SESSION.fullmatch(session):
        return None
    return os.path.join(state_dir(make), session)


def marker_path(data, spare=False, make=True):
    """The exception marker of the payload's call, `<session>/ask-<tool_use_id>.json`, or None
    when the session_id or the tool_use_id is no plain file name. With `spare`, its spare copy in SPARE_FOLDER, written
    beside it on every ask (state.write_marker). PostToolUse's pre-filter asks for either file first, without
    `make`: a look makes no folder, only a written marker does."""
    folder = session_dir(data, make) if not spare else None
    if spare and isinstance(data.get("session_id"), str) and _SESSION.fullmatch(data["session_id"]):
        folder = os.path.join(pathgate.hostrule_spare_dir(make), data["session_id"])
    call = data.get("tool_use_id")
    if not folder or not isinstance(call, str) or not _SESSION.fullmatch(call):
        return None
    return os.path.join(folder, "ask-%s.json" % call)


CACHE_LIMIT = 64 * 1024  # the session's app.json


def find_toml(data):
    """The nearest deskcheck.toml at or above the call's folder (the Call's folder), as the runner finds it, through
    pathgate (a folder it refuses has none), or None."""
    folder = pathgate.nearest(calls.of(data).folder, TOML, want_file=True)
    return os.path.join(folder, TOML) if folder else None


def toml_key(path):
    """(path, mtime, size) of a deskcheck.toml, or None for no file."""
    if path is None:
        return None
    st = pathgate.stat_of(path)
    return path, st.st_mtime, st.st_size


def read_cache(folder, key):
    """The session's cached (exe, process) for `key` (toml_key), or None for a cache that is missing or stale."""
    try:
        cached = json.loads(pathgate.read_text(os.path.join(folder, "app.json"), CACHE_LIMIT, errors="strict"))
        if (cached["toml"], cached["mtime"], cached["size"]) != key:
            return None
        return cached["exe"], cached["process"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def app_overrides(exe, process):
    """(exe, process) with the hook's environment applied as the runner applies it (EnvironmentOverrides: the
    environment beats deskcheck.toml): DESKCHECK_APP_EXE's file name and DESKCHECK_APP_PROCESS, each when set and not
    empty. deskcheck.local.toml has no [app] keys the runner reads, so it changes neither."""
    env_exe, env_process = os.environ.get(APP_EXE), os.environ.get(APP_PROCESS)
    return (re.split(r"[\\/]", env_exe)[-1] if env_exe else exe), (env_process or process)


def app_names_cached(data):
    """The pre-filter's application names for the call - `[app] exe`'s file name and `[app] process`'s stem, lower
    case, after app_overrides() - from the cache; the environment's alone where no deskcheck.toml is found; None when
    the cache cannot answer (a session folder not made yet among them: a read makes no folder)."""
    try:
        key = toml_key(find_toml(data))
        folder = session_dir(data, make=False) if key else None
        cached = read_cache(folder, key) if folder else None
    except (OSError, ValueError):
        return None
    if key is None:
        cached = (None, None)
    if cached is None:
        return None
    exe, process = app_overrides(*cached)
    names = [re.split(r"[\\/]", n)[-1].lower() for n in (exe, process) if n]
    return tuple(n[:-4] if n.endswith(".exe") else n for n in names)


def call_text(data):
    """The text the pre-filter reads: a shell call's command, or a file tool's path."""
    this = calls.of(data)
    return this.command or this.file_path


def may_concern(text, app_names=()):
    """False only for a call whose text (a command, or a file tool's path) holds no trigger: the classifier would call
    it none. `app_names` are the project's `[app] exe` file name and `[app] process` name, lower case."""
    low = (text or "").lower()
    if any(t in low for t in TRIGGER_TEXT) or any(n and n in low for n in app_names):
        return True
    return not TRIGGER_WORDS.isdisjoint(_WORD.findall(low))
