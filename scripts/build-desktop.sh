#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
build_python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
build_snapshot=$(mktemp)
trap 'rm -f "$build_snapshot"' EXIT
"$build_python" -m oxypanel.desktop_build snapshot --source "$project_dir" --snapshot "$build_snapshot"
npm --prefix "$project_dir/desktop" ci
npm --prefix "$project_dir/desktop" run build
cargo build --locked -j 2 --features custom-protocol --manifest-path "$project_dir/desktop/src-tauri/Cargo.toml"
"$build_python" -m oxypanel.desktop_build record --source "$project_dir" --snapshot "$build_snapshot" --binary "$project_dir/desktop/src-tauri/target/debug/acier-corten-desktop"
