<#
.SYNOPSIS
  The golden phase of the VM setup: the build VM, the project's provisioning steps in it, and the sealed golden
  image every lane hangs off. -Mode Show says what it would do; -Mode Write does it, elevated. Exit 0 shown or
  done; 1 refused; 2 usage.

.DESCRIPTION
  -Group <g> builds the golden of one lane group (default: the default group, whose names are below): build VM
  DESKCHECK-BUILD-<G>, computer name DCKB-<G>, address from the group's ip_block in [fleet.groups.<g>] (Write records
  the table, golden = '<g>' and the block, before the golden folder and any VM), golden
  %ProgramData%\Deskcheck\golden\<g>\deskcheck-gui-golden.vhd, record golden\<g>\golden-projects.json; step 7 removes
  only the group's lanes DESKCHECK-<G>-NN. A VM wearing the group's names that setup did not make is a foreign fleet.
  The group's table may set storage = '<folder>' (single quotes; an absolute folder on a fixed local drive): the golden
  folder is then <storage>\golden\<g> and the build VM's folder <storage>\vms; a storage it refuses ends the phase
  in setup.bad_storage (exit 1). keep_previous = false removes the old golden's .previous once the new one is sealed.
  Default group: build VM DESKCHECK-GUI-BUILD (kept after the golden is sealed, so a second project or a
  rebuild starts from it), golden %ProgramData%\Deskcheck\golden\deskcheck-gui-golden.vhd. The guest is Windows
  Server from the evaluation VHD. The steps, each skipped when done (the log says skip <step>):
    1 provision-vm    provision-gui-vm.ps1 -SourceVhd -VmStore %ProgramData%\Deskcheck\vms -VmName DESKCHECK-GUI-BUILD
                      -GuestAddress 192.168.230.10
    2 first-boot      before the first start: unattend.xml into the VM's disk (Windows\Panther; EULA accepted, the
                      Administrator password generated, computer name DESKCHECK-BUILD, the host's time zone), the
                      credential kept with
                      Export-Clixml as %ProgramData%\Deskcheck\guest-admin.cred; Start-VM; PowerShell Direct within
                      15 minutes
    3 network         configure-gui-guest-network.ps1 -VmName DESKCHECK-GUI-BUILD -GuestIP 192.168.230.10
    4 prepare-guest   the fleet module copied into the guest (C:\deskcheck-setup), prepare-gui-guest.ps1 -Part
                      Prepare -SkipRunner -AutologonPassword <generated> there; a restart, the console account signs in
    5 project-steps   provision-database-engines.ps1 -Request <every engine the golden's projects and this one name>
                      with the kept passwords (DPAPI %ProgramData%\Deskcheck\golden\database-secrets.clixml; an
                      installed engine is skipped but recorded), then -RewriteMachineFile; then per project each
                      other[].how. With no database server, a comment-only %ProgramData%\Deskcheck\deskcheck.local.toml
                      in the guest when it has none (the guest preflight needs one; a file already there is kept).
                      Last, add-lane-printer.ps1 -Golden, all machine-wide: the printer "Deskcheck XPS"
                      writing %ProgramData%\Deskcheck\print\out.xps and [print] xps_port with set_default = true
                      in the machine file, so a run of a project with [print] folder makes it the signed-in
                      user's default printer
    6 quiet-and-base  the Windows language pack the group's display language needs (-DisplayLanguage, else its
                      display_language; the machine file's [fleet.language_packs.<tag>]: a language pack cab and its
                      LanguageFeatures-Basic cab, each with its SHA-256) copied into the guest and installed with
                      dism /add-package, a restart, the tag then in MUILanguages (Install-GuiFleetGuestLanguagePack; one
                      the guest has is skipped); quiet-gui-guest.ps1 -Patch; take-golden-base.ps1 -GuestRoot C:\deskcheck;
                      the VM shut down
    7 golden-image    -Replace: the lanes removed (a held lease: setup.lane_busy); an old golden moved to
                      <golden>.previous; build-golden.ps1; the project recorded in golden-projects.json; with
                      keep_previous = false, then the .previous removed (a locked one: a warning, delete it by hand)
  Steps 3-6 start the build VM when it is off (it never starts with Windows). Steps 1-4 are recorded in the build
  VM's notes (deskcheck-setup: <steps>[; languages: <tags>]; source: <path>|<length>|<last write UTC>), so a stopped
  phase resumes: the machine is the progress. Step 1 records the VHD it was made from, step 6 the guest's languages
  after its language packs; a re-run with the same -SourceVhd (the same full
  path in any letter case, length and last write time) resumes too, as a run without -SourceVhd does. A build VM with
  no step noted was left half made by provision-gui-vm.ps1: it needs -SourceVhd and is made again (-Replace).
  golden-projects.json (schema deskcheck.golden-projects/2; /1 still reads) is written, empty, before step 1, and a project goes
  into it only when the golden holding it is sealed. Step 7 also records languages: the guest's languages after step 6
  (Win32_OperatingSystem.MUILanguages), which the fleet state compares with the language pack the group's display
  language needs. In the guest, a command's error output is logged as text;
  its exit code decides.

  -DisplayLanguage <tag> (with -Group) is the Windows display language of the group's lanes, read as the lanes phase
  reads it: Write records display_language = '<tag>' in the group's table with golden and ip_block, and the golden is
  built again when its record does not list the language (the fleet state's language_pack difference), so step 6
  installs its pack. Without it the group's recorded display_language counts the same way. Refused on the default group
  (setup.display_language_default_group), when the pack must be installed and has no [fleet.language_packs.<tag>] table
  (setup.display_language_no_pack; asked or recorded, never en-US), and while the group has finished lanes (with
  golden-idle) recorded in another language (setup.display_language_differs), in Show too, before any VM step.

  A second project: steps 5-7 on the kept build VM. A new build VM (a Windows refresh, -SourceVhd while the build
  VM exists, with -Replace: a VHD other than the recorded one, or any VHD for a build VM with none recorded; or the
  build VM gone): every step runs, for every recorded project. The same VHD file resumes, so -Replace cannot
  refresh Windows from it: to start again from the same file, remove the build VM in Hyper-V Manager and its folder
  (<vm store>\<build VM>, which holds its disk) by hand, or use a new download. The same when a
  version asked by this project or a kept one differs from the one the record holds for that engine, or an engine only
  schema-1 projects name is held at another version than the driver's pinned default (rebuild lists them; needs
  source_vhd and -Replace): an installed engine is skipped, so a kept build VM cannot change a version. The same when
  the group's display language needs a pack and the kept build VM's step 6 began to patch it (its patch-started or
  quiet-and-base note, or sealed) and its noted languages lack it: Windows takes a language pack only before its
  cumulative update (rebuild names it, with no engine). Step 5 places
  no installer for an engine the build VM's database-engines.json already holds at the asked version, and the driver
  stops before installing anything when an installed engine's record names another version, or none.
  A schema-1 project shares an engine with one that asks an exact version when that is the version it has (its
  record's, or the pinned default when it is provisioned now); otherwise setup.version_clash. A file database
  (sqlite) has no server: nothing is installed or recorded for it. The record keeps, per project, each server engine's
  version and client, and each other entry's name, version and setup hash (its installers and how); and, for the
  group, engines: every server the build VM's database-engines.json names, so an engine no project names any more is
  still compared. Two projects naming different clients of one server version (the library ignoring case, the
  version on its first three parts, as step 5 checks it): setup.version_clash. A kept database administrator password
  with -- or help, when Firebird installs: replaced before any step (only an install reads it; the Runner and app
  passwords stay). A new build VM is noted every-project until step 7 seals it, so a run stopped before then resumes
  for every recorded project.

  -Mode Show (unelevated) prints (schema deskcheck.golden-plan/2)
    {"schema", "steps": [{"name", "does", "admin"}], "needs": [...], "rebuild": [{"engine", "recorded", "asked"}],
    "versions": [{"engine", "version", "projects", "pinned"}] (pinned: a schema-1 engine, Deskcheck's pinned default;
    its version is the one the record holds, or null),
    "other_commands": [{"name", "how"}]}
  needs: source_vhd (no build VM and no -SourceVhd), database (a project names a database server),
  other_commands (other[].how, shown for the one yes), replace_lanes (lanes exist), replace_build_vm (a refresh).

  -Mode Write -AnsiCodePage -ForUser -ResultPath -LogPath (elevated, Invoke-DeskcheckElevated.ps1 -Phase golden) does
  them and writes (schema deskcheck.phase-golden/1) {"schema", "golden", "projects", "lanes_removed": [...]}.
  Show reads the project's ANSI code page through its runner; Write never starts the runner and takes the page as
  -AnsiCodePage, which Invoke-DeskcheckElevated.ps1 reads before the prompt.

  Refused: setup.foreign_fleet (a fleet built by hand), setup.no_source_vhd, setup.source_not_vhd (a -SourceVhd
  not named .vhd), setup.source_gpt (its disk is GPT: the lanes are Generation 1, MBR only), setup.lanes_exist
  (lanes and no -Replace), setup.build_vm_exists (a -SourceVhd other than the one the build VM was made from, or
  any for a build VM with none recorded, details.recorded_source null: run again without -SourceVhd to resume it,
  unless it has no step noted either - left half made, -Replace only; or a version rebuild: details.rebuild; and no
  -Replace), setup.prerequisites_invalid (a project's file, or a recorded project's gone: details.remedy; a file
  installer missing or not its sha256, checked before the administrator prompt; a second installer for a family
  with no patch switches; a kept project whose file no longer names the version the golden holds for it:
  details.remedy), setup.lane_busy (before any
  step, and again at step 7), setup.no_deskcheck_source (no clone; in Show too when a step would run),
  setup.no_ip_block (a new lane group and the nine address blocks all taken; details.group),
  setup.display_language_default_group, setup.display_language_differs (-DisplayLanguage, above),
  setup.display_language_no_pack (-DisplayLanguage or the recorded display_language, above), setup.language_pack_invalid
  (a [fleet.language_packs.<tag>] table it cannot read, or, when step 6 runs, a cab of the needed pack that is
  not there or not its SHA-256, named; in Show too; details.machine_file), setup.guest_unreachable
  (no PowerShell Direct after 15 minutes; details.log), setup.golden_step_failed (a fleet script or a project
  command failed; details.step, details.log), and the phase contract's setup.not_elevated, setup.other_admin.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File New-DeskcheckGolden.ps1 -Mode Show -ProjectRoot C:\work\my-app -SourceVhd D:\iso\server.vhd
#>
param(
    # Show or Write.
    [string]$Mode = 'Show',
    # The developer's project root.
    [string]$ProjectRoot = '',
    # The Windows Server evaluation VHD. The one the build VM was made from resumes it; another one replaces it.
    [string]$SourceVhd = '',
    # Remove the lanes (and, with another -SourceVhd, the build VM) first.
    [switch]$Replace,
    # Write: the account the phase works for.
    [string]$ForUser = '',
    # Write: where the result JSON goes.
    [string]$ResultPath = '',
    # Write: the transcript.
    [string]$LogPath = '',
    # The Deskcheck source, a clone or an unpacked release; default: as Find-DeskcheckSource (lib\SetupCommon.ps1) finds it.
    [string]$DeskcheckRoot = '',
    # The lane group whose golden this is; '' is the default group.
    [string]$Group = '',
    # The Windows display language of the group's lanes, a language tag (uk-UA): recorded in its table, its pack installed.
    [string]$DisplayLanguage = '',
    # Write: the project's ANSI code page, a number or none, read by Invoke-DeskcheckElevated.ps1 before the prompt.
    [string]$AnsiCodePage = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')
. (Join-Path $PSScriptRoot 'lib\Prerequisites.ps1')

$Steps = @('provision-vm', 'first-boot', 'network', 'prepare-guest', 'project-steps', 'quiet-and-base', 'golden-image')
$VmSteps = @('provision-vm', 'first-boot', 'network', 'prepare-guest')
# Noted beside the steps from step 1 of a new build VM until step 7 seals it: the VM is made for every recorded project.
$EveryProjectNote = 'every-project'
# Step 6's note on the build VM right before the patch: from then on a language pack would go in after the cumulative
# update, also when the step stops before its own note (Get-LanguagePackChanges).
$PatchStartedNote = 'patch-started'
$GuestSetup = 'C:\deskcheck-setup'
# Every installer is placed in this guest folder and checked there (a url one is downloaded, a file one copied).
$GuestInstallers = "$GuestSetup\installers"

# False for a password with -- or HELP (any case) in it: the Firebird installer opens its help, which waits for a
# click, on either anywhere in its command line (Assert-GuiFleetAdminPassword -Firebird).
# The guest keeps the same rule (Assert-GuiFleetAdminPassword -Firebird in the fleet module): change both together.
function Test-GuestPasswordUsable([string]$Plain) { $Plain -notmatch '--|help' }

# A password Windows takes: 20 characters, each class present, and usable by every installer (above).
function New-GuestPassword {
    $sets = @('ABCDEFGHJKLMNPQRSTUVWXYZ', 'abcdefghijkmnopqrstuvwxyz', '23456789', '-_.!#%+=')
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $pick = {
        param([string]$From)
        $b = New-Object byte[] 4
        $rng.GetBytes($b)
        $From[[int]([BitConverter]::ToUInt32($b, 0) % $From.Length)]
    }
    $all = -join $sets
    do {
        $chars = @(foreach ($s in $sets) { & $pick $s })
        while ($chars.Count -lt 20) { $chars += & $pick $all }
        $order = @(0..19 | Sort-Object { $b = New-Object byte[] 4; $rng.GetBytes($b); [BitConverter]::ToUInt32($b, 0) })
        $plain = -join @($order | ForEach-Object { $chars[$_] })
    } while (-not (Test-GuestPasswordUsable $plain))
    ConvertTo-SecureString $plain -AsPlainText -Force
}

function ConvertFrom-Secure([securestring]$Secure) {
    (New-Object Management.Automation.PSCredential('x', $Secure)).GetNetworkCredential().Password
}

# The answer file of the guest's first boot: the out-of-box pages answered, the Administrator password (the only
# place it is written, XML-escaped), the computer name.
# SystemLocale is the culture of the projects' ANSI code page (Get-GoldenSystemLocale); the user, input and UI
# languages stay en-US (the group's regional_format is a separate setting). TimeZone is the host's (Get-GoldenTimeZone):
# without it the guest kept the evaluation's Pacific time and its logs read hours off the host's; '' leaves
# the element out.
function New-UnattendXml([securestring]$Password, [string]$ComputerName, [string]$SystemLocale = 'en-US', [string]$TimeZone = '') {
    $pw = [Security.SecurityElement]::Escape((ConvertFrom-Secure $Password))
    $systemLocale = [Security.SecurityElement]::Escape($SystemLocale)
    $zoneLine = if ($TimeZone) { "`r`n      <TimeZone>$([Security.SecurityElement]::Escape($TimeZone))</TimeZone>" } else { '' }
    $name = [Security.SecurityElement]::Escape($ComputerName)
    $component = 'processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS"'
    @"
<?xml version="1.0" encoding="utf-8"?>
<unattend xmlns="urn:schemas-microsoft-com:unattend">
  <settings pass="specialize">
    <component name="Microsoft-Windows-Shell-Setup" $component>
      <ComputerName>$name</ComputerName>
    </component>
  </settings>
  <settings pass="oobeSystem">
    <component name="Microsoft-Windows-International-Core" $component>
      <InputLocale>en-US</InputLocale>
      <SystemLocale>$systemLocale</SystemLocale>
      <UILanguage>en-US</UILanguage>
      <UserLocale>en-US</UserLocale>
    </component>
    <component name="Microsoft-Windows-Shell-Setup" $component>
      <OOBE>
        <HideEULAPage>true</HideEULAPage>
        <SkipMachineOOBE>true</SkipMachineOOBE>
        <SkipUserOOBE>true</SkipUserOOBE>
      </OOBE>$zoneLine
      <UserAccounts>
        <AdministratorPassword>
          <Value>$pw</Value>
          <PlainText>true</PlainText>
        </AdministratorPassword>
      </UserAccounts>
    </component>
  </settings>
</unattend>
"@
}

# The database servers' passwords, one set per machine: generated and kept (DPAPI, this account) the first time,
# read back for every later project, so each engine keeps the logins it was installed with.
function Get-DatabaseSecrets([string]$Path) {
    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        $kept = Import-Clixml -LiteralPath $Path
        return [pscustomobject]@{ AdminPassword = $kept.AdminPassword; RunnerPassword = $kept.RunnerPassword; AppPassword = $kept.AppPassword }
    }
    $secrets = [pscustomobject]@{ AdminPassword = New-GuestPassword; RunnerPassword = New-GuestPassword; AppPassword = New-GuestPassword }
    $dir = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $secrets | Export-Clixml -LiteralPath $Path
    $secrets
}

# The arguments that run one other[].how command in powershell.exe as written. -EncodedCommand (UTF-16LE in
# base64): Windows PowerShell 5.1 drops the escaping of a " inside an argument it hands a native program.
function Get-GuestCommandArguments([string]$Command) {
    @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($Command)))
}

# Runs in the guest: a program, its output and error lines handed back as text, its exit code last. Over
# PowerShell Direct an error line (git's progress, an installer's warning) would otherwise end the caller's step.
$GuestRun = {
    param([string]$Exe, [string[]]$Arguments)
    $global:LASTEXITCODE = 0
    & $Exe @Arguments 2>&1 | ForEach-Object { "$_" }
    $LASTEXITCODE
}

# A named group's table in the machine file: golden = '<g>' and the address block, each only when missing. The build
# VM takes its address from the block, and the state script reads a group's build VM without its table as foreign,
# so this is written before the golden folder and before any VM step. -DisplayLanguage (the phase's, canonical) is
# written as display_language when the table holds another or none: the lanes phase clones the group's lanes in it.
function Initialize-GroupTable($GroupPaths, [int]$Block, [string]$DisplayLanguage = '') {
    $text = if (Test-Path -LiteralPath $GroupPaths.machine_file -PathType Leaf) { [IO.File]::ReadAllText($GroupPaths.machine_file) } else { '' }
    $have = Get-FleetGroupTable $text $GroupPaths.group
    $values = [ordered]@{}
    if (-not $have.Contains('golden')) { $values['golden'] = $GroupPaths.group }
    if ($null -eq (Get-FleetGroupBlock $text $GroupPaths.group)) { $values['ip_block'] = $Block }
    if ($DisplayLanguage -and (Get-TableDisplayLanguage $have) -ne $DisplayLanguage) { $values['display_language'] = $DisplayLanguage }
    if (-not $values.Count) { return }
    if (-not (Test-Path -LiteralPath $GroupPaths.machine_dir)) { New-Item -ItemType Directory -Force -Path $GroupPaths.machine_dir | Out-Null }
    [IO.File]::WriteAllText($GroupPaths.machine_file, (Set-FleetTable $text $values $GroupPaths.group), (New-Object Text.UTF8Encoding($false)))
}

# Where an installer lives in the guest: <first 12 hex of its SHA-256 in lower case>-<the file's own name>, the name
# prerequisites.json's leaf check read (Get-PrereqInstallerLeaf: a url's path unescaped).
function Get-GuestInstallerName($Installer) {
    $leaf = [regex]::Replace((Get-PrereqInstallerLeaf $Installer), '[^A-Za-z0-9._+-]', '_')
    if (-not $leaf) { $leaf = 'installer' }
    $sha = ([string](Get-PrereqProp $Installer 'sha256')).ToLowerInvariant()
    '{0}-{1}' -f $sha.Substring(0, [Math]::Min(12, $sha.Length)), $leaf
}

# A file installer's full path on the host ($null for a url one, or a name Windows cannot read as a path).
function Get-HostInstallerPath([string]$Root, $File) {
    if ($null -eq $File) { return $null }
    try { [IO.Path]::GetFullPath([IO.Path]::Combine($Root.TrimEnd('\') + '\', [string]$File)) } catch { $null }
}

# The installers of one entry as the golden handles them: where from, the hash, the name and path in the guest.
function Get-EntryInstallers($Entry, [string]$Root) {
    $out = @()
    foreach ($i in @(Get-PrereqProp $Entry 'installers')) {
        $name = Get-GuestInstallerName $i
        $file = Get-PrereqProp $i 'file'
        $out += [pscustomobject]@{ root = $Root; url = (Get-PrereqProp $i 'url'); file = $file; sha256 = [string](Get-PrereqProp $i 'sha256')
            name = $name; guest_path = "$GuestInstallers\$name"; host_path = (Get-HostInstallerPath $Root $file) }
    }
    $out
}

# The versions the build VM's database-engines.json holds (the guest record provision writes, read at step 5), by
# engine: {engine: [version, ...]}. Blank text is a guest with no record. Read with the fleet module's reader.
function Get-GuestEngineVersions([string]$Text) {
    $by = @{}
    if ([string]::IsNullOrWhiteSpace($Text)) { return $by }
    foreach ($e in @(Read-GuiFleetDatabaseEnginesRecord -Text $Text)) {
        $name = [string]$e['name']
        if (-not $by.ContainsKey($name)) { $by[$name] = @() }
        $by[$name] += ([string]$e['version']).Trim()
    }
    $by
}

# What the golden keeps of one project in golden-projects.json (/2): the exact versions it holds. A schema-2 engine
# keeps the version it asked, which the guest record must hold; a schema-1 file's engine keeps the pinned version
# the guest installed (the version is known once installed, so upgrading the file to that exact version is no
# change). A guest record without the engine, or with another version, throws: a record never names a version that
# is not installed. A project with no database keeps an empty list.
function New-GoldenProjectRecord([string]$Root, [string]$GuestEnginesText = '', $AnsiCodePage = $null, [switch]$NoCodePage) {
    $pre = Read-AppPrerequisites $Root
    $guest = Get-GuestEngineVersions $GuestEnginesText
    $versions = @()
    $other = @()
    if ($pre.schema -in 1, 2) {
        foreach ($d in @($pre.databases)) {
            $engine = [string](Get-PrereqProp $d 'engine')
            # A file database (sqlite) and an embedded one have no server in the golden.
            if ($PrereqServerEngines -notcontains $engine -or (Test-PrereqEmbedded $d)) { continue }
            $held = @(if ($guest.ContainsKey($engine)) { $guest[$engine] | Select-Object -Unique })
            $holds = if ($held.Count) { "$engine $($held -join ', ')" } else { "no $engine" }
            if ($pre.schema -eq 2) {
                $asked = ([string](Get-PrereqProp $d 'version')).Trim()
                if (-not $asked) { continue }
                if (-not @($held | Where-Object { [string]::Equals($_, $asked, [StringComparison]::Ordinal) }).Count) {
                    throw "the build VM's database-engines.json holds $holds, not the $engine $asked that $Root asks: the golden would record a version it does not hold"
                }
                # The client too: the fleet state compares it (a changed client runs step 5's check again).
                $client = Get-PrereqProp $d 'client'
                if ($null -ne $client) { $client = [ordered]@{ library = ([string](Get-PrereqProp $client 'library')).Trim(); version = ([string](Get-PrereqProp $client 'version')).Trim() } }
                $versions += [ordered]@{ engine = $engine; version = $asked; client = $client }
            }
            else {
                if ($held.Count -ne 1) {
                    throw "the build VM's database-engines.json holds $holds, not one pinned $engine for $Root (schema 1): the golden cannot record the version it installed"
                }
                $versions += [ordered]@{ engine = $engine; version = $held[0]; client = $null }
            }
        }
    }
    foreach ($o in @($pre.other)) {
        $v = Get-PrereqProp $o 'version'
        # setup: the hash of its installers and how, so the fleet state sees a changed command or installer.
        $other += [ordered]@{ name = [string](Get-PrereqProp $o 'name'); version = $(if ($null -ne $v) { ([string]$v).Trim() } else { $null })
            setup = (Get-PrereqSetupHash $o) }
    }
    $record = [ordered]@{ root = $Root; prerequisites_hash = (Get-PrerequisitesHash $Root); versions = $versions; other = $other
        ansi_code_page = $AnsiCodePage }
    # A project whose code page this run did not learn keeps a record without the key.
    if ($NoCodePage) { $record.Remove('ansi_code_page') }
    $record
}

# Step 7's record of one planned project: -ProjectRoot's page as the launcher read it (-AnsiCodePage); another
# project's page as its record holds it (its runner is never started). Another project whose record has no
# key (or that has no record) stays without the key: "unknown, with a warning" never becomes "known: none" by a seal,
# so the warning keeps asking for a golden run from that project, which records its real page.
function New-SealedProjectRecord([string]$Root, [string]$GuestEnginesText, $Records, [string]$ThisRoot) {
    $key = $Root.TrimEnd('\')
    if ([string]::Equals($key, $ThisRoot.TrimEnd('\'), [StringComparison]::OrdinalIgnoreCase)) {
        return New-GoldenProjectRecord $Root $GuestEnginesText (Get-ProjectAnsiCodePage $Root)
    }
    $mine = @(@($Records) | Where-Object { $null -ne $_ -and [string]::Equals(([string]$_.root).TrimEnd('\'), $key, [StringComparison]::OrdinalIgnoreCase) })
    if ($mine.Count -and $mine[0].PSObject.Properties['ansi_code_page']) {
        $value = $mine[0].ansi_code_page
        return New-GoldenProjectRecord $Root $GuestEnginesText $(if ($null -ne $value) { [int]$value } else { $null })
    }
    New-GoldenProjectRecord $Root $GuestEnginesText -NoCodePage
}

# The ANSI code page a project's application needs ([app] ansi_code_page), as the runner resolves it
# (deskcheck config --resolved --json: app.ansiCodePage), or $null for a project that sets none (a readable result
# without the key). A runner that is missing, exits non-zero or prints no JSON is a refusal, not "none": the golden
# would be built for en-US and every run refused afterwards. The machine's facts file may name the pages
# (ansi_code_pages: {root: code page}) in place of the runner; DESKCHECK_SETUP_RUNNER_EXE names another runner (tests).
#
# Only -ProjectRoot (the project this run sets up) is read through its runner with those refusals, in Show. Every
# other project's page is its golden record's ansi_code_page alone: the golden never depends on another
# project's live state, so that project's runner is never started (its checkout, built or broken, is not this run's to
# read or fix). -Mode Write is elevated and starts no runner at all: -ProjectRoot's page is its -AnsiCodePage
# ($GivenPage). A record that holds the key is believed (null too); a record without the key (one written before the
# key existed, on a golden built for en-US) is none, which is en-US, with one warning on stderr naming the project.
# Read once per root.
$script:CodePageMemo = @{}
function Get-ProjectAnsiCodePage([string]$Root) {
    $key = $Root.TrimEnd('\')
    if ($script:CodePageMemo.ContainsKey($key.ToLowerInvariant())) { return $script:CodePageMemo[$key.ToLowerInvariant()] }
    $facts = Get-Variable -Name Facts -Scope Script -ValueOnly -ErrorAction SilentlyContinue
    $this = $true
    $thisRoot = Get-Variable -Name ProjectRoot -Scope Script -ValueOnly -ErrorAction SilentlyContinue
    if ($thisRoot) { $this = [string]::Equals(([string]$thisRoot).TrimEnd('\'), $key, [StringComparison]::OrdinalIgnoreCase) }
    $page = $null
    $given = Get-Variable -Name GivenPage -Scope Script -ValueOnly -ErrorAction SilentlyContinue
    if ($this -and $given) { $page = $given.code_page }
    elseif ($this) {
        $read = Read-ProjectAnsiCodePage $key $facts
        if ($read.status -ne 'ok') { Exit-AnsiCodePageUnread $key $read }
        $page = $read.code_page
    }
    else {
        $record = @(Get-RecordedProjects | Where-Object { [string]::Equals(([string]$_.root).TrimEnd('\'), $key, [StringComparison]::OrdinalIgnoreCase) })
        if ($record.Count -and $record[0].PSObject.Properties['ansi_code_page']) {
            $value = $record[0].ansi_code_page
            $page = $(if ($null -ne $value) { [int]$value } else { $null })
        }
        else {
            [Console]::Error.WriteLine("warning: the ANSI code page of $key is taken as none (en-US): its golden record does not name one, and another project's runner is never started; its record gets the page when the golden is next built from $key (a run from there that changes nothing records nothing)")
        }
    }
    $script:CodePageMemo[$key.ToLowerInvariant()] = $page
    $page
}

# The code pages the golden's projects ask for, the planned ones as Get-ProjectAnsiCodePage reads them and the kept
# ones from their record: [{project, code_page}].
function Get-GoldenCodePages($Plan) {
    $planned = @($Plan.Projects | ForEach-Object { ([string]$_).TrimEnd('\') })
    $out = @()
    foreach ($root in $planned) {
        $page = Get-ProjectAnsiCodePage $root
        if ($null -ne $page) { $out += [pscustomobject]@{ project = $root; code_page = [int]$page } }
    }
    foreach ($r in Get-RecordedProjects) {
        $root = ([string]$r.root).TrimEnd('\')
        $page = Get-Property $r 'ansi_code_page'
        if ($planned -notcontains $root -and $null -ne $page) { $out += [pscustomobject]@{ project = $root; code_page = [int]$page } }
    }
    $out
}

# The system locale change a kept build VM cannot make: the locale is set by the unattend when the build VM
# is made, so a project whose code page now needs another system locale than the one the golden holds (the one page
# the group's records name; none: en-US), or a new project that asks another one, needs a fresh build VM like a
# version change. The comparison
# is Compare-GoldenCodePage (held page from all the group's records, this project's page as Show read it or -AnsiCodePage gives it, the others' from
# their records), the fleet state's too. [{kind, engine, recorded, asked, reason}] (engine $null), or @()
# when the locale stays, or when the pages clash or have no culture (Assert-GoldenVersions refuses those).
function Get-CodePageChanges {
    $fit = Compare-GoldenCodePage @(Get-RecordedProjects) $ProjectRoot (Get-ProjectAnsiCodePage $ProjectRoot)
    if ($fit.same -or -not $fit.held_known -or $fit.clash -or $fit.unknown) { return @() }
    $asked = @($fit.asked)
    $recorded = Get-CodePageLocale $fit.held
    $locale = Get-CodePageLocale $fit.asked_page
    $who = if ($asked.Count) { ($asked | ForEach-Object { "$($_.project) asks ANSI code page $($_.code_page)" }) -join ', ' } else { 'no project asks an ANSI code page any more' }
    @([pscustomobject]@{ kind = 'code_page'; engine = $null; recorded = $recorded; asked = $locale
            reason = "the guest's system locale is $recorded and is set only when the build VM is made; $who, which needs $locale" })
}

# The languages the kept build VM holds: another fact than what the golden's record lists (the fleet state's
# language.in_golden). They are the ones step 6 noted on it, read from the guest. With none noted (an older
# setup made it) a sealed build VM holds what its golden's record lists; one made since the last seal is not the one the
# record describes, so nothing is known of it: @().
function Get-BuildVmHeldLanguages {
    $noted = @(Get-BuildVmLanguages)
    if ($noted.Count) { return $noted }
    if (@(Get-BuildVmSteps) -contains $EveryProjectNote) { return @() }
    @(Get-StateGoldenLanguages $State)
}

# The language pack a kept build VM cannot take: Windows takes a language pack only before its cumulative update, and
# step 6 installs the needed pack (-Needed: its language, '' for none), then patches the guest. A build VM whose patch
# has begun (its patch-started or quiet-and-base note, or one sealed into a golden: no every-project note, as step 7 runs after 6)
# would get the pack after the update; so when it does not hold the needed pack's language it is replaced by a fresh
# one, as a system locale change does (Get-CodePageChanges). What the build VM itself holds decides, not the golden's
# record: there may be no golden yet (step 7 failed), or a record of another build VM. One that holds it is no
# change: a run stopped after step 6 resumes. [{kind, engine, recorded, asked, reason}] (engine $null), or @() when no
# pack is needed or the patch has not begun.
function Get-LanguagePackChanges([string]$Needed) {
    if (-not $Needed) { return @() }
    $done = @(Get-BuildVmSteps)
    if ($done -notcontains 'quiet-and-base' -and $done -notcontains $PatchStartedNote -and $done -contains $EveryProjectNote) { return @() }
    $languages = @(Get-BuildVmHeldLanguages)
    if ($languages -contains $Needed) { return @() }
    $held = if ($languages.Count) { $languages -join ', ' } else { 'no language noted' }
    $holds = if ($languages.Count) { "holds $held" } else { 'has no language noted' }
    @([pscustomobject]@{ kind = 'language_pack'; engine = $null; recorded = $held; asked = $Needed
            reason = "the build VM may be patched already (step 6 ran on it, or its patch began) and $holds; the language pack $Needed goes in only before the cumulative update, so on a fresh build VM" })
}

# A kept project's record as step 7 writes it again: what its record holds, ansi_code_page included; a /1
# record has no versions, other or code page, and they stay unknown.
function ConvertTo-KeptProjectRecord($Recorded) {
    $record = [ordered]@{ root = [string]$Recorded.root; prerequisites_hash = [string]$Recorded.prerequisites_hash }
    foreach ($key in 'versions', 'other') {
        if ($Recorded.PSObject.Properties[$key]) { $record[$key] = @($Recorded.$key | Where-Object { $null -ne $_ }) }
    }
    if ($Recorded.PSObject.Properties['ansi_code_page']) {
        $record['ansi_code_page'] = $(if ($null -ne $Recorded.ansi_code_page) { [int]$Recorded.ansi_code_page } else { $null })
    }
    $record
}

# The guest's system locale: the culture of the one code page the projects ask for, en-US when none does.
function Get-GoldenSystemLocale($Plan) {
    $pages = @(Get-GoldenCodePages $Plan | ForEach-Object { $_.code_page } | Select-Object -Unique)
    if (-not $pages.Count) { return 'en-US' }
    Get-CodePageCulture $pages[0]
}

# The guest's time zone: the host's Windows time zone id (the unattend's TimeZone takes the same ids), so the guest's
# logs and screens read the host's clock.
function Get-GoldenTimeZone { (Get-TimeZone).Id }

# golden-projects.json (/2) as step 7 writes it: the projects' records, and engines - every server the build VM's
# database-engines.json names ({engine, version}, in its order; '' text is none). A project may drop an engine the
# build VM still holds, so the plan reads what is installed from engines, not only from the projects.
# Step 7's seal: the old golden moves to .previous before the build, so a build or record that fails leaves it
# there; only after the new golden is built AND its record written does keep_previous = false remove the copy - also
# one an earlier failed build left (a retry then finds no golden to move). A copy that cannot be removed (locked) is a
# warning to delete it by hand, not a failed step: the new golden and its record are already in place. Its path goes
# into $Result.previous_left, so the phase result says it, not only the phase log; $null there when
# nothing was left, so the key is always set (the reader runs under StrictMode).
function Invoke-GoldenSeal($Paths, [scriptblock]$Build, [scriptblock]$WriteRecord, [hashtable]$Result = @{}) {
    $Result.previous_left = $null
    $previous = "$($Paths.golden).previous"
    if (Test-Path -LiteralPath $Paths.golden) {
        if (Test-Path -LiteralPath $previous) { Remove-Item -LiteralPath $previous -Force }
        Move-Item -LiteralPath $Paths.golden -Destination $previous
        Write-Output ('[{0}] golden-image: the old golden kept as {1}' -f (Get-Date -Format 'HH:mm:ss'), $previous)
    }
    & $Build
    & $WriteRecord
    if (-not $Paths.keep_previous -and (Test-Path -LiteralPath $previous)) {
        try {
            Remove-Item -LiteralPath $previous -Force -ErrorAction Stop
            Write-Output ('[{0}] golden-image: the old golden removed (keep_previous = false)' -f (Get-Date -Format 'HH:mm:ss'))
        } catch {
            Write-Output ('[{0}] golden-image: WARNING: the old golden could not be removed ({1}); delete {2} by hand' -f (Get-Date -Format 'HH:mm:ss'), $_.Exception.Message, $previous)
            $Result.previous_left = $previous
        }
    }
}

# languages: the guest's languages step 6 read back ($Languages; no key when $null, as in a file written before it).
function New-GoldenProjectsFile($Projects, [string]$GuestEnginesText, [string[]]$GuiUserAdministrators = @(), $Languages = $null) {
    $engines = @(if (-not [string]::IsNullOrWhiteSpace($GuestEnginesText)) {
            Read-GuiFleetDatabaseEnginesRecord -Text $GuestEnginesText | ForEach-Object { [ordered]@{ engine = [string]$_['name']; version = ([string]$_['version']).Trim() } }
        })
    # gui_user_administrators: the projects that made the console account an administrator; an older file has none.
    $file = [ordered]@{ schema = 'deskcheck.golden-projects/2'; engines = $engines; projects = @($Projects)
        gui_user_administrators = @($GuiUserAdministrators) }
    if ($null -ne $Languages) { $file.languages = @($Languages | Where-Object { $_ } | ForEach-Object { [string]$_ }) }
    $file
}

# One entry per server engine the golden holds, in the driver's order, from the version entries of all its projects
# ({project, engine, version, pinned, installers, client}). An engine with a versioned entry takes that entry's
# version, installers and client (Assert-GoldenVersions lets one server version have one client); an engine whose
# entries are all schema-1 projects is pinned.
function Get-RequestEngines($Entries) {
    $by = [ordered]@{}
    foreach ($e in @($Entries | Where-Object { $null -ne $_ })) {
        if (-not $by.Contains($e.engine)) { $by[$e.engine] = [pscustomobject]@{ engine = $e.engine; pinned = $true; version = ''; installers = @(); client = $null } }
        $r = $by[$e.engine]
        if ($e.pinned) { continue }
        if ($r.pinned) { $r.pinned = $false; $r.version = [string]$e.version; $r.installers = @($e.installers) }
        if ($null -eq $r.client -and $null -ne $e.client) { $r.client = $e.client }
    }
    @($PrereqServerEngines | Where-Object { $by.Contains($_) } | ForEach-Object { $by[$_] })
}

# The -Request file for provision-database-engines.ps1 (no password in it): a versioned engine with its version,
# client and installers (`file` is the name in the guest's installers folder), a pinned one as {engine, pinned}.
function ConvertTo-ProvisionRequest($Engines) {
    [ordered]@{ engines = @(@($Engines) | ForEach-Object {
                if ($_.pinned) { [ordered]@{ engine = $_.engine; pinned = $true } }
                else {
                    $client = $null
                    if ($null -ne $_.client) { $client = [ordered]@{ library = [string](Get-PrereqProp $_.client 'library'); version = [string](Get-PrereqProp $_.client 'version') } }
                    [ordered]@{ engine = $_.engine; version = $_.version; client = $client
                        installers = @(@($_.installers) | ForEach-Object { [ordered]@{ file = $_.name; sha256 = $_.sha256 } }) }
                }
            }) }
}

# The host half of the check of a `file` installer, before it is copied to the guest: a real file inside the project
# whose SHA-256 is the one its prerequisites.json names (compared case-insensitively). Throws when not.
function Assert-HostInstaller($Installer) {
    $i = $Installer
    if (-not (Test-PrereqFileInside ([string]$i.file) $i.root) -or -not $i.host_path) {
        throw "the installer file '$($i.file)' of $($i.root) is not inside the project"
    }
    if (-not (Test-Path -LiteralPath $i.host_path -PathType Leaf)) {
        throw "the installer file '$($i.file)' of $($i.root) is missing: there is no file $($i.host_path)"
    }
    $hash = (Get-FileHash -LiteralPath $i.host_path -Algorithm SHA256).Hash
    if ($hash -ne ([string]$i.sha256).ToUpperInvariant()) {
        throw "the installer file '$($i.file)' of $($i.root) has SHA-256 $hash, not the $($i.sha256) its prerequisites.json names: nothing was installed"
    }
}

# The guest half, run IN THE GUEST (Send-Installers hands this function's body to PowerShell Direct, so it calls
# nothing of this script): each job {name, url, sha256} is downloaded into <Dir> when it has a url, then its SHA-256
# is checked; a mismatch removes the file. Throws at the first problem; returns a "verified <name>" line per job.
function Confirm-GuestInstallers {
    param([string]$Dir, $Jobs)
    # Windows PowerShell 5.1 redraws Invoke-WebRequest's progress bar for every block it reads, which slows a large
    # download many times over; this function's scope only.
    $ProgressPreference = 'SilentlyContinue'
    foreach ($j in @($Jobs)) {
        $path = Join-Path $Dir $j.name
        if ($j.url) {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            # The error names the file, not the url: its query may hold a signed token, and this goes into the log.
            try { Invoke-WebRequest -Uri $j.url -OutFile $path -UseBasicParsing -ErrorAction Stop }
            catch { throw "the installer $($j.name) could not be downloaded: $($_.Exception.Message)" }
        }
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "the installer $($j.name) is not in the guest" }
        $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
        if ($hash -ne ([string]$j.sha256).ToUpperInvariant()) {
            Remove-Item -LiteralPath $path -Force
            throw "the installer $($j.name) has SHA-256 $hash, not $($j.sha256): removed, nothing was installed"
        }
        "verified $($j.name)"
    }
}

# An other[].how command with the verified installers' guest paths in front: how reads $Installer (the first) or
# $Installers (all, in order).
function Get-OtherCommandText([string]$Command, [string[]]$GuestPaths) {
    $paths = @($GuestPaths | Where-Object { $_ })
    if (-not $paths.Count) { return $Command }
    $list = ($paths | ForEach-Object { ConvertTo-Literal $_ }) -join ', '
    "`$Installers = @($list); `$Installer = `$Installers[0]; $Command"
}

# The version each server engine gets as Deskcheck's pinned default (a schema-1 project's), read from the $Pinned table
# of provision-database-engines.ps1 through the parser: {engine: version}. The driver needs elevation, so it is never run.
function Get-PinnedEngineVersions([string]$DriverPath) {
    $ast = [Management.Automation.Language.Parser]::ParseFile($DriverPath, [ref]$null, [ref]$null)
    $assign = $ast.Find({ param($n) $n -is [Management.Automation.Language.AssignmentStatementAst] -and $n.Left.Extent.Text -eq '$Pinned' }, $true)
    if (-not $assign) { throw "$DriverPath has no `$Pinned table" }
    $table = $assign.Right.Expression
    if ($table -is [Management.Automation.Language.ConvertExpressionAst]) { $table = $table.Child }
    $out = @{}
    foreach ($entry in $table.KeyValuePairs) {
        $name = $entry.Item1.Extent.Text.Trim("'")
        if ($PrereqServerEngines -notcontains $name) { continue }
        foreach ($pair in $entry.Item2.PipelineElements[0].Expression.KeyValuePairs) {
            if ($pair.Item1.Extent.Text -eq 'Version') { $out[$name] = $pair.Item2.Extent.Text.Trim("'") }
        }
    }
    $out
}

# The installers step 5 places in the guest: those of each versioned engine of the request, except an engine the build
# VM's database-engines.json already holds at the asked version (its service is kept, so nothing would run them, and a
# vendor url that went away must not fail the golden). <GuestEnginesText> '' is a guest with no record.
function Select-InstallersToSend($Request, [string]$GuestEnginesText) {
    $held = Get-GuestEngineVersions $GuestEnginesText
    foreach ($e in @($Request | Where-Object { $null -ne $_ -and -not $_.pinned })) {
        if ($held.ContainsKey($e.engine) -and @($held[$e.engine] | Where-Object { [string]::Equals($_, ([string]$e.version).Trim(), [StringComparison]::Ordinal) }).Count) { continue }
        @($e.installers | Where-Object { $null -ne $_ })
    }
}

# Why the kept database administrator password (<Path>, Get-DatabaseSecrets' file) cannot install Firebird, or $null:
# none kept yet (a new one is made usable), or one without -- or help. Older setups kept passwords made before the
# rule, and the guest refuses such a one only at step 5 (Assert-GuiFleetAdminPassword -Firebird).
function Get-KeptPasswordProblem([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    if (Test-GuestPasswordUsable (ConvertFrom-Secure (Import-Clixml -LiteralPath $Path).AdminPassword)) { return $null }
    "the database administrator password kept in $Path holds -- or help, which the Firebird installer takes for a request for its help (a silent install then waits for ever)"
}

# Replaces a kept administrator password that Get-KeptPasswordProblem names with a new one, in place, and says so;
# $null when there is nothing to replace. The Runner and app passwords are kept as they are.
function Repair-KeptAdminPassword([string]$Path) {
    if (-not (Get-KeptPasswordProblem $Path)) { return $null }
    $kept = Import-Clixml -LiteralPath $Path
    [pscustomobject]@{ AdminPassword = New-GuestPassword; RunnerPassword = (Get-Property $kept 'RunnerPassword'); AppPassword = (Get-Property $kept 'AppPassword') } |
        Export-Clixml -LiteralPath $Path
    "a new administrator password for the database servers is kept in ${Path}: the old one holds -- or help, which the Firebird installer takes for a request for its help (the servers installed with it never need it again; the Runner and app passwords stay)"
}

# The build VM's notes: 'deskcheck-setup: <steps>[; languages: <tags>]; source: <path>|<length>|<last write UTC, o>'.
# Step 1 records the VHD it was made from; step 6 the guest's languages after its language packs (a pack it holds is
# no reason for a fresh build VM: Get-LanguagePackChanges). A build VM an older setup made has the steps only.
function Format-BuildVmNotes([string[]]$Steps, $Source, [string[]]$Languages = @()) {
    $notes = 'deskcheck-setup: ' + (@($Steps | Where-Object { $_ }) -join ',')
    $tags = @($Languages | Where-Object { $_ })
    if ($tags.Count) { $notes += '; languages: ' + ($tags -join ',') }
    if ($Source) { $notes += "; source: $($Source.Path)|$($Source.Length)|$($Source.LastWriteUtc)" }
    $notes
}
function Read-BuildVmNotesSteps([string]$Notes) {
    if ($Notes -match 'deskcheck-setup:\s*([a-z,\-]*)') { return @($Matches[1] -split ',' | Where-Object { $_ }) }
    @()
}
function Read-BuildVmNotesLanguages([string]$Notes) {
    if ($Notes -match '^deskcheck-setup:[^;]*;\s*languages:\s*([A-Za-z0-9,\-]*)') { return @($Matches[1] -split ',' | Where-Object { $_ }) }
    @()
}
function Read-BuildVmNotesSource([string]$Notes) {
    # A path cannot hold '|', but it can hold ';': the path is everything up to the last two '|'.
    if ($Notes -match ';\s*source:\s*(.+)\|(\d+)\|(\S+)\s*$') {
        return [pscustomobject]@{ Path = $Matches[1]; Length = [long]$Matches[2]; LastWriteUtc = $Matches[3] }
    }
    $null
}
# The identity of a VHD file: its full path (a relative one resolved, a subst drive as the folder behind it), length
# and last write time (UTC, 'o').
function Get-VhdIdentity([string]$Path) {
    $f = Get-Item -LiteralPath $Path
    [pscustomobject]@{ Path = (Get-RealPath $f.FullName); Length = [long]$f.Length; LastWriteUtc = $f.LastWriteTimeUtc.ToString('o') }
}
# The same VHD: the same full path (any letter case), length and last write time. No recorded source is never the same.
function Test-SameVhd($Recorded, $Identity) {
    if (-not $Recorded -or -not $Identity) { return $false }
    $when = $Recorded.LastWriteUtc
    if ($when -is [datetime]) { $when = $when.ToUniversalTime().ToString('o') }
    [string]::Equals((Get-RealPath ([string]$Recorded.Path)), [string]$Identity.Path, [StringComparison]::OrdinalIgnoreCase) -and
    [long]$Recorded.Length -eq [long]$Identity.Length -and
    [string]::Equals([string]$when, [string]$Identity.LastWriteUtc, [StringComparison]::Ordinal)
}

# The roots of these projects whose gui-tests\prerequisites.json declares gui_user administrator. A root
# with no file (or a gone folder) is a standard one.
function Get-GoldenGuiUserAdministrators([string[]]$Roots) {
    @($Roots | Where-Object { $_ -and (Get-PrereqGuiUser (Read-AppPrerequisites $_)) -eq 'administrator' })
}

# The projects of the golden after this build whose console account must be an administrator. A planned project
# reads its gui-tests\prerequisites.json now (the build provisions it from that folder); a kept project keeps what its
# record says, the old golden file's gui_user_administrators, as it keeps its versions: its folder today may be
# another branch's checkout. A golden file written before gui_user names none: kept projects stay standard.
function Get-GoldenHeldAdministrators([string[]]$Planned, [string[]]$Kept, [string[]]$RecordedAdministrators) {
    $was = @($RecordedAdministrators | Where-Object { $_ } | ForEach-Object { ([string]$_).TrimEnd('\') })
    @(@(Get-GoldenGuiUserAdministrators $Planned) + @($Kept | Where-Object { $was -contains ([string]$_).TrimEnd('\') }))
}

# Get-GoldenHeldAdministrators for this build: the planned projects and the recorded ones the build keeps.
function Get-GoldenPlanAdministrators($Plan) {
    $planned = @($Plan.Projects | ForEach-Object { ([string]$_).TrimEnd('\') })
    $kept = @(Get-RecordedProjects | ForEach-Object { ([string]$_.root).TrimEnd('\') } | Where-Object { $planned -notcontains $_ })
    Get-GoldenHeldAdministrators $planned $kept @(Get-Property (Get-RecordedFile) 'gui_user_administrators')
}

# Run in the guest: the console account is in Administrators (by SID: a German guest calls the group
# Administratoren) exactly when $Administrator. The build VM is kept between builds, so this runs on every build and
# also takes the membership away when the last project that asked it is gone. Prints added, removed or unchanged.
function Get-GuiUserMembershipScript {
    {
        param([string]$User, [bool]$Administrator)
        $sid = 'S-1-5-32-544'
        $member = @(Get-LocalGroupMember -SID $sid -ErrorAction Stop | Where-Object { ([string]$_.Name -split '\\')[-1] -eq $User }).Count -gt 0
        if ($Administrator -and -not $member) { Add-LocalGroupMember -SID $sid -Member $User -ErrorAction Stop; 'added' }
        elseif (-not $Administrator -and $member) { Remove-LocalGroupMember -SID $sid -Member $User -ErrorAction Stop; 'removed' }
        else { 'unchanged' }
    }
}

# Dot-sourced (the tests): the functions above only.
if ($MyInvocation.InvocationName -eq '.') { return }

# The pinned versions of this clone's driver, read once, when a schema-1 engine needs comparing.
$script:PinnedVersions = $null
function Get-PinnedVersions {
    if ($null -eq $script:PinnedVersions) {
        $c = Find-DeskcheckClone $DeskcheckRoot $ProjectRoot
        $script:PinnedVersions = Get-PinnedEngineVersions (Join-Path $c 'fleet\Deskcheck.Fleet\scripts\provision-database-engines.ps1')
    }
    $script:PinnedVersions
}

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if (-not $ProjectRoot -or -not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: '$ProjectRoot'" }
# As the elevated phases record it: a subst drive is the folder behind it (Invoke-DeskcheckElevated.ps1).
$ProjectRoot = (Get-RealPath (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath).TrimEnd('\')
if ($SourceVhd -and -not (Test-Path -LiteralPath $SourceVhd -PathType Leaf)) { Exit-Usage "-SourceVhd is not a file: $SourceVhd" }
if ($Mode -eq 'Write') {
    if (-not $ForUser -or -not $ResultPath -or -not $LogPath) { Exit-Usage '-Mode Write needs -ForUser, -ResultPath and -LogPath' }
    $GivenPage = ConvertFrom-AnsiCodePageArgument $AnsiCodePage
    if (-not $GivenPage.valid) { Exit-Usage "-Mode Write needs -AnsiCodePage, the project's code page number or none (Invoke-DeskcheckElevated.ps1 passes it): '$AnsiCodePage'" }
    $script:PhaseResultPath = $ResultPath
    Assert-ElevatedAs $ForUser
    Start-Transcript -LiteralPath $LogPath -Append | Out-Null
}
if ($SourceVhd -and [IO.Path]::GetExtension($SourceVhd) -ne '.vhd') {
    # Hyper-V reads a disk by its extension, and the golden built from it is named .vhd.
    Exit-Refused 'setup.source_not_vhd' "-SourceVhd is the Windows Server evaluation as a .vhd file, not $([IO.Path]::GetFileName($SourceVhd))" ([ordered]@{ source_vhd = $SourceVhd })
}

if (-not (Test-GroupName $Group)) { Exit-Usage "not a lane group name: '$Group'" }
$askedLanguage = Get-AskedDisplayLanguageOrRefuse $DisplayLanguage $Group
$Paths = Get-FleetPathsOrRefuse $Group
if ($Mode -eq 'Write') { Initialize-MachineFolder $Paths $ForUser }
$Facts = $null
if ($env:DESKCHECK_SETUP_FLEET_FACTS) { $Facts = [IO.File]::ReadAllText($env:DESKCHECK_SETUP_FLEET_FACTS) | ConvertFrom-Json }
# A named group with no table and no golden folder is new: the state script is called with -NewGroup (it skips only
# setup.no_group; every other rule, foreign VMs included, is its own). The address block is the one Write will take
# (Show writes nothing). Write records the table later, at the golden folder.
$machineText = if (Test-Path -LiteralPath $Paths.machine_file -PathType Leaf) { [IO.File]::ReadAllText($Paths.machine_file) } else { '' }
if ($Facts -and $Group) { $machineText = [string](Get-Property $Facts 'machine_text') }
$GroupBlock = $null
$NewGroup = $false
if ($Group) {
    $factFolders = if ($Facts) { @(Get-Property $Facts 'golden_folders' | Where-Object { $_ }) } else { @() }
    $folder = if ($Facts) { $factFolders -contains $Group } else { Test-Path -LiteralPath $Paths.golden_dir -PathType Container }
    $NewGroup = (@(Get-FleetGroupNames $machineText) -notcontains $Group) -and -not $folder
    $GroupBlock = $Paths.ip_block
    if ($Facts -and $null -eq $GroupBlock) {
        $GroupBlock = Get-FleetGroupBlock $machineText $Group
    }
    if ($null -eq $GroupBlock) {
        try { $GroupBlock = New-FleetIpBlock $machineText }
        catch {
            Exit-Refused 'setup.no_ip_block' "no address block is left for lane group '$Group': the nine blocks are other groups' (remove a [fleet.groups.<g>] table this machine no longer uses)" ([ordered]@{ group = $Group })
        }
    }
    $Paths.ip_block = $GroupBlock
    $Paths.build_address = '{0}.{1}' -f $Paths.subnet, (100 + 16 * ($GroupBlock - 1))
}
$stateArgs = @{ ProjectRoot = $ProjectRoot; Group = $Group }
if ($NewGroup) { $stateArgs.NewGroup = $true }
# The state judges the asked display language against the golden (the group's table has it only after Write).
if ($askedLanguage) { $stateArgs.DisplayLanguage = $askedLanguage }
# Write is elevated: the state compares the given page and starts no runner.
if ($Mode -eq 'Write') { $stateArgs.AnsiCodePage = $AnsiCodePage }
$State = (& (Join-Path $PSScriptRoot 'Get-DeskcheckFleetState.ps1') @stateArgs) | ConvertFrom-Json
if ($State.fleet -eq 'foreign') {
    Exit-Refused 'setup.foreign_fleet' 'this machine has a fleet this flow did not build (VMs, a [fleet] table or a record, and no golden-projects.json): the setup never changes a hand-built fleet' ([ordered]@{ lanes = @($State.lanes | ForEach-Object { $_.name }) })
}
# A lane keeps the display language of its golden-idle: another one while the group has finished lanes is refused, as the
# lanes phase refuses it. The fleet state decides (its language object).
if ($State.language.differs) {
    Exit-Refused 'setup.display_language_differs' (Get-DisplayLanguageDiffersMessage ([string]$State.display_language) $askedLanguage $Group $State.language.in_golden @(Get-StateGoldenLanguages $State)) ([ordered]@{
            group = $Group; recorded = $State.display_language; asked = $askedLanguage; lanes = @(Get-StateFinishedLanes $State) })
}

# The SHA-256 of no bytes: the hash a golden record keeps for a project with no prerequisites.json.
$NoBytesHash = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'

# golden-projects.json, parsed; $null when there is none. Parsed once per text: a run asks for it many times, and
# step 7 writes it anew (the text then differs, so the next call parses that).
$script:RecordedFileMemo = $null
function Get-RecordedFile {
    $text = if ($Facts) { Get-Property $Facts 'golden_projects_json' }
    elseif (Test-Path -LiteralPath $Paths.golden_projects -PathType Leaf) { [IO.File]::ReadAllText($Paths.golden_projects) }
    else { $null }
    if (-not $text) { return $null }
    if ($null -eq $script:RecordedFileMemo -or -not [string]::Equals($script:RecordedFileMemo.Text, $text, [StringComparison]::Ordinal)) {
        $script:RecordedFileMemo = @{ Text = $text; Parsed = (ConvertTo-RealProjectRoots ($text | ConvertFrom-Json)) }
    }
    $script:RecordedFileMemo.Parsed
}

function Get-RecordedProjects {
    @(Get-Property (Get-RecordedFile) 'projects' | Where-Object { $null -ne $_ })
}

# The guest reads what it holds from its own database-engines.json (provision's Assert-InstalledVersions); this is
# the host's view of the same, from the records. The version of each server engine the build VM holds, as trimmed text: {engine: version, or $null for the pinned
# default of a record that does not name it}. From the projects' records, and from the file's engines (what the build
# VM's own record named at the last golden) where it has them: those win, an engine no project names any more too.
function Get-HeldVersions {
    $held = [ordered]@{}
    foreach ($r in Get-RecordedProjects) {
        foreach ($v in @(Get-Property $r 'versions' | Where-Object { $null -ne $_ })) {
            $ver = Get-Property $v 'version'
            $val = if ($null -eq $ver) { $null } else { ([string]$ver).Trim() }
            # A version wins over a null (the pinned default) another project holds for the same engine.
            if (-not $held.Contains([string]$v.engine) -or $null -eq $held[[string]$v.engine]) { $held[[string]$v.engine] = $val }
        }
    }
    foreach ($e in @(Get-Property (Get-RecordedFile) 'engines' | Where-Object { $null -ne $_ })) {
        # Step 7 writes both fields; a hand-edited entry without one is not a server the build VM is known to hold.
        $engine = [string](Get-Property $e 'engine')
        $version = ([string](Get-Property $e 'version')).Trim()
        if ($PrereqServerEngines -contains $engine -and $version) { $held[$engine] = $version }
    }
    $held
}

function Get-BuildVmSteps {
    if (-not $State.build_vm) { return @() }
    if ($Facts) {
        # Without build_vm_steps the facts' build VM has steps 1-4 done; an empty list is one with none noted.
        if (-not $Facts.PSObject.Properties['build_vm_steps']) { return $VmSteps }
        return @($Facts.build_vm_steps | Where-Object { $_ })
    }
    Read-BuildVmNotesSteps ([string](Get-VM -Name $Paths.build_vm).Notes)
}

# The guest's languages step 6 noted on the build VM (after its language packs), or @() (none noted).
function Get-BuildVmLanguages {
    if (-not $State.build_vm) { return @() }
    if ($Facts) { return @(Get-Property $Facts 'build_vm_languages' | Where-Object { $_ } | ForEach-Object { [string]$_ }) }
    Read-BuildVmNotesLanguages ([string](Get-VM -Name $Paths.build_vm).Notes)
}

# The VHD the build VM was made from, as step 1 recorded it ({Path, Length, LastWriteUtc}), or $null (none recorded).
function Get-BuildVmSource {
    if (-not $State.build_vm) { return $null }
    if ($Facts) {
        $source = Get-Property $Facts 'build_vm_source'
        if (-not $source) { return $null }
        return [pscustomobject]@{ Path = [string]$source.Path; Length = [long]$source.Length
            LastWriteUtc = $source.LastWriteUtc }
    }
    Read-BuildVmNotesSource ([string](Get-VM -Name $Paths.build_vm).Notes)
}

# Every (project, engine, version) the golden would hold: the provisioned projects from their files, the kept ones
# from the record. A schema-1 database, or a kept project whose record has no versions property (a /1 record), is a
# pinned entry (version unknown). A kept project's installers come from its file, for the version the record holds.
#
# A pinned entry carries recorded: the version the record holds for that project and engine ('' none, or null in it),
# and kept: the project is kept from the record, not provisioned now (Assert-GoldenVersions reads both for a clash).
# A file database (sqlite) has no server in the golden and gives no entry. Read once per plan: the checks, Show's
# versions and step 5 all ask of the same one.
$script:VersionEntries = $null
function Get-VersionEntries($Plan) {
    if ($null -ne $script:VersionEntries -and [object]::ReferenceEquals($script:VersionEntries.Plan, $Plan)) { return $script:VersionEntries.Entries }
    $out = @()
    $planned = @($Plan.Projects | ForEach-Object { ([string]$_).TrimEnd('\') })
    $recordedVersion = @{}
    foreach ($r in Get-RecordedProjects) {
        foreach ($v in @(Get-Property $r 'versions' | Where-Object { $null -ne $_ })) {
            $ver = Get-Property $v 'version'
            if ($null -ne $ver -and ([string]$ver).Trim()) { $recordedVersion["$(([string]$r.root).TrimEnd('\'))`n$($v.engine)"] = ([string]$ver).Trim() }
        }
    }
    foreach ($root in $Plan.Projects) {
        $pre = Read-AppPrerequisites $root
        foreach ($d in @($pre.databases)) {
            $engine = [string](Get-PrereqProp $d 'engine')
            if ($PrereqServerEngines -notcontains $engine -or (Test-PrereqEmbedded $d)) { continue }
            $version = ([string](Get-PrereqProp $d 'version')).Trim()
            if ($pre.schema -eq 2 -and $version) {
                $out += [pscustomobject]@{ project = $root; engine = $engine; version = $version; pinned = $false
                    installers = @(Get-EntryInstallers $d $root); client = (Get-PrereqProp $d 'client') }
            }
            else {
                $out += [pscustomobject]@{ project = $root; engine = $engine; version = ''; pinned = $true; installers = @(); client = $null
                    recorded = [string]$recordedVersion["$(([string]$root).TrimEnd('\'))`n$engine"]; kept = $false }
            }
        }
    }
    foreach ($r in Get-RecordedProjects) {
        $root = ([string]$r.root).TrimEnd('\')
        if ($planned -contains $root) { continue }
        $pre = Read-AppPrerequisites $root
        $held = @(Get-Property $r 'versions' | Where-Object { $null -ne $_ -and $PrereqServerEngines -contains [string]$_.engine })
        # Whether the record has versions is told by the property, not its value: a /2 entry with versions []
        # holds no server for the project, so an engine its file names since gives no entry (its own fleet state
        # sends it to the golden). Only an entry written before exact versions (no property) is read from the file.
        if ($r.PSObject.Properties['versions']) {
            foreach ($v in $held) {
                if ($null -eq (Get-Property $v 'version') -or $pre.schema -eq 1) {
                    # A schema-1 project's engine: the pinned default (an older record holds null; a newer one, the
                    # pinned version the build VM installed, but the file names no installer for it).
                    $out += [pscustomobject]@{ project = $root; engine = [string]$v.engine; version = ''; pinned = $true; installers = @(); client = $null
                        recorded = [string]$recordedVersion["$root`n$($v.engine)"]; kept = $true }
                    continue
                }
                $version = ([string]$v.version).Trim()
                $d = @(@($pre.databases) | Where-Object { [string](Get-PrereqProp $_ 'engine') -eq [string]$v.engine -and
                        ([string](Get-PrereqProp $_ 'version')).Trim() -ceq $version })[0]
                $out += [pscustomobject]@{ project = $root; engine = [string]$v.engine; version = $version; pinned = $false
                    installers = $(if ($d -and $pre.schema -eq 2) { @(Get-EntryInstallers $d $root) } else { @() })
                    client = $(if ($d) { Get-PrereqProp $d 'client' } else { $null }) }
            }
        }
        else {
            foreach ($d in @($pre.databases)) {
                $engine = [string](Get-PrereqProp $d 'engine')
                if ($PrereqServerEngines -contains $engine -and -not (Test-PrereqEmbedded $d)) {
                    $out += [pscustomobject]@{ project = $root; engine = $engine; version = ''; pinned = $true; installers = @(); client = $null; recorded = ''; kept = $true }
                }
            }
        }
    }
    $script:VersionEntries = @{ Plan = $Plan; Entries = $out }
    $out
}

# Step 5's commands: the database servers once, in ONE -Request call, for every engine the golden's projects and the
# provisioned ones name (the guest's database-engines.json is written from the engines of one call, so each call
# names them all; a schema-1 engine is a pinned entry of the request), then each provisioned project's other[].how.
function Get-PlanCommands($Plan) {
    $out = @()
    $request = @(Get-RequestEngines @(Get-VersionEntries $Plan))
    if ($request.Count) {
        $facts = @($request | ForEach-Object {
                if ($_.pinned) { "$($_.engine) version unknown (schema 1): Deskcheck's pinned default" }
                else {
                    # A url without its query: this text goes into Show and the log; the guest downloads the whole url.
                    $from = @($_.installers | ForEach-Object { if ($null -ne $_.url) { Get-PrereqLogUrl $_.url } else { "file $($_.file)" } }) -join ' + '
                    "$($_.engine) $($_.version) from $from, checked against its SHA-256 in the guest before it runs"
                }
            })
        $out += [pscustomobject]@{ kind = 'database'; engines = @($request | ForEach-Object { $_.engine }); root = ''; request = $request
            text = "provision-database-engines.ps1 -Request ($(@($request | ForEach-Object { $_.engine }) -join ', ')), then -RewriteMachineFile [$($facts -join '; ')]" }
    }
    foreach ($root in $Plan.Projects) {
        foreach ($o in @((Read-AppPrerequisites $root).other)) {
            $out += [pscustomobject]@{ kind = 'other'; name = [string](Get-PrereqProp $o 'name'); root = $root
                text = [string](Get-PrereqProp $o 'how'); installers = @(Get-EntryInstallers $o $root) }
        }
    }
    $out
}

# The refusals of the versions the golden's projects ask for, in this order, among others: below the engine minimum,
# an invalid file (a kept project's too), a clash inside the group, a version the driver has no family for. Run
# before any step, in Show too.
function Assert-GoldenVersions($Plan, [string]$FleetDir) {
    $planned = @($Plan.Projects | ForEach-Object { ([string]$_).TrimEnd('\') })
    $reads = @($Plan.Projects | ForEach-Object { [pscustomobject]@{ root = $_; kept = $false; pre = (Read-AppPrerequisites $_) } })
    $recordedHash = @{}
    foreach ($r in Get-RecordedProjects) {
        $root = ([string]$r.root).TrimEnd('\')
        $recordedHash[$root] = [string](Get-Property $r 'prerequisites_hash')
        if ($planned -contains $root) { continue }
        $reads += [pscustomobject]@{ root = $root; kept = $true; pre = (Read-AppPrerequisites $root) }
    }
    foreach ($r in $reads) {
        if ($r.pre.schema -ne 2) { continue }
        foreach ($d in @($r.pre.databases)) {
            if (Test-PrereqEmbedded $d) { continue }
            $engine = [string](Get-PrereqProp $d 'engine')
            $version = ([string](Get-PrereqProp $d 'version')).Trim()
            $min = Get-EngineMinimum $engine
            if ($min -and $version -match '^\d+\.\d+' -and (Compare-EngineVersion $version $min) -lt 0) {
                Exit-Refused 'setup.version_below_minimum' "$engine $version in $($r.root) is below $min, the lowest version Deskcheck supports for $engine" ([ordered]@{
                        project = $r.root; engine = $engine; version = $version; minimum = $min })
            }
        }
    }
    foreach ($r in $reads) {
        $problems = @(@(Test-AppPrerequisites $r.pre $r.root) | Where-Object { $_ -notmatch 'is below the minimum' })
        $remedy = $null
        # A project the golden holds with a prerequisites.json whose file (or folder) is gone reads as schema 0 and would
        # drop its engine without a word. (This project's own file may be gone: that is the developer's change.)
        if ($r.pre.schema -eq 0 -and -not $r.pre.error -and $r.root -ne $ProjectRoot -and
            $recordedHash.ContainsKey($r.root) -and $recordedHash[$r.root] -and $recordedHash[$r.root] -ne $NoBytesHash) {
            $problems += "file missing: the golden holds this project with a gui-tests\prerequisites.json, and it is gone; restore the file, or remove the project's entry from $($Paths.golden_projects)"
            $remedy = "restore $($r.root)\gui-tests\prerequisites.json, or remove the project's entry from $($Paths.golden_projects) (the golden then no longer holds it)"
        }
        if (-not $problems.Count -and -not $r.kept) {
            # A file installer must be there, with the pinned SHA-256, before an hour of steps is spent (step 5 checks
            # it again before the copy). A kept project's are not: its engines are in the build VM, so step 5 sends none
            # of their installers, and its other[].how never runs again.
            foreach ($entry in @(@($r.pre.databases) + @($r.pre.other))) {
                foreach ($i in @(Get-EntryInstallers $entry $r.root)) {
                    if ($null -eq $i.file) { continue }
                    try { Assert-HostInstaller $i } catch { $problems += $_.Exception.Message }
                }
            }
        }
        if ($problems.Count) {
            $what = if ($r.kept) { "gui-tests\prerequisites.json of $($r.root), a project already in the golden," } else { "gui-tests\prerequisites.json of $($r.root)" }
            $details = [ordered]@{ project = $r.root; problems = $problems }
            if ($remedy) { $details['remedy'] = $remedy }
            Exit-Refused 'setup.prerequisites_invalid' "$what is not valid: $($problems[0])$(if ($problems.Count -gt 1) { " (and $($problems.Count - 1) more)" })" $details
        }
    }
    # One system locale per golden: two code pages are two golden images, and a code page with no known
    # culture cannot be set.
    $codePages = @(Get-GoldenCodePages $Plan)
    foreach ($c in $codePages) {
        if ($null -eq (Get-CodePageCulture $c.code_page)) {
            Exit-Refused 'setup.code_page_unknown' "$($c.project) asks for ANSI code page $($c.code_page), which has no culture the golden knows to set as the system locale" ([ordered]@{
                    project = $c.project; code_page = $c.code_page; known = @(Get-CodePageCultures | ForEach-Object { [int]$_.Key }) })
        }
    }
    if (@($codePages | ForEach-Object { $_.code_page } | Select-Object -Unique).Count -gt 1) {
        $list = ($codePages | ForEach-Object { "$($_.project) $($_.code_page)" }) -join ', '
        Exit-Refused 'setup.code_page_clash' "projects of one lane group need different ANSI code pages ($list): the guest has one system locale; settle one, or give the project its own lane group" ([ordered]@{
                code_pages = @($codePages | ForEach-Object { [ordered]@{ project = $_.project; code_page = $_.code_page } }) })
    }
    $entries = @(Get-VersionEntries $Plan)
    # A kept project's version comes from the record; its installers from the file. A file that no longer names that
    # version gives an entry with none, which the guest could not install (a changed version is a rebuild instead).
    foreach ($e in @($entries | Where-Object { -not $_.pinned -and -not @($_.installers | Where-Object { $null -ne $_ }).Count })) {
        $root = $e.project
        # Its fleet state names the dropped engine, so the golden phase for that project records it without the engine.
        Exit-Refused 'setup.prerequisites_invalid' "gui-tests\prerequisites.json of $root, a project already in the golden, no longer names $($e.engine) $($e.version), which the golden holds for it: run the golden phase for $root first (its file changed), or put the entry back" ([ordered]@{
                project = $root; problems = @("the golden holds $($e.engine) $($e.version) for this project, and its prerequisites.json no longer names it")
                remedy = "run the golden phase for $root first, or put $($e.engine) $($e.version) back into $root\gui-tests\prerequisites.json" })
    }
    $driver = Join-Path $FleetDir 'scripts\provision-database-engines.ps1'
    $pinnedVersions = $null
    foreach ($engine in @($entries | ForEach-Object { $_.engine } | Select-Object -Unique)) {
        $of = @($entries | Where-Object { $_.engine -eq $engine })
        $versioned = @($of | Where-Object { -not $_.pinned })
        $unknown = @($of | Where-Object { $_.pinned })
        if ($versioned.Count -and $unknown.Count) {
            # A schema-1 project shares an exact version when that is the version it has: the one the record holds for
            # it, or, provisioned now, the pinned default too. A record's null is not known.
            if ($null -eq $pinnedVersions) { $pinnedVersions = Get-PinnedEngineVersions $driver }
            $want = [string]$versioned[0].version
            $unknown = @($unknown | Where-Object {
                    $have = @($_.recorded) + @(if (-not $_.kept) { [string]$pinnedVersions[$engine] })
                    -not @($have | Where-Object { $_ -and [string]::Equals($_, $want, [StringComparison]::Ordinal) }).Count })
        }
        $listing = @($of | ForEach-Object { [ordered]@{ project = $_.project; version = $(if ($_.pinned) { 'unknown (schema 1)' } else { $_.version }) } })
        if (@($versioned | ForEach-Object { $_.version } | Select-Object -Unique).Count -gt 1) {
            $list = ($of | ForEach-Object { "$($_.project) $(if ($_.pinned) { 'unknown' } else { $_.version })" }) -join ', '
            Exit-Refused 'setup.version_clash' "projects of one lane group name different versions of $engine ($list): settle one version, or give the project its own lane group" ([ordered]@{
                    engine = $engine; versions = $listing })
        }
        if ($versioned.Count -and $unknown.Count) {
            $names = (@($unknown | ForEach-Object { $_.project } | Select-Object -Unique)) -join ', '
            Exit-Refused 'setup.version_clash' "$engine in $names has version unknown - upgrade its prerequisites.json to schema 2, then it can share a lane group with a project that names $engine $($versioned[0].version)" ([ordered]@{
                    engine = $engine; versions = $listing; schema1_projects = @($unknown | ForEach-Object { $_.project } | Select-Object -Unique)
                    note = 'version unknown - upgrade its prerequisites.json to schema 2' })
        }
        # One server, one client check: step 5 checks a single client per engine, and each project's record names its
        # own client as checked. A project that names none shares the server with any.
        # Two clients the guest checks the same way are one: the library ignoring case, the version on its first
        # three parts (Get-PrereqClientKey).
        $clients = @($versioned | Where-Object { $null -ne $_.client } | ForEach-Object {
                [pscustomobject]@{ project = $_.project; client = (Get-PrereqClientText $_.client); key = (Get-PrereqClientKey $_.client) } })
        if (@($clients | ForEach-Object { $_.key } | Select-Object -Unique).Count -gt 1) {
            $list = ($clients | ForEach-Object { "$($_.project) $($_.client)" }) -join ', '
            Exit-Refused 'setup.version_clash' "projects of one lane group name different clients of $engine $($versioned[0].version) ($list): the golden checks one client per server; settle one, or give the project its own lane group" ([ordered]@{
                    engine = $engine; version = $versioned[0].version; clients = @($clients | ForEach-Object { [ordered]@{ project = $_.project; client = $_.client } }) })
        }
    }
    $wanted = @($entries | Where-Object { -not $_.pinned } | ForEach-Object { [pscustomobject]@{ engine = $_.engine; version = $_.version } } |
            Sort-Object engine, version -Unique)
    if ($wanted.Count) {
        . (Join-Path $FleetDir 'Import-DeskcheckFleetModule.ps1')
        Import-DeskcheckFleetModule -Manifest (Join-Path $FleetDir 'Deskcheck.Fleet.psd1')
        foreach ($d in $wanted) {
            $engine = $d.engine
            $version = $d.version
            try { $install = Resolve-GuiFleetEngineInstall -Engine $engine -Version $version }
            catch {
                $families = @(Get-GuiFleetEngineFamilies -Engine $engine | ForEach-Object { [string]$_['family'] })
                Exit-Refused 'setup.version_unsupported' "$engine $version is not a version Deskcheck's $engine driver installs (families: $($families -join ', ')); a maintainer adds a family" ([ordered]@{
                        engine = $engine; version = $version; families = $families })
            }
            # A second installer is a patch, run with the family's patch switches; the guest refuses one for a family
            # with none, so it is refused here, before an hour of steps.
            if (-not $install.patch) {
                foreach ($e in @($entries | Where-Object { -not $_.pinned -and $_.engine -eq $engine -and $_.version -eq $version -and @($_.installers | Where-Object { $null -ne $_ }).Count -gt 1 })) {
                    $problem = "$engine $version has $(@($e.installers).Count) installers, but Deskcheck's $engine driver has no patch switches for $($install.family): name one installer"
                    Exit-Refused 'setup.prerequisites_invalid' "gui-tests\prerequisites.json of $($e.project) is not valid: $problem" ([ordered]@{ project = $e.project; problems = @($problem) })
                }
            }
        }
    }
}

# What the phase would do here: the steps to run and the projects step 5 provisions. A new build VM (provision-vm
# planned) provisions every recorded project; the kept one holds them already.
# The engines whose asked version (this project's file, or a kept project's) differs from what the record holds, as
# trimmed ordinal text: [{engine, recorded, asked, reason}]. A /1 record holds no versions: when its project names a
# server engine or its file cannot be read, any exact version asked is a change for the kept build VM. An engine only
# schema-1 projects name is compared as the driver's pinned default.
function Get-VersionChanges {
    $recorded = @(Get-RecordedProjects)
    $held = Get-HeldVersions
    # A /1 record, or an entry with no "versions" property, was written before exact
    # versions: when its project names a server engine (or its file cannot be read), the kept build VM holds unknown
    # pinned engines, so any exact version asked on such a VM is a change. One that names none holds no server for it.
    $legacy = [bool](@($recorded | Where-Object {
                if ($_.PSObject.Properties['versions']) { return $false }
                $pre = Read-AppPrerequisites ([string]$_.root)
                [bool]$pre.error -or [bool]@($pre.databases | Where-Object { $PrereqServerEngines -contains [string](Get-PrereqProp $_ 'engine') -and -not (Test-PrereqEmbedded $_) }).Count
            }).Count)
    $roots = @($ProjectRoot) + @($recorded | ForEach-Object { ([string]$_.root).TrimEnd('\') } | Where-Object { $_ -ne $ProjectRoot })
    $out = @()
    $exact = @{}
    $pinnedOnly = @()
    foreach ($root in $roots) {
        $pre = Read-AppPrerequisites $root
        if ($pre.schema -eq 1) {
            $pinnedOnly += @(@($pre.databases) | Where-Object { -not (Test-PrereqEmbedded $_) } | ForEach-Object { [string](Get-PrereqProp $_ 'engine') } | Where-Object { $PrereqServerEngines -contains $_ })
        }
        if ($pre.schema -ne 2) { continue }
        foreach ($d in @($pre.databases)) {
            $engine = [string](Get-PrereqProp $d 'engine')
            $asked = ([string](Get-PrereqProp $d 'version')).Trim()
            if ($PrereqServerEngines -notcontains $engine -or -not $asked -or (Test-PrereqEmbedded $d)) { continue }
            $exact[$engine] = $true
            $known = $held.Contains($engine)
            if (-not $known -and -not $legacy) { continue }
            $was = if ($known) { $held[$engine] } else { $null }
            # A null held version is the pinned default: an exact version asked now cannot be had by a kept build VM.
            if (($null -eq $was -or -not [string]::Equals($was, $asked, [StringComparison]::Ordinal)) -and
                -not @($out | Where-Object { $_.engine -eq $engine -and $_.asked -eq $asked }).Count) {
                $out += [pscustomobject]@{ engine = $engine; recorded = $was; asked = $asked
                    reason = $(if (-not $known) { 'recorded before exact versions' } else { $null }) }
            }
        }
    }
    # An engine only schema-1 projects name is requested as the pinned default. When the record holds another exact
    # version of it (a project's file went back to schema 1, or the pin moved), a kept build VM cannot change it.
    foreach ($engine in @($pinnedOnly | Select-Object -Unique)) {
        if ($exact.ContainsKey($engine) -or -not $held.Contains($engine) -or $null -eq $held[$engine]) { continue }
        $pin = [string](Get-PinnedVersions)[$engine]
        if ($pin -and -not [string]::Equals($held[$engine], $pin, [StringComparison]::Ordinal)) {
            $out += [pscustomobject]@{ engine = $engine; recorded = $held[$engine]; asked = $pin; reason = $null }
        }
    }
    $out
}

# Why a version rebuilds the build VM, one entry of Get-VersionChanges as text (Show's step text and Write's refusal).
function Get-RebuildReason($Change) {
    if ($Change.PSObject.Properties['kind'] -and @('code_page', 'language_pack') -contains $Change.kind) { $Change.reason }
    elseif ($Change.reason) { "$($Change.engine) $($Change.asked) is asked, and the golden was $($Change.reason)" }
    elseif ($null -eq $Change.recorded) { "$($Change.engine) is Deskcheck's pinned default (version not recorded), now asked $($Change.asked)" }
    else { "$($Change.engine) is installed as $($Change.recorded), now asked $($Change.asked)" }
}

# Why a kept build VM cannot take these changes: a database server's version, the system locale, a language pack.
function Get-RebuildWhy($Changes) {
    $locale = @($Changes | Where-Object { $_.PSObject.Properties['kind'] -and $_.kind -eq 'code_page' }).Count
    $language = @($Changes | Where-Object { $_.PSObject.Properties['kind'] -and $_.kind -eq 'language_pack' }).Count
    $engines = @($Changes).Count - $locale - $language
    $parts = @()
    if ($engines) { $parts += 'an installed database server cannot change version' }
    if ($locale) { $parts += 'the system locale is set only when the build VM is made' }
    if ($language) { $parts += 'a language pack goes in only before the cumulative update, which the kept build VM may have already' }
    $parts -join ', and '
}

function Get-GoldenPlan {
    $build = [bool]$State.build_vm
    # A -SourceVhd is a new Windows (a refresh) unless it is the VHD the kept build VM was made from: a re-run after a
    # failed step passes the same arguments and resumes. A build VM with no recorded VHD is a refresh.
    $refresh = [bool]($SourceVhd -and $build -and -not (Test-SameVhd (Get-BuildVmSource) (Get-VhdIdentity $SourceVhd)))
    $done = @(if (-not $refresh) { Get-BuildVmSteps })
    $halfMade = $build -and -not $refresh -and -not $done.Count
    $vmTodo = @($VmSteps | Where-Object { $done -notcontains $_ })
    # A build VM made since the last seal (a refresh or a version rebuild that stopped before step 7) holds none of
    # the recorded projects' other[].how yet, although its notes show steps 1-4 as a kept one does: it resumes for
    # every recorded project, as the run that made it would have.
    $unsealed = $done -contains $EveryProjectNote
    $run = @()
    $projects = @()
    if ($refresh -or $vmTodo.Count -or $unsealed -or -not $State.this_project_in_golden) {
        $run = $vmTodo + @('project-steps', 'quiet-and-base', 'golden-image')
        $projects = @($ProjectRoot)
        if ($run -contains 'provision-vm' -or $unsealed) {
            $projects += @(Get-RecordedProjects | ForEach-Object { ([string]$_.root).TrimEnd('\') } | Where-Object { $_ -ne $ProjectRoot })
        }
    }
    # The engine's installer skips a service that already exists, so a kept build VM cannot change an installed version:
    # when a planned or kept project asks a version that differs from the one the record holds, the plan is a
    # fresh build VM (steps 1-4) with every recorded project planned from its file. The same for a system locale change
    # and for a language pack asked of a build VM step 6 already patched (that one also on a build VM not yet sealed).
    $rebuild = @()
    $fresh = $false
    if ($run.Count -and $build -and -not $halfMade) {
        # The reason is computed even when -SourceVhd already makes the build VM fresh, so Show always says why.
        $packs = @(Get-LanguagePackChanges $neededLanguage)
        $rebuild = @(Get-VersionChanges) + @(Get-CodePageChanges) + $packs
        if ($rebuild.Count -and -not $refresh -and (-not $unsealed -or $packs.Count) -and $run -notcontains 'provision-vm') {
            $fresh = $true
            $refresh = $true
            $run = @($VmSteps) + @('project-steps', 'quiet-and-base', 'golden-image')
            $projects = @($ProjectRoot) + @(Get-RecordedProjects | ForEach-Object { ([string]$_.root).TrimEnd('\') } | Where-Object { $_ -ne $ProjectRoot })
        }
    }
    [pscustomobject]@{ Run = $run; Projects = $projects; Refresh = $refresh; HalfMade = $halfMade; Rebuild = $rebuild; Fresh = $fresh
        Lanes = @($State.lanes | ForEach-Object { $_.name }) }
}

function Get-StepText([string]$Name, $Plan) {
    switch ($Name) {
        'provision-vm' {
            $t = "provision-gui-vm.ps1 creates $($Paths.build_vm) from the evaluation VHD in $($Paths.vm_store), address $($Paths.build_address)"
            if ($Plan.Rebuild.Count) {
                $t += "; a fresh build VM instead of keeping the old one, because $(Get-RebuildWhy $Plan.Rebuild): " +
                (@($Plan.Rebuild | ForEach-Object { Get-RebuildReason $_ }) -join '; ')
            }
            $t
        }
        'first-boot' { "writes unattend.xml into its disk (the Administrator password generated, kept as $($Paths.credential)), starts it and waits for PowerShell Direct, at most 15 minutes" }
        'network' { "configure-gui-guest-network.ps1 gives the guest $($Paths.build_address)" }
        'prepare-guest' { "prepare-gui-guest.ps1 -Part Prepare -SkipRunner in the guest: no lock, no sleep, the console account $($Paths.console_user) signing in by itself, .NET 9, git; then a restart" }
        'project-steps' {
            $commands = @(Get-PlanCommands $Plan)
            $parts = @($commands | Where-Object { $_.kind -eq 'database' } | ForEach-Object { "database servers: $($_.text)" })
            if (-not $parts.Count) {
                $parts += 'no database server: a comment-only %ProgramData%\Deskcheck\deskcheck.local.toml in the guest when it has none'
            }
            $parts += @($Plan.Projects | ForEach-Object {
                    $root = $_
                    $cmds = @($commands | Where-Object { $_.kind -eq 'other' -and $_.root -eq $root } | ForEach-Object {
                            $first = @($_.installers)[0]
                            if ($first) { "$($_.text) (with `$Installer = $($first.guest_path), checked against its SHA-256 in the guest first)" } else { $_.text }
                        })
                    $what = if ($cmds.Count) { $cmds -join '; ' } else { 'nothing else to install' }
                    "${root}: $what"
                })
            $parts += ('then the lane printer "Deskcheck XPS" (add-lane-printer.ps1 -Golden, [print] xps_port and set_default = ' +
                'true in the guest machine file: a run of a project with [print] folder makes it the default printer)')
            $admins = @(Get-GoldenPlanAdministrators $Plan)
            $parts += $(if ($admins.Count) {
                    "then the console account $($Paths.console_user) goes into Administrators (by SID), because gui_user administrator is declared by: $($admins -join ', ')"
                }
                else { "then the console account $($Paths.console_user) stays a standard user (no project declares gui_user administrator; a membership left from an earlier build is taken away)" })
            $parts -join ' | '
        }
        'quiet-and-base' {
            $t = 'quiet-gui-guest.ps1 -Patch (every pending update, then Windows Update off for good), take-golden-base.ps1, the VM shut down'
            if ($LanguagePacks.Count) {
                $tags = @($LanguagePacks | ForEach-Object { $_.language }) -join ', '
                $t = "the language pack $tags (dism /add-package: its language pack, then its LanguageFeatures-Basic; a restart; " +
                    "checked in MUILanguages); then $t"
            }
            $t
        }
        'golden-image' {
            $t = "build-golden.ps1 seals $($Paths.golden)"
            if ($Plan.Lanes.Count) { $t += "; first the lanes $($Plan.Lanes -join ', ') are removed" }
            if ($State.golden -and $Paths.keep_previous) { $t += "; the old golden is kept as $($Paths.golden).previous" }
            elseif ($State.golden) { $t += "; the old golden is removed once the new one is sealed (keep_previous = false)" }
            $t
        }
    }
}

# The display language whose Windows language pack this group's golden needs, as the fleet state says ('' for none or
# en-US). The machine file's packs for other groups' languages stay out: on a kept build VM that step 6 already patched
# such a pack would go in after the cumulative update. Any table it cannot read refuses here.
$neededLanguage = [string]$State.language.needs_pack
try { $allPacks = @(Get-FleetLanguagePacks $machineText) }
catch { Exit-Refused 'setup.language_pack_invalid' $_.Exception.Message ([ordered]@{ machine_file = $Paths.machine_file }) }

$plan = Get-GoldenPlan
# A step to run needs the clone's fleet scripts: without one, Show refuses before the administrator prompt.
$clone = if ($plan.Run.Count) { Find-DeskcheckClone $DeskcheckRoot $ProjectRoot } else { '' }

$versions = @()
$systemLocale = 'en-US'
if ($plan.Run.Count) {
    # The versions the projects ask for are checked now, before the administrator prompt (and before any step).
    Assert-GoldenVersions $plan (Join-Path $clone 'fleet\Deskcheck.Fleet')
    $systemLocale = Get-GoldenSystemLocale $plan
    $entries = @(Get-VersionEntries $plan)
    $versions = @($entries | Where-Object { -not $_.pinned } | Group-Object { "$($_.engine)`n$($_.version)" } | ForEach-Object {
            [ordered]@{ engine = $_.Group[0].engine; version = $_.Group[0].version; projects = @($_.Group | ForEach-Object { $_.project } | Select-Object -Unique)
                pinned = $false }
        })
    # A schema-1 engine is Deskcheck's pinned default: its version is the one a record holds for it (the build VM
    # installed it; Get-VersionEntries' recorded), else null (not known on the host).
    $versions += @($entries | Where-Object { $_.pinned } | Group-Object engine | ForEach-Object {
            $engine = $_.Name
            $projects = @($_.Group | ForEach-Object { $_.project } | Select-Object -Unique)
            $known = @($_.Group | ForEach-Object { $_.recorded } | Where-Object { $_ } | Select-Object -Unique)
            [ordered]@{ engine = $engine; version = $(if ($known.Count -eq 1) { $known[0] } else { $null }); projects = $projects; pinned = $true }
        })
}

# The packs step 6 installs: the needed one, unless the kept build VM holds it; a fresh one holds en-US alone. With no
# step to run the golden holds the language already (else the fleet state names it as a difference): no table and no
# cab is needed then.
$LanguagePacks = @()
if ($neededLanguage -and $plan.Run.Count -and ($plan.Run -contains 'provision-vm' -or @(Get-BuildVmHeldLanguages) -notcontains $neededLanguage)) {
    $LanguagePacks = @($allPacks | Where-Object { [string]$_.language -eq $neededLanguage })
    # Asked now or recorded for the group: without its table the build would take hours and the lanes phase refuse it.
    if (-not $LanguagePacks.Count) {
        Exit-Refused 'setup.display_language_no_pack' ("display language $neededLanguage needs its Windows language pack, and the machine file " +
            "($($Paths.machine_file)) has no [fleet.language_packs.$neededLanguage] table: add it (pack, pack_sha256, basic_features, " +
            "basic_features_sha256; the cabs on a local volume the elevated golden phase can see), then this phase again; " +
            "or, while the group has no finished lanes, -DisplayLanguage en-US builds it without a pack") ([ordered]@{
                group = $Group; display_language = $neededLanguage; machine_file = $Paths.machine_file })
    }
    # A cab that is not there or not its SHA-256 refuses too: in Show before the administrator prompt, in Write before
    # any step.
    try { Assert-LanguagePackFiles $LanguagePacks }
    catch { Exit-Refused 'setup.language_pack_invalid' $_.Exception.Message ([ordered]@{ machine_file = $Paths.machine_file }) }
}

if ($Mode -eq 'Show') {
    $needs = @()
    if ((-not $State.build_vm -or $plan.HalfMade -or $plan.Fresh) -and -not $SourceVhd) { $needs += 'source_vhd' }
    $commands = @()
    if ($plan.Run.Count) { $commands = @(Get-PlanCommands $plan) }
    if (@($commands | Where-Object { $_.kind -eq 'database' }).Count) { $needs += 'database' }
    $other = @($commands | Where-Object { $_.kind -eq 'other' } | ForEach-Object { [ordered]@{ name = $_.name; how = $_.text } })
    if ($other.Count) { $needs += 'other_commands' }
    if ($plan.Run.Count -and $plan.Lanes.Count) { $needs += 'replace_lanes' }
    if ($plan.Refresh) { $needs += 'replace_build_vm' }
    $out = [ordered]@{
        schema         = 'deskcheck.golden-plan/2'
        group          = $Group
        steps          = @($plan.Run | ForEach-Object { [ordered]@{ name = $_; does = (Get-StepText $_ $plan); admin = $true } })
        needs          = $needs
        rebuild        = @($plan.Rebuild | ForEach-Object { [ordered]@{ engine = $_.engine; recorded = $_.recorded; asked = $_.asked; reason = $_.reason } })
        versions       = @($versions)
        system_locale  = $systemLocale
        time_zone      = Get-GoldenTimeZone
        other_commands = $other
    }
    if ($Group) { $out['ip_block'] = $GroupBlock }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 5 -InputObject $out)
    exit 0
}
# The Write steps run the release's fleet scripts in this process: a lease keeps an install from replacing it meanwhile.
$script:ReleaseLease = Enter-ReleaseLease $clone

# ------------------------------------------------------------------------------------------------ Write
if ($plan.Run.Count -and $plan.Lanes.Count -and -not $Replace) {
    Exit-Refused 'setup.lanes_exist' "the lanes $($plan.Lanes -join ', ') hang off the golden this phase replaces: run it again with -Replace (the lanes are removed, and the lanes skill creates them again)" ([ordered]@{ lanes = $plan.Lanes })
}
if ($plan.Refresh -and -not $Replace) {
    if ($plan.Fresh) {
        # A version rebuild, not a Windows refresh: no -SourceVhd needs to be new, so the message names the versions.
        $why = (@($plan.Rebuild | ForEach-Object { Get-RebuildReason $_ })) -join '; '
        Exit-Refused 'setup.build_vm_exists' "the build VM $($Paths.build_vm) is made again, because $(Get-RebuildWhy $plan.Rebuild) ($why): run it again with -Replace" ([ordered]@{
                build_vm = $Paths.build_vm; rebuild = @($plan.Rebuild | ForEach-Object { [ordered]@{ engine = $_.engine; recorded = $_.recorded; asked = $_.asked; reason = $_.reason } }) })
    }
    # A build VM an older setup made (its notes record no VHD) cannot tell a re-run from a new Windows: name both ways.
    $recorded = Get-BuildVmSource
    # No step noted either: step 1 stopped after it made the VM. A run without -SourceVhd is refused no_source_vhd
    # for it, so the only way out is -Replace.
    if (-not $recorded -and -not @(Get-BuildVmSteps).Count) {
        Exit-Refused 'setup.build_vm_exists' ("the build VM $($Paths.build_vm) was left half made (no step noted): " +
            'run it again with -Replace') ([ordered]@{ build_vm = $Paths.build_vm; recorded_source = $null })
    }
    if (-not $recorded) {
        Exit-Refused 'setup.build_vm_exists' ("the build VM $($Paths.build_vm) has no record of the VHD it was made " +
            'from: to resume it, run again without -SourceVhd; to replace it, add -Replace') ([ordered]@{
                build_vm = $Paths.build_vm; recorded_source = $null })
    }
    Exit-Refused 'setup.build_vm_exists' ("a -SourceVhd other than the one $($Paths.build_vm) was made from replaces " +
        'it: run it again with -Replace') ([ordered]@{ build_vm = $Paths.build_vm; recorded_source = $recorded.Path })
}
if ((-not $State.build_vm -or $plan.HalfMade -or $plan.Fresh) -and -not $SourceVhd) {
    Exit-Refused 'setup.no_source_vhd' 'there is no build VM yet, one left half made, or a version the installed one cannot change: name the Windows Server evaluation VHD with -SourceVhd' $null
}
if ($plan.Run -contains 'golden-image') {
    # A lane in use refuses now, not after an hour of steps. Step 7 looks again: a run may have begun since.
    foreach ($lane in @($State.lanes)) {
        $lease = Join-Path $Paths.machine_dir "leases\$($lane.name).lease"
        if ((Test-Path -LiteralPath $lease) -and [string]$lane.state -eq 'Running') {
            Exit-Refused 'setup.lane_busy' "$($lane.name) holds a lease (a run is using it): wait for it to end, then run the golden phase again" ([ordered]@{ lane = $lane.name; lease = $lease })
        }
    }
}
if ($plan.Run -contains 'provision-vm' -and -not $Facts) {
    # The lanes are Generation 1 (Set-VMVideo sizes only those), which boots an MBR disk only; provision-gui-vm.ps1
    # would make a Generation 2 build VM of a GPT disk, and only the first clone would refuse it.
    $style = $null
    try {
        $disk = Mount-VHD -Path $SourceVhd -ReadOnly -NoDriveLetter -Passthru | Get-Disk
        $style = [string]$disk.PartitionStyle
    }
    finally { Dismount-VHD -Path $SourceVhd -ErrorAction SilentlyContinue }
    if ($style -eq 'GPT') {
        Exit-Refused 'setup.source_gpt' "$SourceVhd is a GPT disk: the lanes boot MBR only; use the Windows Server evaluation VHD" ([ordered]@{ source_vhd = $SourceVhd })
    }
}

$fleetDir = if ($clone) { Join-Path $clone 'fleet\Deskcheck.Fleet' } else { '' }
$scripts = if ($clone) { Join-Path $fleetDir 'scripts' } else { '' }
$vm = $Paths.build_vm
# The seal's outcome for the phase result: previous_left, a .previous it could not remove, $null when none
# was left or the seal did not run. The key is always there: under StrictMode a missing one throws in the phase result
# after the golden is sealed.
$seal = @{ previous_left = $null }
$lanesRemoved = @()
# The guest's database-engines.json text, read at step 5 after provision; '' when no database server is provisioned.
$GuestEnginesText = ''
# The guest's languages, read at step 6 after the language packs; step 7 records them.
$GuestLanguages = $null

function Say([string]$Text) { Write-Output ('[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $Text) }
function Stop-Step([string]$Step, [string]$Message) {
    Exit-Refused 'setup.golden_step_failed' "$Step`: $Message" ([ordered]@{ step = $Step; log = $LogPath })
}
function Invoke-FleetScript([string]$Step, [string]$Name, [hashtable]$Arguments) {
    Say "$Step`: $Name"
    $global:LASTEXITCODE = 0
    try { & (Join-Path $scripts $Name) @Arguments } catch { Stop-Step $Step "$Name failed: $($_.Exception.Message)" }
    if ($LASTEXITCODE) { Stop-Step $Step "$Name ended with exit code $LASTEXITCODE" }
}
# Every notes write keeps the source VHD step 1 recorded and the languages step 6 noted; step 1 passes the source
# ($Source), step 6 the guest's languages ($Languages).
function Add-VmStep([string]$Step, $Source = $null, [string[]]$Languages = $null) {
    if (-not $Source) { $Source = Get-BuildVmSource }
    if ($null -eq $Languages) { $Languages = @(Get-BuildVmLanguages) }
    $done = @(Get-BuildVmSteps) + @($Step) | Select-Object -Unique
    Set-VM -Name $vm -Notes (Format-BuildVmNotes $done $Source $Languages)
}
function Remove-VmStep([string]$Step) {
    $done = @(Get-BuildVmSteps | Where-Object { $_ -ne $Step })
    Set-VM -Name $vm -Notes (Format-BuildVmNotes $done (Get-BuildVmSource) @(Get-BuildVmLanguages))
}
function Get-GuestCredential {
    (Import-Clixml -LiteralPath $Paths.credential)
}
function G([scriptblock]$Sb, [object[]]$A = @()) { Invoke-Command -VMName $vm -Credential (Get-GuestCredential) -ScriptBlock $Sb -ArgumentList $A }
# G for the waits: under ErrorActionPreference Stop each refused PowerShell Direct call became a terminating
# error, and the transcript (the phase log) wrote it as two 'PS>TerminatingError(...)' lines even when caught; a throw
# out of a function is written too. So GQ throws nothing: it returns Out (the call's output) and Error (the first
# error record of the call, $null when none), and the caller reads Error.Exception as it read a caught error before.
# Its type name is quiet-gui-guest.ps1's GQ result's, Deskcheck.GuestCall.
function GQ([scriptblock]$Sb, [object[]]$A = @()) {
    $guestErrors = $null
    $out = $null
    try {
        $out = Invoke-Command -VMName $vm -Credential (Get-GuestCredential) -ScriptBlock $Sb -ArgumentList $A -ErrorAction SilentlyContinue -ErrorVariable guestErrors
    }
    catch { $guestErrors = @($_) }
    $first = $null
    if ($guestErrors) { $first = $guestErrors[0] }
    [pscustomobject]@{ PSTypeName = 'Deskcheck.GuestCall'; Out = $out; Error = $first }
}
# Waits until the guest answers PowerShell Direct (with a boot other than -NotBoot, when given) and returns its boot
# time. Every error is waited through. The log gets 'waiting for PowerShell Direct (n/<Minutes> min)' at most once a
# minute and each distinct error once.
function Wait-Guest([int]$Minutes = 15, [string]$NotBoot = '') {
    $start = Get-Date
    $deadline = $start.AddMinutes($Minutes)
    $told = @{}
    $saidAt = $null
    while ((Get-Date) -lt $deadline) {
        $r = GQ { "$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o'))" }
        if ($r.Error) {
            $msg = "$($r.Error.Exception.GetType().Name): $($r.Error.Exception.Message)"
            if (-not $told.ContainsKey($msg)) {
                $told[$msg] = $true
                Write-Host ('[{0}]   guest not ready yet ({1}); waiting' -f (Get-Date -Format 'HH:mm:ss'), $msg)
            }
        }
        elseif (-not $NotBoot -or $r.Out -ne $NotBoot) { return $r.Out }
        $now = Get-Date
        if ($null -eq $saidAt -or ($now - $saidAt).TotalMinutes -ge 1) {
            $saidAt = $now
            Write-Host ('[{0}]   waiting for PowerShell Direct ({1}/{2} min)' -f (Get-Date -Format 'HH:mm:ss'),
                [int][Math]::Floor(($now - $start).TotalMinutes), $Minutes)
        }
        Start-Sleep -Seconds 10
    }
    Exit-Refused 'setup.guest_unreachable' "$vm did not answer PowerShell Direct within $Minutes minutes: look at it in Hyper-V Manager" ([ordered]@{ vm = $vm; log = $LogPath })
}
function Start-BuildVm {
    if ((Get-VM -Name $vm).State -ne 'Running') { Start-VM -Name $vm; $null = Wait-Guest -Minutes 15 }
}
# $GuestRun in the guest: its lines into the log, its exit code returned.
function Invoke-GuestRun([string]$Exe, [string[]]$Arguments) {
    $lines = @(G $GuestRun @($Exe, $Arguments))
    for ($i = 0; $i -lt $lines.Count - 1; $i++) { Write-Host "  $($lines[$i])" }
    if ($lines.Count) { [int]$lines[-1] } else { 0 }
}
function Restart-GuestToConsole {
    $before = Wait-Guest -Minutes 2
    # The session drops under the restart: that error is expected, and not read.
    $null = GQ { Restart-Computer -Force }
    $null = Wait-Guest -Minutes 30 -NotBoot $before
    . (Join-Path $fleetDir 'Import-DeskcheckFleetModule.ps1')
    Import-DeskcheckFleetModule -Manifest (Join-Path $fleetDir 'Deskcheck.Fleet.psd1')
    $deadline = (Get-Date).AddMinutes(10)
    $told = @{}
    $last = ''
    while ((Get-Date) -lt $deadline) {
        # Right after the restart PowerShell Direct still answers with errors: wait, to the same deadline.
        $q = $null
        # $last: the error of the last call, or '' when it answered (then the STOP names no stale error).
        $r = GQ { quser 2>&1 | Out-String }
        if (-not $r.Error) { $q = $r.Out; $last = '' }
        else {
            $msg = "$($r.Error.Exception.GetType().Name): $($r.Error.Exception.Message)"
            $last = $msg
            if (-not $told.ContainsKey($msg)) {
                $told[$msg] = $true
                Write-Host ('[{0}]   guest not ready yet ({1}); waiting' -f (Get-Date -Format 'HH:mm:ss'), $msg)
            }
        }
        if ($q -and (Test-GuiFleetConsoleActive -Quser $q)) { return }
        Start-Sleep -Seconds 10
    }
    $why = if ($last) { "; the last error: $last" } else { '' }
    Stop-Step 'prepare-guest' ("no console session in $vm after the restart (the autologon of " +
        "$($Paths.console_user))$why")
}
function Copy-FleetToGuest {
    $session = New-PSSession -VMName $vm -Credential (Get-GuestCredential)
    try {
        Invoke-Command -Session $session -ScriptBlock { param($d) New-Item -ItemType Directory -Force -Path $d | Out-Null } -ArgumentList $GuestSetup
        Copy-Item -LiteralPath $fleetDir -Destination $GuestSetup -ToSession $session -Recurse -Force
        # A release unpacked by Explorer marks every file with the zip's Mark of the Web, and the copy keeps it; the
        # guest's RemoteSigned then refuses prepare-gui-guest.ps1 and the other fleet scripts run here. Unblock-File
        # leaves the mark on a read-only file without an error, so the files are made writable first.
        Invoke-Command -Session $session -ScriptBlock { param($d) Get-ChildItem -LiteralPath $d -Recurse -File -Force | ForEach-Object { $_.IsReadOnly = $false; $_ } | Unblock-File -ErrorAction Stop } -ArgumentList $GuestSetup
    }
    finally { Remove-PSSession $session }
}

# Places every installer in the guest's installers folder and checks its SHA-256 there; nothing is run here. A host
# `file` is checked on the host first (a real file inside the project) and then copied; a `url` one is downloaded in
# the guest. SHA-256 is compared case-insensitively. A mismatch or a missing file stops the step.
function Send-Installers($Installers) {
    $items = @($Installers | Where-Object { $null -ne $_ } | Sort-Object name -Unique)
    if (-not $items.Count) { return }
    $session = New-PSSession -VMName $vm -Credential (Get-GuestCredential)
    try {
        Invoke-Command -Session $session -ScriptBlock { param($d) New-Item -ItemType Directory -Force -Path $d | Out-Null } -ArgumentList $GuestInstallers
        foreach ($i in @($items | Where-Object { $null -ne $_.file })) {
            try { Assert-HostInstaller $i } catch { Stop-Step 'project-steps' $_.Exception.Message }
            Say "project-steps: copying $($i.file) to the guest"
            Copy-Item -LiteralPath $i.host_path -Destination "$GuestInstallers\$($i.name)" -ToSession $session -Force
        }
    }
    finally { Remove-PSSession $session }
    $jobs = @($items | ForEach-Object { @{ name = $_.name; url = $(if ($null -ne $_.url) { [string]$_.url } else { '' }); sha256 = $_.sha256 } })
    $lines = @(G ${function:Confirm-GuestInstallers} @($GuestInstallers, $jobs))
    foreach ($l in $lines) { Write-Host "  $l" }
}

if ($Group) { Initialize-GroupTable $Paths $GroupBlock $askedLanguage }
if (-not (Test-Path -LiteralPath $Paths.golden_dir)) { New-Item -ItemType Directory -Force -Path $Paths.golden_dir | Out-Null }
if (-not (Test-Path -LiteralPath $Paths.golden_projects)) {
    Write-PhaseResult $Paths.golden_projects ([ordered]@{ schema = 'deskcheck.golden-projects/2'; projects = @() })
}

if (-not $plan.Run.Count) {
    Say 'nothing to do: the golden holds this project'
}

if ($plan.Run -contains 'project-steps' -and @(Get-VersionEntries $plan | Where-Object { $_.engine -eq 'firebird' }).Count) {
    # The Firebird installer reads -- or help anywhere in its command line as a request for its help, and the guest
    # refuses such an administrator password at step 5. A password kept from before that rule is replaced
    # here: only an install reads it, so the servers already installed, in this group's build
    # VM or another group's (the file is the machine's), never need it again; the Runner and app passwords, which
    # every group's lanes sign in with, stay.
    $repaired = Repair-KeptAdminPassword $Paths.db_secrets
    if ($repaired) { Say $repaired }
}

if ($plan.Refresh) {
    Say "refresh: removing the build VM $vm"
    Stop-VM -Name $vm -TurnOff -Force -ErrorAction SilentlyContinue
    Remove-VM -Name $vm -Force
    $folder = Join-Path $Paths.vm_store $vm
    if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
    $State.build_vm = $null
}

foreach ($step in $Steps) {
    if ($plan.Run -notcontains $step) { Say "skip $step"; continue }
    # Any error a step meets is its failure, reported with the step and the log: the phase can be run again.
    try {
        switch ($step) {
            'provision-vm' {
                Invoke-FleetScript $step 'provision-gui-vm.ps1' @{ SourceVhd = $SourceVhd; VmStore = $Paths.vm_store; VmName = $vm
                    GuestAddress = $Paths.build_address; SwitchName = $Paths.switch; NatName = $Paths.nat }
                if (-not (Get-VM -Name $vm -ErrorAction SilentlyContinue)) { Stop-Step $step "provision-gui-vm.ps1 left no VM $vm" }
                # The build VM is started by the phase alone, and holds no checkpoint but golden-base:
                # build-golden.ps1 puts the top disk straight onto the base, dropping any disk between them.
                Set-VM -Name $vm -AutomaticStartAction Nothing -AutomaticCheckpointsEnabled $false
                $State.build_vm = [pscustomobject]@{ name = $vm; state = 'Off' }
                Add-VmStep $step (Get-VhdIdentity $SourceVhd)
                Add-VmStep $EveryProjectNote
            }
            'first-boot' {
                $password = if (Test-Path -LiteralPath $Paths.credential) { (Get-GuestCredential).Password } else { New-GuestPassword }
                if ((Get-VM -Name $vm).State -ne 'Running') {
                    $disk = @(Get-VMHardDiskDrive -VMName $vm)[0].Path
                    Say "first-boot: unattend.xml into $disk"
                    $mounted = Mount-VHD -Path $disk -Passthru | Get-Disk
                    try {
                        $part = @(Get-Partition -DiskNumber $mounted.Number | Sort-Object Size -Descending)[0]
                        if (-not $part.DriveLetter -or $part.DriveLetter -eq [char]0) {
                            $part | Add-PartitionAccessPath -AssignDriveLetter
                            $part = Get-Partition -DiskNumber $mounted.Number -PartitionNumber $part.PartitionNumber
                        }
                        $panther = "$($part.DriveLetter):\Windows\Panther"
                        New-Item -ItemType Directory -Force -Path $panther | Out-Null
                        [IO.File]::WriteAllText((Join-Path $panther 'unattend.xml'), (New-UnattendXml $password $Paths.build_computer (Get-GoldenSystemLocale $plan) (Get-GoldenTimeZone)))
                    }
                    finally { Dismount-VHD -Path $disk }
                    New-Object Management.Automation.PSCredential($Paths.admin_user, $password) | Export-Clixml -LiteralPath $Paths.credential
                    Start-VM -Name $vm
                }
                $null = Wait-Guest -Minutes 15
                Add-VmStep $step
            }
            'network' {
                Start-BuildVm
                Invoke-FleetScript $step 'configure-gui-guest-network.ps1' @{ VmName = $vm; GuestIP = $Paths.build_address
                    SwitchName = $Paths.switch; CredentialPath = $Paths.credential }
                Add-VmStep $step
            }
            'prepare-guest' {
                Start-BuildVm
                Copy-FleetToGuest
                Say 'prepare-guest: prepare-gui-guest.ps1 -Part Prepare -SkipRunner'
                $autologon = New-GuestPassword
                # Its error lines come back as text (see $GuestRun); its exit code is the last line.
                $lines = @(G {
                        param($dir, $pw)
                        $global:LASTEXITCODE = 0
                        & (Join-Path $dir 'Deskcheck.Fleet\scripts\prepare-gui-guest.ps1') -Part Prepare -SkipRunner -AutologonPassword $pw -NoSummary 2>&1 |
                            ForEach-Object { "$_" }
                        $LASTEXITCODE
                    } @($GuestSetup, $autologon))
                for ($i = 0; $i -lt $lines.Count - 1; $i++) { Write-Host "  $($lines[$i])" }
                if (@($lines)[-1]) { Stop-Step $step "prepare-gui-guest.ps1 ended with exit code $(@($lines)[-1])" }
                Restart-GuestToConsole
                Add-VmStep $step
            }
            'project-steps' {
                Start-BuildVm
                Copy-FleetToGuest
                $commands = @(Get-PlanCommands $plan)
                # Every installer is placed in the guest and checked there before anything runs (the database
                # servers' driver checks its own again; an other[].how runs only after this).
                # An engine the build VM already holds at the asked version is kept by the driver: its installers are
                # not placed (its record, read with the fleet module's reader, says what it holds).
                . (Join-Path $fleetDir 'Import-DeskcheckFleetModule.ps1')
                Import-DeskcheckFleetModule -Manifest (Join-Path $fleetDir 'Deskcheck.Fleet.psd1')
                $heldText = [string](G {
                        $p = Join-Path $env:ProgramData 'Deskcheck\database-engines.json'
                        if (Test-Path -LiteralPath $p -PathType Leaf) { [IO.File]::ReadAllText($p) } else { '' }
                    })
                # What step 7 records as the build VM's engines when no server is provisioned now.
                $GuestEnginesText = $heldText
                $all = @()
                foreach ($cmd in $commands) {
                    if ($cmd.kind -eq 'database') { $all += @(Select-InstallersToSend $cmd.request $heldText) }
                    else { $all += @($cmd.installers) }
                }
                Send-Installers $all
                foreach ($cmd in $commands) {
                    if ($cmd.kind -eq 'database') {
                        Say "project-steps: database servers: $($cmd.text)"
                        $s = Get-DatabaseSecrets $Paths.db_secrets
                        # ONE -Request call names every engine of the golden (a schema-1 one as a pinned entry). No password in it.
                        $requestPath = "$GuestSetup\request.json"
                        $requestText = ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 8 -InputObject (ConvertTo-ProvisionRequest $cmd.request))
                        G { param($path, $text) [IO.File]::WriteAllText($path, $text) } @($requestPath, $requestText)
                        $lines = @(G {
                                param($dir, $admin, $runner, $app, $requestFile)
                                $script = Join-Path $dir 'Deskcheck.Fleet\scripts\provision-database-engines.ps1'
                                $global:LASTEXITCODE = 0
                                & $script -InstallerDir (Join-Path $dir 'installers') -AdminPassword $admin -RunnerPassword $runner `
                                    -AppPassword $app -Request $requestFile 2>&1 | ForEach-Object { "$_" }
                                if (-not $LASTEXITCODE) { & $script -RewriteMachineFile 2>&1 | ForEach-Object { "$_" } }
                                $LASTEXITCODE
                            } @($GuestSetup, $s.AdminPassword, $s.RunnerPassword, $s.AppPassword, $requestPath))
                        for ($i = 0; $i -lt $lines.Count - 1; $i++) { Write-Host "  $($lines[$i])" }
                        $code = @($lines)[-1]
                        if ($code) { Stop-Step $step "'$($cmd.text)' ended with exit code $code" }
                        # The guest record provision wrote (/2, each engine with its version, no password): step 7
                        # records from it what was installed, a schema-1 project's pinned version too. Read now,
                        # while the build VM runs; steps 5-7 always run together, so step 7 has it.
                        $GuestEnginesText = [string](G {
                                $p = Join-Path $env:ProgramData 'Deskcheck\database-engines.json'
                                if (Test-Path -LiteralPath $p -PathType Leaf) { [IO.File]::ReadAllText($p) } else { '' }
                            })
                    }
                    else {
                        $command = Get-OtherCommandText ([string]$cmd.text) @($cmd.installers | ForEach-Object { $_.guest_path })
                        Say "project-steps: $($cmd.root): $($cmd.text)"
                        if ($command.Trim()) {
                            $code = Invoke-GuestRun 'powershell.exe' (Get-GuestCommandArguments $command)
                            if ($code) { Stop-Step $step "$($cmd.root): '$($cmd.text)' ended with exit code $code" }
                        }
                    }
                }
                if (-not @($commands | Where-Object { $_.kind -eq 'database' }).Count) {
                    # No database server provisioned: the guest preflight still needs a machine file, so a comment-only
                    # one is written (UTF-8 with no BOM, like -RewriteMachineFile). One the guest already holds (an
                    # earlier database project's, on a kept build VM) is kept.
                    $machineText = New-GuiFleetDatabaseMachineFile -Engines @()
                    $wrote = @(G {
                            param($text)
                            $path = Join-Path $env:ProgramData 'Deskcheck\deskcheck.local.toml'
                            if (Test-Path -LiteralPath $path -PathType Leaf) { return $false }
                            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
                            [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false))
                            $true
                        } @($machineText))[-1]
                    if ($wrote) { Say 'project-steps: no database server: wrote a comment-only %ProgramData%\Deskcheck\deskcheck.local.toml in the guest' }
                    else { Say 'project-steps: no database server: the guest''s %ProgramData%\Deskcheck\deskcheck.local.toml is kept as it is' }
                }
                # The lane printer last, after -RewriteMachineFile (which writes the machine file anew). All of
                # it is machine-wide (no account, no wait); the default printer is the Runner's, at the start of each
                # verb of a project with [print] folder ([print] set_default = true).
                Say 'project-steps: the lane printer: add-lane-printer.ps1 -Golden'
                $lines = @(G {
                        param($dir)
                        $global:LASTEXITCODE = 0
                        & (Join-Path $dir 'Deskcheck.Fleet\scripts\add-lane-printer.ps1') -Golden 2>&1 | ForEach-Object { "$_" }
                        $LASTEXITCODE
                    } @($GuestSetup))
                for ($i = 0; $i -lt $lines.Count - 1; $i++) { Write-Host "  $($lines[$i])" }
                if (@($lines)[-1]) { Stop-Step $step "add-lane-printer.ps1 ended with exit code $(@($lines)[-1])" }
                # The console account's Administrators membership follows the projects the golden holds.
                $guiAdmins = @(Get-GoldenPlanAdministrators $plan)
                $membership = G (Get-GuiUserMembershipScript) @($Paths.console_user, [bool]$guiAdmins.Count)
                Say "project-steps: the console account $($Paths.console_user) in Administrators: $membership$(if ($guiAdmins.Count) { " (gui_user administrator: $($guiAdmins -join ', '))" })"
                G { param($d) Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue } @($GuestSetup)
            }
            'quiet-and-base' {
                Start-BuildVm
                # The needed language pack first: Windows takes a language pack only before its cumulative update, which the
                # patch below installs. So a pack lands in time only on a build VM step 6 has not patched yet: the plan
                # makes a fresh build VM when a pack is asked of one it has (Get-LanguagePackChanges). A language the
                # guest has is skipped; with none, its languages are only read.
                . (Join-Path $fleetDir 'Import-DeskcheckFleetModule.ps1')
                Import-DeskcheckFleetModule -Manifest (Join-Path $fleetDir 'Deskcheck.Fleet.psd1')
                if ($LanguagePacks.Count) { Say "quiet-and-base: the language pack $(@($LanguagePacks | ForEach-Object { $_.language }) -join ', ')" }
                $GuestLanguages = @(Install-GuiFleetGuestLanguagePack -VmName $vm -Credential (Get-GuestCredential) -Packs $LanguagePacks)
                Say "quiet-and-base: the guest's languages: $($GuestLanguages -join ', ')"
                Add-VmStep $PatchStartedNote -Languages @($GuestLanguages)
                $quiet = @{ VmName = $vm; CredentialPath = $Paths.credential; Patch = $true; GuestRoot = $Paths.guest_root }
                # The group's disk_reserve_gb (a machine with one small data drive) in place of the patch's 40 GB.
                $reserve = Get-FleetDiskReserveGb $Paths.machine_file $Group
                if ($null -ne $reserve) { $quiet.ReserveGB = $reserve }
                Invoke-FleetScript $step 'quiet-gui-guest.ps1' $quiet
                $force = [bool](Get-VMSnapshot -VMName $vm -Name 'golden-base' -ErrorAction SilentlyContinue)
                Invoke-FleetScript $step 'take-golden-base.ps1' @{ Name = $vm; CredentialPath = $Paths.credential; GuestRoot = $Paths.guest_root
                    Force = $force }
                Say 'quiet-and-base: shutting the build VM down'
                Stop-VM -Name $vm -Force
                # Patched now: a language pack asked later needs a fresh build VM (Get-LanguagePackChanges), unless the
                # guest's languages noted here hold it (a run stopped before step 7 recorded them resumes).
                Add-VmStep $step -Languages @($GuestLanguages)
            }
            'golden-image' {
                # The records first, before a lane is removed or the golden sealed: one that cannot name what the build
                # VM holds stops the step here.
                if ($GuestEnginesText) {
                    . (Join-Path $fleetDir 'Import-DeskcheckFleetModule.ps1')
                    Import-DeskcheckFleetModule -Manifest (Join-Path $fleetDir 'Deskcheck.Fleet.psd1')
                }
                $newRecords = @($plan.Projects | ForEach-Object { New-SealedProjectRecord $_ $GuestEnginesText @(Get-RecordedProjects) $ProjectRoot })
                foreach ($lane in $plan.Lanes) {
                    # A lease on a lane that is not running is left over from a run that died: it holds nothing.
                    $lease = Join-Path $Paths.machine_dir "leases\$lane.lease"
                    if ((Test-Path -LiteralPath $lease) -and [string](Get-VM -Name $lane).State -eq 'Running') {
                        Exit-Refused 'setup.lane_busy' "$lane holds a lease (a run is using it): wait for it to end, then run the golden phase again" ([ordered]@{ lane = $lane; lease = $lease })
                    }
                }
                foreach ($lane in $plan.Lanes) {
                    Say "golden-image: removing the lane $lane"
                    Stop-VM -Name $lane -TurnOff -Force -ErrorAction SilentlyContinue
                    Remove-VM -Name $lane -Force
                    $folder = Join-Path $Paths.vm_store $lane
                    if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
                    $lanesRemoved += $lane
                }
                Invoke-GoldenSeal $Paths {
                    Invoke-FleetScript $step 'build-golden.ps1' @{ VmName = $vm; GoldenPath = $Paths.golden; WorkDir = (Join-Path $Paths.golden_dir 'work') }
                } {
                    $kept = @(Get-RecordedProjects | Where-Object { $plan.Projects -notcontains ([string]$_.root).TrimEnd('\') })
                    # A kept project keeps what its record holds (a /1 record has no versions: they stay unknown).
                    $projects = @($kept | ForEach-Object { ConvertTo-KeptProjectRecord $_ }) + $newRecords
                    Write-PhaseResult $Paths.golden_projects (New-GoldenProjectsFile $projects $GuestEnginesText @(Get-GoldenPlanAdministrators $plan) $GuestLanguages)
                } $seal
                # Sealed, with every recorded project in it: a later golden keeps this build VM for its own project.
                Remove-VmStep $EveryProjectNote
            }
        }
    }
    catch { Stop-Step $step $_.Exception.Message }
}

$recorded = @(Get-RecordedProjects | ForEach-Object { [string]$_.root })
Write-PhaseResult $ResultPath ([ordered]@{ schema = 'deskcheck.phase-golden/1'; group = $Group; golden = $Paths.golden; projects = $recorded; lanes_removed = $lanesRemoved
        previous_left = $seal.previous_left })
Stop-Transcript | Out-Null
exit 0
