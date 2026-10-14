#!/usr/bin/env bash
npm --prefix desktop test > docs/verification/implementation-d503-2026-10-13/node-tests.log 2>&1
result=$?
printf '%s\n' "$result" > docs/verification/implementation-d503-2026-10-13/node-tests.exit
exit "$result"
