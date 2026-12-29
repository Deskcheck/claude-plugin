"""The host rule's session-start check where Python 3.11 runs, started by
session-start.sh as `python -S session_start.py` with the SessionStart payload on stdin.

It warns once per session when the Deskcheck plugin is enabled under two names, so every hook runs twice (one name
enabled at user scope and at project scope is one copy), and when the fleet readiness record's folder is not owned
by Administrators or SYSTEM (setup's record-rules.json, TRUSTED), so its owner can delete the record
(a %ProgramData%\\Deskcheck made unelevated, by the fleet's leases), or this user can rename or move that folder (the
rules a machine set up before 0.1.5 gave it), or the record itself has such an owner, or an access list lets this
user delete it (a record written unelevated) - one of these at most, the folder's first (without the
rules file what this user can delete goes before the owners); and it deletes the host
rule's session folders older than 7 days, and those of the markers' spare copies in the user's cache folder (a
declined `ask` leaves its marker behind).
Prints nothing else and always exits 0: a session never fails to start because of it.

The payload is read once, into the Journal's Call (deskcheck_journal.call); every file - the settings files, setup's
record-rules.json, the record's folder and the record, the host rule's state folder and its spare markers' folder - is
read, asked about or deleted through the Journal's pathgate (deletes only in those two folders)."""
import json
import os
import stat
import sys
import time

import deskcheck_hostrule as H
from deskcheck_hostrule import calls, pathgate, record

TWICE = "Two copies of the Deskcheck plugin are enabled, so every hook runs twice: remove one."
# The record's rules themselves live only in Set-DeskcheckFleetRecord.ps1 (Set-RecordOwnerAndRules): the remedy names
# that step, never its icacls lines, and never a bare command line: the step needs a passed fleet run's record.
FIX_RECORD = (" Run the record step of /deskcheck:setup again (it needs a passed fleet run and asks for one "
              "administrator prompt): it gives the record rules of its own and Administrators as its owner.")
FIX_FOLDER = (" Run the record step of /deskcheck:setup again (it needs a passed fleet run and asks for one "
              "administrator prompt): it gives the folder its rules again and Administrators as its owner.")
# The record step gives the folder its owner and rules too (an icacls /reset, the remedy before, gave it
# %ProgramData%'s inherited rules again)
OWNED = ("The folder of the Deskcheck fleet readiness record, %s, is not owned by Administrators, so its owner can "
         "delete the record and turn the host rule off." + FIX_FOLDER)
# A machine set up before 0.1.5 gave the fleet's account Modify (DELETE) on the folder itself
FOLDER_ACCESS = ("The folder of the Deskcheck fleet readiness record, %s, can be renamed or moved by this user, so "
                 "the agent can move the record away from its path and turn the host rule off." + FIX_FOLDER)
ACCESS = ("The Deskcheck fleet readiness record, %s, can be deleted by this user, so the agent can delete it and turn "
          "the host rule off." + FIX_RECORD)
RECORD_OWNED = ("The Deskcheck fleet readiness record, %s, is not owned by Administrators, so its owner can give "
                "themselves the right to delete it and turn the host rule off." + FIX_RECORD)
NOT_PRIVATE = ("The state folder %s is not private to this user (a link or junction, another owner, a "
               "folder other users can open, a folder closed to this session, a folder that cannot be made, or a "
               "drive that keeps no owners, such as FAT32), so Deskcheck keeps that state in %s instead. Remove %s if "
               "it is yours (one closed to this session: from an elevated prompt); on a drive that keeps no owners, "
               "move the temp folder to another drive.")
NO_STATE = ("Neither the state folder %s nor %s is private to this user (a link or junction, another owner, a folder other "
            "users can open, a folder closed to this session, a folder that cannot be made, a path that is not a plain "
            "local one, or a drive that keeps no owners, such as FAT32), so "
            "Deskcheck keeps that state nowhere: %s. Remove either one if it is yours (one closed to this session: from "
            "an elevated prompt); on a drive that keeps no owners, move the temp folder to another drive%s.")
# NO_STATE's last two parts, what is lost and one more remedy: the host rule's folder, and the Journal's
HOSTRULE_LOSS = ("its warnings may repeat", "")
JOURNAL_LOSS = ("warnings may repeat, and the Journal may miss a background run's result",
                ", or set %s to a folder of your own" % pathgate.JOURNAL_STATE_ENV)
# The spare markers' folder (pathgate.hostrule_spare_dir) and what is lost with it: nothing while the marker in the host
# rule's state folder is kept, SPARE_LOSS when that state is kept nowhere either
SPARE = ("The folder of the host rule's spare markers, %s, is not private to this user, so Deskcheck keeps "
         "nothing there%s. Remove it if it is yours (one closed to this session: from an elevated prompt).")
SPARE_LOSS = ": an approved host exception may go unrecorded in the Journal"
# In place of all of them where Windows does not tell who the user is (pathgate.user_known): there is no folder to
# remove then. The second text is the Journal's part, while DESKCHECK_JOURNAL_STATE_DIR names no folder.
NO_USER = ("Windows does not tell Deskcheck who this user is, so Deskcheck keeps the host rule's state nowhere: its "
           "warnings may repeat, and an approved host exception may go unrecorded in the Journal.")
NO_USER_JOURNAL = (" The Journal's state is kept nowhere either, so it may miss a background run's result: set %s to a "
                   "folder of your own." % pathgate.JOURNAL_STATE_ENV)
# The record's rules file of setup's record step (Set-DeskcheckFleetRecord.ps1), the one source of the owners trusted
RULES_FILE = pathgate.rules_file()
RULES = ("The rules file of the Deskcheck fleet readiness record, %s, is missing, cannot be read or lists no owner, so "
         "Deskcheck cannot tell whether the owner of %s is trusted and trusts none: reinstall the Deskcheck plugin.")


def trusted_owners(path=RULES_FILE):
    """The owners an unelevated agent is not (Administrators, SYSTEM): `trusted_owners` of setup's
    record-rules.json (UTF-8, a byte-order mark allowed), which Set-DeskcheckFleetRecord.ps1 reads to decide whether a
    record still needs its rules. None for a file that is missing or cannot be read, or a list that is no list of
    strings: no owner is trusted, and the warnings about an owner say the rules file is the cause (_owner_text) -
    a warning too many, never one missed. pathgate.trusted_owners reads it, for the Journal's machine file too."""
    return pathgate.trusted_owners(path)


TRUSTED = trusted_owners()
# files in the session folder: the warning was given (the other copy's hook, a resumed session)
WARNED_TWICE, WARNED_OWNER, WARNED_PRIVATE = "twice", "owner", "private"
MAX_AGE = 7 * 24 * 3600
SETTINGS_LIMIT = 4 << 20  # a Claude Code settings file


def _enabled(path):
    """{plugin key: bool} of a settings file's enabledPlugins entries for the Deskcheck plugin; {} when the file is
    missing or cannot be read."""
    try:
        plugins = json.loads(pathgate.read_text(path, SETTINGS_LIMIT, encoding="utf-8-sig",
                                                errors="strict")).get("enabledPlugins") or {}
        return {k: v for k, v in plugins.items()
                if isinstance(v, bool) and str(k).lower().split("@", 1)[0] == "deskcheck"}
    except (OSError, ValueError, AttributeError):
        return {}


def copies(data):
    """True when two copies are enabled: two keys that are enabled after the scopes are merged (project-local over
    project over user). One key enabled in several scopes is one copy: Claude Code merges the scopes, so its hooks
    run once (measured with Claude Code 2.1.346)."""
    config = pathgate.claude_config()
    project = os.path.join(pathgate.project_dir() or calls.of(data).folder, ".claude")
    user = _enabled(os.path.join(config, "settings.json"))
    shared, local = (_enabled(os.path.join(project, n)) for n in ("settings.json", "settings.local.json"))
    merged = {**user, **shared, **local}
    return sum(1 for v in merged.values() if v) > 1


def owner_sid(path):
    """The string SID of the owner of a file or folder (pathgate.owner_sid); None off Windows or when it cannot be
    read."""
    return pathgate.owner_sid(path)


def _owner_text(sid, path, text):
    """`text` for an owner `sid` of `path` not in TRUSTED, None for a trusted one; RULES (naming the rules file) where
    record-rules.json could not be read (TRUSTED None), so no owner is blamed for a missing file."""
    if TRUSTED is None:
        return RULES % (RULES_FILE, path)
    return None if sid in TRUSTED else text


def owner_warning(folder):
    """The warning when `folder` has an owner not in TRUSTED (record-rules.json; _owner_text); None when it is one of
    them or the owner cannot be read."""
    sid = owner_sid(folder)
    if sid is None:
        return None
    return _owner_text(sid, folder, OWNED % folder)


def elevated():
    """True when this process runs with an administrator's full token (pathgate.elevated)."""
    return pathgate.elevated()


def can_delete(path):
    """True when this unelevated process could delete `path` (pathgate.can_delete)."""
    return pathgate.can_delete(path)


def folder_warning(folder):
    """The warning when this user can delete or rename the record's `folder` (can_delete): the record, whatever its own
    rules, would leave its path with it. None otherwise. Asked after owner_warning, whose remedy also fixes this, but
    first without the rules file (record_and_folder_warning).
    It asks for DELETE only, the right the old rules gave: Test-MachineFolderNeedsRules (setup) also asks for the
    rights to change the folder's rules or owner and to delete through it, which give that DELETE only in a further
    step an access check here would not see, so the record step's Show, not this warning, names those."""
    return FOLDER_ACCESS % folder if can_delete(folder) else None


def record_warning(path):
    """The warning, naming its cause, when this user can delete the record at `path` (can_delete) or it has an owner
    not in TRUSTED (record-rules.json); None otherwise. ACCESS goes first, also when the owner cannot be read: it names
    what the agent can do now, and the remedy, the same for both, fixes the owner too. It asks only these two
    questions; which rules the record should have is setup's (record-rules.json, Set-DeskcheckFleetRecord.ps1)."""
    text = access_warning(path)
    if text:
        return text
    sid = owner_sid(path)
    return None if sid is None else _owner_text(sid, path, RECORD_OWNED % path)


def access_warning(path):
    """The warning when this user can delete the record at `path` (can_delete); None otherwise."""
    return ACCESS % path if can_delete(path) else None


def private_warnings():
    """One warning for each state folder in the temp folder - the host rule's, and the Journal's unless
    DESKCHECK_JOURNAL_STATE_DIR names another - that is not private to the user, so its state is kept in the user's
    cache folder instead (NOT_PRIVATE), or nowhere when that one is not private either (NO_STATE): the choice pathgate
    made for that folder (pathgate.state_folder_choice), never a check of its own. One more for the host rule's spare
    markers' folder when that one is refused (SPARE); where the host rule's state is kept nowhere either, it says that
    an approved exception may go unrecorded (SPARE_LOSS). It asks as a writer (folders made and checked): the
    session's start sets up its state, which a hook's look (make=False) would only name. Where Windows does not tell who
    the user is there is one text, with that cause (NO_USER)."""
    if not pathgate.user_known():
        return [NO_USER + ("" if pathgate.journal_state_overridden() else NO_USER_JOURNAL)]
    journal, hostrule = pathgate.STATE_FOLDERS
    names = [hostrule] + ([] if pathgate.journal_state_overridden() else [journal])
    said = []
    for name in names:
        default, used = pathgate.state_folder_choice(name)
        if used == pathgate.NO_FOLDER:
            own = os.path.join(pathgate.cache_dir(), pathgate.CACHE_FOLDERS[name])
            said.append(NO_STATE % ((default, own) + (JOURNAL_LOSS if name == journal else HOSTRULE_LOSS)))
        elif used != default:
            said.append(NOT_PRIVATE % (default, used, default))
    if pathgate.hostrule_spare_dir() == pathgate.NO_FOLDER:
        lost = SPARE_LOSS if pathgate.hostrule_state_dir() == pathgate.NO_FOLDER else ""
        said.append(SPARE % (os.path.join(pathgate.cache_dir(), pathgate.SPARE_FOLDER), lost))
    return said


def warn_once(data, name):
    """True for the first call of the session: creates the session's `name` file, which a later call finds."""
    folder = H.session_dir(data)
    if not folder:
        return True
    try:
        return pathgate.create_new(os.path.join(folder, name))
    except OSError:
        return True  # no state: a repeated warning, never a lost one


def clean(data, now=None):
    """Deletes the session folders not changed in 7 days, except the current session's: those of the state folder and
    those of the spare markers' folder in the user's cache folder (pathgate.hostrule_spare_dir). The folders are named
    as a writer names them (made where missing): the session's start sets up its state."""
    limit = (now or time.time()) - MAX_AGE
    current = H.session_dir(data)
    spare = pathgate.hostrule_spare_dir()
    for root, current in ((H.state_dir(), current),
                          (spare, os.path.join(spare, os.path.basename(current)) if current else None)):
        try:
            entries = pathgate.scandir(root)
        except OSError:
            continue
        for entry in entries:
            try:
                st = pathgate.lstat(entry.path)
                if stat.S_ISDIR(st.st_mode) and not pathgate.is_link(st) and entry.path != current \
                        and st.st_mtime < limit:
                    pathgate.remove_tree(entry.path)
            except OSError:
                pass


def record_and_folder_warning(path):
    """The one warning about the record at `path` and its folder: the folder's owner first, then whether this user can
    rename the folder (an owner it trusts gives no such right), then the record itself. Without the rules file
    (TRUSTED None) every owner gets RULES, so what this user can delete now, the folder or the record, goes first."""
    folder = os.path.dirname(path)
    if TRUSTED is None:
        return folder_warning(folder) or access_warning(path) or owner_warning(folder) or record_warning(path)
    return owner_warning(folder) or folder_warning(folder) or record_warning(path)


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
        if not isinstance(data, dict):
            data = {}
    except ValueError:
        data = {}
    calls.of(data)  # the payload's one reading
    said = []
    try:
        if copies(data) and warn_once(data, WARNED_TWICE):
            said.append(TWICE)
    except Exception:
        pass
    try:
        path = record.record_path()
        if pathgate.has_readiness_record(path):
            text = record_and_folder_warning(path)
            if text and warn_once(data, WARNED_OWNER):
                said.append(text)
    except Exception:
        pass
    try:
        private = private_warnings()
        if private and warn_once(data, WARNED_PRIVATE):
            said.extend(private)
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
