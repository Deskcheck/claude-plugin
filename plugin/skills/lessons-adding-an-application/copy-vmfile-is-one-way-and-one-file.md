---
agent_step: adding-an-application
last_verified: 2026-10-25
---

# `Copy-VMFile` copies one file, host to guest only: push a tree as one archive

`Copy-VMFile` copies a single file per call and only from the host into the guest, and every call is a WMI call
into Hyper-V's provider. Thousands of them break that provider for the whole host (measured 2026-10-25: one call
per file, 3,197 files, 3 lanes - "Call cancelled" on every Hyper-V cmdlet after 27 minutes). The fleet's own push
therefore sends one archive; do the same by hand.

To put a tree into a guest you are preparing, pack it into one `.zip` without compression, copy it with one
`Copy-VMFile`, and unpack it in the guest with `ZipFile` (the fleet's `Expand-GuiFleetPushArchive`). Measured on
300 MB: 2 s pack, 6 s copy, 5.5 s unpack. `Copy-Item -ToSession` over PowerShell Direct makes no WMI calls but
took 235 s for the same tree. Bring results home with
`Copy-Item -FromSession`, or base64 them inside `Invoke-Command` and decode on the host. Re-hash a pushed
executable in the guest and compare it with the one you built before you trust anything it does.
