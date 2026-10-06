import json
import os
import subprocess
import sys


def test_worker_error_is_written_to_stderr():
    env = os.environ.copy()
    env["ACIER_CORTEN_DEBUG"] = "0"
    result = subprocess.run(
        [sys.executable, "-m", "oxypanel.desktop_worker"],
        input=json.dumps({"operation": "nope"}) + "\n",
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert result.returncode == 2
    assert "Worker error:" in result.stderr
    assert "Worker error: schema" in result.stderr
    event = json.loads(result.stdout.strip().splitlines()[-1])
    assert event["event"] == "error"
    assert "inconnue" in event["data"]["message"]
    assert "Traceback" not in result.stderr


def test_debug_env_adds_a_traceback():
    env = os.environ.copy()
    env["ACIER_CORTEN_DEBUG"] = "1"
    result = subprocess.run(
        [sys.executable, "-m", "oxypanel.desktop_worker"],
        input=json.dumps({"operation": "nope"}) + "\n",
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert "Worker traceback" in result.stderr
    assert "in dispatch" in result.stderr
    assert "Worker error:" in result.stderr
