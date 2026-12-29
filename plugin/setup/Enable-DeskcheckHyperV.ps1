<#
.SYNOPSIS
  The Hyper-V phase of the VM setup: Hyper-V on, and the developer's account in Hyper-V Administrators. -Mode Show
  says what it would do; -Mode Write does it, elevated. Exit 0 shown or done; 1 refused; 2 usage.

.DESCRIPTION
  -Mode Show (unelevated) reads the fleet state (Get-DeskcheckFleetState.ps1) and prints one JSON object
  (schema deskcheck.hyperv-plan/1):
    {"schema", "status": "done"|"write"|"restart", "steps": [{"name", "does"}], "restart_needed": bool}
  steps: install-hyperv (Hyper-V is off) and hyperv-administrators (this account is not in the group). A
  membership counts from the next sign-in, and installing Hyper-V needs a restart: restart_needed when either
  step is there, or a restart is already pending (status restart).

  -Mode Write -ForUser <DOMAIN\user> -ResultPath <file> -LogPath <file> (elevated, through
  Invoke-DeskcheckElevated.ps1 -Phase hyperv) runs, when Hyper-V is off,
    <clone>\fleet\Deskcheck.Fleet\scripts\install-hyperv.ps1 -VmStore %ProgramData%\Deskcheck\vms -Yes
  and adds -ForUser to Hyper-V Administrators (S-1-5-32-578) when it is not a member. It never restarts the
  machine: the skill says so and the developer restarts. Result (schema deskcheck.phase-hyperv/1):
    {"schema", "hyperv", "group_added": bool, "restart_needed": bool}

  Refused: Hyper-V cannot run here (setup.hyperv_unavailable, details.reason edition, cpu or nested); install-hyperv
  failed (setup.hyperv_failed, details.log); not elevated, or elevated as another account (setup.not_elevated,
  setup.other_admin); no Deskcheck source, neither a clone nor an installed release (setup.no_deskcheck_source). A fleet built by hand is not refused: this
  phase changes no fleet (the golden and lanes phases refuse a foreign one).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Enable-DeskcheckHyperV.ps1 -Mode Show
#>
param(
    # Show or Write.
    [string]$Mode = 'Show',
    # Write: the account the phase works for.
    [string]$ForUser = '',
    # Write: where the result JSON goes.
    [string]$ResultPath = '',
    # Write: the transcript.
    [string]$LogPath = '',
    # The Deskcheck source, a clone or an unpacked release; default: as Find-DeskcheckSource (lib\SetupCommon.ps1) finds it.
    [string]$DeskcheckRoot = '',
    # The project being set up: the clone the plugin comes from is its source only when the project lies inside it;
    # '' = the current folder. Invoke-DeskcheckElevated passes its caller's folder (an elevated process starts elsewhere).
    [string]$ProjectRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$HyperVAdministrators = 'S-1-5-32-578'

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if ($Mode -eq 'Write') {
    if (-not $ForUser -or -not $ResultPath -or -not $LogPath) { Exit-Usage '-Mode Write needs -ForUser, -ResultPath and -LogPath' }
    $script:PhaseResultPath = $ResultPath
    Assert-ElevatedAs $ForUser
    Start-Transcript -LiteralPath $LogPath -Append | Out-Null
    # The first elevated phase makes the machine folder with its own rules; the later phases check them again.
    Initialize-MachineFolder (Get-FleetPathsOrRefuse) $ForUser
}

# A fleet built by hand is no refusal here: Hyper-V and the Hyper-V Administrators group change no fleet, and a named
# lane group beside a hand-built default group needs them too. The golden and lanes phases refuse a foreign fleet.
# Write is elevated: the state it reads must not start the project's runner.
$state = (& (Join-Path $PSScriptRoot 'Get-DeskcheckFleetState.ps1') -NoRunner:($Mode -eq 'Write')) | ConvertFrom-Json
if ($state.hyperv -eq 'unavailable') {
    $reason = if ($state.details.PSObject.Properties['reason']) { $state.details.reason } else { $null }
    Exit-Refused 'setup.hyperv_unavailable' "Hyper-V cannot run on this machine ($reason): the VMs need Windows Pro, Enterprise or Server on a processor with virtualization on" ([ordered]@{ reason = $reason })
}

# Write asks the group itself: this sign-in's token may predate the account's membership. The facts seam's
# group_listed stands in for the group's list (default: the token's answer).
function Test-GroupMember([string]$User) {
    if ($Mode -eq 'Show') { return [bool]$state.hyperv_admin }
    if ($env:DESKCHECK_SETUP_FLEET_FACTS) {
        $facts = [IO.File]::ReadAllText($env:DESKCHECK_SETUP_FLEET_FACTS) | ConvertFrom-Json
        $listed = Get-Property $facts 'group_listed'
        if ($null -eq $listed) { return [bool]$state.hyperv_admin }
        return [bool]$listed
    }
    [bool]@(Get-LocalGroupMember -SID $HyperVAdministrators -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $User }).Count
}

$install = $state.hyperv -eq 'disabled'
$group = -not (Test-GroupMember $ForUser)
$pending = $state.hyperv -eq 'restart_pending'
# A membership counts from the next sign-in: until this sign-in's token holds it, a restart is still needed.
$signIn = -not $state.hyperv_admin
# A step that needs the clone finds it now, so Show refuses before the administrator prompt.
$clone = if ($install) { Find-DeskcheckClone $DeskcheckRoot $ProjectRoot } else { '' }

if ($Mode -eq 'Show') {
    $steps = @()
    if ($install) {
        $steps += [ordered]@{ name = 'install-hyperv'; does = 'install-hyperv.ps1 installs Hyper-V and its tools, VM store %ProgramData%\Deskcheck\vms; a restart follows, yours to start' }
    }
    if ($group) {
        $steps += [ordered]@{ name = 'hyperv-administrators'; does = 'adds this account to Hyper-V Administrators, so the skills manage the VMs without admin; it counts from the next sign-in' }
    }
    $status = if ($steps.Count) { 'write' } elseif ($pending) { 'restart' } else { 'done' }
    $out = [ordered]@{ schema = 'deskcheck.hyperv-plan/1'; status = $status; steps = $steps; restart_needed = [bool]($steps.Count -or $pending) }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 4 -InputObject $out)
    exit 0
}

if ($install) {
    $script = Join-Path $clone 'fleet\Deskcheck.Fleet\scripts\install-hyperv.ps1'
    $global:LASTEXITCODE = 0
    $hyperv = @{ VmStore = (Get-FleetPaths).vm_store; Yes = $true }
    # [fleet] disk_reserve_gb only raises install-hyperv.ps1's 60 GB: the golden built on the store's drive needs
    # its disk chain and the seal's room beside it whatever the lanes keep free, so a lower reserve would let the install
    # pass a drive the golden build stops on hours later (the maintainer's ruling 2026-11-30).
    $reserve = Get-FleetDiskReserveGb (Get-FleetPaths).machine_file
    if ($null -ne $reserve -and $reserve -gt 60) { $hyperv.MinFreeGB = $reserve }
    try { & $script @hyperv }
    catch {
        Exit-Refused 'setup.hyperv_failed' "install-hyperv.ps1 failed: $($_.Exception.Message)" ([ordered]@{ log = $LogPath })
    }
    if ($LASTEXITCODE) {
        Exit-Refused 'setup.hyperv_failed' "install-hyperv.ps1 ended with exit code $LASTEXITCODE; its output is in the log" ([ordered]@{ exit_code = $LASTEXITCODE; log = $LogPath })
    }
}
if ($group) {
    try { Add-LocalGroupMember -SID $HyperVAdministrators -Member $ForUser }
    catch {
        # Get-LocalGroupMember cannot list a group holding an orphaned or Entra ID member, so "not a member" may
        # be wrong: already being one is what this step wants.
        if ($_.FullyQualifiedErrorId -notlike 'MemberExists*') {
            Exit-Refused 'setup.hyperv_failed' "could not add $ForUser to Hyper-V Administrators: $($_.Exception.Message)" ([ordered]@{ log = $LogPath })
        }
        $group = $false
    }
    if ($group) { Write-Output "added $ForUser to Hyper-V Administrators" }
}

$hyperv = if ($install) { 'restart_pending' } else { [string]$state.hyperv }
Write-PhaseResult $ResultPath ([ordered]@{ schema = 'deskcheck.phase-hyperv/1'; hyperv = $hyperv; group_added = $group
        restart_needed = [bool]($install -or $group -or $pending -or $signIn) })
Stop-Transcript | Out-Null
exit 0
