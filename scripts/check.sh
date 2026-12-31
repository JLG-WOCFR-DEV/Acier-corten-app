#!/usr/bin/env bash
# Local replacement for the former .github/workflows/ci.yml default jobs.
# CI runs on this machine only. The mesh, docker and campaign suites stay opt-in:
#   .venv/bin/python -m pytest -q -m mesh
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
cd "$project_dir"

echo "== Python: fast suite"
ACIER_CORTEN_BASE_PYTHON="$python" bash scripts/test-python.sh

echo "== Python: Ruff"
ACIER_CORTEN_BASE_PYTHON="$python" bash scripts/lint-python.sh

echo "== Desktop: format, tests, build, bundle budget"
(cd desktop && npm run format:check && npm test && npm run build && npm run check:bundle)

echo "== Desktop: Rust"
cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml
