---
agent_step: adding-an-application
last_verified: 2026-11-23
---

# List what the application's checks need from the machine and pin it in the golden image

The fleet's provisioning makes a desktop that can run a suite unattended; it knows nothing of the
application. It pins neither an Office program a COM import needs nor the guest's OS language and regional format.
Of printers it adds only the lane printer "Deskcheck XPS" (`add-lane-printer.ps1`: a golden built by
`New-DeskcheckGolden.ps1` runs it, and so may a project's own provisioning or its `[fleet] guest_setup`). The
script also writes `[print] set_default = true` into the machine file, and only with that key a project with
`[print] folder` gets it as the default printer, set at the start of each verb that starts the application. Any
other project gets the default the restored guest has (a run's change stays in the profile until the next
restore), and "Microsoft Print to PDF" may not exist there. A check that depends on one of these fails in the
lane with a symptom that points at the application.

Before sealing, list every machine-level thing the checks touch - printer, file associations, COM servers,
fonts, locale, a database server - and install and assert each in the project's own provisioning step
(`prepare-gui-guest.ps1 -Part Prepare`, then the project's steps, then `-Part Runner`). A check that needs
the opposite state (a program absent) cannot run on that golden image; say so instead of writing it.
