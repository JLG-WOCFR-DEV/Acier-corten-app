#!/usr/bin/env bash
# Fast Python suite, in its own session (see scripts/isolated.sh). Extra arguments replace the
# defaults: `bash scripts/test-python.sh tests/test_verdict.py -q`.
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
cd "$project_dir"
# Worktrees borrow the main checkout's .venv, whose editable install points elsewhere.
export PYTHONPATH="$project_dir/src${PYTHONPATH:+:$PYTHONPATH}"
if [ "$#" -eq 0 ]; then
  set -- -q -n auto -m 'not mesh and not docker and not campaign and not budget'
fi
exec bash "$project_dir/scripts/isolated.sh" "$python" -m pytest "$@"
