---
name: golden
description: Use to build or rebuild the golden image the Deskcheck fleet's VMs are cloned from - Hyper-V on, a Windows Server build VM from the evaluation VHD, the project's provisioning steps, patched and sealed - to add another project to it, or to refresh its Windows. Triggers on "build the golden image", "add this project to the VMs", "refresh the golden", /deskcheck:golden.
---

# Golden

This skill builds the golden image every VM of this machine's fleet is cloned from, or adds the project to
it. One fleet per lane group: one build VM (`DESKCHECK-GUI-BUILD` in the default group,
`DESKCHECK-BUILD-<G>` in a named one; kept, so the next project or a Windows refresh starts from it), one
golden image, one set of lanes. A machine holds the default group and any named groups. It works from the
project's root and is safe to run again: it starts from the fleet state script every time, and the state
script reads the machine, so after a restart or any stop it goes on where it stopped. Every question goes
through `AskUserQuestion`, one decision per question.

Every script prints one JSON object. A refusal prints nothing on stdout and an envelope `{"code", "message",
"details"}` on stderr: report its message and stop, unless a step says otherwise. Admin is asked for only by
the elevated phases, each behind one administrator prompt, run through `Invoke-DeskcheckElevated.ps1` with its
arguments in a JSON file (write it with the Write tool under `%LOCALAPPDATA%\Deskcheck\setup\`). It prints
`{"schema", "phase", "exit_code", "result", "log"}`; a phase that refused has its envelope in `result`: report
its message and the log. Before saying that an administrator prompt comes, run
`Invoke-DeskcheckElevated.ps1 -Phase <phase> -Check` (it runs nothing; each step that announces one gives
the command): `elevated` true means Claude Code itself runs elevated (started from an administrator
terminal), so no UAC prompt shows: say "this runs elevated already, no administrator prompt" instead, and
that the project's runner (`.deskcheck\bin\deskcheck.exe`), which several steps start to read the project's
settings, then runs with administrator rights too; from a normal terminal it does not. Every
step below that names an administrator prompt means one unless `-Check` answered `elevated` true.
`exit_code` not 0 and `result` null: the phase stopped unexpectedly; show the log's last lines.
`setup.elevation_declined` (the prompt was cancelled): nothing changed; ask with
`AskUserQuestion` whether to ask again or stop. `setup.bad_storage`: the group's `storage` key in
`[fleet.groups.<g>]` (`details.storage`, as written) is not a single-quoted absolute folder on a fixed drive
this machine has; tell the developer to fix that key in the machine file, then run this skill again.
`setup.machine_file_unreadable`: the machine file could not be read or a key in it is not a value setup can
use, or the plugin's own `setup/record-rules.json` is missing or cannot be used (the message names the file;
the remedy is to reinstall the plugin); report the message, nothing changed. `setup.machine_untrusted`: a
file or folder under the machine folder (`details.reason` names it) is owned by another account, is a
junction or link, or its owner cannot be read, so another account may have put it there; report
the message, nothing changed; the developer does what the message says, then runs this skill again. Never
remove, rename or take over that path yourself: it may be another account's fleet. The fleet's scripts come
from the Deskcheck source: the installed release of the plugin's version
(`%LOCALAPPDATA%\Deskcheck\releases\<version>`), or a Deskcheck
clone. An elevated phase may run as another account, whose profile has no release: give every arguments JSON
`"DeskcheckRoot": "<source>"`, the `source` that `Install-DeskcheckRunner.ps1 -ProjectRoot . -Mode Show`
names. `setup.no_deskcheck_source` (a Show refuses it before any prompt: neither a release nor a clone):
install the release (`/deskcheck:setup` step 1, `Install-DeskcheckRelease.ps1 -Mode Write`), or ask with
`AskUserQuestion` for a clone's path, then add `-DeskcheckRoot "<source>"` to every script after the fleet
state; after a restart, ask again.

## Steps

1. **Where the fleet stands.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckFleetState.ps1" -ProjectRoot "<project root>" [-Group "<group>" [-NewGroup] [-DisplayLanguage <tag>]]
   ```

   The lane group. The first run has no `-Group`. `project_group` not null: the project is in that group's
   golden (`""`: the default group); use it, unless the developer asks for another group for this project (one
   with a regional format, say): then that group, as chosen below. `null`: ask with `AskUserQuestion` which
   group the project goes to, when `groups` names any named group, the default group's golden holds other
   projects (`golden.projects` beyond this one), the project's ANSI code page is not 1252 (below), or this
   first output's `fleet` is `foreign` (a fleet built by hand holds the default group's names); otherwise it
   is the default group, no question. The options: the default group (recommended; left out when the first
   output's `fleet` is `foreign`, since this flow never changes a hand-built fleet - then a new group is the
   recommended one), each existing named group (`groups`), and a new group (Other: a name of 1 to 8 lowercase
   letters or digits, starting with a letter, and not `gui`, `build` or `work`). The code page is
   `app.ansiCodePage` of `deskcheck config --resolved --json` (none is 1252). Another page means an
   application that shows its dates and numbers in a culture of that page (which one is the developer's: 1251
   is Ukrainian, Russian, Bulgarian or Serbian, say), while the default group's lanes run `en-US`: say so,
   name the page, and recommend a new group instead, whose lanes `/deskcheck:lanes` gives the regional format
   the developer names - one golden, where the default group first costs a second golden later. Then the
   options come in this order: a new group first (recommended), each existing named group, and the default
   group last, not marked recommended.
   `details.skipped_groups` (`[{"group", "reason"}]`): those groups' paths could not be read (a refused
   `storage`, a drive not there now), so their golden was not looked for; they are still in `groups`: leave
   them out of the question, name each with its `reason` before it, and do not offer to build one of them: fix
   what its `reason` names first - its `storage` key, or a drive not there now. `-Group
   "<group>"` is for a named group only: every script below except Hyper-V's (`Enable-DeskcheckHyperV.ps1` has
   none) gets it, and every arguments JSON `"Group": "<group>"`; for the default group leave both out (an
   empty `-Group ""` is dropped by a PowerShell host and the script fails). The group is a named one: run this
   script again with `-Group "<group>"` (and `-NewGroup` for a new group), and judge everything below -
   `fleet`, `next`, `build_vm`, `golden`, `lanes` - from that second output only; the first output's `fleet`
   is the default group's, which may be a fleet built by hand that a named group does not touch.

   `fleet` `foreign` (in the chosen group's output): a fleet built by hand (VMs, a `[fleet]` table or a
   fleet readiness record, and no `golden-projects.json`). Say this flow never changes a hand-built fleet,
   and stop, nothing changed.

   The disk, before a group's first build starts (the chosen group's output has `golden` null and `build_vm`
   null), the default group too: no later step measures it before the build. A build that was cut off
   (`build_vm` not null) is not measured again: its build VM already holds part of that space. A group keeps
   its golden, its build VM and a lane, about 65 GB (measured on a laptop), on the drive `disk.path` of that
   output (the drive of `%ProgramData%`, or of the group's `storage`), and the lanes step keeps
   `disk.reserve_gb` free on that drive (40 GB, or the group's `disk_reserve_gb` in the machine file on a
   machine with a small data drive) plus 10 GB per lane after the first (`Get-DeskcheckFleetCapacity.ps1`;
   the laptop had 100 GB free and its lanes were still limited by disk). The need for one lane is about 65 GB
   + `disk.reserve_gb`: about 105 GB with the 40 GB reserve. Step 3 may download the VHD, about 10 GB more,
   to `%LOCALAPPDATA%\Deskcheck\downloads`, usually the same drive; step 1 does not know yet whether it
   will, so count it: about 115 GB with the 40 GB reserve. `disk.free_gb` under the need with the VHD: say
   the numbers (under the need without the VHD: short whatever step 3 does; else: short only when step 3 has
   to download the VHD to that drive), and that the build may still pass (hours), and the lanes step
   then offers no VM; then ask with `AskUserQuestion`. A named group: a folder on another fixed drive
   (recommended; add `storage = '<folder>'` (single quotes) to the group's table `[fleet.groups.<g>]` of the
   machine file with the Edit tool - a Git Bash `printf` turned the backslashes of such a path into other
   characters - then run this script again for the group), free space on that drive first and run this skill
   again, or go on as it is. The default group has no `storage` key: free space on that drive first and run
   this skill again (recommended), a new named group with its `storage` on another drive, or go on as it is.
   `disk.free_gb` null: the drive did not answer; say so and go on.

   Python next, before anything changes: the fleet's host rule, which keeps all GUI work of this machine in
   the VMs, runs in the plugin's hooks, and they start Python 3.11 or later (without one they do nothing).

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Show
   ```

   The `python` part of `parts` `present`: go on. Not present and its `install` null: say to install Python
   3.11 or later from python.org, and stop. Otherwise ask once with `AskUserQuestion` whether to install it,
   then:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Install -Parts 'python'
   ```

   A no: say that without Python the host rule cannot run, and stop. `setup.install_failed`: report its
   `details`, and stop. `setup.path_shadowed`: Python is installed, but an older one comes first for every
   new program; report its `message` and `details.path`, and stop. Installed: the running Claude Code does
   not see a new Python, so the host rule would stay off through the build, the lanes and the first VM run.
   Say to restart Claude Code now and then run `/deskcheck:golden` again (`/deskcheck:setup` when it called
   this skill), which goes on from here; stop. Name the chosen group and any asked display language in what
   you tell the developer to type: the new session knows neither.

   `-DisplayLanguage <tag>` (a named group only): a display language is asked for this run, because the
   developer named one or the lanes skill sent you here with it (step 4 says when). Give the tag to this
   script too, on the group's run: its `language` then judges the golden for that tag, and `language.asked`
   repeats it (`null` when a tag was named: run it again with the tag). `language.ask` `golden`: ask now with
   `AskUserQuestion` in which Windows display language the group's lanes are to run (`None - keep en-US
   (Recommended)`, Other: a tag such as `uk-UA`), because the golden gets only that language's pack and
   another language later costs a second build; a tag: run this script again with it; `None`: go on without
   one. Any other `language.ask`: ask nothing here. `language.wanted` is the group's language, asked or
   recorded (`null`: none, en-US); `this_project_in_golden` is false while the golden lacks it.
   `setup.display_language_default_group`: the default group runs en-US; offer a named group.

   `this_project_in_golden` true and no Windows refresh asked for: the golden holds this project and the
   group's language; say so and go to step 6. Its `details.notice` `versions unknown, upgrade offered` (the
   project's `prerequisites.json` is schema 1, so it got Deskcheck's pinned database versions): say so and
   offer the upgrade to schema 2 (the `setup` skill's step 2); it is not a reason to
   build. `details.differences` lists what differs from the golden's record (`engine` or `other`, `recorded`,
   `asked`): show them. `recorded` null is a new entry (or a schema-1 engine recorded before the golden read
   its version); `changed` names the rest: `client`, `how or installer`, `dropped` (the file no longer names
   it; `asked` null), `unknown engine` (a misspelled engine, which the golden refuses: fix the name) and
   `gui_user` (the project now asks another `gui_user` than its golden gave it, `standard` or
   `administrator`: the rebuild changes the console account's membership).
   `changed` `language_pack`: the group's display language (`language.wanted`) needs a Windows language pack
   (`asked`, its tag) that this golden does not hold; the build installs it from the machine file's
   `[fleet.language_packs.<tag>]` table (step 4's `quiet-and-base`, which installs that pack alone), on a
   fresh build VM when the kept one may be patched already (step 4's `rebuild`). `language.pack_table`
   `absent` or `unreadable`: step 4's plan refuses until the developer adds or fixes that table.
   `changed` `ansi_code_page`: the project's `ansi_code_page` in its default application's table (`asked`;
   that table is `[app]` of `deskcheck.toml`, or `[apps.<default>]` in a project with `[apps]` - the one
   `[apps] default` names, or the only `[apps.<name>]` table -, never an `[app]` table beside `[apps]`) needs
   another system locale than the one the golden was built for (`recorded`: the page any project's record of
   this golden names; null when no record names one, which is `en-US`, the same as 1252, and also when the
   records name two different pages, so the golden's locale is not known), or clashes with another project's
   page; the guest's system locale must change, which needs a new build VM (a clash is refused,
   `setup.code_page_clash`). When this project's runs are refused with `guest has no deskcheck.local.toml` (a
   golden built before Deskcheck wrote that file for a project with no database server), say that one Windows
   refresh writes it, and offer it.
2. **Hyper-V.** `next` `hyperv` only; otherwise skip this step and say so.

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Enable-DeskcheckHyperV.ps1" -Mode Show
   ```

   `setup.hyperv_unavailable`: say why from `details.reason` (`edition`: Windows Home has no Hyper-V; `cpu`:
   virtualization is off in the firmware; `nested`: this machine is a VM without nested virtualization), and
   stop. `status` `write`: before anything runs, say why admin is asked: Hyper-V itself, and this account in
   Hyper-V Administrators, so the skills manage the VMs without admin from then on; one administrator
   prompt; and that a restart of Windows follows, which the developer starts (this skill never restarts the
   machine). Run this before you say it (it runs nothing): with `elevated` true, say "this runs elevated
   already, no administrator prompt" in place of the prompt.

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase hyperv -Check
   ```

   Then:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase hyperv
   ```

   `restart_needed` in its `result`, or `status` `restart`: say to restart Windows and sign in again, then
   run `/deskcheck:golden` again, which goes on from here, with the chosen group and any asked display
   language named in what you tell the developer to type; stop.
3. **The Windows image.** Only when there is no build VM (`build_vm` null), step 4's plan needs
   `source_vhd`, or the developer asked to refresh Windows. The guest is Windows Server, from the Microsoft
   Evaluation Center: the Windows Server evaluation as a VHD (not the ISO, not a `.vhdx`:
   `setup.source_not_vhd`; its disk MBR, as the evaluation's is: `setup.source_gpt`), a download of about
   10 GB. Say that an evaluation is for evaluation and testing only, and that its
   terms are the developer's to read and accept. First:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckServerVhd.ps1" -Mode Show [-Destination "<folder>"]
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckServerVhd.ps1" -Mode Write [-Destination "<folder>"]
   ```

   Show names the VHD the golden is built from (`windows`, Windows Server 2022), its `size_bytes`, its
   `sha256` and the `path` it goes to; `present`: that file is there already, with the right size and SHA-256
   (with no `-Destination`, also a `*.vhd` in the Downloads folder that has both; one of the right size and
   other bytes is passed over), take `path`. Show reads such a file to hash it, which takes minutes for 10 GB:
   run it in the background and wait for it. `download`: ask once with
   `AskUserQuestion`, the download offered first: download it now (one command, the second above, run in
   the background since 10 GB outlives any tool time-out; its size and SHA-256 are checked),
   or give the path of a VHD
   the developer already has. Write removes a `.part` an earlier run left first. `downloaded`: take `path`.
   `setup.download_failed` or `setup.vhd_size_mismatch` (nothing is left behind, but a `.part` another
   program holds open: stderr names it, and the next Write removes it first): report the message and
   ask for the path of a VHD downloaded by hand from the Evaluation Center (the ISO is not it). But a
   `setup.download_failed` whose message says the file at the destination, or the download's `.part`, could
   not be read keeps that file: say to close what holds it open (a browser still writing it, say), then run
   Show again.
   `setup.vhd_hash_mismatch`: the bytes are not the evaluation VHD's. With `details.kept` true, Show or Write
   refused a file that was there already at `details.path`, and that file is kept: say it is not the
   evaluation VHD (damaged, replaced or another file), and ask with `AskUserQuestion` whether to delete it
   (then run Write) or to run Show and Write again with `-Destination "<folder>"` elsewhere. With
   `details.kept` false, Write refused its own download, the `.part` at `details.path`, and removed it (one
   another program holds open stays: stderr names it, and the next Write removes it first): report the message
   and ask for the path of a VHD downloaded by hand, as above; Microsoft may
   have replaced the file behind the link, which is for the maintainer to measure again (the size and
   SHA-256 pinned in `Get-DeskcheckServerVhd.ps1`). A VHD the developer gives by path is not checked
   against this hash; the golden is built for Windows Server 2022 (build 20348).
   `setup.vhd_no_space` (nothing is fetched, nothing is left behind): the drive of `details.destination`
   (by default `%LOCALAPPDATA%\Deskcheck\downloads`, usually on C:) has less than `details.needed_bytes`
   free, the VHD and a margin; say so, and run Show and Write again with `-Destination "<folder>"` on a
   drive with room that the developer names, or after they free space there.
   `setup.download_busy` (nothing is fetched): another Write still downloads into `details.path` (one
   started in the background earlier); wait for it to end, or stop it, then run Write again.
   `setup.vhd_no_drive` (nothing is fetched): the drive `details.drive` is not available on this machine
   (no such drive, no media, or locked); run Show and Write again with `-Destination "<folder>"` on a drive
   it has. The VHD file the build VM was
   made from resumes it, not a refresh: to refresh Windows from that same file, say to remove the build VM
   (`build_vm`'s name) in Hyper-V Manager and its folder, which holds its disk, by hand first; or use a new
   download (delete the file at Show's `path` first: a file there of the right size and SHA-256 is not
   fetched again).
   When that `path` is in the developer's Downloads folder (their own browser download), do not delete it:
   ask with `AskUserQuestion` first, or run Show and Write with `-Destination "<folder>"` elsewhere.
4. **The plan.**

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/New-DeskcheckGolden.ps1" -Mode Show -ProjectRoot "<project root>" [-Group "<group>" [-DisplayLanguage <tag>]] -SourceVhd "<vhd>"
   ```

   (`-SourceVhd` only from step 3.) `-DisplayLanguage <tag>` (a named group only): the group's lanes are to
   run in that Windows display language, because the developer named one for the group, or the lanes skill's
   `setup.display_language_not_in_golden` sent you here with it. The golden then holds its language pack (the
   plan's `quiet-and-base` installs it when the golden lacks it) and Write records `display_language` in the
   group's table, which the lanes skill uses. `setup.display_language_default_group`: the default group runs
   en-US; offer a named group. `setup.display_language_no_pack`: the pack of the asked or recorded language
   must be installed, and the machine file has no `[fleet.language_packs.<tag>]` table for it (the message
   names it); the developer adds it, with the cabs
   on a local volume (the elevated phase does not see mapped network drives), then runs this again.
   `setup.display_language_differs`: the group's finished lanes were made in another language; show its
   remedy, as given. `needs` names `source_vhd` and there is no `-SourceVhd` yet (a build VM left half
   made): go to step 3 for the VHD, then run this again with it. `setup.no_ip_block`: the nine
   address blocks are the other lane groups'; say so and stop, nothing changed. No `steps`: nothing to do;
   go to step 6. Otherwise show each step's `name` and `does`, say that it takes one to four hours, mostly
   Windows Update, and that an update round prints nothing while it installs: in a cold-install dry run on
   2026-12-10 the build VM (2 GB of memory, nested) ran three update rounds in 4 h, one cumulative update
   alone 2 h 24 min with no log line meanwhile. A silent round is not a hang. Show `other_commands` as
   given: they run in the guest as written.
   An old evaluation VHD (the 2022-02 one) takes two cumulative update rounds, because Windows Update offers
   the newer cumulative update only after the older one is installed: on a laptop on 2026-11-30
   `install-updates` took 72 minutes and the whole golden 84. The base is the cause, not a fault.
   `project-steps` also says whether the console account goes into Administrators: it does while a project
   the golden holds declares `"gui_user": "administrator"` in `gui-tests/prerequisites.json` (an application
   that asks for administrator rights), and a membership left from an earlier build is taken away when none
   does. Lanes made before the change keep the old account: make them again (`/deskcheck:lanes`).
   `database`: the project's database server is installed in the guest, with passwords generated and kept for
   this machine. Ask once with `AskUserQuestion`: build it now? `replace_lanes` gets its own question: the
   lanes there are removed (a lane in use refuses, `setup.lane_busy`) and `/deskcheck:lanes` creates them
   again afterwards. `replace_build_vm` gets its own question too: the build VM is made again and every
   project the golden held is provisioned again. It is asked for a Windows refresh and for a version rebuild.
   A named group's table may keep its files on another drive (`storage`) and skip the `.previous` copy
   (`keep_previous = false`); `does` of `golden-image` names the golden path and what happens to the old one.
   `rebuild` lists the engines: an installed engine cannot be changed in place, so a kept build VM cannot
   take a version that differs from the one it holds. Show each `engine` with its `recorded` and `asked`
   version, and say the rebuild needs the Windows VHD (step 3) and `-Replace`. A `reason` `recorded before
   exact versions` is a golden built before versions were asked: its `recorded` is unknown, so say that
   the rebuild installs the asked version. An entry with no `engine` is the guest's system locale or a
   language pack; its `reason` says which. For the system locale its `recorded` and `asked` are cultures
   (`en-US`, `uk-UA`) and its `reason` names the projects' ANSI code pages; the locale is set only when the
   build VM is made, so it needs the same rebuild. For a language pack `recorded` lists the languages the
   kept build VM holds and `asked` is the pack's tag: Windows takes a language pack only before its cumulative
   update, and the kept build VM may be patched already (by an earlier build, or by one that stopped in
   its patch or later), so the pack goes in on a fresh build VM, the same rebuild. A no: stop, nothing
   changed.

   `system_locale` is the guest's system locale, the culture of the one ANSI code page the projects ask for
   (`ansi_code_page` in the default application's table of their `deskcheck.toml`), `en-US` when none does.
   Say it with the steps. Another project of this golden is read from its golden record alone; its runner is
   never started. A record that holds no code page (written before the golden recorded one) is read as none,
   `en-US`: the plan says so on stderr in a line starting `warning:`; report it (running this skill from that
   project records its code page; a golden built from another project keeps that record without one).

   A `quiet-and-base` step whose `does` starts with `the language pack` installs the Windows language pack
   of the group's display language first (`[fleet.language_packs.<tag>]` of the machine file; the lanes
   phase sets the display language): say which. A pack must match the image's Windows build (Windows
   Server 2022, build 20348).

   `time_zone` is the guest's time zone: this host's Windows time zone (`Get-TimeZone`), so the guest's logs
   and screens read the host's clock. It is set when the build VM is made; a kept build VM keeps its own.
   Say it with the steps.

   `versions` is what the golden will hold: per `engine` the `version` and the `projects` that ask for it.
   `pinned` true is a schema 1 file's engine, Deskcheck's pinned default: its `version` is the one the
   golden installed before, or `null` when not known yet. Show it with the steps. The plan refuses, nothing
   changed, with an envelope whose `message` you report and whose `details` you show:

   - `setup.prerequisites_invalid`: a `prerequisites.json` (or a recorded project's, missing now) is not
     valid, or a `file` installer is missing or not its `sha256`. Show `details` problems, and tell the
     developer to fix the file; `/deskcheck:setup` step 2 asks. For a recorded project's missing file show
     `details.remedy`: restore the file, or remove that project's entry from `golden-projects.json`.
   - `setup.version_below_minimum`: a database version is under Deskcheck's minimum (PostgreSQL 13.0,
     Firebird 3.0). Name the minimum; the developer picks a version at or above it.
   - `setup.version_clash`: two projects of one lane group name different versions of an engine (or one
     is schema 1, and the other asks a version that is neither the pinned default nor the one the golden
     holds for it), or different `client`s of one server version (`details.clients`). They share one
     server, so one version (or client) must be settled, or the project goes to its own lane group; for
     schema 1, upgrade its file to schema 2 first. A client in another letter case, or with the same first
     three version parts, is the same client.
   - `setup.version_unsupported`: no driver family installs the version (`details` name the engine,
     the version and the families). A maintainer adds a family; the developer may pick a version of one.
   - `setup.code_page_clash`: two projects of one lane group ask different ANSI code pages
     (`details.code_pages`); a guest has one system locale. One code page must be settled, or the project
     goes to its own lane group (`-Group`).
   - `setup.code_page_unknown`: a project asks a code page with no culture the golden knows to set
     (`details.known` lists them). The developer corrects
     `ansi_code_page` in the default application's table.
   - `setup.language_pack_invalid`: a `[fleet.language_packs.<tag>]` table of the machine file
     (`details.machine_file`) cannot be read, or a cab of the pack this group needs is not there or not its
     SHA-256; the message names the table or the file. The developer fixes the table or puts the right file
     there (on a local volume: the elevated phase does not see mapped network drives), then runs this again.
   - `setup.runner_missing`: this project's runner (`details.runner`) is not there, so its code page cannot
     be read. Run the `setup` skill's step 4 here (`details.remedy`), then this again.
   - `setup.config_unreadable`: this project's runner could not read its configuration; `details.what`
     quotes what it said. Fix this project's `deskcheck.toml` (or run step 4 here), then this again.
5. **Build it.** Write the arguments, `{"ProjectRoot": "<project root>", "Group": "<group>",
   "DisplayLanguage": "<tag>", "SourceVhd": "<vhd>", "Replace": true}` (`Group` only for a named group,
   `DisplayLanguage` only as in step 4's plan, `SourceVhd` only from step 3, `Replace` only after a yes to
   step 4's own question), say that the one administrator prompt is for the golden phase (it creates the
   VM, writes into its disk, installs in the guest and seals the image), or, when the line below
   answers `elevated` true, that this runs elevated already, no administrator prompt:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase golden -Check
   ```

   Then run the phase in the background, since it outlives any tool time-out:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase golden -ArgumentsPath "<arguments json>"
   ```

   While it runs, read its `log` now and then and say which step it is on. Done: report the `result`'s
   `golden`, its `projects` and any `lanes_removed`. `previous_left` not null: the old golden's `.previous`
   could not be removed (`keep_previous = false`, the file was locked); say its path and that it can be
   deleted by hand. `lanes_removed`: until `/deskcheck:lanes` makes them
   again, this machine's GUI work has no VM to go to (a fleet readiness record stays as it is); say so,
   and go on with `/deskcheck:lanes` now. `setup.guest_unreachable`: the VM never answered;
   point to its log and to Hyper-V Manager. `setup.golden_step_failed`: name `details.step` and show the
   log's last lines; running this skill again goes on from that step. A re-run after a failed step passes the
   same arguments, the same `-SourceVhd` too: the build VM resumes. `setup.build_vm_exists` then means a
   different VHD; with `details.recorded_source` null it is a build VM made before the VHD was recorded:
   run again without `-SourceVhd` to resume it. A `message` that says the build VM was left half made (no
   step noted) is the exception: it cannot resume, so ask step 4's `replace_build_vm` question and run again
   with `-Replace`.
6. **Hand over.** A display language was asked for this run: give the lanes skill that tag too (it is not
   recorded yet when the golden held the language already and nothing was built), or the answer `None`.
   Called from `setup`: go on with `/deskcheck:lanes`. Otherwise say that `/deskcheck:lanes` creates the
   VMs next (again, when this run removed them), for the same group; a new group gets its
   `[fleet.groups.<g>]` table (golden and `ip_block`) from this run, and its processors per VM are asked
   there. A project now in the goldens of two groups runs in the one its `deskcheck.toml` pins. When this
   run's group is the default group, ask nothing: say that the project runs there unpinned, and that removing
   a `group` pin from its `[fleet]` table takes it back there (the runner refuses `group = ""`). When it is a
   named group, ask once
   with `AskUserQuestion` whether to pin this run's group, and say in the question that the pin goes into the
   committed `deskcheck.toml`, so it reaches every checkout (CI, colleagues), and that a machine whose
   `deskcheck.local.toml` has no `[fleet.groups.<g>]` table is then refused where it ran on its default group
   before. On a yes add `group = "<g>"` to the `[fleet]` table of the project's `deskcheck.toml` (the gate
   reads that pin at run time). `/deskcheck:lanes` then
   reads the pinned group (or, unpinned, the group the developer names) with `-Group`, where the state's
   `project_group` is that group, so the project's own step for its lanes runs there.
