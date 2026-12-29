---
name: lanes
description: Use to create the Deskcheck fleet's VMs (lanes) from the golden image, or to add more - how many this machine can run, how many to make, the machine's fleet settings, the project's fleet wrapper, the project's own step for its lanes (a seed refresh) and a health check. Triggers on "create the VMs", "add a lane", "how many VMs can I run", /deskcheck:lanes.
---

# Lanes

This skill creates the VMs runs go to, `DESKCHECK-GUI-01` and on (`DESKCHECK-<G>-01` and on in a named lane
group), each a clone of the golden image, and writes what the project and this machine need to reach them.
It works from the project's root and is safe to run again: a lane with its `golden-idle` is kept, never
removed; one whose clone stopped before it is cloned again from scratch.
Every question goes through `AskUserQuestion`, one decision per question.

Every script prints one JSON object. A refusal prints nothing on stdout and an envelope
`{"code", "message", "details"}` on stderr: report its message and stop (step 6's `setup.new_lanes_failed`
goes on, as step 6 says). A stop after step 1 and before step 6 ends like this when the project has a
`gui-tests/fleet/new-lanes.ps1`: give step 6's Write command as it is written there, saying the group's lanes
may lack the project's own step, which this run did not reach, and that it needs the project's fleet wrapper
(step 5). The lanes phase is the one step that asks for admin, behind one administrator prompt, through
`Invoke-DeskcheckElevated.ps1` with its arguments in a JSON file (write it with the Write tool under
`%LOCALAPPDATA%\Deskcheck\setup\`); it prints `{"schema", "phase", "exit_code", "result", "log"}`, and a phase
that refused has its envelope in `result`. Before saying that an administrator prompt comes, run
`Invoke-DeskcheckElevated.ps1 -Phase <phase> -Check` (it runs nothing; each step that announces one gives
the command): `elevated` true means Claude Code
itself runs elevated (started from an administrator terminal), so no UAC prompt shows: say "this runs
elevated already, no administrator prompt" instead. `exit_code` not 0 and `result` null: the phase stopped
unexpectedly; show the log's last lines, and stop. `setup.elevation_declined` (the prompt was cancelled):
nothing changed; ask with `AskUserQuestion` whether to ask again or stop. `setup.bad_storage`: the group's
`storage` key in `[fleet.groups.<g>]` (`details.storage`, as written) is not a single-quoted absolute folder
on a fixed drive this machine has; tell the developer to fix that key in the machine file, then run this skill
again. `setup.machine_file_unreadable`: the machine file could not be read or a key in it is not a value setup
can use, or the plugin's own `setup/record-rules.json` is missing or cannot be used (the message names the
file; the remedy is to reinstall the plugin); report the message, nothing changed.
`setup.machine_untrusted`: a file or folder under the machine folder (`details.reason` names it) is owned by
another account, is a junction or link, or its owner cannot be read, so another account may have
put it there; report the message, nothing changed; the developer does what the message says, then
runs this skill again. Never remove, rename or take over that path yourself: it may be another account's
fleet. The fleet's scripts come from the Deskcheck source (the installed release, or a clone): give the
arguments JSON `"DeskcheckRoot": "<source>"`, the `source` that
`Install-DeskcheckRunner.ps1 -ProjectRoot . -Mode Show` names, since the elevated phase may run as another
account. `setup.no_deskcheck_source` (a Show refuses it before any prompt: neither a release nor a clone):
install the release (`/deskcheck:setup` step 1), or ask with `AskUserQuestion` for a clone's path, then add
`-DeskcheckRoot "<source>"` to every script after the capacity.

## Steps

1. **Where the fleet stands.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckFleetState.ps1" -ProjectRoot "<project root>" [-Group "<group>"]
   ```

   First `details.skipped_groups` (`[{"group", "reason"}]`): those groups' paths could not be read (a refused
   `storage`, a drive not there now), so their goldens' records were not read either. When it is not empty and
   `project_group` is `null`, stop: name each skipped group with its `reason`, say the project may belong to
   one of them, and fix what its `reason` names first - its `storage` key, or a drive not there now (not
   `/deskcheck:golden`).

   The lane group is the group the project pins (`fleet.group` of `deskcheck config --resolved --json`) when
   its golden lists the project; unpinned, the group the developer asked for when its golden lists the
   project; else the state's `project_group` (`""`: the default group's golden lists the project; a name:
   that group's golden lists it; `null`: no golden that was read lists it: say
   `/deskcheck:golden` comes first, and stop). `-Group "<group>"` is for a named group only: every script
   after this one gets it, and the arguments JSON `"Group": "<group>"`; for the default group leave both out
   (an empty `-Group ""` is dropped by a PowerShell host and the script fails). The first run has no `-Group`.
   The lane group a named group (the pin, the first output's `project_group`, or a group the developer asked
   for whose golden lists the project): run this script again with `-Group "<group>"`, and judge everything
   below - `fleet`, `golden`, `lanes`, `cores_per_vm`, `scaling`, `language`, `rdp_probe`,
   `regional_format` - from that second output
   only; the first output's fields are the default group's, which may be a fleet built by hand that this group
   does not touch. A project more than one golden lists is, in the second output, the named group's
   (`project_group`), which the project's step for its lanes needs. Skipped groups that
   did not stop you above: name each with its `reason`.

   `fleet` `foreign` (in the chosen group's output): a fleet built by hand; say
   this flow never changes a hand-built fleet, and stop. No `golden`: there is no golden image yet; say
   `/deskcheck:golden` comes first, and stop. Name the lanes already there (`lanes`).
2. **Processors per VM.** First the processors, before any count. The group has lanes (`lanes` not empty):
   their count is `cores_per_vm`, else 2 (lanes made before it was recorded); say it, ask nothing, use it.
   Otherwise ask with `AskUserQuestion` "How many processors for each VM of this group?", the options
   `2 (Recommended)` (right for a light application on a quiet golden; 4 measured slower on WpfDemo, 20 runs
   each, 2026-10-25), `4`, and Other (a whole number 1 to 16). A lane that exists keeps its count: when the
   developer wants another one and `New-DeskcheckLanes.ps1` refuses with `setup.cores_differ`, name the
   `set_clone_vcpu` line of its `details` (`set-clone-vcpu.ps1 -Vm <lanes> -ProcessorCount <n>`) for the
   developer to run; this skill never runs it. The answer is `<cores>` below.

   **Scaling** (a named group only; the default group has none and gets no `-Scaling`). The group has lanes:
   their display scaling is `scaling`, else 100 (lanes made before it was recorded); say it, ask nothing, use
   it. Otherwise ask with `AskUserQuestion` "At what display scaling should this group's lanes run?", the
   options `100 % (Recommended)`, `125 %` and `150 %`, and say in one line that the gate and the default group
   stay at 100 %, and that suites sent to this group need catalogues captured at that scaling. A lane keeps
   the scaling of its golden-idle: `setup.scaling_differs` means the group's finished lanes already run at
   another one (a lane whose clone stopped before golden-idle refuses none of these settings: the lanes
   phase removes it and clones it from scratch with them, so nothing that stopped clone set stays).
   The answer is `<scaling>` below.

   **Regional format** (a named group only; the default group runs en-US and gets no `-RegionalFormat`). The
   group has lanes: their format is `regional_format` in the group's table, else none; say it, ask nothing,
   use it (none: pass nothing). Otherwise read the project's code page, `app.ansiCodePage` of
   `deskcheck config --resolved --json` (none is 1252), and ask with `AskUserQuestion` "Which regional
   format do this group's application's users have?": with page 1252 the options
   `None - keep en-US (Recommended)` and Other (a specific culture name such as `uk-UA`; a neutral one such
   as `uk` is refused); with another page, name the page in the question: a culture of that page first,
   recommended - which one is the developer's (1251 is `uk-UA`, `ru-RU`, `bg-BG` or `sr-Cyrl-RS`, say; the
   culture `/deskcheck:golden` heard for this group, when it did, else ask; `uk-UA (Recommended)` is only an
   example) - then `None - keep en-US` and Other, as `/deskcheck:golden` recommended this group for it. Say
   in one line that it sets the number, date and time formats of every lane in the group, and that catalogues
   and expected values need to be captured under it. A lane keeps the format of its golden-idle:
   `setup.regional_format_differs` means the group's finished lanes already run at another one; show its
   remedy without running it: a lane is off between runs, so for each lane, while no run holds it (`-Health`
   shows no lease over it), first restore its golden-idle - the one `Get-VMSnapshot -VMName <lane>` lists:
   `golden-idle`, or `golden-idle-new` or `-old` after a re-take that stopped - and start it
   (`Restore-VMSnapshot -VMName <lane> -Name <the golden-idle checkpoint Get-VMSnapshot lists>
   -Confirm:$false`, then `Start-VM <lane>`), then
   `take-golden-idle.ps1 -Force -RegionalFormat <asked> -Name <lane>`. The answer is `<regional format>`
   below.

   **Display language** (a named group only; the default group runs en-US and gets no `-DisplayLanguage`).
   The developer or `/deskcheck:golden` named a language for this run, or answered `None` there: use that
   and ask nothing, also when the group has lanes. Otherwise the state's `language` decides.
   `language.ask` null: the group's language is `language.wanted` (null: none, en-US); say it, ask nothing,
   use it (none: pass nothing). A developer who wants en-US for a group with another language recorded names
   `en-US`. `language.ask` `lanes`: ask with `AskUserQuestion` "In which Windows display language should
   this group's lanes run?", the options `None - keep en-US (Recommended)` and Other (a language tag such
   as `uk-UA`). Say in one line
   that it changes the text of every window Windows draws in the group's lanes (message boxes, common
   dialogs), so catalogues and expected texts need to be captured under it. A language other than en-US
   needs its Windows language pack in the golden: a golden built for it (`/deskcheck:golden -Group <group>
   -DisplayLanguage <tag>`, which installs the pack from the machine file's `[fleet.language_packs.<tag>]`
   table). A golden that already holds the language needs no table. A lane keeps the display language of
   its golden-idle: `setup.display_language_differs` means the group's finished lanes already run in
   another one; show its remedy as given. When the golden holds the asked language it is the re-take of
   each lane's golden-idle, as for the regional format, with `take-golden-idle.ps1 -Force -DisplayLanguage
   <asked> -Name <lane>`; when it does not, it is the language written into the group's table,
   `/deskcheck:golden -Group <group> -Replace` (the pack installed, the lanes removed), then this skill
   again. The answer is `<display language>` below.

   **RDP probe** (a named group only). Ask nothing: `rdp_probe` true passes `-RdpProbe`, else nothing. Pass
   it on a group without it only when the developer asks for the desktop-over-RDP probe in its lanes; a lane
   gets it only when it is cloned, so `setup.rdp_probe_differs` means the group's finished lanes were made
   without it: say so, and go on without it.
3. **How many fit, then how many to make.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckFleetCapacity.ps1" [-Group "<group>"] -CoresPerVm <cores>
   ```

   Show the number (`vms`) and the resource that limits it (`limited_by`), with its numbers: memory (a VM
   counts at the 3 GB it starts with, though it may grow to 6 GB, and 4 GB stay free above what running VMs
   hold), disk (`disk.reserve_gb` stay free, 40 GB unless the group's table sets `disk_reserve_gb`, and 10 GB
   per VM) or cores (`<cores>` per VM, and the lanes of the other groups count against the host). `vms` 0: say
   why from the limiting resource's numbers and what would make room, create none, and stop (the rule for a
   stop before step 6, above); no fleet readiness record is written. On a machine with one small data drive,
   what makes room for disk may be a lower `disk_reserve_gb` in the group's table, no lower than the golden's
   disk chain plus its child disks, which the seal wants free. Whatever `vms` is, `previous` not null means
   old goldens a golden build kept (`.previous`, ReadOnly) fill that drive: name each `files` path, the
   `size_gb` and `vms_without_them`, and say the developer may delete them by hand to make room; never delete
   them yourself. A line on stderr that names `disk_reserve_gb` means its value was not used: say so.
   Otherwise ask how many lanes with `AskUserQuestion`, the default the capacity's `vms` (the first option,
   marked recommended), the options 1 to `vms` up to 4, and the lanes already there counted in: the number is
   how many lanes there are to be.
4. **The lanes.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/New-DeskcheckLanes.ps1" -Mode Show -Count <n> [-Group "<group>" -Scaling <scaling> [-RegionalFormat <regional format>] [-DisplayLanguage <display language>] [-RdpProbe]] -CoresPerVm <cores>
   ```

   No `create`: the lanes are there; say so and go to step 5. Otherwise show the lanes to create and their
   addresses, and the machine file whose `[fleet]` table is set (`machine_file`; for a named group its
   `[fleet.groups.<g>]` table, and `[fleet]` is left as it is). `unfinished` names lanes whose clone stopped
   before their `golden-idle` checkpoint: the phase removes them and clones them again from scratch, as it
   creates the others. Say that the one administrator prompt is for the lanes phase (the clones, each
   started once for its `golden-idle` checkpoint, and the machine file), or,
   when the line below answers `elevated` true, that this runs elevated already, no administrator prompt:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase lanes -Check
   ```

   Then write the arguments `{"Count": <n>, "Group": "<group>", "CoresPerVm": <cores>, "Scaling": <scaling>,
   "RegionalFormat": "<regional format>", "DisplayLanguage": "<display language>", "RdpProbe": true}` (no
   `"Group"` and no `"Scaling"` for the default group, no `"RegionalFormat"` or `"DisplayLanguage"` when
   none, no `"RdpProbe"` without it), and run it in the background, since a clone takes minutes and the tool
   would time out:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase lanes -ArgumentsPath "<arguments json>"
   ```

   Report the `result`'s `lanes` and `created`. `setup.count_over_capacity`: show `details.capacity` (its
   `previous` as in step 3) and ask again. `setup.lanes_step_failed`: name `details.lane` and show the log's
   last lines, and stop (the lanes cloned before it are recorded: the rule for a stop before step 6, above).
   `setup.cores_differ`: the lanes there have another processor count; show `details.set_clone_vcpu` as
   given, without running it, and ask again with the count they have. `setup.regional_format_default_group`:
   the default group runs en-US; ask for a named group or none. `setup.regional_format_differs`: as above.
   `setup.display_language_default_group` and `setup.rdp_probe_default_group`: the same for a display
   language and the RDP probe. `setup.display_language_differs` and `setup.rdp_probe_differs`: as above.
   `setup.display_language_no_pack`: the machine file has no `[fleet.language_packs.<tag>]` table for the
   language (the message names it); no lane was cloned. Say the developer adds that table (its cabs on a local
   volume: the elevated golden phase does not see mapped network drives), then runs
   `/deskcheck:golden -Group <group> -DisplayLanguage <tag>`, which installs the pack, then this skill again.
   `setup.display_language_not_in_golden`: the group's golden does not hold the language
   (`details.golden_languages` lists what it holds); no lane was cloned. Run the golden skill for this group
   with `-DisplayLanguage <tag>` (it rebuilds the golden with the pack and records the language), then this
   skill again.
   `setup.language_pack_invalid`: a `[fleet.language_packs.<tag>]` table cannot be read; the message names
   it. The developer fixes it, then runs this skill again.

5. **The project's way in.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckFleetWrapper.ps1" -ProjectRoot "<project root>" [-Group "<group>"] [-SourceDir "<source folders>" -SourceFilter "<patterns>" -BuildFile "<build files>"] -Mode Show
   ```

   `-SourceDir` names the folders the application is built from (relative to the project root or absolute,
   several separated by commas) and `-SourceFilter` the name patterns of its source files
   (`*.pas,*.dfm,*.dpr,*.inc` for Delphi, `*.cs,*.csproj,*.resx,*.xaml` for .NET; a toolkit's own for
   another): with them the gate refuses (71) a run whose application build is older than the newest source
   file, so a build from before the last edit is never run as today's. `-BuildFile` names the files the
   application's build writes, each a path or a wildcard relative to the exe's folder or absolute, several
   separated by commas: the newest of them is the build. Without it the gate compares the exe alone, which
   is right only where every build of these sources writes the exe.

   Read the project's build once (its project files, its build script, the notes) and take all three from
   it; do not guess them from the folder:

   - **Delphi, C++**: the exe; add the application's own packages and libraries the same build writes
     (`MyApp.exe,*.bpl`, `MyApp.exe,Core.dll`).
   - **.NET**: a build can leave the exe as it was and write only a dll, and a .NET Framework application's
     code is in the exe itself, so name both: `MyApp.exe,*.dll`. Add `*\*.resources.dll` where the
     application or a library of it has translations.
   - Name only patterns that match a file after a build: one that matches none is refused (71).
   - The newest of the named files stands for all of them. A build that wrote only one (the package, not
     the exe) is not told from a build of all: the check catches a build nobody ran, not a build of a part.
   - Name as source folders only what those files are built from: not a folder that holds the tests or the
     build's output (every edit of a case would read as a newer source), and not the sources of a library
     whose file `-BuildFile` does not name (its rebuild would leave the compared files as they were).
   - Give `-SourceFilter` whenever you give `-SourceDir`: without it every file there counts, and a map
     file or a log that the build writes beside the sources refuses each run. Folders named `bin` or `obj`,
     in any case, are not read: sources in such a folder need it named in `-SourceDir` too.

   Ask the developer once when the build does not show them. An application that is not built from this
   repository gets none of the three: say that the gate then compares no build with its sources. Pass the
   same values to Show and to Write.

   `drops` in Show's answer is not empty: the wrapper there compares the application's build with the
   sources in these folders, and yours would compare nothing. Run Show again with the folders of `drops` as
   `-SourceDir`, not those in the wrapper's text (it keeps them relative to the repository), and with the
   `-SourceFilter` and `-BuildFile` values of `.deskcheck\deskcheck-fleet.ps1`. An older setup cut a build
   file's path at a comma in it (`'C:\Contoso', 'Inc\out\*.bpl'`): take that path from the build again. Only
   when the developer says that the check is to go, write without them. With a comma in the project's path and
   several folders in `drops`, give them relative to the project: a list is cut at every comma.

   `written`: skip it and say so. `write` or `differs`: say that `.deskcheck\deskcheck-fleet.ps1` (this
   machine's wrapper of the gate, git-ignored) is written and a `## Fleet` section is added to
   `gui-tests/AGENT-NOTES.md`, or in notes an older setup wrote, its old run line is replaced with today's
   (`differs`: a wrapper of other text there is replaced, e.g. an older one that
   passed `-Group`; the wrapper passes the group as `-DefaultGroup`, which the gate takes only when the
   checkout it runs pins no group), ask once with `AskUserQuestion`, and on a yes run the same command with
   `-Mode Write`.
6. **The project's step for its lanes** (a seed refresh, for one). No `.deskcheck\deskcheck-fleet.ps1` (step 5
   answered no to a first wrapper): skip it, say the step needs the wrapper, and give the Write command below
   for later (an older wrapper kept on a no is used as it is). The script finds the lanes itself: every
   finished lane of the group, not only this run's (a lane an earlier run made and then stopped may lack the
   step and nothing records which; the hook skips a lane that has it). Pass the group as step 1 did (no
   `-Group` for the default group), and no lane names:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckNewLanes.ps1" -ProjectRoot "<project root>" [-Group "<group>"] -Mode Show
   ```

   `setup.new_lanes_failed` (Show or Write): the step did not start (the lanes could not be read: Hyper-V did
   not answer, the state read refused, a hand-built fleet, or a group that is not the project's;
   or the hook could not be started); show its message, give the Write command below for later, and go on to
   step 7: this refusal does not stop the run. `hook` null: the project has no
   `gui-tests/fleet/new-lanes.ps1`; say so in one line and go on. Name each of `left_out` with its `why`
   (`unfinished`: its clone stopped before `golden-idle`, and the next `/deskcheck:lanes` clones it again from
   scratch;
   `not_read`: Hyper-V faulted on it, its `fault`), and when any is `not_read`, give the Write command below
   to run once Hyper-V answers. `lanes` empty: no finished lane to take; say so and go on. Otherwise say that
   it runs the project's own step on `lanes` (it skips a lane that has it and leaves each at its
   `golden-idle`), ask once with `AskUserQuestion`, and on a yes run it in the background (a seed refresh
   takes minutes) and wait for its result before step 7; on a no, give the Write command for later:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckNewLanes.ps1" -ProjectRoot "<project root>" [-Group "<group>"] -Mode Write
   ```

   `exit` 0: say it is done. `exit` null: no hook ran (the file is gone, or no finished lane); say so. Any
   other `exit`: name it, show the last lines of `log` (`log_error` when `log` is null), say the lanes are
   made and usable (their first run may be slower; a lane the log names as held by another run was skipped),
   and give the Write command above to run it again. `setup.new_lanes_failed`: as for Show, above.
7. **Health.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .deskcheck\deskcheck-fleet.ps1 -Health
   ```

   Report its verdict line, and any fault it names. Called from `setup`: go back to its step 8.
