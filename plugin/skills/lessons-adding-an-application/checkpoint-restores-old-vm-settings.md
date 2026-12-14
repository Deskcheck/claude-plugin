---
agent_step: adding-an-application
last_verified: 2026-09-10
---

# A running-state checkpoint restores its old settings: verify in the guest, then re-take it

`golden-idle` is a checkpoint taken while the VM was running, a memory image. After `Set-VM -ProcessorCount 2`
and a restore, `(Get-VM).ProcessorCount` on the host reads 2, but the restored Windows enumerated its CPUs at
boot and still has the old count: a host-side probe "confirms" a change no run sees. A whole timing
comparison was void for that reason.

Ask the guest:

```powershell
Invoke-Command -VMName <lane> -Credential $cred { (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors }
```

Anything changed with `Set-VM` or `Enable-VMIntegrationService` needs `golden-idle` re-taken before a run sees
it; for the core count, `set-clone-vcpu.ps1` does the cold boot, the guest check and the re-take.
