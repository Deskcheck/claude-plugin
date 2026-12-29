---
agent_step: adding-an-application
last_verified: 2026-12-19
---

# PowerShell Direct is session 0: drive the guest's desktop from a session-1 task

`Invoke-Command -VMName` and `Enter-PSSession -VMName` land in session 0, which has no desktop. Injected mouse
and keyboard input is swallowed without an error, a screen capture is black, and `Process.MainWindowHandle`
of the application running in session 1 reads 0 - so "the application has no window" is the wrong conclusion
from there. `query session` inside the guest shows which session is which.

Run anything that clicks, types or photographs as a scheduled task with an Interactive principal for the
console account: the fleet's `run-in-guest-session1.ps1` does that and brings the log home, and the pictures
the script saved in its state folder as `guest-shot.png` or `guest-shot-<1 to 32 letters or digits>.png`; a
picture of any other name stays in the guest, with a warning. Window messages are the exception: reading
text with `SendMessageTimeout(WM_GETTEXT)` and posting `BM_CLICK` reach a session-1 window from session 0
too. Do not filter `EnumWindows` by `IsWindowVisible` there.

A session-0 step (copy a file, read a registry key, register that task) goes in a script of its own, run by
`Invoke-GuiFleetLaneScript -Vm <lane> -Path <script>.ps1` from the fleet module
(`Import-Module <Deskcheck>\fleet\Deskcheck.Fleet\Deskcheck.Fleet.psd1`): the host rule reads a script block written
into the host's command (`Invoke-Command -VMName <lane> { ... }`) as the host's, and asks when it starts the
application. The command refuses a lane another live process holds; called from the script that reserved the lane
(`reserve-a-lane-with-a-held-lease.md`), it runs.
