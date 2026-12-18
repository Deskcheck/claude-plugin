"""The host rule's session-start check where Python 3.11 runs, started by
session-start.sh as `python -S session_start.py` with the SessionStart payload on stdin.

It warns once per session when the Deskcheck plugin is enabled under two names, so every hook runs twice (one name
enabled at user scope and at project scope is one copy), and when the fleet readiness record's folder is not owned
by Administrators, so its owner can delete the record (a %ProgramData%\\Deskcheck made unelevated, by the fleet's
leases); and it deletes the host rule's session folders older than 7 days (a declined `ask` leaves its marker
behind). Prints nothing else and always exits 0: a session never fails to start because of it."""
import json
import os
import shutil
import sys
import time

import deskcheck_hostrule as H
from deskcheck_hostrule import record

TWICE = "Two copies of the Deskcheck plugin are enabled, so every hook runs twice: remove one."
OWNED = ("The folder of the Deskcheck fleet readiness record, %s, is not owned by Administrators, so its owner can "
         "delete the record and turn the host rule off. From an elevated prompt: icacls \"%s\" /setowner *S-1-5-32-544, "
         "then icacls \"%s\" /reset.")
# owners an unelevated agent is not: Administrators, SYSTEM, TrustedInstaller
TRUSTED = {"S-1-5-32-544", "S-1-5-18", "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"}
# files in the session folder: the warning was given (the other copy's hook, a resumed session)
WARNED_TWICE, WARNED_OWNER = "twice", "owner"
MAX_AGE = 7 * 24 * 3600


def _enabled(path):
    """{plugin key: bool} of a settings file's enabledPlugins entries for the Deskcheck plugin; {} when the file is
    missing or cannot be read."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            plugins = json.load(f).get("enabledPlugins") or {}
        return {k: v for k, v in plugins.items()
                if isinstance(v, bool) and str(k).lower().split("@", 1)[0] == "deskcheck"}
    except (OSError, ValueError, AttributeError):
        return {}


def copies(data):
    """True when two copies are enabled: two keys that are enabled after the scopes are merged (project-local over
    project over user). One key enabled in several scopes is one copy: Claude Code merges the scopes, so its hooks
    run once (measured with Claude Code 2.1.346)."""
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    project = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd(), ".claude")
    user = _enabled(os.path.join(config, "settings.json"))
    shared, local = (_enabled(os.path.join(project, n)) for n in ("settings.json", "settings.local.json"))
    merged = {**user, **shared, **local}
    return sum(1 for v in merged.values() if v) > 1


def owner_sid(path):
    """The string SID of the owner of a file or folder; None off Windows or when it cannot be read."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    advapi32, kernel32 = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    sid, descriptor = ctypes.c_void_p(), ctypes.c_void_p()
    # SE_FILE_OBJECT = 1, OWNER_SECURITY_INFORMATION = 1
    if advapi32.GetNamedSecurityInfoW(wintypes.LPCWSTR(path), 1, 1, ctypes.byref(sid), None, None, None,
                                      ctypes.byref(descriptor)):
        return None
    try:
        text = wintypes.LPWSTR()
        if not advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
            return None
        try:
            return text.value
        finally:
            kernel32.LocalFree(text)
    finally:
        kernel32.LocalFree(descriptor)


def owner_warning(folder):
    """The warning when `folder` has an owner other than Administrators, SYSTEM or TrustedInstaller; None when it is
    one of them or the owner cannot be read."""
    sid = owner_sid(folder)
    if sid is None or sid in TRUSTED:
        return None
    return OWNED % (folder, folder, folder)


def warn_once(data, name):
    """True for the first call of the session: creates the session's `name` file, which a later call finds."""
    folder = H.session_dir(data)
    if not folder:
        return True
    try:
        os.makedirs(folder, exist_ok=True)
        os.close(os.open(os.path.join(folder, name), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except FileExistsError:
        return False
    except OSError:
        return True  # no state: a repeated warning, never a lost one


def clean(data, now=None):
    """Deletes the session folders not changed in 7 days, except the current session's."""
    root = H.state_dir()
    current = H.session_dir(data)
    limit = (now or time.time()) - MAX_AGE
    try:
        entries = list(os.scandir(root))
    except OSError:
        return
    for entry in entries:
        try:
            if (entry.is_dir(follow_symlinks=False) and entry.path != current
                    and entry.stat(follow_symlinks=False).st_mtime < limit):
                shutil.rmtree(entry.path, ignore_errors=True)
        except OSError:
            pass


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
        if not isinstance(data, dict):
            data = {}
    except ValueError:
        data = {}
    said = []
    try:
        if copies(data) and warn_once(data, WARNED_TWICE):
            said.append(TWICE)
    except Exception:
        pass
    try:
        path = record.record_path()
        if os.path.lexists(path):
            text = owner_warning(os.path.dirname(path))
            if text and warn_once(data, WARNED_OWNER):
                said.append(text)
    except Exception:
        pass
    if said:
        sys.stdout.write(json.dumps({"systemMessage": " ".join(said)}) + "\n")
    try:
        clean(data)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
