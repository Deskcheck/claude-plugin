---
name: update
description: Use to update Deskcheck from a new release archive, or roll it back - install deskcheck-<version>.zip beside the earlier releases, switch Claude Code's deskcheck plugin to it, then after a restart copy the runner into the project and run doctor. Triggers on "update Deskcheck", "install the new Deskcheck archive", "roll Deskcheck back", /deskcheck:update <zip>, /deskcheck:update rollback.
---

# Update

This skill moves a project to another Deskcheck release: the release archive `deskcheck-<version>.zip`
installed beside the earlier releases (`%LOCALAPPDATA%\Deskcheck\releases\<version>`), Claude Code's
`deskcheck` plugin switched to it, the project's runner copied from it, and `deskcheck doctor` run. It works
from the project's root. A plugin change takes effect only when Claude Code starts again, and the skill text
that runs is the one of the plugin that is loaded, so the update has two phases around a restart:

- `/deskcheck:update <path to deskcheck-<version>.zip>`: phase 1 (install the release, switch the plugin),
  then the restart.
- `/deskcheck:update <version>`: phase 1 onto a release that is installed already (no archive), for example
  the one a rollback went back from.
- `/deskcheck:update` with no argument, after the restart: phase 2 (the runner and doctor).
- `/deskcheck:update rollback`: phase 1 onto the newest installed release below the plugin's version, then the
  restart and phase 2.

Every question goes through `AskUserQuestion`, one decision per question. Every script prints one JSON object:
read it with `ConvertFrom-Json`, never by matching its text. A script's exit 1 puts an envelope
`{"code", "message", "details"}` on stderr, and exit 2 is a usage error: report it, and stop. `deskcheck` is
the project's runner, `.deskcheck\bin\deskcheck.exe`, called by its path.

## Steps

1. **Phase, then version.** First the argument decides the phase: a path that ends in `.zip`, a version
   `x.y.z` or `rollback` is phase 1; none is phase 2. Anything else: say what the four forms are, and stop.
   Then run `deskcheck --version`; it prints the runner's version. No runner in `.deskcheck\bin`: the
   project is not set up for Deskcheck; say to run `/deskcheck:setup` and stop. In phase 1 refuse below 0.1.4,
   naming both versions (for example: the runner is 0.0.9, this skill needs 0.1.4 or later) and the way on:
   run `/deskcheck:update` with no argument first (phase 2 copies the plugin's runner into the project), then
   this `/deskcheck:update` again; and stop. The bare `<version>` form (no archive) installs nothing, so it
   skips that refusal (no runner check): else a project with an old runner and a stale plugin cache would be
   sent from phase 1 to phase 2 and back. In phase 2 a runner below 0.1.4 is the one this phase replaces:
   keep its version as the old one and go on.
2. **Where to go.** A path that ends in `.zip`: step 3. A version `x.y.z`: step 4, with that version.
   `rollback`: step 5. No argument: step 7.
3. **The archive.** Its name must be `deskcheck-<version>.zip`, with `<version>` three numbers; another name:
   say so and stop. An update is never "not checked": refuse an archive with no `<zip>.sha256` beside it,
   saying where the file was looked for, and stop.

   <!-- allowed: Test-Path -->
   ```powershell
   Test-Path -LiteralPath "<zip>.sha256"
   ```

   Then the release:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckRelease.ps1" -Mode Show -Archive "<zip>" -Version <version>
   ```

   `installed`: the release is installed already (the same version and build); it is used as it is, and the
   archive is not checked again. `install`: when `<version>` is not greater than the plugin's version
   (`version` in `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`), ask once with `AskUserQuestion` (going
   back is what `rollback` is for; the same version is a rebuilt archive of it); then run the same line with
   `-Mode Write` instead of `-Mode Show` (the developer asked for the update; no further question); its
   `sha256` is the archive's hash, checked against the `.sha256`. `setup.archive_mismatch`: show its
   `details` (nothing was unpacked) and stop. `setup.release_in_use`: say which process or fleet wrapper's
   lease holds the release, from `details.process`, ask the developer to end it, and run the line again. Any
   other refusal: report it, and stop. Then step 4 with `<version>`: its Show line compares Claude Code's
   cached copy of the plugin with the release, so a rebuilt release of the version the plugin comes from
   answers `reinstall` there.
4. **The plugin.** Claude Code's `deskcheck` marketplace moves to the release folder:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Switch-DeskcheckPlugin.ps1" -Version <version> -Mode Show
   ```

   This first answer, before any Write: `switched`: the plugin comes from that release already, and Claude
   Code's cached copy of it holds the release's files; when the plugin's version is `<version>` too, go on
   with phase 2 (step 7) now, else go to step 6. `switch` or `reinstall` (`reinstall`: the marketplace is at
   the release already, but Claude Code's cached copy of the plugin differs from it - `stale` names those
   installs - as after a release rebuilt at the same version): ask once with `AskUserQuestion`, naming
   `current` (with `current_version`), `target`, for `reinstall` that the plugin's cached copy differs from
   the release, `installs` (the plugin is removed and made again at each of these scopes and projects), any
   `skipped` (an install that is not made again: its project folder is gone, or on a UNC
   path that the claude found cannot work in), any `disabled` (it stays disabled there), with
   `fresh_install` that the plugin is installed nowhere now and will be installed at user scope, and that
   every open Claude Code session must restart afterwards (the plugin cache other sessions load from is
   rewritten); on a yes run the same line with `-Mode Write` instead of `-Mode Show`. It runs
   `claude plugin marketplace remove deskcheck` only when `current` is not null (it uninstalls the plugin at
   every scope; with no deskcheck marketplace the command fails, Marketplace 'deskcheck' not found),
   `claude plugin marketplace add "<target>"`, for each of `installs`
   `claude plugin install deskcheck@deskcheck --scope <scope>` in its `project` folder (user scope: any
   folder), and for each of `disabled` `claude plugin disable deskcheck@deskcheck --scope <scope>` the same
   way, and confirms the switch from Claude Code's files, the plugin cache included. A Write that answers
   `switched`: step 6, always, also when the plugin's version is `<version>` (the plugin that runs changes
   only at the restart). When Claude Code refuses to run the line, give the developer those commands to run
   in a terminal themselves, then run the Show line again: it must answer `switched`; then step 6.
   Refusals:
   `setup.marketplace_is_clone`: the plugin comes from a Deskcheck clone, a developer's own tree, which this
   skill never switches; say so (the release stays installed) and stop.
   `setup.release_not_installed`: name `details.missing` (and, with `details.clone`, that the folder is a
   Deskcheck clone), and stop. `setup.marketplace_not_restorable`: the marketplace's source is one a failed
   switch could not add back, so nothing was run; show its `message`, give the commands above to run by hand,
   and stop. `setup.claude_plugins_unreadable`: Claude Code's file `details.file` (its list of marketplaces or
   installs, or a settings file) is empty or does not parse, so nothing was run; show its `message`, and stop.
   `setup.no_install_left`: every install of the plugin is in `details.skipped`, so nothing was run; name
   them, say to install it by hand where it is used, and stop. `setup.release_unreadable`: a file of the
   release's plugin (`details.file`) cannot be read, so its cache could not be compared and nothing was run;
   show its `message`, and stop. `setup.no_claude_cli`: give the commands its `message` lists
   to run by hand, then run the Show line again (it must answer `switched`), then step 6.
   `setup.plugin_switch_failed`: show its `message`, which says whether the previous marketplace is back
   (`details.restored`; when it is not, the message lists the commands that put it back, one a line). With
   no previous marketplace (`details.previous` empty) the message names the marketplace the failed switch
   left (`details.leftover`), the commands that finish the switch and the one that undoes it
   (`claude plugin marketplace remove deskcheck`). Show the last lines of `details.output` too, and stop.
5. **Rollback.** The release to go back to is the newest installed one below the plugin's version:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Switch-DeskcheckPlugin.ps1" -Rollback -Mode Show
   ```

   `setup.no_earlier_release`: no earlier release is installed; say so, and stop (an earlier archive goes in
   with `/deskcheck:update <zip>`). Otherwise name `version` and `target` and go on as step 4 does from its
   Show answer, with `-Rollback` in place of `-Version <version>`. The release rolled back from stays
   installed: `/deskcheck:update <its version>` goes forward again with no archive.
6. **The restart.** The plugin moved in every project that had it: its local and project installs were made
   again at the new version (`installs`). Tell the developer to restart every open Claude Code session (each
   keeps the plugin it started with), and in this project to run `/deskcheck:update` again with no argument,
   which copies the runner and runs doctor. A release older than this skill has no `/deskcheck:update`: after
   a rollback onto one, run `/deskcheck:setup` there instead; its runner step copies that release's runner.
   The other projects keep their copied runners until their own `/deskcheck:update` with no argument (or
   `/deskcheck:setup`). Stop here.
7. **Phase 2: the plugin, then the runner.** First check that Claude Code runs the release it was switched
   to. The plugin's version is `version` in `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Switch-DeskcheckPlugin.ps1" -Version <plugin version> -Mode Show
   ```

   A `current_version` that is a release version other than the plugin's version: Claude Code has not been
   restarted onto the release it was switched to, or the switch did not take; say so, naming `current` and
   `current_version`, and stop: never report a runner `x -> x` as an update. `reinstall`, or a `stale` that
   is not empty, whatever the `status`: Claude Code runs a
   cached copy of the plugin that differs from the release (`stale`), as after a release rebuilt at the same
   version; say to run `/deskcheck:update <plugin version>`, which installs it again, and stop. Otherwise go
   on with the runner, whatever else the `status`: a `switch` with `current_version` the plugin's version
   or empty is a marketplace outside the releases folder (an unpacked archive added by hand, or GitHub),
   which `/deskcheck:update` did not install. A refusal does not stop this phase either:
   `setup.marketplace_is_clone` (the plugin comes from a Deskcheck clone), `setup.release_not_installed`
   (no release of the plugin's version is installed) or another one (name its `code`); go on. Then the
   project's runner, copied from the release of the plugin's version:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckRunner.ps1" -ProjectRoot . -Mode Show
   ```

   `built`: the runner is the plugin's version already; say so. `build`: run it with `-Mode Write` instead of
   `-Mode Show`. `setup.no_deskcheck_source`: there is no release of the plugin's version to copy the runner
   from, so the plugin was not installed by `/deskcheck:update`. When the Show line above answered a `status`
   (`releases\<plugin version>` is installed), say to run `/deskcheck:update <plugin version>`; when it
   refused, `setup.release_not_installed` or any other code, say to run `/deskcheck:setup`; stop.
   `setup.build_failed`: report its `details`, and stop. A `source_kind` of `clone`: the plugin comes from a
   Deskcheck clone, whose runner is built from it.
8. **Doctor.**

   ```powershell
   deskcheck doctor
   ```

   Report what it says, and end with the runner's old and new version - the old one step 1's, the new one
   the `version` of step 7's last answer from `Install-DeskcheckRunner.ps1` (the Write's when it ran, else
   the Show's): for example "runner 0.0.9 -> 0.1.0, doctor passed".
