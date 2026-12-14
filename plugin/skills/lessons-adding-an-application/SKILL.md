---
name: lessons-adding-an-application
description: Use when adding an application - bringing a new application under Deskcheck test - before you build it, choose UIA or an in-app adapter, pin its settings, or prepare the lane VM and golden image for it. Lessons on adapter blind spots per toolkit, patched test builds, language and settings pinning, guest session and scheduled-task traps, and Hyper-V checkpoint pitfalls.
---

# Lessons: adding an application

Traps the Deskcheck maintainers hit while bringing real applications under test, each with its fix. Read the
ones that match what you are about to do.

## Building the test build

- [Clean tagged clone](build-from-a-clean-tagged-clone.md) - fixed tag, no edits, output in the project; a
  pinned release download when the adapter comes in through the launch.
- [The patch only adds](adapter-patch-only-adds.md) - add the adapter; never patch a module out.
- [Exact adapter version](pin-the-adapter-version-exactly.md) - a floating version built the wrong adapter in.
- [LF patch files](patch-files-need-lf.md) - a CRLF patch fails `git apply` in an autocrlf clone.
- [Random UI content](pin-random-ui-content.md) - rotating texts keep a catalogue from ever being clean.
- [Run-time controls](name-controls-created-at-run-time.md) - a control made in code needs a name to be found.
- [Tracked files](restore-tracked-files-from-head.md) - restore what a build rewrote, keep an ignored file.
- [Unique exe name](give-the-test-app-a-unique-exe-name.md) - a common name collides with guest processes.
- [A case first](a-new-project-needs-a-case-before-a-dry-run.md) - the fleet refuses a project with no cases.
- [Scratch cases](put-scratch-cases-in-the-cases-folder.md) - the runner never reads `measurement/raw`.

## Choosing and checking the adapter

- [Measure, then choose](choose-the-adapter-from-a-measured-capture.md) - capture key windows on the fleet.
- [VCL under UIA](vcl-under-uia-is-partly-blind.md) - UIA missed edits and misread rectangles.
- [Handle-less controls](handle-less-controls-need-the-in-app-adapter.md) - a `TSpeedButton` has no handle.
- [FMX draws its controls](fmx-draws-its-controls-use-the-in-app-adapter.md) - UIA sees one empty window; use
  `adapters/delphi-fmx`.
- [Delphi on Android](android-delphi-apk-needs-the-api-31-emulator.md) - only the android-31 x86_64 image runs
  the APK; use the AVD script, the intent extras, `exec-out` and mind the snapshot.
- [VCL form by class](find-a-vcl-form-by-class.md) - `MainWindowHandle` is the empty `TApplication` window.
- [WinForms tool strips](winforms-toolbar-buttons-have-only-captions.md) - captions bind you to a language.
- [WPF window ids](wpf-window-without-xname-has-no-id.md) - no `x:Name` means no id.
- [WPF tab content](wpf-tab-content-needs-a-selected-content-host.md) - a custom tab control hides pages.
- [Shown pages only](only-shown-pages-have-controls.md) - capture each page as its own mode.
- [Repeated user controls](repeated-user-controls-are-ambiguous.md) - count them with `assert shape` instead.
- [Unnamed menu items](unnamed-menu-items-take-keys.md) - reach a nameless item with `Down`.
- [`drop` and OLE](drop-is-a-real-drag.md) - an OLE target that asks a box holds Explorer; answer it next.

## Pinning settings and machine state

- [UI language](pin-the-ui-language.md) - "Automatic" followed the regional format, not the display language.
- [Portable config](portable-config-pins-only-the-keys-it-sets.md) - a profile setting hid the start window.
- [Guest culture](guest-culture-formats-numbers.md) - a lane wrote `5,0`; take expected values from the lane.
- [Regional format](regional-format-is-a-group-setting.md) - a prerequisite cannot reach the console account.
- [Guest prerequisites](pin-guest-prerequisites.md) - COM servers and locale are not provisioned; of
  printers only the lane printer, the default only on an opted-in lane for a project with `[print] folder`.
- [Licences expire](licences-in-the-golden-image-expire.md) - record each lapse date in the golden image.
- [Seed catalogue](give-a-schema-upgrading-app-a-seed-catalogue.md) - an app that upgrades its database brings
  its own seed per version; take the backups on the lanes' SQL Server.
- [Database path in the app's INI](an-app-that-reads-its-database-path-from-its-ini.md) - point the INI at a
  Firebird 3 alias defined beside the engine with `$(this)`, so each machine opens its own reset copy (lane
  half observed, not measured on the file).
- [Stale file association](stale-file-association-shows-a-picker.md) - a hidden picker voids open-checks.
- [File dialog folder](file-dialog-folder-is-machine-state.md) - a bare file name is machine state.
- [Drag from Explorer](drag-from-explorer-needs-an-explorer-launch.md) - UIPI blocks drops into it.
- [Guest setup](declare-a-guest-setup-not-a-checkpoint.md) - declare `[fleet] guest_setup`, not a checkpoint
  of your own: that ties the project to one lane.

## Working in the guest

- [Session 1](drive-the-guest-desktop-from-session-1.md) - PowerShell Direct is session 0 and swallows input.
- [One script per walk](one-guest-script-per-walk.md) - the application dies with the task that started it.
- [Redirect in `-Command`](guest-task-redirect-needs-command.md) - `-File x *> log` writes no log and exits 0.
- [No environment](guest-task-gets-no-environment.md) - a scheduled task's input goes in a file.
- [Hide the console](hide-the-guest-task-console.md) - the task's console covers the application.
- [`Copy-VMFile`](copy-vmfile-is-one-way-and-one-file.md) - one file, host to guest only: push one archive.
- [Guest root](never-wipe-the-guest-root.md) - it holds machine-resident files that no push carries.
- [Reserve a lane](reserve-a-lane-with-a-held-lease.md) - hold its lease in one long-lived process.
- [Administrator rights](an-application-that-asks-for-administrator-rights.md) - `requireAdministrator`
  fails with 740: declare `gui_user` `administrator`, rebuild the golden.

## Lane VMs and checkpoints

- [Guest Service Interface](enable-guest-service-interface.md) - a new VM has it off and every push fails.
- [Old VM settings](checkpoint-restores-old-vm-settings.md) - verify inside the guest, re-take it.
- [Restore, then remove](restore-before-removing-a-checkpoint.md) - removal merges the dirty state.
- [Saved, not Off](restored-vm-is-saved-not-off.md) - poll a restored VM to `Off` before `Set-VM`.
- [`Stop-VM` refused](stop-vm-is-refused-by-a-limited-guest-user.md) - a limited guest user blocks it.
- [Two vCPUs](give-each-lane-two-vcpus.md) - one core made locators time out.
