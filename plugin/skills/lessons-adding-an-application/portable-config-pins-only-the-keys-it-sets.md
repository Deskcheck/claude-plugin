---
agent_step: adding-an-application
last_verified: 2026-10-17
---

# A seeded portable config overrides the user profile only for the keys it sets

ScreenToGif reads its portable `Settings.xaml` beside the exe and merges `%APPDATA%\ScreenToGif\Settings.xaml`
under it: every key the portable file leaves out comes from the user profile. A profile with
`StartMinimized=True` made the start window never appear, and the run failed at its first step on a build
that was fine.

When you seed an application's settings for a test build, write every key a run depends on (start-up
window, window state, theme, language, update checks), not only the ones you wanted to change, and look for a
settings file in the profile of the guest's console account before the golden image is sealed.
