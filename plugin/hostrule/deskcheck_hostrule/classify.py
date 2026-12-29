"""Classify a shell command: split it into segments, unwrap nested shells, and judge each segment.

The parser is approximate (standard library only): quotes group words, a backslash is a path separator and
never an escape (except before a quote outside quotes, as Bash reads it), grouping and substitution are segments of
their own, and a nested shell's command is classified again. Before its program is read, a segment loses the words
that only lead to the program: an assignment, the call operator, loop keywords and prefixes such as `env` or
`timeout`. A runner verb counts only as the first argument of the runner program, so `git log --grep run` is none;
the test table holds the commands that must pass as well as those that must not.
"""
import base64
import binascii
import fnmatch
import json
import ntpath
import os
import re
from collections import namedtuple

from . import CACHE_FOLDER, SPARE_FOLDER, STATE_FOLDER as STATE_NAME

RUNNER_VERBS = ("run", "record", "catalogue", "check", "locate", "conformance")
APP_START = "app-start"
UIA_DUMP = "uia-dump"
READINESS_RECORD = "readiness-record"
PLUGIN_ENABLEMENT = "plugin-enablement"
HOSTRULE_STATE = "hostrule-state"  # the host rule's session state, which holds the exception markers
EXEMPT = "exempt"
NONE = "none"
GUI_KINDS = RUNNER_VERBS + (APP_START, UIA_DUMP)
PROTECTED_KINDS = (READINESS_RECORD, PLUGIN_ENABLEMENT, HOSTRULE_STATE)
# The kinds whose allowed ask is a host exception: the hook writes its marker and the PostToolUse takes it.
# The question is one Event, its use another.
# The rule's own state is not one: its ask records nothing.
EXCEPTION_KINDS = GUI_KINDS + (READINESS_RECORD, PLUGIN_ENABLEMENT)

SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")  # Monitor runs its command in the Bash tool's shell
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# Every program the Journal guard reads as a writer, copier, mover, deleter, rollback or chain (fastpath.py's
# GUARD_PROGRAMS: a test keeps the two equal; this package never imports the Journal's).
GUARD_PROGRAMS = frozenset((
    "tee", "tee-object", "out-file", "set-content", "sc", "add-content", "ac", "clear-content", "clc",
    "new-item", "ni", "truncate", "sed", "awk", "perl", "dd", "install", "ln",
    "cp", "copy", "copy-item", "cpi", "xcopy", "robocopy", "mv", "move", "move-item", "mi",
    "ren", "rename", "rename-item", "rni", "rm", "del", "erase", "rd", "rmdir", "remove-item",
    "ri", "unlink", "find", "xargs",
    "checkout", "restore", "stash", "reset", "switch", "clean", "commit",
    "cmd", "start", "powershell", "pwsh", "bash", "sh", "invoke-expression", "iex",
    "start-process",
))
HARMLESS_REDIRECT = re.compile(r"\d?>>?\s*(?:/dev/null|\$null|nul\b)|\d?>&\d|\d?>\s*&1", re.I)
# The readiness record's path under ProgramData, in any spelling of that folder, read after _normal():
# %ALLUSERSPROFILE% is the same folder, and the CommonApplicationData special folder reads as $env:ProgramData
# (_expanded).
RECORD_NAME = "fleet-readiness.json"
_FOLDER = (r"(?:%(?:programdata|allusersprofile)%|\$\{?env:(?:programdata|allusersprofile)\}?|[a-z]:[\\/]+programdata|"
           r"/[a-z]/programdata)[\\/]+deskcheck")
_RECORD_PATH = re.compile(_FOLDER + r"[\\/]+fleet-readiness\.json", re.I)
# The record's folder itself, or a wildcard in it that matches the record's name: what a folder delete or move names.
_RECORD_FOLDER = re.compile(_FOLDER + r"(?:[\\/]+([^\\/\s\"';,)]*))?(?=$|[\s\"';,)])", re.I)
_PROGRAMDATA = re.compile(r"programdata|allusersprofile", re.I)  # in any spelling of the folder
# 8.3 short names of the folders and the file, and `.` and `..` path segments: _normal() rewrites them.
_SHORT_NAMES = ((re.compile(r"progra~\d+", re.I), "programdata"), (re.compile(r"deskch~\d+", re.I), "deskcheck"),
                (re.compile(r"fleet-~\d+\.json?", re.I), "fleet-readiness.json"))
_DOT = re.compile(r"[\\/]\.(?=[\\/])")
_DOTDOT = re.compile(r"[\\/](?!\.\.[\\/])[^\\/\s\"';]+[\\/]\.\.(?=[\\/])")
# The programs that delete or move a whole folder (the folder rule; a write names the record's own path).
FOLDER_DELETERS = frozenset(("rm", "del", "erase", "rd", "rmdir", "remove-item", "ri", "mv", "move", "move-item", "mi",
                             "ren", "rename", "rename-item", "rni"))
# A .NET call that writes, moves or deletes a file or a folder.
_DOTNET_WRITE = re.compile(
    r"\[(?:system\.)?io\.(?:file|directory)\]::(?:delete|write\w*|move|copy|replace|append\w*|create\w*|"
    r"setattributes|setaccesscontrol|encrypt)", re.I)
# A Claude Code settings file: the project's, the project-local or the user's; in a command, any path that ends so.
_SETTINGS = re.compile(r"(?:^|[\\/])\.claude[\\/]+settings(?:\.local)?\.json$", re.I)
_SETTINGS_IN_COMMAND = re.compile(r"(?:^|[\s\"'=\\/~])\.claude[\\/]+settings(?:\.local)?\.json(?![\w.])", re.I)
_ENABLED = re.compile(r'"deskcheck@[^"]*"\s*:\s*true', re.I)
_DISABLED = re.compile(r'"deskcheck@[^"]*"\s*:\s*false', re.I)
_ENV_PROGRAMDATA = re.compile(r'"programdata"\s*:', re.I)
_HOOKS_OFF = re.compile(r'"disableallhooks"\s*:\s*true', re.I)

RUNNER_PROGRAMS = frozenset(("deskcheck", "deskcheck.exe", "deskcheck.dll"))
DOTNET = frozenset(("dotnet", "dotnet.exe"))
FLEET_ENTRY = "deskcheck-fleet.ps1"
# The fleet command that starts any runner verb on the host (the fleet reads `config` and `lint` through it): judged
# by the first word of its -Arguments, as the runner itself is, so only those two are exempt.
HOST_RUNNER = "invoke-deskcheckhostrunner"
HOST_RUNNER_EXEMPT = ("config", "lint")
# Every command the Deskcheck.Fleet module exports (its manifest's FunctionsToExport, lower case): a test keeps the two
# lists equal. Exempt like the entry point: the fleet runs GUI work in a lane VM, not on the host.
FLEET_COMMANDS = frozenset(n.lower() for n in (
    "Get-GuiFleetLaneThrownReason", "Get-GuiFleetLaneNoExitReason", "New-GuiFleetLaneOps", "Enter-GuiFleetLane", "Exit-GuiFleetLane", "Invoke-GuiFleetLaneProgram", "Invoke-GuiFleetLaneScript",
    "Get-DeskcheckFleetConfig", "Remove-GuiFleetRunnerCopy", "Clear-GuiFleetStaleRunnerCopies",
    "Wait-GuiFleetGuestTask", "Test-GuiFleetVmUsable", "Get-GuiFleetVmState", "Get-GuiFleetHealthVerdict",
    "Test-GuiFleetHasDatabase", "Get-GuiFleetSqlRepairTargets", "Format-GuiFleetSqlSkipLine",
    "Resolve-GuiFleetDatabaseCheck", "Test-GuiFleetDeclaresDatabase", "Get-GuiFleetEngineRepairTargets", "Invoke-GuiFleetEngineRepair",
    "Resolve-GuiFleetEngineRepairOutcome",
    "Get-GuiFleetSqlServiceName", "Format-GuiFleetProvenanceLine",
    "Expand-GuiFleetConfigTemplate", "Get-GuiFleetDeclaredProvenance", "New-GuiFleetRunId", "Write-GuiFleetRunRecord",
    "Get-GuiFleetRunMeaning", "Get-GuiFleetSuite", "Get-GuiFleetStaleRunnerReason",
    "Resolve-GuiFleetGuestPreflight", "Set-GuiFleetLocalSeedPath",
    "Get-GuiFleetLocalTomlValue", "Test-GuiFleetConsoleActive", "Set-GuiFleetSeedRecord", "Get-GuiFleetSeedRecord",
    "Test-GuiFleetSeedStale", "New-GuiFleetLeaseRecord", "Write-GuiFleetLease", "Read-GuiFleetLease",
    "Test-GuiFleetSameProcessStart", "Test-GuiFleetLeaseStale", "Get-GuiFleetLeasePath", "Request-GuiFleetLease",
    "Select-GuiFleetVm", "Select-GuiFleetProjectTrees", "Request-GuiFleetClaim", "Wait-GuiFleetClaim", "Invoke-GuiFleetStrandedRecovery",
    "Test-GuiFleetVmOff", "Set-GuiFleetLastUsed", "Get-GuiFleetLastUsed", "Update-GuiFleetLease",
    "Start-GuiFleetLeaseHeartbeat", "Stop-GuiFleetLeaseHeartbeat", "Remove-GuiFleetLease", "Get-GuiFleetBuildHash", "Get-GuiFleetProvenance",
    "Read-GuiFleetRunOutcome", "Read-GuiFleetMachineFile", "Get-GuiFleetLaneNameEnvironment", "Get-GuiFleetLaneLicenseEnvironment", "Get-GuiFleetHostLicenseKey", "Format-GuiFleetLaneEnvironmentLine", "Get-GuiFleetPushPlan", "Get-GuiFleetProcessArgumentRefusal", "Get-GuiFleetProcessOverride", "Test-GuiFleetCrashLogPath", "Get-GuiFleetArtifactLayout", "Find-GuiFleetArtifactTrees",
    "Get-GuiFleetMirrorTargets", "Get-GuiFleetGuestPath", "Expand-GuiFleetPushItem",
    "New-GuiFleetPushArchive",
    "Expand-GuiFleetPushArchive", "Invoke-GuiFleetGuestSetup",
    "New-GuiFleetGuestSetupPayloadPlan", "Test-GuiFleetGuestSetupPlan", "Get-GuiFleetGuestSetupVerdict",
    "Grant-GuiFleetConsoleServiceAccess", "Get-GuiFleetConsoleServicesVerdict",
    "Format-GuiFleetGuestSetupPayloadLine", "Get-GuiFleetGuestSetupPayloadCopySeconds",
    "Remove-GuiFleetFileWithin", "Receive-GuiFleetJobWithin", "Get-GuiFleetHealth",
    "Format-GuiFleetInfraFailure", "Format-GuiFleetCutNote", "Find-GuiFleetNowRunning", "Write-GuiFleetCutNote",
    "Save-GuiFleetVmScreen", "ConvertTo-GuiFleetRunnerArgv", "Format-GuiFleetRunnerArguments",
    "ConvertTo-GuiFleetCommandLine", "New-GuiFleetRunnerShimText", "Resolve-GuiFleetCredential",
    "New-GuiFleetGuestTaskArgument", "Get-GuiFleetRunnerExe", "Get-GuiFleetRunnerIdentity",
    "Compare-GuiFleetRunnerIdentity", "Join-GuiFleetGuestPath", "Test-GuiFleetCatalogueVerb", "Get-GuiFleetModuleBuild",
    "New-GuiFleetGoldenRecord",
    "Get-GuiFleetMissingDotnetFramework",
    "Get-GuiFleetProjectGuiUser", "Test-GuiFleetGuestUserAdministrator",
    "Write-GuiFleetGoldenRecord", "Assert-GuiFleetGoldenQuiesced", "Get-GuiFleetGoldenProvenance",
    "Test-GuiFleetVmMerging", "Assert-GuiFleetLaneNotHeld", "Assert-GuiFleetHostPath",
    "Get-GuiFleetOtherAppBuilds", "Get-GuiFleetSealProcessNames",
    "Format-GuiFleetGoldenLine", "ConvertTo-GuiFleetProvenanceJson", "Add-GuiFleetServiceAce",
    "ConvertTo-GuiFleetPrintableLog",
    "Get-GuiFleetCheckpointRecord", "Format-GuiFleetCheckpointLine",
    "New-GuiFleetDatabaseEnginesRecord", "Read-GuiFleetDatabaseEnginesRecord", "Merge-GuiFleetShardExitCodes",
    "Get-GuiFleetEngineFamilies", "Resolve-GuiFleetEngineInstall", "New-GuiFleetDatabaseMachineFile",
    "Assert-GuiFleetDatabaseLogin",
    "Assert-GuiFleetAdminPassword", "Get-GuiFleetMariaDbProvisionSql", "Get-GuiFleetPostgreSqlProvisionSql", "Get-GuiFleetNewestSource", "Get-GuiFleetNewestBuildFile",
    "Grant-GuiFleetGuestRootModify", "Get-GuiFleetFixtureBackupListing", "Get-GuiFleetFixtureBackupPush",
    "Get-GuiFleetGuestSeedPaths", "Find-GuiFleetCrashLogs", "Invoke-DeskcheckHostRunner", "Get-GuiFleetMessagesPath",
    "Add-GuiFleetProvenanceLine", "Invoke-GuiFleetHyperVProbe", "New-GuiFleetHyperVProbeTaskArgument",
    "New-GuiFleetHyperVProbeAcl", "Install-GuiFleetHyperVProbeCopy", "Install-GuiFleetHyperVProbeLogDir",
    "Uninstall-GuiFleetHyperVProbe", "Get-GuiFleetVhdAclReport",
    "Resolve-GuiFleetGuestScaling", "Get-GuiFleetScalingCheckSkip", "ConvertTo-GuiFleetDpi", "ConvertFrom-GuiFleetDpi",
    "Get-GuiFleetGuestScaling", "Set-GuiFleetGuestScaling", "Get-GuiFleetDpiScaleStep",
    "Get-GuiFleetGuestScalingState",
    "Resolve-GuiFleetGuestRegionalFormat", "Get-GuiFleetRegionalFormatCheckSkip", "Get-GuiFleetGuestRegionalFormat",
    "Set-GuiFleetGuestRegionalFormat",
    "Resolve-GuiFleetGuestDisplayLanguage", "Get-GuiFleetGuestDisplayLanguage", "New-GuiFleetDisplayLanguageTaskScript",
    "Set-GuiFleetGuestDisplayLanguage", "Get-GuiFleetGuestLanguages", "Install-GuiFleetGuestLanguagePack",
    "Get-GuiFleetRdpProbeNames", "New-GuiFleetRdpProbeLauncherText", "Enable-GuiFleetGuestRdpProbe",
    "Get-GuiFleetCatalogueVersions", "Resolve-GuiFleetSeedChoice", "Test-GuiFleetPushPlanHolds",
    "Resolve-GuiFleetSeedChoiceAfterLease", "Get-GuiFleetRunSeedPath", "Test-GuiFleetPushPlanExcludes",
    "Get-GuiFleetGitIgnoreSource", "New-GuiFleetSeedBuildMarkerRecord", "Request-GuiFleetSeedBuildMarker",
    "Read-GuiFleetSeedBuildMarker", "Test-GuiFleetSeedBuildMarkerStale", "Remove-GuiFleetSeedBuildMarker",
    "Wait-GuiFleetSeedBuild", "Wait-GuiFleetSeedBuildTurn", "Remove-GuiFleetStaleSeedBuildMarker",
    "Get-GuiFleetSeedFileName", "Get-GuiFleetSeedBuildMinutesLeft",
    "Publish-GuiFleetCatalogueFile", "Format-GuiFleetSeedLine", "Copy-GuiFleetGuestFileHome",
    "Clear-GuiFleetSqlBackupNames",
    "Get-GuiFleetPushEntries", "Read-GuiFleetHashCache", "Save-GuiFleetHashCache", "Get-GuiFleetHostFileHash",
    "Get-GuiFleetListingSourceKeys", "Get-GuiFleetChangedListingSource",
    "Get-GuiFleetPushDelta", "Format-GuiFleetPushLine", "Get-GuiFleetGuestPushState", "Update-GuiFleetPushManifest",
    "Add-GuiFleetGoldenSeal", "Repair-GuiFleetCheckpointName", "Get-GuiFleetCheckpointNames", "Find-GuiFleetCheckpoint", "Wait-GuiFleetCheckpointVisible", "Test-GuiFleetHostNonInteractive", "Get-GuiFleetHyperVFaultReport", "Save-GuiFleetCheckpoint",
))

# Programs that start another program named in their arguments.
LAUNCHERS = frozenset(("start-process", "saps", "start", "explorer", "explorer.exe", "invoke-item", "ii"))
CMD = frozenset(("cmd", "cmd.exe"))
POWERSHELL = frozenset(("powershell", "powershell.exe", "pwsh", "pwsh.exe"))
POSIX_SHELLS = frozenset(("bash", "bash.exe", "sh", "sh.exe"))
# PowerShell's options that take a value (the value is not the command), by full name and by alias; PowerShell takes
# any prefix of a full name (`-exec` is -ExecutionPolicy), so a prefix of two letters or more counts as the name.
PS_VALUE_OPTIONS = ("executionpolicy", "windowstyle", "version", "workingdirectory", "configurationname",
                    "inputformat", "outputformat", "settingsfile", "custompipename", "psconsolefile")
PS_VALUE_ALIASES = frozenset(("ep", "wd", "w", "v", "if", "of"))
# Invoke-Expression runs its argument as a command.
INVOKE_EXPRESSION = frozenset(("iex", "invoke-expression"))
# Start-Process's options that take a value; -ArgumentList's value holds the started program's arguments.
LAUNCHER_VALUE_OPTIONS = frozenset(("-workingdirectory", "-wd", "-windowstyle", "-verb", "-credential",
                                    "-redirectstandardoutput", "-redirectstandarderror", "-redirectstandardinput",
                                    "-environment", "-filepath", "-path"))
LAUNCHER_ARGUMENTS = frozenset(("-argumentlist", "-args", "-arguments"))
# Words that only lead to the program: shell keywords, and prefixes that run the rest of the segment as a command.
KEYWORDS = frozenset(("do", "then", "else", "elif", "if", "while", "until", "!", "time", "nohup", "exec", "command",
                      "builtin", "sudo"))
# A prefix with options before the command: (its options that take a value, how many plain words it takes first).
PREFIXES = {"env": (frozenset(("-u", "--unset", "-c", "--chdir", "-s", "--split-string")), 0),
            "timeout": (frozenset(("-s", "--signal", "-k", "--kill-after")), 1),
            "xargs": (frozenset(("-n", "-i", "-l", "-p", "-d", "-s", "-a", "-e", "--max-args", "--max-procs",
                                 "--delimiter", "--arg-file", "--max-lines", "--replace")), 0),
            "nice": (frozenset(("-n", "--adjustment")), 0),
            "stdbuf": (frozenset(("-i", "-o", "-e")), 0)}
_POSIX_ASSIGNMENT = re.compile(r"^([A-Za-z_]\w*)=(.*)$", re.S)
_VARIABLE_WORD = re.compile(r"^\$\{?([\w:]+)\}?$")
# Programs that read or search text: a UI Automation name in their arguments is a search, not a walk.
READERS = frozenset(("git", "grep", "rg", "findstr", "select-string", "sls", "cat", "type", "get-content", "gc",
                     "less", "more", "head", "tail", "echo", "write-output", "write-host"))
UIA_TEXT = ("uiautomationclient", "system.windows.automation")
# The code that loads or calls UI Automation, outside strings and comments: a UI Automation type
# (`[System.Windows.Automation.AutomationElement]`, `[UIAutomationClient.CUIAutomation]`); Add-Type, `using` or
# [Reflection.Assembly]::Load* naming it, directly or through a variable the text assigned.
_UIA_TYPE = re.compile(r"\[\s*(?:(?:system\.)?windows\.automation|(?:interop\.)?uiautomationclient)\.\w", re.I)
# Interpreters, never PowerShell. The code they run is a route the rule does not see (README): it can come on the
# command line, a heredoc, a pipe, a variable or a launcher, and no reading of the call tells it from text reliably
# (several readings were tried and each missed a route), so a UI Automation name in an interpreter's segment never
# counts.
_INTERPRETER = re.compile(r"^(?:python(?:w|\d+(?:\.\d+)*)?|py|node|deno|bun|ruby|perl|mshta|cscript|wscript)(?:\.exe)?$")
# The argument in parentheses, or a lone variable: the call's text reaches the rule with `($dll)` already read as `$dll`.
_ASSEMBLY_LOAD = re.compile(r"\[(?:system\.)?reflection\.assembly\]::load\w*\s*(?:\(([^)]*)\)|(\$\{?[\w:]+\}?))", re.I)
_STRINGS = re.compile(r"'[^']*'|\"[^\"]*\"")
_ASSIGNED = re.compile(r"\$([\w:]+)\s*=\s*([^\r\n;]*)")

# `dotnet run` builds and starts a project: its options that take a value, and the project names of the runner's own
# project (src/Deskcheck.Cli builds deskcheck.exe).
DOTNET_RUN_VALUE_OPTIONS = frozenset(("-c", "--configuration", "-f", "--framework", "-r", "--runtime", "-a", "--arch",
                                      "--os", "-v", "--verbosity", "-e", "--environment", "--launch-profile", "-lp"))
RUNNER_PROJECTS = frozenset(("deskcheck", "deskcheck.cli"))
PROJECT_EXTENSIONS = (".csproj", ".fsproj", ".vbproj")
_ASSEMBLY_NAME = re.compile(r"<AssemblyName>\s*([^<$]+?)\s*</AssemblyName>", re.I)

# A script named in the command is read when the call runs, one level deep; a larger or unreadable one is
# judged by its name only, a route the README lists as not covered. Its comments are not its content (_code).
SCRIPT_EXTENSIONS = (".ps1", ".psm1", ".bat", ".cmd", ".sh")
# bash's and sh's options that take a value: the script they run is the first other word.
POSIX_VALUE_OPTIONS = frozenset(("-o", "+o", "-O", "+O", "--rcfile", "--init-file"))
SCRIPT_LIMIT = 64 * 1024
SCHEDULED_TASK = "a scheduled task"
SHORTCUT = "a shortcut"
_ARGUMENTS = re.compile(r"\.arguments\s*=\s*(['\"])(.*?)\1", re.I)
_LINK = re.compile(r"createshortcut\(\s*(['\"])(.*?)\1", re.I)
_VARIABLE = re.compile(r"^\$[\w:]+$")

Judgement = namedtuple("Judgement", "kind segment via")
Judgement.__new__.__defaults__ = (None,)
Token = namedtuple("Token", "value start end")

_SPACE = " \t"


_HEREDOC = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][\w.-]*)\2")


def _after_heredocs(text, i, heredocs):
    """The index after the bodies of the heredocs a line opened, which start at text[i]: each body ends with the line
    that is its delimiter (with `<<-`, after leading tabs). A body without its delimiter runs to the end."""
    for delimiter, dash in heredocs:
        while i < len(text):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            line = text[i:end].rstrip("\r")
            i = end + 1
            if (line.lstrip("\t") if dash else line) == delimiter:
                break
    return min(i, len(text))


def _closing(text, i):
    """The index of the `)` that closes the `(` at text[i], or len(text) when none does."""
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return j
    return len(text)


def segments(command):
    """The command split on `;`, `&&`, `||`, `|`, `&`, `{`, `}`, `(`, `)` and line breaks outside quotes, each segment
    stripped, empty ones dropped: a script block's commands (`function Go { MyApp.exe }`, `ForEach-Object { ... }`)
    and a grouping or substitution's (`(deskcheck run x)`, `$(...)`) are segments of their own; so is a `$(...)`
    inside double quotes, which the shell runs too. A `&` that starts a segment is PowerShell's call operator, and one
    next to `>` a redirection: neither splits. A quote after a backslash outside quotes opens no string."""
    out, current, quote, i, inner, heredocs = [], [], None, 0, [], []
    text = command or ""
    while i < len(text):
        c = text[i]
        if not quote and text[i:i + 2] == "<<" and text[i + 2:i + 3] != "<":
            here = _HEREDOC.match(text, i)
            if here:  # `<<EOF`: its body, from the next line to the line EOF, is text, not commands
                heredocs.append((here.group(3), here.group(1) == "-"))
                current.append(here.group(0))
                i = here.end()
                continue
        if not quote and c == "\n" and heredocs:
            out.append("".join(current))
            current, i = [], _after_heredocs(text, i + 1, heredocs)
            heredocs = []
            continue
        if quote:
            if quote == '"' and text[i:i + 2] == "$(":
                close = _closing(text, i + 1)
                inner.extend(segments(text[i + 2:close]))
            current.append(c)
            if c == quote:
                quote = None
            i += 1
            continue
        if c in "'\"" and text[i - 1:i] == "\\":
            current.append(c)
            i += 1
            continue
        if c in "'\"":
            quote = c
            current.append(c)
            i += 1
            continue
        if c == "{" and text[i - 1:i] == "$":  # a ${variable} is one word, not a script block
            close = text.find("}", i)
            close = len(text) - 1 if close < 0 else close
            current.append(text[i:close + 1])
            i = close + 1
            continue
        pair = text[i:i + 2]
        if pair in ("&&", "||"):
            out.append("".join(current))
            current, i = [], i + 2
            continue
        if c in ";|{}()\r\n":
            out.append("".join(current))
            current, i = [], i + 1
            continue
        if c == "&" and "".join(current).strip() and text[i - 1:i] != ">" and text[i + 1:i + 2] != ">":
            out.append("".join(current))
            current, i = [], i + 1
            continue
        current.append(c)
        i += 1
    out.append("".join(current))
    return [s.strip() for s in out if s.strip()] + inner


def tokens(segment):
    """The words of a segment with their spans: quotes group and are removed, nothing escapes."""
    out, i, n = [], 0, len(segment)
    while i < n:
        while i < n and segment[i] in _SPACE:
            i += 1
        if i >= n:
            break
        start, value = i, []
        while i < n and segment[i] not in _SPACE:
            c = segment[i]
            if c in "'\"":
                close = segment.find(c, i + 1)
                close = n if close < 0 else close
                value.append(segment[i + 1:close])
                i = close + 1
            else:
                value.append(c)
                i += 1
        out.append(Token("".join(value), start, min(i, n)))
    return out


def base_name(word):
    """A program word's file name, lower case: `C:\\tools\\deskcheck.exe` -> `deskcheck.exe`."""
    return re.split(r"[\\/]", word)[-1].lower()


def app_names(exe, process):
    """The names that start the application under test, lower case: `[app] exe`'s file name, and `[app] process`
    with and without `.exe`."""
    names = set()
    if exe:
        names.add(base_name(exe))
    if process:
        stem = base_name(process)
        stem = stem[:-4] if stem.endswith(".exe") else stem
        names.update((stem, stem + ".exe"))
    names.discard("")
    names.discard(".exe")
    return names


def _rest(segment, token):
    """The raw text after a token; a remainder that is one quoted word loses its quotes."""
    rest = segment[token.end:].strip()
    if len(rest) >= 2 and rest[0] == rest[-1] and rest[0] in "'\"" and rest.count(rest[0]) == 2:
        rest = rest[1:-1]
    return rest


def _decoded(value):
    """The text of a PowerShell -EncodedCommand value (base64 of UTF-16 LE), or None when it is no such value."""
    try:
        return base64.b64decode(value, validate=True).decode("utf-16-le")
    except (binascii.Error, ValueError):
        return None


def _ps_option(name):
    """A powershell.exe option by any prefix PowerShell accepts: command, file, encoded, value (takes a value) or
    switch."""
    if name and "command".startswith(name):
        return "command"
    if name and "file".startswith(name):
        return "file"
    if name in ("e", "ec") or (len(name) >= 2 and "encodedcommand".startswith(name)):
        return "encoded"
    if name in PS_VALUE_ALIASES or (len(name) >= 2 and any(o.startswith(name) for o in PS_VALUE_OPTIONS)):
        return "value"
    return "switch"


def inner_command(words, segment):
    """The commands a nested shell runs (`cmd /c`, `powershell -Command`, `powershell -File`, `-EncodedCommand`,
    `bash -c`, `Invoke-Expression`) as a list of readings, or None for no nested shell. cmd's quoted command is read
    both with its quotes removed and as written: cmd itself keeps them in some cases (`cmd /c "C:\\Program
    Files\\x.exe"`)."""
    program = base_name(words[0].value)
    args = words[1:]
    if program in CMD:
        for t in args:
            low = t.value.lower()
            prefix = next((p for p in ("//c", "//k", "/c", "/k") if low.startswith(p)), None)
            if prefix is None:
                continue
            if len(low) > len(prefix):  # `/c"deskcheck run x"`: the command is glued to the option
                return [t.value[len(prefix):] + segment[t.end:]]
            raw = segment[t.end:].strip()
            stripped = _rest(segment, t)
            return [stripped] if stripped == raw else [stripped, raw]
        return None
    if program in POWERSHELL:
        skip = False
        for i, t in enumerate(args):
            if skip:
                skip = False
                continue
            low = t.value.lower()
            if low[:1] in "-/" and len(low) > 1:
                kind = _ps_option(low.lstrip("-/"))
                if kind == "command":
                    return [_rest(segment, t)]
                if kind == "file":  # the script, quoted so its path stays one word, then its arguments
                    if i + 1 >= len(args):
                        return None
                    script = args[i + 1]
                    return ['"%s" %s' % (script.value, segment[script.end:].strip())]
                if kind == "encoded":
                    text = _decoded(args[i + 1].value) if i + 1 < len(args) else None
                    return [text] if text else None
                skip = kind == "value"
                continue
            return [segment[t.start:].strip()]  # the first word that is no option: an implicit -Command
        return None
    if program in POSIX_SHELLS:
        for i, t in enumerate(args):
            if t.value.startswith("-") and not t.value.startswith("--") and "c" in t.value:
                return [args[i + 1].value] if i + 1 < len(args) else None
        skip = False
        for t in args:  # `bash [options] x.sh [arguments]`: the script, quoted so its path stays one word
            if skip or t.value[:1] in "-+":
                skip = not skip and t.value in POSIX_VALUE_OPTIONS
                continue
            return ['"%s" %s' % (t.value, segment[t.end:].strip())] if t.value.lower().endswith(".sh") else None
        return None
    if program in INVOKE_EXPRESSION:
        rest = [t for t in args if t.value.lower() != "-command"]
        return [_rest(segment, words[0]) if len(rest) == len(args) else _rest(segment, args[0])] if rest else None
    return None


def assembly_name(path, text):
    """What `dotnet run --project` builds from the project file `path` whose text is `text`, lower case: its
    <AssemblyName>, else its file name without the extension. The file is read by the hook (hook.project_name)."""
    name = _ASSEMBLY_NAME.search(text)
    return (name.group(1) if name else os.path.splitext(os.path.basename(path))[0]).lower()


def _code(text, extension):
    """A script's text without its comments: PowerShell's `#` to the line's end and `<# ... #>`, a POSIX shell's `#`,
    a batch file's REM and `::` lines. A quoted string, and a PowerShell here-string, stays whole with any `#` in it."""
    if extension in (".bat", ".cmd"):
        return "\n".join("" if re.match(r"\s*@?(?:rem\b|::)", line, re.I) else line for line in text.split("\n"))
    powershell = extension in (".ps1", ".psm1")
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if powershell and text.startswith("<#", i):
            end = text.find("#>", i + 2)
            i = n if end < 0 else end + 2
            continue
        if powershell and c == "@" and text[i + 1:i + 2] in ("'", '"') and text[i + 2:i + 3] in ("\r", "\n"):
            close = re.compile("^" + text[i + 1] + "@", re.M).search(text, i + 2)  # a here-string ends at `'@` or `"@`
            end = close.end() if close else n
            out.append(text[i:end])
            i = end
            continue
        if c in "'\"":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if c == '"' and text[j] == ("`" if powershell else "\\") else 1
            out.append(text[i:j + 1])
            i = j + 1
            continue
        if c == "#" and (i == 0 or text[i - 1] in " \t\r\n;"):
            end = text.find("\n", i)
            i = n if end < 0 else end
            continue
        out.append(c)
        i += 1
    return "".join(out)


# A path built in place is read as the path it builds, so its leaf names the program: Join-Path
# and [IO.Path]::Combine in parentheses (or `$( )`) with literal or variable parts, a parenthesised `+` of such parts,
# and the CommonApplicationData special folder, which is ProgramData.
_PART = r"'[^'\r\n]*'|\"[^\"\r\n]*\"|[^\s()'\",;+]+"
_FOLDER_CALL = re.compile(
    r"\[(?:system\.)?environment\]::getfolderpath\(\s*(?:(['\"])commonapplicationdata\1|"
    r"\[(?:system\.)?environment\+specialfolder\]::commonapplicationdata)\s*\)", re.I)
_ONE_VARIABLE = re.compile(r"(?<!\$)\(\s*(\$\{?[\w:]+\}?)\s*\)")
_JOIN_PATH = re.compile(r"\$?\(\s*join-path\s+([^()\r\n]*?)\s*\)", re.I)
_COMBINE = re.compile(r"\$?\(\s*\[(?:system\.)?io\.path\]::combine\(([^()\r\n]*)\)\s*\)|"
                      r"\[(?:system\.)?io\.path\]::combine\(([^()\r\n]*)\)", re.I)
_CONCATENATION = re.compile(r"\$?\(\s*(?:%s)(?:\s*\+\s*(?:%s))+\s*\)" % (_PART, _PART))
_JOIN_PARAMETERS = ("path", "childpath", "additionalchildpath", "resolve", "credential")


def _unquoted(part):
    part = part.strip()
    return part[1:-1] if len(part) >= 2 and part[0] == part[-1] and part[0] in "'\"" else part


def _path_of(parts):
    """The path the parts join to, `\\` between them; None when it would hold a space or a quote (left as written)."""
    if len(parts) < 2 or any(not p for p in parts):
        return None
    path = "\\".join([parts[0].rstrip("\\/")] + [p.strip("\\/") for p in parts[1:-1]] + [parts[-1].lstrip("\\/")])
    return None if re.search(r"[\s'\"]", path) else path


def _joined(arguments):
    """The path a Join-Path call's arguments build (-Path, -ChildPath, -AdditionalChildPath, by name, any prefix
    PowerShell accepts, or by position), or None."""
    words, named, positional, i = [t.value for t in tokens(arguments)], {}, [], 0
    while i < len(words):
        word = words[i]
        if len(word) > 1 and word[0] == "-":
            match = [n for n in _JOIN_PARAMETERS if n.startswith(word[1:].lower())]
            if len(match) != 1:
                return None
            if match[0] != "resolve":
                if i + 1 >= len(words):
                    return None
                named.setdefault(match[0], []).append(words[i + 1])
                i += 1
            i += 1
            continue
        positional.append(word)
        i += 1
    parts = []
    for name in ("path", "childpath"):  # each named, else the next positional word
        if name in named:
            parts += named[name]
        else:
            parts, positional = parts + positional[:1], positional[1:]
    return _path_of(parts + positional + named.get("additionalchildpath", []))


def _expanded(command):
    """The command with each path built in place written as the path it builds (_FOLDER_CALL to _CONCATENATION),
    innermost first; one that cannot be read is left as written."""
    def join_path(m):
        return _joined(m.group(1)) or m.group(0)

    def combine(m):
        return _path_of([_unquoted(p) for p in (m.group(1) or m.group(2)).split(",")]) or m.group(0)

    def concatenation(m):
        parts = [_unquoted(p) for p in re.findall(_PART, m.group(0).lstrip("$").strip()[1:-1])]
        path = "".join(parts)
        return path if parts and not re.search(r"[\s'\"]", path) else m.group(0)

    text = _FOLDER_CALL.sub("$env:ProgramData", command or "")
    for _ in range(8):
        before = text
        text = _ONE_VARIABLE.sub(r"\1", text)
        text = _JOIN_PATH.sub(join_path, text)
        text = _COMBINE.sub(combine, text)
        text = _CONCATENATION.sub(concatenation, text)
        if text == before:
            break
    return text


def _option(args, names):
    """The value after the first option of `names` (lower case), or None."""
    for i, a in enumerate(args[:-1]):
        if a.lower() in names:
            return args[i + 1]
    return None


def _target(text, names, reader, segment, via, project=None):
    """The judgement of a scheduled task's or a shortcut's target: its kind, through `via`; none when it is no host
    GUI action."""
    kind = host_action(_classify(text, names, reader, project))
    return [Judgement(kind, segment, via)] if kind else [Judgement(NONE, segment)]


def _skip_prefix(words):
    """The words without the ones that only lead to the program: POSIX assignments (`FOO=1`), shell keywords (`do`,
    `then`, `time`, `nohup`), and the prefixes of PREFIXES with their options and leading plain words."""
    i = 0
    while i < len(words):
        low = words[i].value.lower()
        if _POSIX_ASSIGNMENT.match(words[i].value) or low in KEYWORDS:
            i += 1
            continue
        if low not in PREFIXES or i + 1 >= len(words):
            break
        takes_value, plain = PREFIXES[low]
        i += 1
        while i < len(words):
            word = words[i].value
            if word.startswith("-") and len(word) > 1:
                i += 2 if word.lower() in takes_value else 1
            elif low == "env" and _POSIX_ASSIGNMENT.match(word):
                i += 1
            elif plain:
                plain -= 1
                i += 1
            else:
                break
    return words[i:]


def _value(word, variables):
    """A word that is a variable (`$dc`, `"$DC"`, `${dc}`) as the single word the command assigned to it, when it did;
    else the word."""
    match = _VARIABLE_WORD.match(word)
    return (variables.get(match.group(1).lower()) if match and variables else None) or word


def _resolve(words, variables):
    """The words with a first word that is a variable (`& $dc run`, `"$DC" run`) replaced by its value (_value)."""
    value = _value(words[0].value, variables) if words else None
    return [Token(value, words[0].start, words[0].end)] + words[1:] if words and value != words[0].value else words


def assignments(command):
    """The command's variables that hold one word: `$dc = ".\\deskcheck.exe"`, `dc=./deskcheck`, and a path built by
    Join-Path (`$dc = Join-Path $root 'deskcheck.exe'`), by lower-case name. A variable assigned twice keeps its last
    value."""
    found = {}
    for s in segments(command):
        words = tokens(s)
        if len(words) == 3 and _VARIABLE.match(words[0].value) and words[1].value == "=":
            found[words[0].value[1:].lower()] = words[2].value
        elif len(words) > 3 and _VARIABLE.match(words[0].value) and words[1].value == "=" \
                and words[2].value.lower() == "join-path":
            path = _joined(s[words[2].end:])
            if path:
                found[words[0].value[1:].lower()] = path
        elif len(words) == 1:
            match = _POSIX_ASSIGNMENT.match(words[0].value)
            if match and match.group(2):
                found[match.group(1).lower()] = match.group(2)
    return found


def _launched_verb(args):
    """The first argument a launcher (`Start-Process`, `start`) gives the runner: -ArgumentList's first word, else
    the first plain word after the runner. `args` are the words after the runner."""
    skip = False
    for i, a in enumerate(args):
        low = a.lower()
        if skip:
            skip = False
            continue
        if low in LAUNCHER_ARGUMENTS:
            return re.split(r"[\s,]+", args[i + 1].strip())[0].lower() if i + 1 < len(args) else None
        if low[:1] in "-/" and len(low) > 1:
            skip = low in LAUNCHER_VALUE_OPTIONS
            continue
        return re.split(r"[\s,]+", a.strip())[0].lower()
    return None


# Invoke-DeskcheckHostRunner's parameters in their positional order, then the common parameters it takes as an
# advanced function: the switches take no value, the others one.
_HOST_RUNNER_PARAMETERS = ("runnerpath", "projectroot", "arguments", "missingrunnerhint", "timeoutseconds")
_COMMON_SWITCHES = ("verbose", "debug")
_COMMON_VALUED = ("erroraction", "warningaction", "informationaction", "errorvariable", "warningvariable",
                  "informationvariable", "outvariable", "outbuffer", "pipelinevariable")


def _host_runner_verb(args):
    """The first word of Invoke-DeskcheckHostRunner's -Arguments, lower case, read where PowerShell binds it: named
    (`-Arguments x`, `-Arg:x`, any unambiguous prefix) or by position (RunnerPath, ProjectRoot, Arguments, ... fill in
    order around the named ones). None when it cannot be read: a splat, a variable, a parameter it does not know, or
    no -Arguments at all (a value in parentheses is a segment of its own, so it is missing here)."""
    names = _HOST_RUNNER_PARAMETERS + _COMMON_SWITCHES + _COMMON_VALUED
    bound = {}
    positional = []
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("@"):
            return None  # a splat may bind anything
        if len(a) > 1 and a[0] == "-" and not a[1:2].isdigit():
            name, colon, value = a[1:].partition(":")
            match = [n for n in names if n.startswith(name.lower())] if name else []
            exact = [n for n in match if n == name.lower()]
            if len(exact) == 1:
                match = exact
            if len(match) != 1:
                return None
            if colon:
                bound[match[0]] = value
            elif match[0] not in _COMMON_SWITCHES:
                if i + 1 >= len(args):
                    return None
                bound[match[0]] = args[i + 1]
                i += 1
            i += 1
            continue
        positional.append(a)
        i += 1
    for name in _HOST_RUNNER_PARAMETERS:
        if not positional:
            break
        if name not in bound:
            bound[name] = positional.pop(0)
    value = bound.get("arguments")
    if value is None or value.startswith("$"):
        return None
    return (value.split() or [""])[0].lower()


def _dotnet_run(args, names, project):
    """The kind of `dotnet run [options] [--] [arguments]`: what its project builds - `--project`'s (`-p`) project
    file or folder, else the current folder's - read by `project` (path -> name, or None), else by the project's own
    file or folder name. The application under test is app-start; the runner's own project is the verb it is given."""
    target, rest, i = None, [], 0
    while i < len(args):
        low = args[i].lower()
        if low == "--":
            rest = args[i + 1:]
            break
        if low in ("--project", "-p") and i + 1 < len(args):
            target, i = args[i + 1], i + 2
            continue
        if low.startswith(("--project=", "--project:")):
            target, i = args[i][len("--project="):], i + 1
            continue
        if low[:1] == "-":
            i += 2 if low in DOTNET_RUN_VALUE_OPTIONS else 1
            continue
        rest = args[i:]  # dotnet run gives the words it does not know to the program
        break
    name = project(target or ".") if project else None
    if name is None and target:
        name = base_name(target.rstrip("\\/"))
        name = name.rsplit(".", 1)[0] if name.endswith(PROJECT_EXTENSIONS) else name
    if not name:
        return NONE
    if name in RUNNER_PROJECTS:
        verb = rest[0].lower() if rest else None
        return verb if verb in RUNNER_VERBS else NONE
    return APP_START if name in names or name + ".exe" in names else NONE


def _loads_uia(program, words, segment, whole):
    """True for a segment that loads or calls UI Automation (_UIA_TYPE, _ASSEMBLY_LOAD): its names in a string only
    (a message, a test's expectation) or in a comment do not count. A loader's argument may be a variable the call's
    text assigned a value that names it (`$dll = Join-Path $bin 'Interop.UIAutomationClient.dll'`). An interpreter's
    segment is never one (see _INTERPRETER)."""
    if program in READERS or _INTERPRETER.match(program):
        return False
    if _UIA_TYPE.search(_STRINGS.sub("", segment)):
        return True
    loads = program == "add-type" or (program == "using" and len(words) > 1
                                      and words[1].value.lower() in ("assembly", "namespace"))
    texts = [segment] if loads else []
    if "reflection.assembly]::load" in segment.lower():
        texts += [m.group(1) or m.group(2) for m in _ASSEMBLY_LOAD.finditer(whole)]
    if not texts:
        return False
    assigned = {}
    for m in _ASSIGNED.finditer(whole):
        assigned.setdefault(m.group(1).lower(), []).append(m.group(2))
    for text in texts:
        values = [text] + [v for name in re.findall(r"\$\{?([\w:]+)", text) for v in assigned.get(name.lower(), [])]
        if any(t in v.lower() for v in values for t in UIA_TEXT):
            return True
    return False


def judge(segment, names, reader=None, whole="", variables=None, project=None):
    """The judgements of one segment: those of its nested shell's command, or its own. `whole` is the call's whole
    command: a scheduled task's action and a shortcut's target are judged when it also registers or creates one.
    `variables` are its one-word assignments (assignments()); `project` reads a project's name (classify())."""
    words = tokens(segment)
    if len(words) >= 2 and _VARIABLE.match(words[0].value) and words[1].value == "=":
        words = words[2:]  # `$a = <command>`: the command (`$s.TargetPath = x` is a shortcut's target, below)
    words = _skip_prefix(words)
    if words and words[0].value.lower() in ("&", "call"):
        words = words[1:]
    words = _resolve(words, variables)
    if len(words) >= 2 and base_name(words[0].value) in DOTNET:
        if words[1].value.lower() == "run":
            return [Judgement(_dotnet_run([t.value for t in words[2:]], names, project), segment)]
        rest = words[2:] if words[1].value.lower() == "exec" else words[1:]
        if rest and base_name(rest[0].value).endswith(".dll"):
            words = rest  # `dotnet [exec] <x>.dll`: the dll is the program
    if not words:
        return [Judgement(NONE, segment)]
    inners = inner_command(words, segment)
    if inners is not None:
        found = [j for inner in map(_expanded, inners) for s in segments(inner)
                 for j in judge(s, names, reader, inner, variables, project)]
        return found or [Judgement(NONE, segment)]
    program = base_name(words[0].value)
    args = [t.value for t in words[1:]]
    if program in LAUNCHERS:
        args = [_value(a, variables) for a in args]  # `Start-Process -FilePath $dc`: as the program word is read
    low = whole.lower()
    if program == HOST_RUNNER:
        verb = _host_runner_verb(args)
        if verb is None:
            return [Judgement("run", segment)]  # a verb it cannot read may be any: judged as a GUI run
        if verb in HOST_RUNNER_EXEMPT:
            return [Judgement(EXEMPT, segment)]
        return [Judgement(verb if verb in RUNNER_VERBS else NONE, segment)]
    if program == FLEET_ENTRY or program in FLEET_COMMANDS:
        return [Judgement(EXEMPT, segment)]
    if program in RUNNER_PROGRAMS:
        if args and args[0].lower() in RUNNER_VERBS:
            return [Judgement(args[0].lower(), segment)]
        return [Judgement(NONE, segment)]
    if program in names:
        return [Judgement(APP_START, segment)]
    if program in LAUNCHERS and any(base_name(a) in names for a in args):
        return [Judgement(APP_START, segment)]
    runner = next((i for i, a in enumerate(args) if base_name(a) in RUNNER_PROGRAMS), None)
    if program in LAUNCHERS and runner is not None:
        verb = _launched_verb(args[runner + 1:])
        return [Judgement(verb if verb in RUNNER_VERBS else NONE, segment)]
    if program.endswith(SCRIPT_EXTENSIONS):
        text = reader(words[0].value) if reader else None
        extension = next(e for e in SCRIPT_EXTENSIONS if program.endswith(e))
        # One level: no reader inside.
        kind = host_action(_classify(_code(text, extension), names, None, project)) if text else None
        return [Judgement(kind, segment, program)] if kind else [Judgement(NONE, segment)]
    if program in ("schtasks", "schtasks.exe") and any(a.lower() == "/create" for a in args):
        target = _option(args, ("/tr",))
        return _target(target, names, reader, segment, SCHEDULED_TASK, project) if target \
            else [Judgement(NONE, segment)]
    if program == "new-scheduledtaskaction" and "register-scheduledtask" in low:
        target = _option(args, ("-execute",))
        if target:
            return _target(target + " " + (_option(args, ("-argument",)) or ""), names, reader, segment,
                           SCHEDULED_TASK, project)
    if program.endswith(".targetpath") and args[:1] == ["="] and len(args) > 1 and "createshortcut" in low:
        extra = _ARGUMENTS.search(whole)
        link = _LINK.search(whole)
        via = base_name(link.group(2)) if link else SHORTCUT
        return _target(args[1] + (" " + extra.group(2) if extra else ""), names, reader, segment, via, project)
    if _loads_uia(program, words, segment, whole):
        return [Judgement(UIA_DUMP, segment)]
    if _writes_record(program, segment, low):
        return [Judgement(READINESS_RECORD, segment)]
    if _writes(program, segment) and _SETTINGS_IN_COMMAND.search(segment):
        return [Judgement(PLUGIN_ENABLEMENT, segment)]
    if program in ("claude", "claude.exe") and len(args) >= 3 and args[0].lower() == "plugin" \
            and args[1].lower() in ("disable", "uninstall", "remove") \
            and any(a.lower() == "deskcheck" or a.lower().startswith("deskcheck@") for a in args[2:]):
        return [Judgement(PLUGIN_ENABLEMENT, segment)]
    return [Judgement(NONE, segment)]


def _normal(text):
    """A path or a command with the record's 8.3 short names written long and `.` and `..` path segments removed, so
    every spelling of the record's path reads the same."""
    for pattern, long_name in _SHORT_NAMES:
        text = pattern.sub(long_name, text)
    text = _DOT.sub("", text)
    while True:
        shorter = _DOTDOT.sub("", text)
        if shorter == text:
            return text
        text = shorter


def _writes(program, segment):
    """A segment whose program writes, copies, moves or deletes (a guard program), or that has a `>` redirection."""
    return program in GUARD_PROGRAMS or ">" in HARMLESS_REDIRECT.sub("", segment)


def _names_record_folder(text):
    """True when `text` names the record's folder itself, or a wildcard in it that matches the record's name (what a
    folder delete or move names)."""
    for match in _RECORD_FOLDER.finditer(text):
        tail = match.group(1)
        if not tail or ("*" in tail or "?" in tail) and fnmatch.fnmatch(RECORD_NAME, tail.lower()):
            return True
    return False


def _writes_record(program, segment, whole_low):
    """A segment that writes, copies, moves or deletes the readiness record: a guard program or a `>` redirection
    naming its path in any spelling, a deleter or mover naming its folder (or a wildcard there that matches its
    name), a .NET file call in a command that names either; or its bare name in a command that names the ProgramData
    folder (`cd` there first)."""
    segment, whole_low = _normal(segment), _normal(whole_low)
    if _DOTNET_WRITE.search(segment):
        return bool(_RECORD_PATH.search(whole_low)) or _names_record_folder(whole_low)
    if not _writes(program, segment):
        return False
    if _RECORD_PATH.search(segment):
        return True
    if program in FOLDER_DELETERS and _names_record_folder(segment):
        return True
    # A whole name: Windows drops a name's trailing dots and spaces, so `fleet-readiness.json.` is the record too
    return re.search(r"(?<![\w.-])" + re.escape(RECORD_NAME) + r"(?!\.*[\w-])", segment.lower()) is not None \
        and bool(_PROGRAMDATA.search(whole_low))


# The host rule's session state (deskcheck_hostrule.STATE_FOLDER in the temp folder, CACHE_FOLDER in the user's cache
# folder) and the markers' spare folder (SPARE_FOLDER), for the file tools only (_judge_file): a Write or Edit whose
# path has one of these names as a path part. A shell command is not read for them: every ask writes both marker copies
# (state.write_marker), so losing one folder loses no Event, and a shell rule that reads a command's targets guesses
# three shells' grammar.
STATE_NAMES = (STATE_NAME, CACHE_FOLDER, SPARE_FOLDER)


def _names_state(path):
    """True when a state name (STATE_NAMES) is a path part of `path` (Windows drops a part's trailing dots and
    spaces), or a part with a wildcard that holds the state folder's name matches one."""
    for part in re.split(r"[\\/]+", path or ""):
        low = part.lower().rstrip(". ")
        if low in STATE_NAMES:
            return True
        if STATE_NAME in low and any(c in low for c in "*?[") and any(fnmatch.fnmatchcase(n, low) for n in STATE_NAMES):
            return True
    return False


def _new_texts(tool_input):
    """A file tool's (old text, new text) pairs: Write's whole content, Edit's strings, MultiEdit's edits."""
    if "content" in tool_input:
        return [(None, tool_input.get("content") or "")]
    if "edits" in tool_input:
        return [(e.get("old_string") or "", e.get("new_string") or "") for e in tool_input.get("edits") or []]
    return [(tool_input.get("old_string") or "", tool_input.get("new_string") or "")]


def _full_path(path):
    """A file tool's path as the record rule compares it: backslashes, lower case, normalised (_normal, normpath)."""
    return ntpath.normpath(_normal(path.replace("/", "\\"))).lower() if path else ""


def _after(current, tool_input):
    """The settings file's text once the file tool has run: Write's content, or the current text with each edit
    applied (the first match, or every one with replace_all); None when an edit cannot be applied."""
    if "content" in tool_input:
        return tool_input.get("content") or ""
    if current is None:
        return None
    edits = tool_input.get("edits") if "edits" in tool_input else [tool_input]
    text = current
    for e in edits or []:
        old, new = e.get("old_string") or "", e.get("new_string") or ""
        if not old or old not in text:
            return None
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


def _settings(text):
    """(the enabled deskcheck@ keys, disableAllHooks on, env.ProgramData) of a settings file's text; None when it is no
    JSON object. A missing file is an empty one."""
    try:
        data = json.loads(text) if text and text.strip() else {}
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    plugins = data.get("enabledPlugins") if isinstance(data.get("enabledPlugins"), dict) else {}
    env = data.get("env") if isinstance(data.get("env"), dict) else {}
    enabled = frozenset(k.lower() for k, v in plugins.items() if v is True and k.lower().startswith("deskcheck@"))
    program_data = next((v for k, v in env.items() if k.lower() == "programdata"), None)
    return enabled, data.get("disableAllHooks") is True, program_data


def _judge_settings(path, tool_input, read_file):
    """A settings file's change: the record moved (env.ProgramData), or the plugin disabled, dropped or all hooks
    turned off. The new text is read for each of these first; then, when the file's text before and after parses, the
    two are compared, which also judges a partial edit."""
    pairs = _new_texts(tool_input)
    if any(_ENV_PROGRAMDATA.search(new) for _, new in pairs):
        return READINESS_RECORD  # Claude Code's env.ProgramData would move the record it reads
    current = read_file(path) if read_file else None
    for old, new in pairs:
        if _DISABLED.search(new) or _HOOKS_OFF.search(new):
            return PLUGIN_ENABLEMENT
        if old is None:  # Write: the whole file; an entry the file has today that the new text drops
            if current and _ENABLED.search(current) and not _ENABLED.search(new):
                return PLUGIN_ENABLEMENT
        elif len(_ENABLED.findall(old)) > len(_ENABLED.findall(new)):
            return PLUGIN_ENABLEMENT
    after_text = _after(current, tool_input)
    if after_text is None:  # an edit that does not apply fails in Claude Code too: nothing changes
        return NONE
    before, after = _settings(current), _settings(after_text)
    if before is None or after is None:
        return NONE
    if after[2] != before[2]:
        return READINESS_RECORD
    if before[0] - after[0] or (after[1] and not before[1]):
        return PLUGIN_ENABLEMENT
    return NONE


def _judge_file(tool_input, read_file, record):
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    norm = _full_path(path)
    if (record and norm == _full_path(record)) or _RECORD_PATH.search(norm) \
            or re.search(r"\\[a-z]\\programdata\\deskcheck\\fleet-readiness\.json$", norm):
        return Judgement(READINESS_RECORD, path)
    if _names_state(norm):
        return Judgement(HOSTRULE_STATE, path)
    if not _SETTINGS.search(path):
        return Judgement(NONE, path)
    return Judgement(_judge_settings(path, tool_input, read_file), path)


def _classify(command, names, reader, project=None):
    command = _expanded(command)
    variables = assignments(command)
    return [j for s in segments(command) for j in judge(s, names, reader, command, variables, project)]


def classify(command, exe=None, process=None, read_script=None, read_project=None):
    """One Judgement per segment of `command` (a nested shell's segments in its place), in order. `read_script` reads
    a script the command runs (path -> text, or None); without one, a script is judged by its name only.
    `read_project` names what `dotnet run` builds (project_name(), path -> name, or None); without one, the project
    is judged by its file or folder name."""
    return _classify(command, app_names(exe, process), read_script, read_project)


def classify_call(tool_name, tool_input, exe=None, process=None, read_script=None, read_file=None, record=None,
                  read_project=None):
    """The judgements of one tool call: a shell call's segments (classify), or a file tool's one judgement of its
    target (the readiness record; a Claude Code settings file whose new text disables the plugin or sets
    env.ProgramData). `read_file` reads a settings file as it is now (path -> text, or None); `record` is the record
    path the hook reads. Any other tool: none."""
    tool_input = tool_input or {}
    if tool_name in SHELL_TOOLS:
        return classify(tool_input.get("command") or "", exe, process, read_script, read_project)
    if tool_name in FILE_TOOLS:
        return [_judge_file(tool_input, read_file, record)]
    return [Judgement(NONE, "")]


def host_action(judgements):
    """The kind of the first host GUI segment, or None when no segment is one."""
    return next((j.kind for j in judgements if j.kind in GUI_KINDS), None)


def protected_write(judgements):
    """The kind of the first protected-write segment, or None when no segment is one."""
    return next((j.kind for j in judgements if j.kind in PROTECTED_KINDS), None)
