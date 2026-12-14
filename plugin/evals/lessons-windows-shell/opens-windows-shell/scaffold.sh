#!/usr/bin/env bash
# The lesson eval "opens-windows-shell": the shared lesson project (../../lessons-project.sh) for this step.
set -euo pipefail
exec bash "$(dirname "${BASH_SOURCE[0]}")/../../lessons-project.sh" windows-shell
