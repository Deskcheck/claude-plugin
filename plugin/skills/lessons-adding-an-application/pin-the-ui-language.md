---
agent_step: adding-an-application
last_verified: 2026-10-14
---

# Pin the application's UI language in its seeded settings; "Automatic" follows the regional format

ShareX's "Automatic" language is .NET's `CultureInfo.InstalledUICulture`, and on a machine whose Windows
display and install language were en-US but whose regional format was another culture, ShareX came up in
that other language. Caption names are language-bound (a control without a usable id is named by its quoted
caption), so a catalogue captured in one language is stale on a machine with another, and the run fails on
names that look right on your screen.

Have the build or seed script write an explicit UI language into the application's portable settings, never
"Automatic", and check the language on the lane's first capture before writing cases.
