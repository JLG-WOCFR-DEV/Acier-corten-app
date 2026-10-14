#!/usr/bin/env bash
.venv/bin/python -m pytest -q tests/test_workshop_package.py > docs/verification/implementation-d503-2026-10-13/package-tests-final.log 2>&1
result=$?
printf '%s\n' "$result" > docs/verification/implementation-d503-2026-10-13/package-tests-final.exit
exit "$result"
