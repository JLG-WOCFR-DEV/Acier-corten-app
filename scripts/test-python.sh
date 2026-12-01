#!/usr/bin/env bash
# Fast Python suite, in its own session (see scripts/isolated.sh). Extra arguments replace the
# defaults: `bash scripts/test-python.sh tests/test_verdict.py -q`.
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
cd "$project_dir"
# Worktrees borrow the main checkout's .venv, whose editable install points elsewhere.
export PYTHONPATH="$project_dir/src${PYTHONPATH:+:$PYTHONPATH}"
if [ "$#" -gt 0 ]; then
  exec bash "$project_dir/scripts/isolated.sh" "$python" -m pytest "$@"
fi
selection='not mesh and not docker and not campaign and not budget'
status=0
bash "$project_dir/scripts/isolated.sh" "$python" -m pytest -q -n auto -m "$selection" || status=$?
# Exit 1 is "some tests failed". Even in its own session, a parallel run on this machine still
# loses a process now and then to an outside SIGKILL (isolated.sh): an xdist worker "not properly
# terminated", or a child the test was waiting for. Those tests pass alone. The failed ones are
# therefore run once more, in one process: a real failure fails again, and this script with it.
if [ "$status" -ne 1 ]; then
  exit "$status"
fi
echo
echo "Rerunning the failed tests alone, in one process (see scripts/isolated.sh)."
exec bash "$project_dir/scripts/isolated.sh" "$python" -m pytest -q -n 0 -m "$selection" \
  --last-failed --last-failed-no-failures none
