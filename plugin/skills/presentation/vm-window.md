# Open, watch and close a lane's window

Step 6 of the [presentation skill](SKILL.md) opens the lane's window this way, and step 8 closes it. Run each
block as a call of its own, in this order: in one call with the first block, the second block's Id prints as a
blank row under the first block's table, and the window opens before the presenter has read the steps.

1. Read whether vmconnect can switch to an enhanced session:

   <!-- allowed: Get-VMHost -->
   <!-- allowed: Select-Object -->
   ```powershell
   Get-VMHost | Select-Object EnableEnhancedSessionMode
   ```

   `EnhancedSessionTransportType` is only `VMBus` or `HvSocket`, so the host decides: with `True`, tell the
   presenter now, before the window opens, to keep View > Enhanced session unticked before the guest boots; a
   saved setting skips the Connect dialog.
2. Give the presenter these steps, in these words, before the window opens:

   - If a Connect dialog with display options appears, close it with its X; never click Connect.
   - If a sign-in prompt asks for a user name and password, click Cancel; never sign in. The VM is signed in
     already, and the tests run in that session.
   - If the window opens in an enhanced session anyway, untick View > Enhanced session, or click Basic session
     on its toolbar.
   - Watch only: never click or type inside the VM window and keep the pointer off it (input goes to the
     guest); move it by its title bar only.
   - Do not close the window until the run ends: the run goes on without it, but no one sees it.
   - Say "go" when the window shows the VM's own screen and no prompt.

   With `False` the window opens in a basic session at once: give the last three steps only.
3. Open the window in a basic session - never an enhanced session, which takes the guest console session the
   tests run in:

   <!-- allowed: Start-Process vmconnect.exe -->
   <!-- allowed: Select-Object -->
   ```powershell
   Start-Process vmconnect.exe -ArgumentList 'localhost','<lane>' -PassThru | Select-Object -ExpandProperty Id
   ```

   This opens `vmconnect.exe localhost <lane>` and prints only the window's process Id: keep the Id it prints.
   After a move to another lane, the newest Id is the open window.
4. Wait for the presenter's "go" before the run starts: the window shows the VM as it is, or turned off; the
   fleet then restores the lane from its checkpoint, so it goes dark and the VM boots. A presenter who said to
   start without waiting, or who will not answer, gets no wait. When the presenter clicked Connect or signed
   in, close the window by its Id (5), open it again (3), give the steps again (2) and wait again: nothing has
   run yet. After a move to another lane, the same.
5. Close the window when the run ends, by the Id kept in 3 and never by name: `Stop-Process -Name vmconnect`
   also closes the lane windows of other sessions.

   <!-- allowed: Stop-Process -Id -->
   ```powershell
   Stop-Process -Id <Id>
   ```
