import json
from pathlib import Path
import subprocess

import pytest

from oxypanel import releases, distribution
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError


def release(prefix, number):
    identifier = "release-" + str(number) * 16
    folder = prefix / "releases" / identifier
    package = folder / "package"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("VERSION=" + repr(number))
    python = folder / "lib/acier-corten/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text("python")
    (folder / "binary").write_text("binary " + str(number))
    write_json(
        folder / "release.json",
        {
            "schema_version": 1,
            "kind": "AcierCortenRelease",
            "id": identifier,
            "version": "0.1.0",
            "created_utc": "test",
            "worker": "lib/acier-corten/bin/python",
            "python_sha256": file_digest(python),
            "worker_package": "package",
            "worker_files": releases.package_files(package),
            "files": {"binary": file_digest(folder / "binary")},
        },
    )
    return identifier, folder


def test_switch_and_return_do_not_touch_projects_or_old_runtime(tmp_path):
    prefix = tmp_path / "prefix"
    a, first = release(prefix, 1)
    b, second = release(prefix, 2)
    project = prefix / "projects" / "panneau"
    project.mkdir(parents=True)
    (project / "note").write_text("keep")
    assert releases.activate(prefix, a)["current"] == a
    assert releases.activate(prefix, b)["previous"] == a
    assert releases.activate(prefix)["current"] == a
    assert releases.activate(prefix)["current"] == b
    assert (first / "binary").read_text() == "binary 1"
    assert (project / "note").read_text() == "keep"
    assert len(releases.listing(prefix)["releases"]) == 2


def test_bad_target_refused_but_broken_current_can_return_to_good_version(tmp_path):
    a, first = release(tmp_path, 1)
    b, second = release(tmp_path, 2)
    releases.activate(tmp_path, a)
    releases.activate(tmp_path, b)
    (second / "package" / "__init__.py").write_text("tampered")
    with pytest.raises(InputError, match="Worker modifié"):
        releases.activate(tmp_path, b)
    assert releases.selected(tmp_path) == b
    assert releases.activate(tmp_path)["current"] == a
    assert not next(r for r in releases.listing(tmp_path)["releases"] if r["id"] == b)["ready"]


def test_unknown_external_or_incomplete_release_refused(tmp_path):
    with pytest.raises(InputError):
        releases.activate(tmp_path, "../../elsewhere")
    identifier, folder = release(tmp_path, 1)
    (folder / "binary").unlink()
    with pytest.raises(InputError, match="Composant"):
        releases.activate(tmp_path, identifier)
    (tmp_path / "current").symlink_to("/tmp/other-runtime")
    with pytest.raises(InputError, match="hors"):
        releases.selected(tmp_path)


def test_failed_install_keeps_active_selection_and_existing_runtime(tmp_path, monkeypatch):
    prefix = tmp_path / "prefix"
    identifier, folder = release(prefix, 1)
    releases.activate(prefix, identifier)
    source = tmp_path / "source"
    (source / "src/oxypanel").mkdir(parents=True)
    (source / "src/oxypanel/__init__.py").write_text("")
    (source / "pyproject.toml").write_text('[project]\nversion="0.1.0"\n')

    def fail(*args, **kwargs):
        raise InputError("pip failed")

    monkeypatch.setattr(releases, "install_pilot", fail)
    with pytest.raises(InputError, match="non activée"):
        releases.install(source, prefix)
    assert releases.selected(prefix) == identifier
    rows = releases.listing(prefix)["releases"]
    assert len(rows) == 2 and sum(row["ready"] for row in rows) == 1


def test_successful_preparation_verifies_source_and_installed_worker(tmp_path, monkeypatch):
    source = tmp_path / "source"
    (source / "src/oxypanel").mkdir(parents=True)
    (source / "src/oxypanel/__init__.py").write_text('VERSION="0.1.0"')
    (source / "pyproject.toml").write_text('[project]\nversion="0.1.0"\n')

    def install(source, root, **kwargs):
        for name in [
            "bin/acier-corten",
            "bin/acier-corten-desktop",
            "share/acier-corten/manifest.json",
            "share/acier-corten/LICENSES.txt",
            "lib/acier-corten/bin/python",
        ]:
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(name)
        package = root / "package"
        package.mkdir()
        (package / "__init__.py").write_text((source / "src/oxypanel/__init__.py").read_text())
        return {"worker": str(root / "lib/acier-corten/bin/python"), "app_version": "0.1.0", "desktop_binary": False}

    def probe(args, **kwargs):
        package = Path(args[0]).parents[3] / "package"
        return subprocess.CompletedProcess(
            args,
            0,
            json.dumps({"path": str(package), "version": "0.1.0", "files": releases.package_files(package)}),
            "",
        )

    monkeypatch.setattr(releases, "install_pilot", install)
    monkeypatch.setattr(releases.subprocess, "run", probe)
    result = releases.install(source, tmp_path / "prefix")
    assert releases.verify(tmp_path / "prefix", result["current"])["version"] == "0.1.0"
    assert "pwd -P" in (tmp_path / "prefix/bin/acier-corten").read_text()
    before = releases.selected(tmp_path / "prefix")

    def bad_probe(args, **kwargs):
        result = probe(args, **kwargs)
        data = json.loads(result.stdout)
        data["files"] = {}
        result.stdout = json.dumps(data)
        return result

    monkeypatch.setattr(releases.subprocess, "run", bad_probe)
    with pytest.raises(InputError, match="concordent"):
        releases.install(source, tmp_path / "prefix")
    assert releases.selected(tmp_path / "prefix") == before


def test_legacy_prefix_not_moved_or_overwritten(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    prefix = tmp_path / "prefix"
    manifest = prefix / "share/acier-corten/manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("legacy")
    with pytest.raises(InputError, match="Ancien préfixe"):
        releases.install(source, prefix)
    with pytest.raises(InputError, match="réinstallation"):
        distribution.install_pilot(source, prefix)
    assert manifest.read_text() == "legacy"


def test_venv_interpreter_link_is_allowed_but_changed_bytes_are_refused(tmp_path):
    identifier, folder = release(tmp_path / "prefix", 1)
    base = tmp_path / "host-python"
    base.write_text("python")
    python = folder / "lib/acier-corten/bin/python"
    python.unlink()
    python.symlink_to(base)
    assert releases.verify(tmp_path / "prefix", identifier)["id"] == identifier
    base.write_text("changed interpreter")
    with pytest.raises(InputError, match="Python.*modifié"):
        releases.verify(tmp_path / "prefix", identifier)


def test_installation_lock_refuses_a_second_writer(tmp_path):
    with releases.locked(tmp_path):
        with pytest.raises(InputError, match="déjà en cours"):
            with releases.locked(tmp_path):
                pass


def test_graphical_release_cannot_be_replaced_by_missing_interface(tmp_path):
    prefix = tmp_path / "prefix"
    identifier, folder = release(prefix, 1)
    receipt = json.loads((folder / "release.json").read_text())
    receipt["desktop_binary"] = True
    write_json(folder / "release.json", receipt)
    releases.activate(prefix, identifier)
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(InputError, match="remplacement absente"):
        releases.install(source, prefix)
    assert releases.selected(prefix) == identifier
