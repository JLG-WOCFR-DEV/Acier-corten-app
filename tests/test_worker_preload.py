"""A worker prepared ahead of time answers exactly like a cold one."""
import json
import os
import subprocess
import sys
import time

from oxypanel import desktop_worker


def run(preload, wait=0.0, request=b'{"operation": "motif_catalog"}\n'):
    env = {**os.environ, "ACIER_CORTEN_PRELOAD": "1" if preload else "0"}
    child = subprocess.Popen([sys.executable, "-u", "-m", "oxypanel.desktop_worker"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    time.sleep(wait)
    out, _ = child.communicate(request, timeout=120)
    return child.returncode, [json.loads(line) for line in out.decode().splitlines() if line.strip()]


def test_prepared_worker_returns_the_same_result_as_a_cold_one():
    cold = run(False)
    warm = run(True, wait=0.5)
    assert cold[0] == warm[0] == 0
    assert cold[1] == warm[1]
    assert warm[1][-1]["event"] == "result"


def test_prepared_worker_exits_when_the_shell_disappears_before_any_request():
    code, events = run(True, request=b"")
    assert code != 0
    assert events[-1]["event"] == "error" and events[-1]["data"]["code"] == "schema"


def test_a_module_that_fails_to_preload_is_reported_by_the_request_not_the_preparation(monkeypatch):
    monkeypatch.setattr(desktop_worker, "PRELOADED", ("module_that_does_not_exist", "geometry"))
    monkeypatch.setattr(desktop_worker, "_request_waiting", lambda: False)
    desktop_worker.preload()
    assert "oxypanel.geometry" in sys.modules
