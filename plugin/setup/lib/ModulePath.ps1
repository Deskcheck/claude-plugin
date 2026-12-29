# Which folders of a PSModulePath are PowerShell 7's own, and the path without them. One rule for setup (SetupCommon.ps1
# starts with it), for the fleet (deskcheck-fleet.ps1 and the module itself; Build-Release.ps1 puts this file beside them
# in the PowerShell Gallery's module) and, in Deskcheck's repository, for the gate (build\WindowsPowerShellEnv.ps1) and
# the scripts under apps\ and samples\ that hash a file or read a .psd1. It needs no other file. A Windows PowerShell that
# PowerShell 7 starts through another program inherits its module path and cannot load, or loads without their functions,
# the built-in modules it finds there first: no Get-FileHash, ConvertTo-SecureString, Get-Acl.
#
# Only PowerShell's engine cmdlets (Where-Object, ForEach-Object) and .NET here: a script that starts with this file
# has loaded no cmdlet of Microsoft.PowerShell.Utility or .Security yet, so the 7.0 copies never load. A script called
# by one that has loaded them (deskcheck-fleet.ps1 from a project's wrapper) gets Windows PowerShell's own beside them.

# $Path as one form to compare by: the full path ([IO.Path]::GetFullPath: forward slashes, . and ..), each 8.3 segment
# (one with a ~) as its long name, no trailing separator. A path that is not one (bad characters) comes back as it is.
# The root stays as GetPathRoot gives it (C:\, or \\server\share of a UNC path).
function ConvertTo-ModuleDirKey([string]$Path) {
    try { $full = [IO.Path]::GetFullPath($Path) } catch { return "$Path" }
    if ($full -like '*~*') {
        $cur = [IO.Path]::GetPathRoot($full)
        foreach ($part in @($full.Substring($cur.Length).Split('\') | Where-Object { $_ })) {
            $next = $null
            if ($part -like '*~*') {
                # FindFirstFile matches a short name too and gives the long one.
                try { $hits = @([IO.Directory]::GetDirectories($cur, $part)); if ($hits.Count -eq 1) { $next = $hits[0] } } catch { }
            }
            if (-not $next) { $next = [IO.Path]::Combine($cur, $part) }
            $cur = $next
        }
        $full = $cur
    }
    if ($full.Length -gt 3) { $full = $full.TrimEnd('\') }
    $full
}

# Windows PowerShell's own module folder ($PSHOME\Modules in Windows PowerShell; from PowerShell 7 the system one).
function Get-WindowsPowerShellModuleDir {
    if ("$($PSVersionTable.PSEdition)" -ne 'Core') { return "$PSHOME\Modules" }
    "$env:SystemRoot\System32\WindowsPowerShell\v1.0\Modules"
}

# The folders of $ModulePath (a PSModulePath value) that hold Microsoft.PowerShell.Utility outside Windows PowerShell's
# own (-OwnDir, default Get-WindowsPowerShellModuleDir, compared as ConvertTo-ModuleDirKey's form, case-insensitive, so
# an 8.3, forward-slash or trailing-slash form of it is never named; and any ...\WindowsPowerShell\v1.0\...): PowerShell
# 7's $PSHOME\Modules, wherever it is installed (the Store build lives under WindowsApps). PowerShell 7's other folders
# (<Documents>\PowerShell\Modules, <Program Files>\PowerShell\Modules) hold no built-in module and may hold the only
# Pester: not these. Each folder once, in its first form. -HoldsUtility (tests) answers whether a folder holds a
# Microsoft.PowerShell.Utility folder.
function Get-ForeignCoreModuleDirs {
    param(
        [string]$ModulePath,
        [scriptblock]$HoldsUtility = {
            param($Dir)
            # Not Join-Path or Test-Path (Microsoft.PowerShell.Management), and no throw for a malformed entry.
            try { [IO.Directory]::Exists([IO.Path]::Combine($Dir, 'Microsoft.PowerShell.Utility')) } catch { $false }
        },
        [string]$OwnDir = (Get-WindowsPowerShellModuleDir)
    )
    $own = ConvertTo-ModuleDirKey $OwnDir
    $found = @()
    $keys = @()
    foreach ($dir in @("$ModulePath" -split ';')) {
        if (-not $dir -or $dir -match '[\\/]WindowsPowerShell[\\/]v1\.0([\\/]|$)') { continue }
        $key = ConvertTo-ModuleDirKey $dir
        if ([string]::Equals($key, $own, [StringComparison]::OrdinalIgnoreCase) -or $keys -contains $key) { continue }
        if (& $HoldsUtility $dir) {
            $found += $dir
            $keys += $key
        }
    }
    $found
}

# $ModulePath without the folders of Get-ForeignCoreModuleDirs, every form of each: Path, and Removed, those folders (an
# array, each once). The other folders stay in their order.
function Get-CleanModulePath {
    param(
        [string]$ModulePath,
        [scriptblock]$HoldsUtility = $null,
        [string]$OwnDir = (Get-WindowsPowerShellModuleDir)
    )
    $foreignArgs = @{ ModulePath = $ModulePath; OwnDir = $OwnDir }
    if ($HoldsUtility) { $foreignArgs.HoldsUtility = $HoldsUtility }
    $removed = @(Get-ForeignCoreModuleDirs @foreignArgs)
    $path = "$ModulePath"
    if ($removed.Count) {
        $keys = @($removed | ForEach-Object { ConvertTo-ModuleDirKey $_ })
        $path = @("$ModulePath" -split ';' | Where-Object { -not $_ -or $keys -notcontains (ConvertTo-ModuleDirKey $_) }) -join ';'
    }
    [pscustomobject]@{ Path = $path; Removed = $removed }
}

# Takes those folders off this process's PSModulePath (so also off that of every process it starts) and returns the line
# that names them (a script whose output is data keeps it out: $null = Repair-ModulePath); returns nothing when there is
# none, and in PowerShell 7, whose own folder it is. A module of such a folder that is loaded already is no reason to
# refuse: with the folder gone Windows PowerShell finds its own Get-FileHash beside it (measured). -Edition is for the tests.
function Repair-ModulePath {
    param([string]$Edition = "$($PSVersionTable.PSEdition)")
    if ($Edition -eq 'Core') { return }
    $clean = Get-CleanModulePath $env:PSModulePath
    if (-not $clean.Removed.Count) { return }
    $env:PSModulePath = $clean.Path
    "modulepath: removed PowerShell 7's module folders from this run's PSModulePath: $($clean.Removed -join '; ')"
}
