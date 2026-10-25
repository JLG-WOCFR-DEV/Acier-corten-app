"""scripts/isolated.sh: own session, exit status kept, Ctrl-C and SIGTERM forwarded."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "isolated.sh"


def run(*command):
    return subprocess.run(["bash", str(SCRIPT), *command], capture_output=True, text=True, timeout=30)


def test_the_command_leads_its_own_session_and_keeps_its_exit_status():
    code = "import os, sys; print(os.getsid(0) == os.getpid(), os.getpgid(0) == os.getpid()); sys.exit(3)"
    result = run(sys.executable, "-c", code)
    assert result.returncode == 3
    assert result.stdout.split() == ["True", "True"]
    assert run().returncode == 2


def test_the_command_reads_no_terminal():
    result = run(sys.executable, "-c", "import sys; print(repr(sys.stdin.read()))")
    assert result.stdout.strip() == "''"


@pytest.mark.parametrize(("sent", "expected"), [(signal.SIGINT, "interrupted"), (signal.SIGTERM, "terminated")])
def test_signals_reach_the_isolated_command(tmp_path, sent, expected):
    ready, outcome = tmp_path / "ready", tmp_path / "outcome"
    code = f"""
import pathlib, signal, sys, time
def stop(number, frame):
    pathlib.Path({str(outcome)!r}).write_text("terminated")
    sys.exit(143)
signal.signal(signal.SIGTERM, stop)
pathlib.Path({str(ready)!r}).write_text("1")
try:
    time.sleep(30)
except KeyboardInterrupt:
    pathlib.Path({str(outcome)!r}).write_text("interrupted")
    sys.exit(130)
"""
    wrapper = subprocess.Popen(["bash", str(SCRIPT), sys.executable, "-c", code])
    deadline = time.monotonic() + 10
    while not ready.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert ready.exists()
    os.kill(wrapper.pid, sent)
    assert wrapper.wait(timeout=10) == (130 if sent == signal.SIGINT else 143)
    assert outcome.read_text() == expected


def test_a_relay_started_in_the_background_still_lets_ctrl_c_reach_the_command():
    # Background jobs of a non-interactive shell may start with SIGINT ignored; the relay must
    # not pass that on, or the isolated suite could never be interrupted.
    probe = "import signal; print(signal.getsignal(signal.SIGINT) is signal.SIG_IGN)"
    shell = f"trap '' INT; bash {SCRIPT} {sys.executable} -c '{probe}' & wait"
    result = subprocess.run(["bash", "-c", shell], capture_output=True, text=True, timeout=30)
    assert result.stdout.strip() == "False"
