from pathlib import Path
from types import SimpleNamespace

import pytest

from oxypanel import mechanical_reuse as cache
from oxypanel.mechanical_case import file_digest, write_json


@pytest.fixture
def inventoried(tmp_path, monkeypatch):
    prior = tmp_path / "source"
    prior.mkdir()
    out = tmp_path / "target"
    out.mkdir()
    run = dict(
        execution_status="completed",
        numerical_status="satisfactory",
        engine_files_match_loaded=True,
        engine_sha256="loaded",
        versions={"python": "test"},
        source_sha256="shape",
        solver="calculix",
        input_sha256="full-case",
        case={"mesh": {"size_mm": 5}, "height_mm": 400},
        artifacts={"mesh": "mesh-attempt-1/mesh.json"},
        mesh={"gmsh_version": "1"},
        solver_execution={"image_id": "image"},
    )
    write_json(prior / "run.json", run)
    write_json(prior / "manifest.json", {"files": {"run.json": file_digest(prior / "run.json")}})
    token = cache.previous_result.set((prior, file_digest(prior / "manifest.json")))
    monkeypatch.setattr(cache, "version", lambda _: "1")
    monkeypatch.setattr(cache.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="image"))
    try:
        yield prior, out, run
    finally:
        cache.previous_result.reset(token)


def test_cache_identity_and_mesh_fallback(inventoried, monkeypatch):
    prior, out, request = inventoried
    assert cache.checked_previous(out, request)[-1]
    for key in ("source_sha256", "engine_sha256", "versions"):
        assert cache.checked_previous(out, dict(request, **{key: "changed"})) is None
    assert cache.checked_previous(out, dict(request, input_sha256="different-load"))[-1] is False
    monkeypatch.setattr(
        cache.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="different-image")
    )
    assert cache.checked_previous(out, request)[-1] is False
    (prior / "run.json").write_text("{}")
    assert cache.checked_previous(out, request) is None


def test_failed_copy_never_publishes_partial_artifacts(inventoried, monkeypatch):
    prior, out, _ = inventoried
    files = {p.name: file_digest(p) for p in prior.iterdir()}
    original = Path.rename

    def partial(path, target):
        if target == out / "run.json":
            raise OSError("Disque plein")
        return original(path, target)

    monkeypatch.setattr(Path, "rename", partial)
    with pytest.raises(OSError):
        cache.copy_verified(prior, files, out, ["manifest.json", "run.json"])
    assert list(out.iterdir()) == []
    assert not list(out.parent.glob(".reuse-*"))
