#!/usr/bin/env bash
.venv/bin/python -m pytest -vv -m 'not docker and not campaign' > docs/verification/implementation-d503-2026-10-13/python-tests.log 2>&1
result=$?
printf '%s\n' "$result" > docs/verification/implementation-d503-2026-10-13/python-tests.exit
exit "$result"
