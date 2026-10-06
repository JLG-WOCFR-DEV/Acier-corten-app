#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
lint_python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
cd "$project_dir"
# Progressive scope: worker transport and its error protocol tests. Expand this
# list after reviewing legacy lint inventory; never silently rewrite solvers.
exec "$lint_python" -m ruff check src/oxypanel/desktop_worker.py tests/test_worker_errors.py tests/test_desktop_debug.py
