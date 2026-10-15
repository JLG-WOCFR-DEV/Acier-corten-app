#!/usr/bin/env bash
ACIER_CORTEN_BASE_PYTHON=/home/legoussejerome/dev/clones/Acier-corten-app/.venv/bin/python cargo test --locked -j 2 --features custom-protocol --manifest-path desktop/src-tauri/Cargo.toml > docs/verification/implementation-d505-2026-10-14/native-tests.log 2>&1
result=$?
printf '%s\n' "$result" > docs/verification/implementation-d505-2026-10-14/native-tests.exit
exit "$result"
