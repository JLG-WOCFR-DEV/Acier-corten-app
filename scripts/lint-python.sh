#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
lint_python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
cd "$project_dir"
# Every Python file of the worker, its tests, scripts and desktop fixtures, with the pyproject
# selection. Legacy files sit in [tool.ruff] extend-exclude; never silently rewrite solvers.
"$lint_python" -m ruff check src tests scripts desktop/tests
# The legacy list may only shrink. When a listed file passes, remove it and lower this count;
# raising the count is a reviewed decision, never a way to make this script pass.
legacy_count=119
exec "$lint_python" - "$legacy_count" <<'EOF'
import json, subprocess, sys, tomllib
from pathlib import Path

allowed = int(sys.argv[1])
legacy = tomllib.loads(Path("pyproject.toml").read_text())["tool"]["ruff"]["extend-exclude"]
problems = [f"{name}: listed as legacy but missing" for name in legacy if not Path(name).is_file()]
present = [name for name in legacy if Path(name).is_file()]
# Explicit paths bypass extend-exclude, so this checks the legacy files themselves.
report = subprocess.run([sys.executable, "-m", "ruff", "check", "--output-format", "json", *present],
                        capture_output=True, text=True)
if report.returncode not in (0, 1):
    sys.exit(report.stderr)
failing = {Path(item["filename"]).resolve() for item in json.loads(report.stdout)}
problems += [f"{name}: passes Ruff, remove it from extend-exclude" for name in present
             if Path(name).resolve() not in failing]
if len(legacy) > allowed:
    problems.append(f"extend-exclude grew to {len(legacy)} files (limit {allowed}): fix the new file instead")
elif len(legacy) < allowed:
    problems.append(f"extend-exclude has {len(legacy)} files: lower legacy_count in scripts/lint-python.sh")
if problems:
    sys.exit("Legacy Ruff list:\n  " + "\n  ".join(problems))
EOF
