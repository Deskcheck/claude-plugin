# Whom a path in the machine folder, %ProgramData%\Deskcheck, may belong to: the one check of the setup scripts
# (SetupCommon.ps1 dot-sources this file) and of the fleet module (Read-GuiFleetMachineFile.ps1), which also asks it
# about the guest credential file, wherever that is (Assert-GuiFleetCredentialFile). The PowerShell
# Gallery's module and the installed Hyper-V probe have no plugin beside them: Build-Release.ps1 and
# Install-GuiFleetHyperVProbeCopy put this file and record-rules.json beside the module there. The runner's own copy,
# in C#, is MachineFileTrust.cs. It defines functions only and needs no other file but record-rules.json.

# The owner of $Path as a SID text, or nothing when it has none. Its own function so tests can stand in for it. Not
# Get-Acl: a Windows PowerShell that inherits PowerShell 7's module path cannot load the module it is in
# (measured), and every path would be refused there.
function Get-PathOwnerSid([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    $security = if ($PSVersionTable.PSEdition -eq 'Core') { [IO.FileSystemAclExtensions]::GetAccessControl($item, 'Owner') }
        else { $item.GetAccessControl('Owner') }
    $owner = $security.GetOwner([Security.Principal.SecurityIdentifier])
    if ($null -ne $owner) { $owner.Value }
}

# %ProgramData% lets every account create a folder or a file there, and the creator owns it, so
# a file another account put in the machine folder would steer the elevated phases (golden-projects.json names folders
# whose prerequisites run as the guest administrator; the machine file moves the golden and the VM store). A machine
# path is trusted when it does not exist, or when its owner is one of record-rules.json's trusted_owners (Administrators,
# SYSTEM) or the account that runs, and it is no reparse point (a junction or a link). The first path that is not, as an
# object; or nothing. Kind: 'owner' (another account's), 'link', 'unreadable' (the path or its owner) or 'no-owner'; Path;
# IsFolder; OwnerSid ('' but for 'owner'); Text, the reason in words. What to do about it depends on the kind, so a
# caller that advises reads Kind, never the words. The account that runs is no entry of that list but added here, as
# the runner does for the machine file (MachineFileTrust.cs, the same list built in): the leases, the license folder and
# a folder made before setup are its own. The session start and the record step's checks ask what that account's agent
# could change, so there it is not trusted. $OwnSid stands for another account than the one that runs: the fleet's
# -Install asks for SYSTEM, the tests for any. The same rule in the runner (MachineFileTrust.cs) and the Journal's hooks
# (pathgate.machine_distrust): tests/fixtures/machine-trust.tsv is its table, run by all three; change them together.
function Get-MachinePathDistrustReason([string[]]$Paths, [string]$OwnSid = '') {
    if (-not $OwnSid) { $OwnSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value }
    $trusted = @((Get-RecordRules).trusted_owners) + $OwnSid
    $reason = { param($Kind, $IsFolder, $Text, $OwnerSid = '')
        [pscustomobject]@{ Kind = $Kind; Path = $path; IsFolder = [bool]$IsFolder; OwnerSid = $OwnerSid; Text = $Text } }
    foreach ($path in $Paths) {
        if (-not $path) { continue }
        $problem = $null
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue -ErrorVariable problem
        if ($null -eq $item) {
            if ($problem -and "$($problem[0].CategoryInfo.Category)" -ne 'ObjectNotFound') { return & $reason 'unreadable' $false "$path cannot be read ($($problem[0].Exception.Message))" }
            continue
        }
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { return & $reason 'link' $item.PSIsContainer "$path is a reparse point (a junction or a link)" }
        try { $sid = Get-PathOwnerSid $path }
        catch { return & $reason 'unreadable' $item.PSIsContainer "the owner of $path cannot be read ($($_.Exception.Message))" }
        if (-not $sid) { return & $reason 'no-owner' $item.PSIsContainer "$path has no owner that can be read" }
        if ($trusted -notcontains $sid) {
            $name = try { (New-Object Security.Principal.SecurityIdentifier $sid).Translate([Security.Principal.NTAccount]).Value } catch { $sid }
            return & $reason 'owner' $item.PSIsContainer "$path is owned by $name" $sid
        }
    }
}

# The reason of Get-MachinePathDistrustReason in words alone, or nothing: what setup reports.
function Get-MachinePathDistrust([string[]]$Paths, [string]$OwnSid = '') {
    $reason = Get-MachinePathDistrustReason $Paths -OwnSid $OwnSid
    if ($reason) { $reason.Text }
}

# record-rules.json: beside this file where both are packed beside the fleet module, else in the setup folder above.
function Get-RecordRulesPath {
    $beside = Join-Path $PSScriptRoot 'record-rules.json'
    if (Test-Path -LiteralPath $beside -PathType Leaf) { $beside } else { Join-Path (Split-Path -Parent $PSScriptRoot) 'record-rules.json' }
}

# record-rules.json, the one source of who owns the machine folder and the record, which owners
# are trusted and who has full control: this file's path check (Get-MachinePathDistrust), folder rules and checks, the
# record step and the host rule's session start all read it; the runner has it built in. A file that is missing, is no
# JSON, or whose owner is no text or lists are no lists of texts (a text alone is no list, as in session_start.py) is
# an error that names it and the remedy: no owner is trusted on a guess. $Path is the tests' seam.
function Get-RecordRules([string]$Path = (Get-RecordRulesPath)) {
    $why = $null
    $rules = $null
    try { $rules = [IO.File]::ReadAllText($Path) | ConvertFrom-Json } catch { $why = $_.Exception.Message }
    if (-not $why) {
        foreach ($key in 'owner', 'trusted_owners', 'full_control', 'read') {
            if ($null -eq $rules -or -not $rules.PSObject.Properties[$key]) { $why = "it has no $key"; break }
            $isList = $rules.$key -is [array]
            $texts = @($rules.$key | Where-Object { $_ -is [string] -and $_.Trim() })
            if ($isList -ne ($key -ne 'owner') -or -not $texts.Count -or $texts.Count -ne @($rules.$key).Count) { $why = "its $key cannot be used"; break }
        }
    }
    if ($why) {
        # Beside this file it is the fleet module's own copy, which the plugin does not renew.
        $fix = if ((Split-Path -Parent $Path) -eq $PSScriptRoot) { 'reinstall the Deskcheck.Fleet module, or for the installed Hyper-V probe run watch-hyperv.ps1 -Install again' }
            else { 'reinstall the Deskcheck plugin' }
        throw "the plugin's rules file $Path is missing or cannot be used: $fix ($why)"
    }
    $rules
}
