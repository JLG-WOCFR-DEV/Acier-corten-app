"""PDFs from real frozen bytes, including historical versions and output races."""

from pathlib import Path
import shutil
import pytest
from oxypanel import cutting_plan as plan, frozen_pieces, projects
from oxypanel.model import InputError
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from test_frozen_pieces import freeze, folder
from test_frozen_pieces import root as root


def source(root):
    snapshot = freeze(root)
    reference = snapshot["project"]["frozen_pieces"][0]
    return folder(root, snapshot), reference


def test_pdf_is_vector_deterministic_with_nominal_dimensions_and_untouched_cutting_files(root, tmp_path):
    directory, ref = source(root)
    before = {str(p.relative_to(directory)): file_digest(p) for p in directory.rglob("*") if p.is_file()}
    a = dispatch(
        {
            "operation": "export_frozen_plan",
            "directory": str(directory),
            "expected_manifest_sha256": ref["manifest_sha256"],
            "destination": str(tmp_path / "a.pdf"),
        }
    )
    b = plan.export(str(directory), ref["manifest_sha256"], str(tmp_path / "b.pdf"))
    assert (tmp_path / "a.pdf").read_bytes().startswith(b"%PDF-")
    assert a["sha256"] == b["sha256"] and a["panels"] == a["pages"] == 3
    assert a["views_per_panel"] == 2 and a["unit"] == "mm" and a["paper"] == "A4_landscape"
    assert a["scale_denominators"] == [5, 5, 5] and not a["authorizes_export"]
    assert {str(p.relative_to(directory)): file_digest(p) for p in directory.rglob("*") if p.is_file()} == before


def test_known_manifest_and_used_bytes_are_checked_before_pdf_publication(root, tmp_path, monkeypatch):
    directory, ref = source(root)
    with pytest.raises(InputError):
        plan.export(str(directory), "0" * 64, str(tmp_path / "wrong.pdf"))
    original = plan.frozen.inspect

    def changed(*args):
        result = original(*args)
        (directory / "geometry/panel-01.wkt").write_text("replaced after verification")
        return result

    monkeypatch.setattr(plan.frozen, "inspect", changed)
    with pytest.raises(InputError):
        plan.export(str(directory), ref["manifest_sha256"], str(tmp_path / "race.pdf"))
    assert not (tmp_path / "race.pdf").exists() and not (tmp_path / "wrong.pdf").exists()


def test_existing_destination_and_publication_race_preserve_outputs(root, tmp_path, monkeypatch):
    directory, ref = source(root)
    target = tmp_path / "exists.pdf"
    target.write_bytes(b"original")
    with pytest.raises(InputError):
        plan.export(str(directory), ref["manifest_sha256"], str(target))
    assert target.read_bytes() == b"original"
    destination = tmp_path / "race.pdf"
    link = plan.os.link

    def race(a, b):
        if Path(b) == destination:
            Path(b).write_bytes(b"other writer")
            raise FileExistsError("race")
        return link(a, b)

    monkeypatch.setattr(plan.os, "link", race)
    with pytest.raises(InputError):
        plan.export(str(directory), ref["manifest_sha256"], str(destination))
    assert destination.read_bytes() == b"other writer" and not list(tmp_path.glob(".acier-plan-*"))


def test_plan_can_be_printed_from_a_portable_copy_without_reactivating_the_project(root, tmp_path):
    directory, ref = source(root)
    copied = tmp_path / "copy"
    shutil.copytree(directory, copied)
    p = projects.load(root)[1]
    projects.save(root, p, force_revoke=True)
    result = plan.export(str(copied), ref["manifest_sha256"], str(tmp_path / "old.pdf"))
    assert result["source_manifest_sha256"] == ref["manifest_sha256"]
    assert frozen_pieces.preparation(root)["state"] == "blocked"


@pytest.mark.parametrize("destination", ["plan.svg", "plan.json", ""])
def test_only_pdf_destinations_are_accepted(root, tmp_path, destination):
    directory, ref = source(root)
    with pytest.raises(InputError):
        plan.export(str(directory), ref["manifest_sha256"], str(tmp_path / destination) if destination else "")


def test_annotations_cannot_be_added_to_the_frozen_source(root):
    directory, ref = source(root)
    with pytest.raises(InputError):
        plan.export(str(directory), ref["manifest_sha256"], str(directory / "plan.pdf"))
    assert not (directory / "plan.pdf").exists()


def test_output_symlink_is_preserved_without_creating_its_target(root, tmp_path):
    directory, ref = source(root)
    target = tmp_path / "missing.pdf"
    link = tmp_path / "linked.pdf"
    link.symlink_to(target)
    with pytest.raises(InputError):
        plan.export(str(directory), ref["manifest_sha256"], str(link))
    assert link.is_symlink() and not target.exists()
