---
agent_step: adding-an-application
last_verified: 2026-10-24
---

# Put a measurement's scratch cases in the cases folder, and delete them before the commit

While you measure a new application, the throwaway cases and suites that probe it belong with the other
measurement files, it seems: under `measurement/raw`. The runner never finds them there: it reads cases only
from the folders the `[deskcheck] cases` globs name (`gui-tests/cases` by default) and suites from
`gui-tests/suites`, and the fleet pushes only those.

Write them in `gui-tests/cases` and `gui-tests/suites` with a `scratch-` prefix, leave them uncommitted, and
delete them before the commit. Keep their console logs and results in `measurement/raw`, where the measurement
notes point.
