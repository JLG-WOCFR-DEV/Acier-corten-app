#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
npm --prefix "$project_dir/desktop" ci
npm --prefix "$project_dir/desktop" run build
cargo build --locked -j 2 --features custom-protocol --manifest-path "$project_dir/desktop/src-tauri/Cargo.toml"
