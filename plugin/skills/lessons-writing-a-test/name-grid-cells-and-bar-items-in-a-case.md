---
agent_step: writing-a-test
last_verified: 2026-11-15
---

# Name a grid cell, a list item or a bar item as the format writes it

Three things in a form look like a plain control or a plain text and are not.

**A grid cell or a column header** is a suffix of the grid's catalogue name, not a control of its own:
`click OrdersForm grdOrders.cell[3,"Customer"]`, `dblclick OrdersForm grdOrders.header[Customer]`. A grid
with levels takes a view segment before it, `grdOrders.view[lvlLines,2].cell[3,Qty]` (`2` is the master row
when two details are expanded). A row can be named by what it shows, `cell[Item=Widget,Qty]`, which fails
when two rows show `Widget`. A caption with a space, `,`, `]`, `=` or `"` goes in double quotes. The adapter
must report `locateCell`; without it the run refuses the case before it starts, and `lint` cannot see that.
The cell is brought on screen by paging toward it, so do not write a `wheel` or a scroll click of your own,
and do not write `type` on a header (refused when the case is read) or on a read-only column
(it fails before the click).

**A bar item** has two names. Its menu entry is its caption path, `"File"/"Save"`, and a toolbar is a branch
rooted at the bar, `"MainToolbar"/"Save"`. Its control entries are one per link, `btnSave@MainToolbar` and
`btnSave@FileMenu`. A link inside a closed submenu is catalogued `unplaced` and has no rectangle: a case
that clicks `btnSave@FileMenu` fails `is not on screen` until a click opens the submenu, so open it first or
click the menu entry, which opens each level itself. Never write `menu <Form> <Item>` for a bar item: it has
no command to post and the run says so.

**A list-view item** is named by its caption, not by a click at `@ x,y`: `click MainWindow lvItems.item["Order 11"]`.
The caption is exact and case-sensitive, in double quotes, and the adapter only says where the item is: the run pages
or wheels the list to it with real input, so write no scroll of your own. It works with `click`, `dblclick` and `rclick` only, and the adapter must declare `locateItem`
(DIP 1.14; not the FMX adapter), or the run refuses the case before it starts. A caption that two items carry (the same
name in two groups) fails as ambiguous: click another item, or ask the application for a distinct caption. A list view
on a tab that is not open answers `control_not_found`, so open the tab first. To assert that an item exists, use
`assert content <Form>.<list>.matches["<caption>"] == 1` where the adapter reports `content`; the UIA adapter does not.
A button of a Delphi `TCategoryButtons` is named the same way; one in a collapsed category fails until a click opens the
category. `assert content` does not read a `TCategoryButtons`.

**A check-box cell** reads as its editor's display text, so `cell[N,C]` of a check-box column reads the column's own
`DisplayChecked` and `DisplayUnchecked` where the application sets them, and where it does not, a ticked box was seen to
read `True` and an unticked one `""` or `False`. Do not assert
that text: test a tick with `assert content <Form>.<grid>.checked[C]`, which reads the tick state only.

Copy the entry names from the committed catalogue. The full grammar is in `docs/format-v1.md` of the Deskcheck source
(the installed release folder `%LOCALAPPDATA%\Deskcheck\releases\<version>`, or a clone), sections "Grid cells and
headers", "List-view items" and "Menus".
