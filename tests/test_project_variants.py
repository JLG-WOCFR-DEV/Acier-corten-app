from copy import deepcopy
from pathlib import Path

import pytest

from oxypanel import drafts, projects, project_variants, variant_study
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError
from oxypanel.project_backup import LOCKS
from test_variant_study import prepared, runner


def inventory(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file() and p.name not in LOCKS}


def test_independent_copy_preserves_results_and_invalidates_after_edit(tmp_path, monkeypatch):
    source = prepared(tmp_path / "source", hole=True)
    batch = variant_study.create_from_project(source, 1, "aster", "run", [1, 3])["variant_study_id"]
    variant_study.launch_from_project(source, batch, runner=runner(lambda case, seen: None))
    (source / "note.txt").write_text("Conserver cette note")
    before = inventory(source)
    initial = projects.load(source)[1]
    monkeypatch.setattr(project_variants, "library_root", lambda: tmp_path / "library")

    def no_calculation(*args, **kwargs):
        pytest.fail("La duplication ne doit pas lancer de calcul")

    monkeypatch.setattr(projects, "run_case", no_calculation)
    monkeypatch.setattr(projects, "run_study", no_calculation)
    copied = dispatch(
        {"operation": "duplicate_project", "path": str(source), "expected_updated_utc": initial["updated_utc"]}
    )
    destination = Path(copied["path"])
    assert inventory(source) == before
    assert copied["project"]["name"] == initial["name"] + " — variante"
    origin = copied["project"]["variant_origin"]
    assert origin["project_sha256"] == file_digest(source / "project.json")
    assert origin["source_sha256"] == initial["source"]["sha256"]
    assert copied["project"]["active_revision"] == initial["active_revision"]
    assert copied["project"]["history"] == initial["history"]
    assert len(copied["runs"]) == len(initial["history"])
    assert copied["variant_studies"][0]["variants_verified"] == 2
    for relative, content in before.items():
        if relative not in ("project.json", "project.previous.json"):
            assert (destination / relative).read_bytes() == content
    config = deepcopy(copied["project"])
    config["settings"]["thickness_mm"] = 2
    config["mechanical"]["material"]["E_MPa"] = 180000
    changed = projects.configure(destination, config["settings"], config["mechanical"], config["raster"])
    assert changed["project"]["dirty"]
    assert not changed["variant_studies"][0]["configuration_matches_active"]
    assert inventory(source) == before
    assert not list((tmp_path / "library").glob(".creating-*"))
    assert drafts.list_drafts(root=tmp_path / "library")["drafts"][0]["state"] == "ready"
    source.rename(tmp_path / "original-unavailable")
    assert projects.snapshot(destination)["project"]["name"] == copied["project"]["name"]


def test_stale_or_missing_version_refused_before_copy(tmp_path):
    source = prepared(tmp_path / "source")
    library = tmp_path / "library"
    for version in ("stale", "", None):
        with pytest.raises(InputError):
            project_variants.duplicate_project(source, version, root=library)
    assert not library.exists()
    for name in ("", "  ", 42, "x" * 121):
        with pytest.raises(InputError, match="Nom de variante"):
            project_variants.duplicate_project(source, projects.load(source)[1]["updated_utc"], name=name, root=library)
    assert not library.exists()


def test_copies_are_unique_and_nested_destination_is_refused(tmp_path):
    source = prepared(tmp_path / "source")
    initial = projects.load(source)[1]
    with pytest.raises(InputError, match="hors du projet"):
        project_variants.duplicate_project(source, initial["updated_utc"], root=source / "library")
    paths = [
        project_variants.duplicate_project(
            source, initial["updated_utc"], name=" Essai 2 mm ", root=tmp_path / "library"
        )["path"]
        for _ in range(2)
    ]
    assert len(set(paths)) == 2
    assert all(projects.load(path)[1]["variant_origin"]["name"] == initial["name"] for path in paths)
    assert all(projects.load(path)[1]["name"] == "Essai 2 mm" for path in paths)


def test_failed_publication_preserves_source_and_keeps_copy_recoverable(tmp_path, monkeypatch):
    source = prepared(tmp_path / "source")
    before = inventory(source)
    initial = projects.load(source)[1]
    rename = Path.rename

    def fail(self, target):
        if self.name == "project.json" and Path(target).parent.name.startswith("variante-"):
            raise OSError("disque indisponible")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(InputError, match="Préparation conservée"):
        project_variants.duplicate_project(source, initial["updated_utc"], root=tmp_path / "library")
    assert inventory(source) == before
    assert not any(p.exists() for p in (tmp_path / "library").glob("variante-*/project.json"))
    assert list((tmp_path / "library").glob(".creating-*/source.acier.zip"))
    with projects.project_writer(source):
        pass  # Failure releases the source writer lock.
