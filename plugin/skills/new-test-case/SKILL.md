---
name: new-test-case
description: Use to author a new Deskcheck GUI test case - interview the developer about a scenario, write the test files it needs (catalogue entries, steps, the case, its suite placement), then capture, check and run them on the fleet first, inside a bounded fix loop. Triggers on "new gui test", "add a gui test case", "catalogue a form", "record a case", /deskcheck:new-test-case.
---

# New test case

This skill interviews the developer, then writes plain test files in Deskcheck's test-file format v1. The
format has no variable, condition, loop or parameter, so near-identical steps are written out again, not
templated: writing them is this skill's job. Nothing it writes needs the runner, or this skill, to read it
again later - a hand-edited case and a case written here run the same way. It is a plugin skill, not runner
code: the runner never knows it exists. A case and a step are the same kind of file, a suite lists cases in
order, and a catalogue is one form's control positions. Where this page is unclear, the format's documents
decide (`docs/format-v1.md` and `docs/cli.md` in the Deskcheck source: the installed release folder or a
clone). GUI work goes to the fleet first ("Fleet or desktop"): while the machine has a fleet readiness
record, every capture, check and run goes through the fleet, which drives the application in a lane VM;
the exit code is the verdict.

## Steps

1. **Version.** Run `deskcheck --version`; it prints the runner's version. Refuse below 0.1.5, naming
   both versions (for example: the runner is 0.0.9, this skill needs 0.1.5 or later), and stop. A
   `deskcheck` that is not on PATH is at the path the project's notes give: `[agent] notes` in
   `deskcheck.toml` names that file.
2. **The project's notes and folders.** Run `deskcheck config --resolved --json` and read `agent.notes`:
   the project's notes file, relative to the folder that holds `deskcheck.toml`. Read all of it before
   going on. It names the paths of `deskcheck` and `deskcheck-fleet`, the settings a run passes and the
   project's own authoring rules (names, where a case lives, what a case must declare) - follow them, and
   stop where they say so. No `agent.notes`, or no such file: say so, then use the plain names. From the
   same output take `tests`, the test root (written `<tests>` below), `cases`, the folders a case may live
   in, and `database.provider`, which is set when the project has a database.
3. **Fleet or desktop.** Look for the machine's fleet readiness record ("Fleet or desktop"); it decides where
   every capture, check and run of this session goes.
4. **Interview** the developer until every question of "The interview" has its answer. Write nothing before.
   Called by the setup skill for a project's first case, "First case from setup" answers them all.
5. **Catalogue** each form whose controls the case needs and its catalogue lacks ("Catalogue entries").
6. **Write** the steps, the case and its suite placement ("The grammar" to "Suites and fixtures").
7. **Check and run** them where step 3 decided, inside the bounded loop ("Check and run").
8. **Prove it can fail.** Run each case this session wrote or changed once more with one control change
   that must turn it red, and put the file back ("Prove the case can fail"). A case that stays green under
   its control verifies nothing.
9. **Report** the files written, the last passing run's verdict and provenance as the gate skill reports
   them, the control run of each case (what was altered, its run id and the line that failed) beside the
   passing run's id, each fix the loop made and why, the pictures read, the ways to stop a long-running
   action that have no case (question 8), and that enrolling the suite is the developer's call. Call it the
   control run in the report, in those words. A case
   without a failed control run is reported as "not proven to fail", never as verified. The report says which
   runs were on the desktop; a desktop run and a fleet run are equal: each verdict counts as much.

## Fleet or desktop

Before the first capture, check or run, look for the fleet readiness record, the file that says this machine
runs its GUI work in the fleet:

<!-- allowed: Test-Path -->
```powershell
Test-Path "$env:ProgramData\Deskcheck\fleet-readiness.json"
```

- **A record exists** (`True`): every capture, check and run goes through the fleet, with the settings the
  notes give - never the runner on the developer's desktop, not even when the fleet is not healthy (report
  what the fleet says instead). Only when the fleet really cannot do a step, say what it cannot do and ask
  the test author for an exception: it is theirs to give, and the host rule asks them on the desktop call
  itself.
- **No record** (`False`): capture, check and run on the desktop, with `deskcheck` itself. A run on the
  desktop and a run on the fleet are equal: each runs the case and its exit code is the verdict. Say in the
  report that it ran on the desktop.
- **Called from setup's step 8 with `where: fleet`** ("First case from setup"): capture, check and run
  through the fleet, as with a record, even without a record: setup writes the record after that run
  passes, never this skill. Wherever this page says "with a record", it means this call too, and no passage
  "without a record" applies to it.
- **Never write, move or delete the record**, and never ask the developer to: a person adds it and removes
  it from an elevated prompt.

## The interview

Ask, in your own words, until you have all eight answers. Do not guess at any of them.

1. **Which form, or forms, does the scenario use?** - the form's id as the application's adapter reports
   it, the name its catalogue file carries (`MainWindow`, `EditDialog` in the samples), never a caption.
2. **Which controls does the developer act on, and what does each action do?** - a click, a double
   click, typed text, a key chord, a wheel notch, a drag from one control onto another, or files dropped on
   a control.
   Ask for the control's name if the developer only knows it by sight; do not invent one.
3. **What proves the scenario worked?** In a project with a database: the stored-data assertion, a
   single-value SQL query against the project's reserved test database and what it must equal, or that
   it must be not-null or null. Without a database: the assertion that states the outcome on the screen.
   A case that acts and never asserts is a vacuous pass - do not close the interview without one, and in
   a project with a database without one `assert sql` line.
4. **Which suite does it belong to, and what must be prepared first?** - an existing suite in
   `<tests>/suites/`, or a new one. `# fresh-preparation: true` only if the scenario needs a fresh start
   immediately before it (the database restored and the application started again). A state beyond the
   seed is a fixture: agree here the existing fixture the suite uses, or the new one to write, before the
   first file is written.
5. **Does any point of the scenario need a picture?** - two verbs, and the difference matters:
   - `shot <label>` is evidence only: filed for a person to read later, never compared, so it can never
     fail a case. Use it where a reviewer would want to see a state a failure report can only describe
     in words (a filled-in form before it is saved). `compare --page` lines up two runs' pictures by the
     shot's label (`form-2` when a label is used again), so name the state a shot shows (`order-saved`).
   - `look <label> <Form> [<Control>]` is an oracle: the run compares the picture with a committed
     baseline every time and fails the case on a difference. Use it when the picture itself must be
     right - always so under question 7.

   Either comes in addition to an outcome assertion, never instead of one. Not every case needs one: ask
   rather than add one by default.
6. **Does the case replay a numbered check from a manual test handbook?** If so, it carries a
   `# check: <Id>` header and the run reports it by that id: the handbook's own id, one token of letters,
   digits, `.`, `-` or `_`, unique across every committed case. A project that numbers its checks one way
   states the shape in `[deskcheck] check_ids` of `deskcheck.toml`, and the run refuses an id outside it.
   Not a handbook check: leave the header out; never invent an id.
7. **Can the runner read what the check says to look at?** - ask whenever the answer to 5 was a
   picture. Some expected results have no window handle at all: text inside a print preview, a grid
   cell's wording, a panel drawn at run time. If the picture is the only evidence for the thing itself,
   take it with `look`, not `shot`: the outcome assertion carries the data half of the verdict and the
   baseline the screen half (the project's notes may ask for a declaration beside it). The baseline is
   added with `deskcheck approve` once the picture has been read ("Pictures"). Ask at the moment the
   developer reaches for a picture; that is when they know the answer.
8. **What happens when the user stops a long-running action in the middle?** - ask for every action of the
   scenario that still works a second or more after the click (an import, a report, a calculation), once for
   each way out: the user closes the form, and the user cancels (a Cancel button, `Esc`). For each: may the
   user do it at all, does a message box ask first, what is on the screen after it, and what is in the
   database or the files - nothing, all of it, or the part done so far? Then ask which of these get a
   case of their own now (both, one or none); name the rest in the report as not tested. For a case, ask too
   how long the action takes and what shows that it runs and that it has ended: a status text, a control that
   is disabled meanwhile, a first row in the table. No action runs that long: nothing to ask.

**What the answers to 3 and 5 become.** Where there is a database, the stored-data assertion is the only
kind that outlives the run - but an assertion may also read the screen (a form's shape, a multi-step
editor's step, one control's live values, the common dialog or input box in front) or name the message box
that is up; "Assertions" has the whole vocabulary. Ask question 3 as "what proves it, in the database?"
first, where there is one, then what on the screen the developer would otherwise have to look at: that
second answer is usually one or two screen assertions, each replacing a screenshot somebody would have had
to judge.

**What the answer to 8 becomes.** A case that stops an action in the middle proves two things besides the
outcome. The action still runs: assert the sign of it directly before the line that stops it, or a case
whose action had already ended, or never began, can pass too. The action has ended: wait for the sign of it
before the stored data is read, or a count of 0 holds before a late write. No sign for one of them: a
`pause` before the stop, or one longer than the whole action before the data is read, and the report says
which of the two the case does not prove. When closing the form ends the application (its main window), the
closing line is the case's last action and ends with `exits` (`key MainWindow Alt+F4 exits`): below it only
`sql` and `file` assertions are legal, and the next case of the suite needs `# fresh-preparation: true`.

**A recording.** If the developer hands over a case written by `deskcheck record <case-path> --attach`
(against an application they started by hand), read it as source material for the actions only: the exact
control names and the typed text it caught. A recording is never a source of catalogue entries - the
recorder takes an action's form from the foreground window, which is unreliable for entries - and never a
finished file: still ask questions 3, 4 and 8, and still derive the assertions and the suite placement
yourself.

## First case from setup

The setup skill calls this skill for a project's first case, and hands over three things: the main
window's form id (`<MainForm>`), the id of an existing control on it that opens a window (an About or Help
button or menu item), and the opened window's form id (`<OpenedForm>`; for a window with no id of its own,
setup has given it an alias in `[windows]` of `deskcheck.toml`); from its step 8 it hands over a fourth,
`where: fleet`: every capture, check and run of this mode then goes through the fleet ("Fleet or desktop"),
record or not. Nothing is added to the application for
this case: it is a click on the existing control, and the opened window is the proof. With those answers
the interview is done, and this skill asks nothing more:

1. The forms: `<MainForm>` and `<OpenedForm>`.
2. The action: a click on the existing control, after `window <MainForm>`.
3. The proof: `window <OpenedForm>`, then `assert window <OpenedForm>.shown == true` - the window opened.
4. The suite: `first-case`, a new suite of this one case. No fixture, and no `# fresh-preparation: true`.
5. The pictures: `shot first-case-opened` after the opened window's `window` line, as evidence; no `look`.
6. No `# check:` header: the case replays no handbook check.
7. Nothing to ask: there is no `look`.
8. Nothing to ask: the click only opens a window.

**Capturing on the desktop** (no fleet readiness record, and no `where: fleet`): setup has already told the
developer that the application is driven on this desktop, so this mode captures both forms itself, with the
runner starting the application, instead of asking the developer to start it and attach. Each form gets its
declaration first ("Catalogue entries"), skipped where its catalogue already has entries:

1. `<MainForm>`: the header `# catalogue: <MainForm>` and `# window: <W>x<H>` (any size, e.g. 800x600:
   capture writes the measured one), then `deskcheck catalogue <MainForm>`. Read it back;
   the control setup named must be one of its entries.
2. `<OpenedForm>`: a step `open-<opened-form>` (`window <MainForm>`, then the click on the control), where
   `<opened-form>` is the form id in lower-case words joined by `-`, since a step name is `[a-z][a-z0-9-]*`
   (`open-edit-dialog` for `EditDialog`); and a declaration with `# path: open-<opened-form>` under its
   `# window:` line, then `deskcheck catalogue <OpenedForm>`: the capture replays the step, so the window is
   open when it looks.

**The control must be in the catalogue.** After `<MainForm>`'s capture, on the desktop or on the fleet, read
it back. The control setup named is not one of its entries (the source creates it later, or hides it):
choose a visible control of that catalogue whose click runs the same handler in the source, or ask the
developer with `AskUserQuestion`, and use that control.

Then write, check, run and prove as always, steps 6 to 9, where step 3 decided; the case may `include` the
step. The control of step 8 is the input: the click taken out, so the line `window <OpenedForm>` must fail.
The report names the suite `first-case` as the developer's to enrol.

## Catalogue entries

An entry is a measured fact about the running application: never typed from memory, never accepted when
dictated. For every control from question 2 that `<tests>/catalogues/<Form>.catalog` lacks, capture the
form where "Fleet or desktop" decided.

**With a record, capture on the fleet**, reaching the form by its path: write the catalogue's declaration
(below) with the `# path:` steps that bring the form on screen from the start (between two steps the replay
waits for the form the next step first acts on, so a path step needs no closing `window` line), then run

```
deskcheck-fleet -Arguments 'catalogue <FormName>'
```

with the settings the notes give. The lane prepares and starts the application, replays the path, captures
the form, and brings the catalogue home: its `Catalogues:` line names the folder. Read the file back. A
form no path can reach is the case for the test author's exception, never for a capture by hand.

**Without a record, the developer captures on the desktop:** ask them to bring that form on screen in an
application they started by hand, and to run:

```
deskcheck catalogue <FormName> --attach
```

It asks the application's adapter for the form's controls and writes that form's catalogue alone. It
refuses, writing nothing, when the adapter does not answer, the form is not on screen, two controls carry
one name, or the display fails the capture's precondition (the refusal names it). With `--attach` nothing
is prepared, started or closed: the form must be on screen in the state its catalogue declares. A test build
with an in-app adapter (any adapter but `uia`: Delphi VCL and FMX (`http-loopback`), WinForms, WPF, Win32, Qt,
Python, Java) listens only when it was started with `DESKCHECK_ENDPOINT=http://127.0.0.1:8099/` in
its environment (started without it, it is an ordinary application), so tell the developer to start it that
way. Wait for the developer to say it ran, then read the file back - do not go on a promise.

A captured catalogue looks like this (lines from the DelphiDemo sample's `MainWindow.catalog`):

```catalogue
# catalogue: MainWindow
# window: 706x609
edtName  27,92,200,23
btnSave  27,232,100,28
tabDetails  17,82,672,270  hidden
grdContacts  247,92,430,200  hidden
mnuEditOpen  menu
```

A trailing `hidden` marks a control that was not visible at capture - most often one on a page that was not
the active one. **Never act on a `hidden` entry without first bringing its page or panel on screen earlier
in the case**: on a build that cannot confirm identity live the runner refuses such an action outright, and
`check` reports a catalogued-visible control that is invisible live as stale. A `menu` line is a menu item:
it has no rectangle, and a case opens its menu (one `click` per level, `rclick` for a popup) before it
clicks it. A menu item without an id (UI Automation: WinForms, Win32) is named by its whole caption path from
the top menu - `"Tools"  menu` in the catalogue, `click ToolsWindow "Tools"` then
`click ToolsWindow "Tools"/"Greet"` in the case - never by its last caption alone. Only the items on screen at
capture are catalogued; a deeper item below a catalogued menu line needs no line of its own. A popup menu's
items are catalogued in a mode whose `# path:` opens the popup, and clicked in that mode
(`click ToolsWindow.popup "Clear"`).

**A new catalogue, or a new mode of one, needs its declaration first:** capture refuses a catalogue whose
file it cannot find. Write the header yourself, with no entries below it - `# catalogue: <Form>`,
`# window: <W>x<H>` (the size you expect; capture writes the measured one), then, as needed, `# mode:`,
`# addressed: by-name`, `# fixture:` (the state it is captured in) and `# path:` lines (the steps that
reach that state, replayed in order). A header with no entries is a stub - a run skips it with a warning
and `check` refuses it - until a capture fills it.

**`--mode <name>`** writes `<Form>.<name>.catalog`, with a `# mode: <name>` header, for a form that opens at
several shapes depending on what it was opened to do: a list, a question and an answer editor in one form,
three sizes and three control sets. A mode names what the form was opened to do, never its size
(`[a-z][a-z0-9-]*`). A case writes the mode where it means it: `type <Form>.<mode> <Control> "<text>"`.
Modes are told apart by the live window size, so two modes of one form may not record the same size.

**`--by-name`** declares a mode whose size another mode already records: the escape for a form whose modes
cannot be told apart that way. In the DelphiDemo sample, `MainWindow` shows its General and Details pages in
one window of one size, so a catalogue of the Details page is a mode reached by name only - this
declaration, then the capture with the Details page on screen:

```catalogue
# catalogue: MainWindow
# window: 706x589
# mode: details
# addressed: by-name
# path: open-details-page
```

```
deskcheck catalogue MainWindow --mode details --by-name --attach
```

Every re-capture of such a mode passes `--by-name` again: a capture without it refuses the declaration's
`# addressed: by-name` line rather than write the file without it. Such a catalogue is never resolved by
size. A case reaches it only by writing the mode
(`click MainWindow.details lstItems`), and what tells it apart instead is the per-action identity guard,
which asks the live application which control owns the point before the click lands. Ask for `--by-name`
only after a plain `--mode` catalogue was refused for sharing its size with another: it is not the default.

## The grammar

Every line of a case or a step is one of the actions below, an `include`, or - in a case only - an
`assert`. A line starting with `#` anywhere in the body (after the header) is a comment, ignored by the
reader: use it to record why a coordinate or a control was chosen, the way the `@ dx,dy` example below
documents its offset.

| Kind | Line | Notes |
|---|---|---|
| `click` | `click <Form> <Control> [@ <dx>,<dy> \| obscured] [once]` | left-clicks the control. `@ dx,dy` is an offset inside the control's own rectangle, never a position measured from the form. `obscured`, in the offset's place - never beside it: a control another control is drawn over (below). A last word `once` (on `click`, `dblclick` and `type`) means the action is never delivered twice: if a dismissed modal may have eaten it, the case fails instead of re-issuing it - write it on anything a second press repeats (a submit, a payment). `interfered`, a conformance marker, also takes the offset's place, and is refused beside `once` |
| `dblclick` | `dblclick <Form> <Control> [@ <dx>,<dy>] [once]` | as `click`, double-clicked - typically to enter a value in a grid cell, the catalogue holding one rectangle for the whole grid |
| `type` | `type <Form> <Control> "<text>" [@ <dx>,<dy>] [once]` | always names a control; the text is any UTF-8 text, written as the application shows it, in any script; the text is quoted, so `"once"` is text, never the marker. One exception: `type Dialog FileName "<file>"` is resolved, not typed as written - write the file's bare name, and the run types its absolute path from the folder the case's own tree declares in its `dialog-fixtures` file (`layout.dialogFixtures`, beside the case's folder: a `# dialog-fixtures` header and one folder line, relative to the project root). A name not in that folder ends the case before it acts; a tree with no declaration is refused, naming the file to create - write it with the tree's first such case. In a step of a catalogue's `# path:` the `dialog-fixtures` file is the one beside the runner's own case folder (`layout.harnessFeature` in the first `cases` glob's wildcards). A file the case SAVES (a Save dialog) takes the last word `new`: `type Dialog FileName "<name>" new`, a bare name only (no folder part, not blank, no trailing dot or space, no device name such as `CON`), on that line only, never in a sign-in step and with no offset (no `Dialog` line takes one); the run types `<case run folder>\saved-files\<name>`, new and empty for every case of every run, so a second run never meets "already exists". A later plain `type Dialog FileName "<name>"` in the same case reopens it; a line before the `new` line still means a fixture, and a name that is both saved and a fixture is refused - rename one |
| `key` | `key <Form> <KeyChord> [x<n>]` | a chord on the named form: `Ctrl+N`, `Ctrl+S`, `Alt+F4`; `x<n>` presses it `n` times, 2 to 100 (`key Main Down x3`). A letter or digit, or `Enter Tab Esc Del Backspace Insert Apps Space Up Down Left Right PageUp PageDown Home End F1`...`F24`, the keypad's `Num0`...`Num9` and `NumDecimal` (the full list: `docs/format-v1.md`), and `Alt`, `Ctrl` or `Shift` alone - a bare modifier is a keystroke of its own (it opens a menu bar that has no accelerators) |
| `wheel` | `wheel <Form> <Control> <WheelChord> [@ <dx>,<dy>]` | one mouse-wheel notch with the pointer over the control: `Up` or `Down`, optionally after `Ctrl+`, `Shift+`, `Alt+` (`Ctrl+Up` zooms many forms). Positioned like a click, and the form must own the foreground; no `obscured`, no horizontal wheel |
| `menu` | `menu <Form> <Item>` | chooses one item of the form's main menu by its component name, never a caption: the run posts the item's own command to the form, so no menu is opened and the focus does not matter. A hidden or disabled item, a submenu header and a popup-menu item fail the case; no catalogue line needed, no offset |
| `clear` | `clear <Form> <Control>` | empties a field as a user does with the keyboard: clicks into it, goes to the end and presses `Backspace` once per character, then reads the field; one that is not empty (a mask, a read-only field) fails the line. Before a `type` into a field that may hold text. Every character is a key press, so a long memo takes long |
| `tab` | `tab <Form> <PageControl> <Page>` | brings the named page of a page control up - the way past a tab strip, which no click can select (its pixels answer the form). Both names must be catalogued; the page is usually `hidden` until then. The run tries the tab indices until the application reports the page visible, so a hidden sheet before it does not matter; no offset |
| `window` | `window <Form> [zoomed] [if-present]` | waits for the form to appear and its rectangle to stop moving, then checks its size against the catalogue. A window of the application that the case already drove, still in front of the form, gets up to 10 s to go; if it stays, the run writes `still covered: ...` and the next step decides (no such wait behind a message box, a common dialog, an allow-listed window, the form's own host when it is embedded, the window that owns the form, a form the case did not drive or another process, nor for `window Dialog` or the sign-in main-window hold). A case that opens a new form, or starts by only looking at one, needs it before acting on it. `zoomed` skips only the size check, for a form that reopens at a stored zoom level; a size the case itself changes later (a `wheel` zoom) is never checked again |
| `wait` | `wait <Form> [gone]`, `wait <Form>.<control> enabled` | `gone`: waits until no window of the form is on screen (two reads), within 240 s; fails at once when the application ends or a message box or common dialog comes up in front while the form may still show (one up once the wait read the form gone - also when the form closed before the wait began - is left to the next line, so `wait <Form> gone` then `dismiss <box>` works; a form shown again after a gone read fails on the box, and so does a second gone-wait in a row whose form never shows when the first one left it the box; under `uia`, `wpf`, `winforms`, `win32`, `qt`, `python`, `java` and the other bindings that read window ids from the live window, any window the project does not catalogue counts as a box); answers an allow-listed window and goes on; any other window in front (the next form, an error window of the application's own class; a form the case drove never counts) is left to the next step's check, so write `window <Next>` before asserting on the next form - at the case's end the next form is judged unless the project catalogues it; after 240 s the failure names a window in front that disables the form; it never re-issues a click a box swallowed, so a box that eats the closing click fails it after 240 s - use it after the action that closes a window only when the application's work returns (a wizard's commit), not `pause`. Without `gone`: the form is already on screen and busy with its own long work (it disables itself): waits until it is enabled and the application answers again, both for 1 s, within 5 minutes - for a measured or slow step, never instead of `window`. A form not on screen, or a window that comes up in front of it, fails at once. `<Form>.<control> enabled`: waits until that catalogued control is enabled for 1 s, within 5 minutes - for a form that shows while it still loads and keeps a control disabled (`type` waits only 5 s for its control; the launch line says the main window is `shown`, not that the application is ready); a read that cannot say waits on; the form gone or a window in front fails at once |
| `pause` | `pause <seconds>` | waits that many whole seconds (1-60) and does nothing else - only for an application's own timer that no window or control shows (a search index that updates 10 s after a change); a window, a busy form or a message is waited for with `window`, `wait` or `dismiss`, never with `pause` |
| `sql` | `sql "<statement>"` | runs one statement in the suite's database mid-case, as another user would (own connection, committed at once) - for a record changed under an open form; guarded like `prepare sql`; an error or more than 30 s (a lock the application holds) fails the case, a refusal while the connection opens or after the statement ends the suite; not in a sign-in step; refused before the run in a project without `[database]`; it cannot expect a failure or read a result - use `assert sql`. A statement over several lines stands between two lines of three quotes (`sql """`, the lines, `"""`), its own quotes written once |
| `clipboard` | `clipboard "<text>"` | empties the clipboard and puts a known plain text on it, before an action whose clipboard an `assert clipboard` then reads |
| `run` | `run <name>` | runs a program `[processes.<name>]` declares (a sync tool, a script that resets an outside database) and waits for it; exit 0 within its limit passes, anything else fails the case |
| `shot` | `shot <Label>` | files a labelled evidence picture at this point; never compared, never a substitute for an outcome assertion |
| `look` | `look <Label> <Form[.mode]> [<Control>]` | waits for the form as `window` does, photographs its rectangle (or the one control's) until two pictures agree, and compares it with the committed baseline `<Label>.png` in the case's baselines folder; a missing baseline, a size difference or too many differing pixels fails the case. The label comes first. An optional `<Label>.mask` beside the baseline leaves varying rectangles out ("Pictures") |
| `dismiss` | `dismiss <MessageName> [if-present]` | waits for a message, confirms it is the one the project's `messages` file records under that name, files a picture of it, presses Enter and carries on. One-button messages only |
| `answer` | `answer <MessageName> <role> [if-present]` | `dismiss` for a message offering a choice: confirmed the same way, then the button the case names is pressed - on a box Windows draws (`#32770`) by the button's dialog id, on the application's own message box through its adapter. `<role>` is one of `ok cancel yes no abort retry ignore`, and one the entry offers; anything else is refused before the case acts. Roles, never captions: the same button's caption changes with the Windows display language |
| `drag` | `drag <Form> <FromControl> [@ <dx>,<dy>] onto <ToControl> [@ <dx>,<dy>]` | presses on the first control and releases on the second, both on the one form. `onto` is required; each end is a named control with an optional offset inside its own rectangle |
| `drop` | `drop <Form> <Control> "<file>" ["<file>" ...]` | drops files on the control, as from the Windows shell. Bare names only, committed under `<tests>/files/` and resolved there before the case acts; no offset (a drop handler never reads the point) |
| `include` | `include <StepName>` | splices a step in exactly as written; a step may include another step, but never itself, through other steps either |
| `assert` | `assert <subject> <target> <op> [<expected>]` | case only - the outcome oracle; a case needs at least one ("Assertions") |

**Every dialog the case causes is planned in the case.** Anything a run meets that the case did not plan,
and the project's `interruptions` allow-list does not name, fails the case, naming the window, with a
picture. So a message that is merely in the way is planned exactly like one the check is about: `dismiss
<name>` for a one-button message, `answer <name> <role>` for a choice, or `window <Form>` and
`key <Form> <chord>` for a window that is a form rather than a registered message (`window EditDialog`, then
`key EditDialog Esc`). `dismiss` is an acting line - judged where it stands, not after the case's last
action - so a check that meets three refusals one after another names all three. The name must already be a
measured entry of the `messages` file; a name that is not there is refused before the case acts, naming the
line.

**`if-present`** is one optional last word on `dismiss`, `answer` and `window`, and on nothing else (a parse
error on any other verb). With it, a box or form that is not showing within 5 s is a no-op that passes,
listed in the report under `Skipped (not present):`; one that does show is handled exactly as without the
word. A skipped `window <Form> if-present` also skips the following lines aimed at that form, up to the next
`window` line, so `window EditDialog if-present` and `key EditDialog Esc` are one block that runs only when
the dialog is up. It exists for boxes that come and go with the data, such as a start-up notice the
database decides; a dialog the case causes is still planned by the case. The name must still be a measured
`messages` entry: the word relaxes presence, never identity. Without it every action is strict, and an
absent box or form fails the case. Never use it to make a check pass that should see the box: a case about
a message names it without the word.

On a `window InputQueryForm` line - the application's input box, where its adapter reads one -
`if-present` may be followed by a text qualifier: `window InputQueryForm if-present text "<fragment>"`. The
line, and the lines aimed at the form after it, then apply only when an input box is showing and its
caption or one of its prompts contains the fragment (case-sensitive, verbatim); a box showing without it is
skipped like an absent one, listed as `skipped`. The qualifier is refused on any other line or form, with
an empty fragment, and with anything after the fragment.

**`dismiss` presses Enter, so it may only name a one-button message.** A message offering Yes and No is
answered with `answer <MessageName> <role>`, the same verb with the key replaced by a named button - and it
is what to write whenever the check is about the decision. Do not write the answer into the project's
`interruptions` file instead: an allow-list entry is a standing permission every suite inherits for the
life of the file, and it only fires when the interruption watch looks (format v1, `interruptions`, says when
it does). The watch does not look before assertions written between two actions, so a message in front of
them is not answered by it before they read the form under it.

**A `shot` is an action**, so the interruption judgement runs before it: an unplanned message in front of a
shot fails the case there. Photograph a message through `dismiss` or `answer`, which file their picture
themselves. A case that ends on a message needs no shot: the run photographs any assertion that does not
hold.

A `shot` of a dialog the project has catalogued needs no `window` line before it: a form with a committed
catalogue in front of a `shot` (or a `pause`) is not an interloper. A window no catalogue knows, in front of
a `shot`, still fails the case, and an `interruptions` entry that covers it is handled first, as before.

**`obscured` is declared, never discovered.** Some controls are covered by another control drawn over them,
so the hit test answers the covering control and an injected click never reaches the target. In the samples,
`btnOver` covers the right part of `btnUnder`. `click MainWindow btnUnder obscured` posts the button
messages to the control's own window instead, finding it by name through the catalogue and refusing when
two descendants match. An undeclared click over a covered control still fails, and loudly: the
exception is visible in the committed text and cannot spread.

**A worked `@ dx,dy` example.** Where the uncovered part of a control is enough, an offset inside its own
rectangle reaches it, and a comment right above the line records the assumption, so a later reader (or a
re-layout that moves the cover) sees it instead of a bare coordinate:

```step
# step: press-under-beside-over
# btnOver covers the right part of btnUnder, so btnUnder's centre belongs to btnOver. The offset
# 20,20 lands inside btnUnder's own 120x40 rectangle, left of btnOver's edge 60 px in; a layout
# that moves btnOver re-points this click without a word.
window MainWindow
click MainWindow btnUnder @ 20,20
```

An assertion is evaluated where it is written: after the actions above it, with the retry window, and before
the action below it. A case can assert a form and then close it; a mid-case assertion that does not hold stops
the case.

## Assertions

`sql` reads the database and is the only subject that outlives the run: in a project with a database every
case has one. The others read the live application through its adapter, and each one replaces a screenshot
a person would otherwise have had to judge.

| Subject | Line | What it asks |
|---|---|---|
| `sql` | `assert sql "<single-value query>" == <value>` | the database. `not-null` and `is-null` are legal here and nowhere else; `!=` on every subject but `process`. A cell that holds RTF (a saved rich edit) reads like an .rtf file with `rtf.<selector>` after the query: `assert sql "<query>" rtf.line[2] == "Kyiv"` (`rtf.lines`, `rtf.line[N]`, `rtf.format[N]`, `rtf.align[N]`), so the old and the new control's RTF compare alike. Over several lines: `assert sql """`, the lines, `""" == <value>` |
| `clipboard` | `assert clipboard <reading> == <value>` | the session's clipboard when the line runs: `lines` and `line[N]` (its plain text, as a text file's), `text` and `rtf` (`yes`/`no`: is plain text, is RTF on it), `rtf.<selector>` (its RTF as an .rtf file's: `rtf.format[1] == "Courier New 10"`). Put a known text on it first with `clipboard "<text>"`, assert a sign that the action is done before reading it, and read it before an `exits` line (refused after one) |
| `shape` | `assert shape <Form> == "<letters>"` | one letter per interactive control of the form, in reading order (top, then left) |
| `shape` | `assert shape <Form>.<kind> == <n>` | how many controls of one kind: `radio check edit memo combo button list grid group` |
| `step` | `assert step <Form> == "<caption>"`, `.captions`, `.index` | a multi-step editor's active caption, all its captions joined by ` > `, or the active index (from 0) |
| `control` | `assert control <Form>.<Name>.<property> == <value>` | one control: `size` (`"200x23"`), `text`, `width`, `height`, `left`, `top`, `visible`, `enabled` (`true`/`false`), `checkState` (`checked`, `unchecked`, `grayed`), `lines`, `present` (`true`/`false`: whether the open form has the control at all; `exists` is another spelling of it), `hasImage` (`true`/`false`) and `imageSize` (`"48x48"`, `"0x0"` for none) of an image control, `scrollX`/`scrollY` (the scroll offset) and `scrollMaxX`/`scrollMaxY` (the largest offset) of a scroll box - these six read DIP 1.12, need an adapter that declares `getControl.image` / `getControl.scroll` (today the Delphi FMX adapter) and a control named by its plain id (not a path or a caption), and state a picture or a scroll position without a picture check - and a property the project's plugin registers (a Delphi data grid's column titles: `items`/`count` from the adapter's `x-vcl.dbGrid`). A menu item answers `enabled` and `checkState` only. `assert control <Form>.left` / `<Form>.top` (two parts) is where the form itself sits on the desktop - a whole number, negative for a maximized form; a control's `left`/`top` is relative to its window |
| `content` | `assert content <Form>.<Name>.<selector> == <value>` | what a list, combo, grid, list view, tree or memo shows, as a table: `count` (all rows), `row[2]` (`"Ben \| 102"`, cells joined by ` \| `), `cell[3,Phone]` (column by number or header), `column[Name]` (`"Ada, Ben, Cleo"`), `selected`, `checked` (the ticked rows of a list with check boxes), `matches[beta]` (how many rows have that cell), `header`; and an editor's `cursorLine`, `cursorColumn`, `selectionCount` and `selection[1]` (the text of selection N, the primary is 1). `count`, `matches[T]`, `cursorLine`, `cursorColumn` and `selectionCount` also take `<=`. Quote a header or value holding a space, `,` or `]` |
| `dialog` | `assert dialog <what> == <value>` | the Windows common dialog in front: `items` (how many it lists), `filter` (the selected file type), `filterCount` (how many types it offers), `title`, `default` (the button Enter fires). `filter` reads the selected row only, so a second "all files" entry is invisible to it; `filterCount` is what states "no all-files fallback" |
| `message` | `assert message current == <name>`, `assert message current.default == <role>` | which message box is up, by its `messages` entry, or which of its buttons fires on Enter; a box that declares no default answers undecided, never a guess |
| `inputquery` | `assert inputquery <what> == "<text>"` | the application's input box: `title`, `prompt` or `value`; `value` fails on a box with a masked (password) edit, whose text is never read |
| `window` | `assert window <Form>.shown == false` | whether the form is open and shown where the assertion stands (after the actions above it): `false` once a dialog has closed |
| `file` | `assert file <folder>:<mask>:<what> == <value>` | the files of a named folder the project resolves (letters, then digits) that match a mask: `count`, or `names` (sorted, comma-joined); or the contents of the one file the mask names: `lines`, `line[N]`, `csv.<selector>` (the `content` selectors over the file read as CSV, its first record the header), or `rtf.<selector>` on an .rtf file read through the rich edit: `rtf.lines`, `rtf.line[N]`, `rtf.format[N]` (`"Arial 10 + Arial 10 bold"`), `rtf.align[N]` |
| `process` | `assert process memory <= <MB>` | the application's private memory now (`memory`) or at its peak (`peakmemory`), in whole MB; `==` or `<=` only |

**The shape letters** are `R` radio, `C` check, `E` edit, `M` memo, `D` combo, `B` button, `L` list, `G`
grid. A group box is counted but never emitted, which is what makes `assert shape <Form>.group == 0` worth
stating: "these radio buttons have no box drawn round them".

**`lines` is the display line count of a text box**, soft wraps included. It exists because `text` cannot
say it: a memo answers its text with its hard breaks only, so a line the box wrapped by itself is invisible
in the text. A control that has no line count answers -1, and the run refuses that by name rather than
compare it.

**Roles, never captions.** A button is `ok cancel yes no abort retry ignore` - a standard dialog control id,
the same in every Windows language. `Ja`, `&Yes` and `Open` are captions, and clicking a caption is the one
thing the runner refuses to do.

What is asserted where: values that were typed are read back from the controls, because that round trip is
what the check is about; what the application stored is read from the database where there is one.

Whether a check box or radio button is ticked is read from the screen with
`assert control <Form>.<Control>.checkState == checked` (or `unchecked`, `grayed`); it works on a menu
item too.

## Messages

A case may name a message box only if the project's `messages` file (`<tests>/messages`) describes it, and
the description is measured against a running application, never typed from memory. One line per message:
name, window class, button roles in the order shown, the measured size and, optionally, a fragment of its
text. The two samples hold one entry each, for the same box:
`save-changes TMessageForm yes,no 186x119 Save changes?` (DelphiDemo, a message form whose text its adapter
serves) and `save-changes #32770 yes,no 216x140` (WinFormsDemo, a box Windows draws, whose text cannot be
read, so the size decides).

The fragment is the only field a second process cannot observe - the text can sit in a label with no
window handle, which only the application's adapter reads - and where it is present it decides. It exists
because several messages can be identical in class, buttons and size to within a few pixels, differing only
in wording. Two entries that nothing can tell apart are refused when the file is read, naming both, so a
case can never assert an identity that does not single out one message.

**How to get the numbers.** Write the case to end on the message, with `assert message current == <name>`,
and run it. That run fails by design, and its failure is not a fix attempt: it names every field of the
entry to add (one line in the report, wrapped here):

```text
(no registry entry matches the message in front: class 'TMessageForm', buttons 'yes,no',
size 186x119, text 'Save changes?')
```

Never fabricate an entry: the refusal that guards the file against ambiguity only works on real numbers.

**Pick the fragment for what the check is about.** If the check is "a refusal appeared", name the rule the
wording states. If the check is "the refusal names row 4 of the input file", the row belongs in the
fragment - and then the entry belongs to one data file, which fails closed and is worth a comment.

## Reusable steps

If part of the scenario is a fragment another case is likely to reuse (open a dialog, reach a page, sign
in), write it as a step: a fixed sequence with its data already in it - no argument, no condition, spliced
in exactly as written. A step carries no assertion; it may include another step. Name it in kebab-case and
write it to `<tests>/steps/<name>.step`; a step is also what a catalogue's `# path:` replays:

```step
# step: open-details-page
# pgcMain turns to its next page on Ctrl+Tab while the focus is inside it, so the click on edtName
# (on the General page) comes first; the Details page follows General.
window MainWindow
click MainWindow edtName
key MainWindow Ctrl+Tab
```

The samples' `open-edit-dialog` step is the other common shape: `window MainWindow`, then
`click MainWindow btnEdit`. If nothing in the scenario is reusable, skip this level - not every case needs a
step.

## The case

Write the case into a folder of `cases` (step 2), the one the project's notes name. Every acting line names
its form and control, never a position measured from the form; a typing line always names a control; the
case ends with its assertions, the outcome assertion of interview question 3 among them (and a `shot` line
before them if question 5 asked for one):

```case
# case: cancel-keeps-the-name
# fresh-preparation: true
# EditDialog opens holding edtName's text; Cancel must leave edtName as it was. A fresh start, so
# edtName holds exactly what this case types.
window MainWindow
type MainWindow edtName "Ada"
include open-edit-dialog
window EditDialog
type EditDialog edtValue "Grace"
shot before-cancel
click EditDialog btnCancel
window MainWindow
assert control MainWindow.edtName.text == "Ada"
```

**The last action is never the case's last word on a message box.** The run looks at what stands in front
before every acting line and fails on a window nobody named, and once more after the last action - but at
that end it does not judge a box Windows draws (class `#32770`: a WinForms or WPF `MessageBox`, a VCL
application's default exception box, a `MessageDlg` shown as a task dialog), because it cannot tell it from
a common dialog the case leaves open. Such a box raised by the last action stays in front, the assertions
read the form under it, and the case passes. So when the last action can raise a box (a save, a delete, an
apply, a close - anything with a handler that can refuse or throw):

- the scenario expects a box: name it below the action - `assert message current == <name>`, `dismiss
  <name>` or `answer <name> <role>` ("Messages");
- the scenario expects none: put one more acting line on the form underneath between the last action and
  the assertions - a click on a control of it that changes nothing the assertions read. That line fails on
  the box. A `window <Form>` line does not: it passes with the box over the form.

**A case that replays a numbered handbook check says so in its header**, and then it usually has more than
one thing to state: the stored effect (with `assert sql`, where there is a database) and the screen the
tester was told to look at.

```case
# case: b2-a-no-answer-is-reported
# check: B2
# Handbook B2: press Ask, answer No to "Save changes?", and the status line reads no.
window MainWindow
click MainWindow btnAsk
answer save-changes no
assert control MainWindow.lblStatus.text == "no"
```

**A project with several applications** (`[apps]` in `deskcheck.toml`) starts every case with the default
one. A case that goes on in another one closes the first and starts the next, in the order they run, and
each form line names a form of the application in front; open the lesson on chains of applications in
`lessons-writing-a-test` before you write it. A form of another application is captured with `--app <name>`
(`deskcheck-fleet -Arguments 'catalogue <FormName> --app <name>'`): it goes into that application's own
`gui_tests` folder, and the capture reaches it as a case does.

## Suites and fixtures

Place the case in the suite of interview question 4. Add its `# catalogue: <Form>` lines if the suite does
not declare every form the case touches yet, then append its path - relative to the project root, like the
suite's other members - after the existing members, keeping their run order:

```suite
# suite: edit-dialog
# catalogue: MainWindow
# catalogue: EditDialog
gui-tests/cases/edit-dialog-roundtrip.case
gui-tests/cases/cancel-keeps-the-name.case
```

**A suite may instead declare shared state**, and then its members are one long session rather than a set
of independent cases: the known starting state is established once, and every case continues from what its
predecessor left - the way a tester walks a feature, and why a long handbook costs one restore rather than
one per check. It is opted into per suite. `# fixture: <name>` names a state established after the seed and
before the first member; a fixture that restores a captured backup is legal only beside
`# shared-state: true` (under independent cases it would be restored before every case, the cost shared
state exists to avoid). In a project with a database:

```suite
# suite: item-list-walk
# shared-state: true
# fixture: one-extra-item
# catalogue: MainWindow
gui-tests/cases/item-list-shows-the-extra-item.case
gui-tests/cases/item-list-keeps-the-selection.case
```

**A fixture may instead lay its state down with SQL, and then it is legal in either kind of suite.** Write
that when a check needs a row or two rather than a whole captured database: a backup would point at a
database nobody can rebuild from a fresh checkout, to carry one `INSERT`. A fixture is
`<tests>/fixtures/<name>.fixture`, its `# fixture:` name the file's name:

```fixture
# fixture: one-extra-item
# captured-at: 2026-10-09
prepare sql "INSERT INTO items (name, quantity) VALUES ('delta', 7)"
verify sql "SELECT COUNT(*) FROM items WHERE name = 'delta'" == 1
```

`# fixture:` and `# captured-at:` are required. Every `prepare` line runs before every `verify` line, in
written order, and the file is written that way round. `# backup:` and `# schema-fingerprint:` are legal
only together (capture derives the fingerprint), and a fixture with neither a backup nor a `prepare` line
establishes nothing and is refused. A `prepare sign-in <USER>` line (at most one, before every other
`prepare` line, never beside a `# backup:`) lets the application lay the state down: the run starts it once
as that user, signs in and closes it before the suite starts (`docs/format-v1.md` in the Deskcheck source).
A `prepare remove "<folder>:<name>"` line (after the sign-in, before every `prepare file` and `prepare sql`
line) deletes one file in a named folder when it is there - a file the application writes itself, such as a
saved form layout, that a database reset does not take away; a missing file is no error.
The `verify` lines are compulsory: they prove the setup took - a
statement that silently touched no row is as invisible a failure as a backup that restored the wrong thing.
A fixture is agreed in the interview and written before the first run; the loop below never changes it.

What shared state buys in speed it charges in discipline:

- **Each case says where the one before it left the application** - which form is in front, which row is
  current, whether a message is still up - and its first actions clear or use that. Write it in a `#`
  comment; the next author has no other way to know.
- **When one member fails, every later member is reported not run**: the state they were written for was
  never established. A green after a failure would be a coincidence, and the first failure is the only one
  worth reading.
- A case may assert a message and then dismiss it: the assertion is evaluated where it is written.

**Enrolment is a separate, deliberate step you do not take for the developer.** Adding a suite to
`<tests>/enrolment` puts it in the gate: a reviewed decision, not something a generated file does quietly.
Tell the developer the suite is ready and that enrolling it is their call, made as its own reviewed edit.

## Check and run

Read every file back. Then check and run where "Fleet or desktop" decided. With a record, run on the fleet
the way the gate skill does (`/deskcheck:gate`): `deskcheck-fleet -Health` first, the settings the notes
give added to every line, one line at a time, and the exit code read with the gate skill's table. Never
start the runner on the developer's desktop then. Without a record, run the same verbs with `deskcheck`
itself (`deskcheck check <FormName>`, then `deskcheck run case <name>`): the exit code reads the same way,
and its verdict counts as much as a fleet run's.

```
deskcheck-fleet -Arguments 'check <FormName>'
deskcheck-fleet -Arguments 'run case <name>'
```

`check <FormName>` (`<Form>.<mode>` for a mode) proves the catalogue entries the case relies on are still
confirmed, not stale: it establishes the catalogue's declared state, starts the application and compares
every entry with the live window - exit 0 confirmed, exit 1 naming each entry that is not.
`run case <name>` proves the case passes against a real, prepared application: never hand the developer
a file that has not run. A case whose data its suite's `# fixture:` stages runs with that state through
`run case <name> --suite <suite>`. **In a shared-state suite `run case` is not enough:** a case there is
written for the state its predecessor leaves, so it is done only when it passes inside its ordered suite -
`deskcheck-fleet -Arguments 'run suite <name>'`. Exit 2 is a usage error: correct the command line; it
costs no fix attempt.

**The bounded loop.** The gate stops at exit 1; this skill then reads the failure as the gate triages one -
the case's `report.txt`, its `Failures:` block and the screenshot it names - and may fix the test:

- **Change only test files this session wrote:** the case, its steps, the catalogue declarations, the
  suite lines and the `messages` entries it added. A stale catalogue entry is captured again by the
  developer, never edited by hand.
- **Never change** the application's code, the framework, `deskcheck.toml` or `deskcheck.local.toml`, a
  fixture, the seed data, the environment, or a test file this session did not write.
- **Fix only a deterministic failure**: the same failed action, for the same reason, in two runs - so run
  the failing case once more before the first fix. A different failure the second time, or exit 70 or 71
  after the gate's one retry, ends the loop: report it as flaky or as the environment.
- **Budget: 3 fix attempts.** An attempt is one change to the test files, then `check` and the run again.
  After the third - or sooner, once the cause is outside the test files - stop and report the last
  `report.txt` excerpt (its `Failures:` block), the screenshots, what each attempt changed, and the
  suspected cause: a product bug, a missing runner feature (with its Runner backlog id where there is one),
  or a mistake in the test.
- **Weakening or deleting an assertion to get a pass uses up the budget:** report it as the last attempt;
  it never stays in the files as the fix.

## Prove the case can fail

A green run says the assertions held. It does not say they could have failed: an assertion that already
held before the first action (a count that was 0 all along, a label that showed the text before the click)
passes whatever the application does. So after a case passes, and before the report, run it once more with
**one control change** that the scenario says must turn it red:

- **The input** - the better control, use it wherever the case has one: change what the case does so that
  the outcome must differ, and leave every assertion as written. Type another text than the one asserted,
  answer the other button, or take out the action the outcome depends on (in a step this session wrote, or
  by writing the step's lines into the case for this run). It shows that the assertion reads what the case
  did.
- **The expectation** - only when no input can be changed without the case stopping before its outcome
  assertion: change the expected value of the outcome assertion (interview question 3) to one the scenario
  cannot produce (`== "saved: Grace"` to `== "saved: Grace (control)"`). It shows that the assertion is
  evaluated and compares; it does not show that the value came from the case's actions, so the report says
  which control was used.

Never use a line that fails by itself and reads nothing from the application (`assert sql "SELECT 1" ==
2`, an assertion on a control that does not exist): it turns the case red without testing its proof.

How to run it:

1. Take the case file's hash (`Get-FileHash <case file>`; also the step file's, if the control changes a
   step) and copy each file whose hash you took to a folder outside the project. The files are as the
   passing run left them.
2. Make the one change, and run the case with the same line that passed (`run case <name>`, with `--suite
   <suite>` or as `run suite <name>` where "Check and run" said so).
3. Read the result:
   - **Exit 1, and the `Failures:` block names the outcome** - the outcome assertion, or the line that waits
     for the outcome (a `window <Form>` line for a window the action opens): the case can fail. Keep the
     run id and the failed line for the report.
   - **Exit 0**: the case cannot fail on what it was written for. Put the file back, then repair the proof:
     an assertion that reads what the scenario changes, with the value it must hold after it. That repair
     is one fix attempt of the bounded loop; the case then has to pass again and to fail under a control.
     That control starts again at step 1: the hash and the copy are then of the repaired file, never of
     the one before the repair. With no fix attempt left, report the case as "not proven to fail".
   - **Exit 1 at another line** (an action that no longer finds its control, a step that stops early): the
     control was wrong, not the case. Put the file back and choose another control.
   - **Exit 70 or 71**, and 6 or 7: the environment or the wrong build, read as the gate skill reads it; it
     proves nothing either way.
4. Put each changed file back and take its hash again: it must equal its hash of step 1. The control never
   stays in a file: where a hash differs, copy that file's copy of step 1 over it and take the hash once more.

A control run is not a fix attempt, and its exit 1 is the result wanted, not a failure to triage. At most
three control runs for one case; a case with no red control after them is reported as "not proven to fail",
with the controls tried. Where the case was written for a defect and the developer hands over a build
without the fix, a run of the unchanged case on that build that fails at the outcome is a control too, and
the stronger one: report it the same way. That build is older than the sources, so the fleet refuses it
(71) unless the run passes `-AllowStaleExe`: here the older build is the one the developer asked for.

## Pictures

**A picture is not evidence until somebody has looked at it.** A `shot` is never judged by the run: open
the filed picture in the run folder the fleet brings home and confirm it shows what the case claims. A new
`look` has no baseline yet, so its first run fails by design - `look '<label>': no baseline; picture filed
at <path>` - and that failure is not a fix attempt. Then:

1. Open that picture and read it against what the case says must be visible. A picture that shows the
   wrong thing (half-painted, a stray window over it, the wrong row) is never approved: fix the case, or
   report the finding.
2. `deskcheck approve <run-directory> <case> <label>` copies it to `<label>.png` in the case's baselines
   folder (`layout.baselines`, beside the case's folder, in a sub-folder named after the case's `# case:`
   name).
3. If part of it varies from run to run (a date, a clock), add `<label>.mask` beside it - lines
   `mask <x> <y> <w> <h>`, relative to the picture - rather than a looser `tolerance` line; better still,
   drive the form to a fixed state so nothing varies.
4. The baseline and its mask belong to the case: they go into the same change, and the report says what was
   checked on the picture.
5. Run the case again: it must now pass on the committed baseline.

## Refusals

Everything this skill writes is read back by the same fail-closed readers every case goes through - it is
not exempt, and neither is a developer who edits its output by hand:

- **No variable, condition, loop, expression or parameter:** a step's data is written into it; reuse is
  spelled `include <step-name>`, nothing else.
- **No position measured from the form:** every acting line names its control; `@ dx,dy` is only an offset
  inside that control's own rectangle.
- **No typing line without a control:** `type` always names one.
- **A `look` or `shot` label is a file-name component** (letters, digits, `.`, `-`, `_`, starting with a
  letter or a digit), and no two pictures of one case - its `look`s, its `shot`s and those of the steps it
  includes - may file under one name; both are refused before anything is driven.
- **Write the application's text as it shows it, in any script** (`"Зберегти"`, `"保存"`); do not
  transliterate it. Only a file that is not valid UTF-8 is refused, naming the line and the byte.
- Allowed freely: a `#` comment line anywhere in the body, after the header - the reader ignores it. Use it
  for the why behind anything that is not obvious. A case or step may even hold only comments, though such
  a case still fails its verdict as "nothing was verified": comments document, they never stand in for an
  action or an assertion.
- A comment line that is a header keyword (`# case`, `# step`, `# check`, `# fresh-preparation`) and at most
  one word after it is refused when the file is read, every such line of the file at once; a sentence that
  begins with a keyword and runs on is a comment, and a line starting `##` is never read as a declaration.
  Run `deskcheck lint` on the host before the first fleet run: it lists every refusal of every file at once.

A file that trips any of these is refused, naming the offending line - never silently accepted, and never
counted as passed when the refusal comes in the middle of a run.

## Running a command

In Claude Code, run each command as one line with the PowerShell tool, from the worktree that changed;
the line's exit code is the result (`$LASTEXITCODE` right after it, if the tool does not report it).
Where the notes give a path for `deskcheck` or `deskcheck-fleet`, put the path in its place, with the
call operator `&` before it. Through a fleet wrapper (the gate skill's step 2), the wrapper's path takes the
place of `deskcheck-fleet` in a run line, with `&` before it and the rest of the line unchanged; Health,
which the wrapper may not take, is the fleet entry's path the same way, with `-Health`, `-ProjectRoot`
and `-RunnerBin` added. A run takes up to its time-out: start it in the background and wait for the
completion notice instead of polling or sleeping. When nothing will wake you when a background command
ends (a headless session), keep the turn: start the run in the background, then wait in foreground
stretches shorter than the tool's time limit until its run record's `state` is `finished`. The fleet
writes that record as `<run-id>.json` in the `runs` folder of the worktree's `.deskcheck` folder; read
it with `ConvertFrom-Json`, never by matching its text. Yours is the newest whose `queued_at` (whole
seconds) is not earlier than the second you started the run, and its `state` goes `queued`, `started`,
`finished`. Its `exit_code` is the verdict (step 5's table). The fleet writes no record for an exit
before it knows the worktree: if the command has ended and no record of yours appeared, the command's
output and exit code are the result - report them. Never start the fleet entry as a new PowerShell
process through its -File switch when a parameter takes a list: -File passes the list as one string.
