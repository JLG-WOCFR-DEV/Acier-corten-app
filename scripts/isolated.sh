#!/usr/bin/env bash
# Run a command in its own session and process group, forwarding Ctrl-C and SIGTERM to it.
#
# On this machine, test runs left in the process group of an agent's shell command (Claude Code,
# Codex) lose processes to an outside SIGKILL: xdist workers "not properly terminated", or the
# whole sequential pytest with exit 137. The same suite in its own session never did in the
# 25 October comparison (see docs/product/BILAN_APP_2026-10-24.md). The command's stdin is
# /dev/null: a background session cannot read the terminal.
#
# A small Python relay rather than `setsid … &`: bash ignores SIGINT in background jobs, and the
# command would inherit that, so Ctrl-C could never reach it.
set -euo pipefail
if [ "$#" -eq 0 ]; then
  echo "usage: scripts/isolated.sh COMMAND [ARG...]" >&2
  exit 2
fi
exec python3 -c '
import os, signal, subprocess, sys

child = None

def forward(number, frame):
    if child is not None:
        try:
            os.killpg(child.pid, number)
        except ProcessLookupError:
            pass

# Installed before the child exists: a relay started in the background inherits SIGINT ignored,
# and an ignored signal would stay ignored across exec; a handled one execs as default.
for number in (signal.SIGINT, signal.SIGTERM):
    signal.signal(number, forward)
child = subprocess.Popen(sys.argv[1:], stdin=subprocess.DEVNULL, start_new_session=True)
status = child.wait()
sys.exit(128 - status if status < 0 else status)
' "$@"
