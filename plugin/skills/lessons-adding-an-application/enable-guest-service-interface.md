---
agent_step: adding-an-application
last_verified: 2026-11-29
---

# A new VM has the Guest Service Interface off: turn it on before the checkpoint

`Copy-VMFile` rides the Guest Service Interface, and `New-VM` leaves it off. Without it every push dies at
the first file with "The device is not ready" (0x80070015), which reads like a timing fault; a retry only
spends minutes against a channel that does not exist.

Turn it on before you take `golden-idle`, and match it by its Id: the name is localised
(`Gastdienstschnittstelle` on a German host), so `-Name 'Guest Service Interface'` fails there:

```powershell
$gsi = @(Get-VMIntegrationService -VMName <lane> |
    Where-Object { $_.Id -like '*6C09BB55-D683-4DA0-8931-C9BF705F6480' })
if ($gsi.Count -ne 1) { throw "<lane>: $($gsi.Count) services with the Guest Service Interface Id, not one" }
$gsi | Enable-VMIntegrationService
```

Check the count: when nothing matches, `Enable-VMIntegrationService` gets no input and does nothing, with no
error, and the push then fails as above. `clone-gui-vm.ps1` and `provision-gui-vm.ps1` stop the same way.

It is a VM setting, so the checkpoint carries it: turning it on later means re-taking the checkpoint. The
fleet's `-Health` reports it per lane.
