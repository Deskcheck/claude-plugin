---
agent_step: adding-an-application
last_verified: 2026-10-27
---

# `drop` is a real drag from Explorer; an OLE target that asks a box holds Explorer until it is answered

The runner's `drop` opens Explorer on a copy of the files beside the target and drags them onto the control with
the mouse, so both of Windows' file-drop routes take it: a window registered with `DragAcceptFiles` (VCL
`WS_EX_ACCEPTFILES`, Win32) gets `WM_DROPFILES`, and an OLE drop target (WinForms `AllowDrop`, WPF) gets its
`Drop` call. Before that, the runner sent `WM_DROPFILES` itself and an OLE-only target ignored it; a note that says
to test an OLE target "another way" is out of date.

One difference remains. Explorer calls an OLE target's `Drop` inside its own drag loop and waits for it to return.
When the handler asks a modal box ("Save changes?"), Explorer's window stays open until the box goes. The drop then
hands over to the case's next line: write the `answer` right after the `drop`. Explorer's window closes once the
box is answered, and the case fails at its next drop or at `(end)` when it has not. A `WM_DROPFILES` target's box
does not hold Explorer.

Find out which route each drop target uses before you plan a case: an OLE target carries the window property
`OleDropTargetInterface` (`GetProp`), and the toolkit tells you the rest.
