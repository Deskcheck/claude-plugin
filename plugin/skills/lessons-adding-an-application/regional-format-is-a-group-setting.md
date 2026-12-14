---
agent_step: adding-an-application
last_verified: 2026-11-20
---

# Declare the regional format as a lane group setting; a guest prerequisite cannot reach the console account

An application whose users have another regional format (uk-UA: `dd.MM.yyyy`, `,` as the decimal mark, Monday
first) is tested in the wrong format when the lane runs en-US. A guest prerequisite is the wrong place to fix
it: it runs as the administrator, and `Set-Culture` there changes the administrator's hive. The application
runs as the console account (`[fleet] guest_user`), whose format stays en-US. Copying values between hives
misses keys (the calendar subkey) and still needs a restart.

Put `regional_format = "uk-UA"` in the lane group's table, `[fleet.groups.<g>]` (a specific culture name; the
default group runs en-US and refuses the key). The lanes phase, `clone-gui-vm.ps1 -RegionalFormat` and
`take-golden-idle.ps1 -RegionalFormat` run `Set-Culture` as the console account in a one-shot task, restart
the guest and read the name back before golden-idle is taken. Every run on that group then asks the guest's
runner (`deskcheck culture --json`) and refuses a lane at another format with 71, so a lane that was not
re-taken cannot pass a run. A lane keeps the format of its golden-idle: to change it, re-take it with `-Force
-RegionalFormat <name>`.

Only the culture name is compared. A custom date pattern set by hand in the guest is not seen. Capture the
project's catalogues and take expected values under the same format.
