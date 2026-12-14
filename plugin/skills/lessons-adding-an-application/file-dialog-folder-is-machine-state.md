---
agent_step: adding-an-application
last_verified: 2026-08-25
---

# A file dialog's start folder is machine state: never type a bare file name into it

A common file dialog whose owner sets no initial folder opens in the folder Windows remembers in
`HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\ComDlg32\OpenSavePidlMRU\<extension>`: keyed by the
file extension and shared by every program on the machine (not `LastVisitedPidlMRU`, which is per program and
misleads). Any program that opened a file of that type moves it. A case that types a bare file name then fails
with "file not found" in another folder, every case after it in a shared-state suite is not run, and the
report never says the folder was why. Restoring the database does not restore the shell.

Make the case independent of that folder: type a path it controls (the folder first, then the file name, or a
path relative to the application's working folder), or have the test build set the dialog's initial folder.
