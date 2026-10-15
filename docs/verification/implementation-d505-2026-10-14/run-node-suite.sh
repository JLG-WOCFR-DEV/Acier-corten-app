#!/usr/bin/env bash
npm --prefix desktop test > docs/verification/implementation-d505-2026-10-14/node-tests.log 2>&1
result=$?
printf '%s\n' "$result" > docs/verification/implementation-d505-2026-10-14/node-tests.exit
exit "$result"
