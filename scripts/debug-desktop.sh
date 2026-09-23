#!/usr/bin/env bash
# Lance l'application avec une trace des opérations et de leur cause d'échec.
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$project_dir/artifacts/debug"
export ACIER_CORTEN_DEBUG="${ACIER_CORTEN_DEBUG:-$project_dir/artifacts/debug/desktop.log}"
export ACIER_CORTEN_PYTHON="${ACIER_CORTEN_PYTHON:-$project_dir/.venv/bin/python}"
echo "Journal de débogage : $ACIER_CORTEN_DEBUG" >&2
exec "$project_dir/scripts/start-desktop.sh" "$@"
