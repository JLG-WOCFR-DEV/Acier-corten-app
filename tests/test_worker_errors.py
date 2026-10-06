import io
import json
import zipfile

from shapely.errors import GEOSException

import pytest

from oxypanel import desktop_worker as worker
from oxypanel.model import InputError


@pytest.mark.parametrize(
    "error,code,exit_code",
    [
        (InputError("Version future", code="future_schema"), "future_schema", 2),
        (InputError("Chemin SVG ouvert"), None, 2),
        (KeyboardInterrupt(), "cancelled", 130),
        (FileNotFoundError("source.png"), "file_missing", 2),
        (PermissionError("Accès refusé"), "permission_denied", 2),
    ],
)
def test_error_protocol_keeps_cause_code_and_operation(monkeypatch, capsys, error, code, exit_code):
    monkeypatch.setattr(worker.sys, "stdin", io.StringIO('{"operation":"analyze"}'))

    def fail(request):
        raise error

    monkeypatch.setattr(worker, "dispatch", fail)
    assert worker.main() == exit_code
    event = json.loads(capsys.readouterr().out)
    assert event["event"] == "error"
    assert event["data"]["operation"] == "analyze"
    assert event["data"].get("code") == code
    assert event["data"]["message"]


def test_bad_json_still_emits_an_error(monkeypatch, capsys):
    monkeypatch.setattr(worker.sys, "stdin", io.StringIO("{broken"))
    assert worker.main() == 2
    assert json.loads(capsys.readouterr().out)["data"]["operation"] is None


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("secret-sentinel-worker"),
        GEOSException("secret-sentinel-worker"),
        zipfile.BadZipFile("secret-sentinel-worker"),
        KeyError("secret-sentinel-worker"),
        TypeError("secret-sentinel-worker"),
        StopIteration("secret-sentinel-worker"),
    ],
)
@pytest.mark.parametrize("debug", ["0", "1"])
def test_unexpected_errors_are_structured_and_trace_never_exposes_values(monkeypatch, capsys, error, debug):
    monkeypatch.setenv("ACIER_CORTEN_DEBUG", debug)
    monkeypatch.setattr(worker.sys, "stdin", io.StringIO('{"operation":"analyze"}'))

    def fail(request):
        raise error

    monkeypatch.setattr(worker, "dispatch", fail)
    assert worker.main() == 2
    captured = capsys.readouterr()
    events = [json.loads(line) for line in captured.out.splitlines()]
    assert [event["event"] for event in events] == ["error"]
    assert events[0]["data"]["code"] == "internal"
    assert events[0]["data"]["operation"] == "analyze"
    assert "secret-sentinel-worker" not in captured.out + captured.err
    assert ("Worker traceback" in captured.err) == (debug == "1")
    if debug == "1":
        assert "in fail" in captured.err


@pytest.mark.parametrize(
    "operation,payload,key",
    [
        ("open_project", {}, "path"),
        ("new_project", {"path": "/fixture"}, "source"),
        ("export_review", {"path": "/fixture"}, "destination"),
        ("configure", {"path": "/fixture"}, "settings"),
        ("calculate", {"path": "/fixture"}, "panel"),
    ],
)
def test_missing_fields_have_explicit_schema_errors(monkeypatch, capsys, operation, payload, key):
    monkeypatch.setattr(worker.sys, "stdin", io.StringIO(json.dumps({"operation": operation, **payload})))
    assert worker.main() == 2
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert not any(e["event"] == "result" for e in events)
    assert events[-1]["data"]["code"] == "schema"
    assert events[-1]["data"]["message"] == f"{key} : " + (
        "texte requis" if key in ("path", "source", "destination") else "champ requis"
    )


@pytest.mark.parametrize("path", [None, "", "   ", True, [], 42])
def test_invalid_required_path_does_not_reach_project_code(monkeypatch, capsys, path):
    monkeypatch.setattr(worker.sys, "stdin", io.StringIO(json.dumps({"operation": "open_project", "path": path})))
    assert worker.main() == 2
    event = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert event["data"]["code"] == "schema"
    assert event["data"]["message"] == "path : texte requis"
