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
"""
import json
import os
import re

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
)
_WORD = re.compile(r"[a-z0-9_-]+")
_SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")
STATE_FOLDER = "deskcheck-hostrule"
TOML = "deskcheck.toml"
# The runner's overrides of `[app] exe` and `[app] process`: the environment beats deskcheck.toml, as for the runner
# (app_overrides).
APP_EXE, APP_PROCESS = "DESKCHECK_APP_EXE", "DESKCHECK_APP_PROCESS"


def state_dir():
    """`deskcheck-hostrule` in the temp folder: the first of TMPDIR, TEMP, TMP that names a folder, as the Journal's
    config.state_dir() finds it, else tempfile's. No override."""
    for name in ("TMPDIR", "TEMP", "TMP"):
        value = os.environ.get(name)
        if value and os.path.isdir(value):
            return os.path.join(os.path.abspath(value), STATE_FOLDER)
    import tempfile
    return os.path.join(tempfile.gettempdir(), STATE_FOLDER)


def session_dir(data):
    """The session's state folder, or None when the payload's session_id is no plain folder name: the session then
    keeps no state (a repeated notice, an app.json read again), never a path outside the state folder."""
    session = data.get("session_id")
    if not isinstance(session, str) or not _SESSION.fullmatch(session):
        return None
    return os.path.join(state_dir(), session)


def marker_path(data):
    """The exception marker of the payload's call, `<session>/ask-<tool_use_id>.json`, or None
    when the session_id or the tool_use_id is no plain file name. PostToolUse's pre-filter is that file's existence."""
    folder = session_dir(data)
    call = data.get("tool_use_id")
    if not folder or not isinstance(call, str) or not _SESSION.fullmatch(call):
        return None
    return os.path.join(folder, "ask-%s.json" % call)


def find_toml(cwd):
    """The nearest deskcheck.toml at or above `cwd`, as the runner finds it, or None."""
    folder = os.path.abspath(cwd or os.getcwd())
    while True:
        path = os.path.join(folder, TOML)
        if os.path.isfile(path):
            return path
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def toml_key(path):
    """(path, mtime, size) of a deskcheck.toml, or None for no file."""
    if path is None:
        return None
    st = os.stat(path)
    return path, st.st_mtime, st.st_size


def read_cache(folder, key):
    """The session's cached (exe, process) for `key` (toml_key), or None for a cache that is missing or stale."""
    try:
        with open(os.path.join(folder, "app.json"), encoding="utf-8") as f:
            cached = json.load(f)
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
    the cache cannot answer."""
    try:
        key = toml_key(find_toml(data.get("cwd")))
        folder = session_dir(data) if key else None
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
    tool_input = data.get("tool_input") or {}
    return tool_input.get("command") or tool_input.get("file_path") or tool_input.get("notebook_path") or ""


def may_concern(text, app_names=()):
    """False only for a call whose text (a command, or a file tool's path) holds no trigger: the classifier would call
    it none. `app_names` are the project's `[app] exe` file name and `[app] process` name, lower case."""
    low = (text or "").lower()
    if any(t in low for t in TRIGGER_TEXT) or any(n and n in low for n in app_names):
        return True
    return not TRIGGER_WORDS.isdisjoint(_WORD.findall(low))
