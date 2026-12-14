---
agent_step: before-a-run
last_verified: 2026-12-04
---

# Check the host's free memory and disk before every fleet or desktop run

A lane VM starts at about 3 GB and dynamic memory lets it grow to about 6 GB. Started on a short host it
does not fail cleanly: the host pages, the guest misses its GUI timings, and the run comes back as
coordinate drift or a time-out that reads exactly like a product defect. Worse cases: `Start-VM` fails
with `Unable to allocate 3072 MB of RAM: Insufficient system resources (0x800705AA)`, or Claude Code's own
low-memory watchdog kills the background run mid-push, leaving a running VM and a lease with a dead holder.
A lane's disk grows on every run, and a checkpoint restore that runs out of disk (Hyper-V event 18440,
`0x80070070`) can leave the lane broken even after space is freed.

`deskcheck-fleet -Health` prints a `host memory : <n> GB free of <m> GB` line, but its verdict counts
lanes, not memory, and it reads no disk at all: `Fleet OK` says nothing about either. Read the numbers
yourself before you start a lane:

```powershell
$os = Get-CimInstance Win32_OperatingSystem; '{0:N1} GB free' -f ($os.FreePhysicalMemory / 1MB)
Get-Volume | Select-Object DriveLetter, @{ n = 'FreeGB'; e = { [math]::Round($_.SizeRemaining / 1GB) } }
Get-Process testhost -ErrorAction SilentlyContinue
```

Start a lane only with at least about 4 GB free above what running lanes already hold, and about 40 GB
free on the drive that holds the lane VMs. Short: wait, or stop an idle VM - never start anyway. A
leftover `testhost` from `dotnet test` is a common culprit (one held 51 GB): end it before the run.

A run on the desktop (no lane VM) needs about 2 GB free for the application, the runner and Claude Code.
`deskcheck doctor` prints a `memory` line (`<x> GB free of <y> GB`) and warns below 2 GB; `run`, an owned
`catalogue`, `check`, `locate`, `conformance` and `record` write the same warning at their start and go on, also
for an Android emulator run; for a runner the fleet starts inside a lane VM (its memory grows on demand) they do not, and doctor's `memory` line
says it skipped the reading. Close programs you do not need before you read a drift or a time-out as a product
defect.
