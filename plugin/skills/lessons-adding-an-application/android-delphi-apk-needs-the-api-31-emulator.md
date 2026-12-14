---
agent_step: adding-an-application
last_verified: 2026-11-09
---

# A Delphi APK runs only on the android-31 x86_64 emulator image: use Deskcheck's AVD and the intent extras

Delphi builds ARM code only (arm64-v8a, armeabi-v7a). An x86_64 emulator runs it through Google's ARM translator
inside the system image, and only one image has a translator that works: `system-images;android-31;google_apis;x86_64`.
The android-30 and android-32 images abort the application at start (`SIGABRT`), API 33 and later have no translator,
and an arm64 image does not boot on an x86_64 host. A "works on my phone" APK that dies on another image is this, not
your code.

Set the route up like this (`docs/cli.md` of the Deskcheck source, *Running on the Android emulator*; the adapter
guide is `adapters/delphi-fmx/README.md`):

- **Create Deskcheck's own virtual device, once**, and never use or change another project's: the AVD
  `deskcheck_fmx_api31` (or the name `[android] avd` gives), a phone (`pixel_4`) on that image, made with
  the Android SDK's `avdmanager` or Android Studio's Device Manager. A clone of the Deskcheck source has a
  script that writes it, `build\android\New-DeskcheckAvd.ps1 -SdkRoot '<android sdk>' -AvdHome '<avd home>'`;
  the release does not carry it. RAD Studio's SDK has no emulator: `adb` comes from `<rad studio sdk>`, the
  emulator and the image from a separate Android SDK. Write both in the machine's `deskcheck.local.toml`
  `[android]` table, never in the committed file.
- **Put `<avd home>` on a drive with room.** The AVD grows to about 9 GB on its first boot. On a full system drive the
  boot wrote a corrupt `roles.xml`, `system_server` crashed on every start and `pm` / `am` answered "Can't find
  service": a full disk looked like a broken emulator. The first boot of a new AVD also takes about 170 s, over the
  Runner's 180 s limit on a slow machine: boot it once by hand, then run.
- **The application gets its settings from the launch intent, not the environment.** An Android process has no
  environment of its own: the test build reads the string extras `DESKCHECK_ENDPOINT` (`http://127.0.0.1:<port>`),
  `DESKCHECK_NONCE` and `DESKCHECK_ARGS` (start arguments joined by U+001F) from `getIntent`. The Runner passes them
  with `am start --es`; in a hand start write them yourself.
- **Forward the port and send the device's Host.** The listener refuses a `Host` that is not its own
  (`127.0.0.1:<device port>`) with 400, so through `adb forward tcp:<host port> tcp:<device port>` the client must still
  send the device port in `Host`. The Runner does this.
- **The snapshot trap.** The emulator saves a snapshot on exit and quick-boots from it with the application still
  running, and the stock FMX manifest starts the activity `singleTask`: a second `am start` keeps the old extras. A
  restart is not a clean slate. Start with `am force-stop` first (or `am start -S`), boot with `-no-snapshot` (the
  Runner does), or `pm clear` the package.
- **Permissions and a database are yours to set up today.** An application that needs a permission gets it with
  `adb shell pm grant <package> <permission>` before the start, so the system's prompt never shows (`pm revoke` it
  for a case that answers the real prompt); one that needs a database reaches the developer's PC at `10.0.2.2` (the emulator's fixed alias
  for the host), never `127.0.0.1`, which is the device itself. Both routes are outside the Runner today: it neither
  grants nor restores.
- **Read native dialogs with `exec-out`, not `shell`.** FMX's message boxes are native `AlertDialog`s that no adapter
  sees. `adb shell uiautomator dump /dev/tty` from a process whose stdout is redirected prints only its trailer line,
  no XML; `adb exec-out uiautomator dump /dev/tty` prints the XML. Likewise a PowerShell 5.1 `>` redirect corrupts
  `adb exec-out screencap -p`: write the bytes raw. A dialog's captions are upper case (the button style).
- **Mark what differs.** A key line the device cannot send (`Ctrl+A`), a dialog that is another `messages` entry, a
  control that sits off a phone's width: write those lines `only windows` / `only android-emulator` in the shared case
  (`docs/format-v1.md` of the Deskcheck source, *The `only` marker*), and keep a catalogue per target
  (`catalogues/<target>/`).

Type text with `input text` only after quoting it for the device shell: `%s` always becomes a space and a non-ASCII
character throws, so a case that needs either cannot type it.
