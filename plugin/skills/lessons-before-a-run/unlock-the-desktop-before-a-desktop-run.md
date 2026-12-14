---
agent_step: before-a-run
last_verified: 2026-12-04
---

# A GUI run on a locked desktop fails: screenshots show the wallpaper and UIA sees almost nothing

Injected input needs a real, unlocked desktop. On a locked one, a screen capture by `CopyFromScreen`
returns the wallpaper, UI Automation sees only bare panes without patterns, and clicks and keys go
nowhere - without an error. Measured: a WPF locate test failed on a developer PC only because its desktop
was locked at the time. The failure points at the test or the application, never at the lock.

Before a run on a desktop (the developer's own, or a runner host's session), make sure the session is unlocked
and stays so for the run: screen saver lock and sleep off, nobody about to press Windows+L. A lane VM's guest
is prepared for this by the fleet; on any other machine it is your precondition. When a desktop run fails on
locate or its screenshots show only the wallpaper, suspect the lock before the code.

A minimized Remote Desktop client window does the same to a session that is not locked: the session stays
connected on its own desktop, but Windows refuses its input (a consuming project's report: `SetCursorPos`
returned false with "access denied"). Keep the Remote Desktop window open while the run goes, or on the client
machine set the DWORD `RemoteDesktop_SuppressWhenMinimized` = 2 under
`HKCU\Software\Microsoft\Terminal Server Client` and reconnect. `deskcheck doctor`'s `session` line fails on
such a session, and a run refuses it before the application starts; a window minimized after the start is not
caught there, but the first key or click Windows refuses ends the case as crashed with `Windows refused the
pointer` (or `the key`) and the same remedy, and its suite ends.
