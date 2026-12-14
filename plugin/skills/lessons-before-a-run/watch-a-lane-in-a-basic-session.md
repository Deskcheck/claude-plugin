---
agent_step: before-a-run
last_verified: 2026-11-02
---

# Watch a lane in a basic session, and only watch

To show a run in a lane, open the lane's window on the host with
`Start-Process vmconnect.exe -ArgumentList 'localhost','<lane>' -PassThru | Select-Object -ExpandProperty Id`
in a call of its own, and keep the Id it prints; close the window by that Id when the run ends, never by name
(`Stop-Process -Name vmconnect` closes other sessions' lane windows too). When you move to another lane, the
newest Id is the open window. In one call after another command's table, `Select-Object Id` printed the Id as
a blank row (measured 2026-11-02).

- Open it in a basic session. An enhanced session takes the guest console session the tests run in.
  `EnhancedSessionTransportType` of a VM is only `VMBus` or `HvSocket` (measured 2026-11-01), so the host's
  `EnableEnhancedSessionMode` decides whether vmconnect offers one. When it is `True`, keep View > Enhanced
  session unticked before the guest boots; a saved setting skips the Connect dialog.
- Tell the person watching what to do with each prompt before the window opens, and start the run only on
  their word. Asked for an enhanced session, vmconnect shows a Connect dialog and then a sign-in prompt: close
  the dialog, never click Connect, and cancel the sign-in, since the guest is signed in already. A presenter
  told only "watch" clicked Connect, met the sign-in, closed the window and missed the run (2026-11-02).
- Only watch. Input and the pointer reach the guest: a click, a key or a pointer resting on the window can move
  focus away from the application under test. Move the window by its title bar only.
- Every run restores the lane's checkpoint and starts it, so the window first shows the VM restored and booting.
  That is expected, not a fault.
