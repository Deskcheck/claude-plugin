---
agent_step: after-a-failed-run
last_verified: 2026-09-07
---

# `Start-VM` failing with 0x800705AA is the host's memory, not the fleet

A lane that will not start fails with "Unable to allocate 3072 MB of RAM: Insufficient system resources
(0x800705AA)", while `deskcheck-fleet -Health` still says every lane can run a suite: health reads leases
and checkpoints, not whether the memory is there. A failed `Start-VM` or restore leaves the VM Saved, not
Off. Measured: a leftover `testhost` process from an earlier `dotnet test` held 51 GB and made Hyper-V
refuse a 2 GB guest on a 64 GB host; other habitual consumers (an emulator, editors, browsers, agent
processes) took several GB more.

Fix: read the free memory first, `(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory` (in KB),
and look for the largest processes (`Get-Process | Sort-Object WorkingSet64 -Descending`). End only
processes that are yours and finished, such as a stray `testhost`; anything else, ask the person. Then
re-run. A host short of memory that does start the lane is worse: the guest misses its GUI timings and the
run fails with drift or time-outs that look like product defects.
