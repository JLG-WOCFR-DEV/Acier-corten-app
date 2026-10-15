import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/registry_status.py"
spec = importlib.util.spec_from_file_location("registry_status", SCRIPT)
registry_status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry_status)


def test_registry_is_consistent_and_status_table_is_current(capsys):
    assert registry_status.main(["--check"]) == 0, capsys.readouterr().err


def test_registry_rejects_unknown_status_and_missing_gate():
    registry = registry_status.json.loads(registry_status.REGISTRY.read_text())
    registry["tasks"][0]["status"] = "done"
    del registry["tasks"][1]["gate"]
    found = registry_status.problems(registry)
    assert any("unknown status 'done'" in item for item in found)
    assert any("unknown gate 'missing'" in item for item in found)
