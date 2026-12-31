"""Autonomous ZIPs from real disposable projects; local declared decisions only."""

import json
from pathlib import Path
import shutil
import stat
import zipfile
import pytest
from oxypanel import workshop_package as package, cutting_package, frozen_pieces as frozen, projects
from oxypanel import dossier_inputs, dossier_choices, dossier_review, quotation
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError, FutureSchema
from test_frozen_pieces import root as root, freeze, folder, update_file
from test_dossier_review import prepare, examine_all, expected
from test_dossier_inputs import bending
from test_review_context import rewrite_report


def frozen_source(root, bend=False):
    if not bend:
        snapshot = freeze(root)
    else:
        prepare(root)
        c = dossier_choices.describe(projects.load(root)[1])
        c["choices"]["pieces"][0]["bending_required"] = True
        dossier_choices.save(root, c["etag"], c["choices"])
        d = dossier_inputs.describe(root)
        d["inputs"]["bending"] = [bending(root)]
        d["inputs"]["bending"][0]["study"]["toolSource"] = '<script>alert("test")</script>'
        dossier_inputs.save(root, d["etag"], d["inputs"])
        review = examine_all(root)
        dossier_review.accept(root, *expected(review))
        offer = frozen.preparation(root)
        snapshot = frozen.freeze(root, offer["revision"], offer["approval_sha256"])
    ref = snapshot["project"]["frozen_pieces"][-1]
    return folder(root, snapshot), ref


def exported(root, tmp_path, bend=False):
    directory, ref = frozen_source(root, bend)
    result = package.export(directory, ref["manifest_sha256"], str(tmp_path / "workshop.zip"))
    return directory, ref, result


def repack(path, change, rehash=False):
    with zipfile.ZipFile(path) as archive:
        files = {n: archive.read(n) for n in archive.namelist()}
    manifest = json.loads(files.pop("manifest.json"))
    change(manifest, files)
    if rehash:
        manifest["files"] = {n: {"bytes": len(v), "sha256": package.sha(v)} for n, v in files.items()}
    with zipfile.ZipFile(path, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
        archive.writestr("manifest.json", cutting_package.encoded(manifest))


def test_zip_moves_without_the_project_and_keeps_exact_cutting_bytes_and_decisions(root, tmp_path):
    directory, ref, result = exported(root, tmp_path)
    before = {str(p.relative_to(directory)): file_digest(p) for p in directory.rglob("*") if p.is_file()}
    with zipfile.ZipFile(result["file"]) as archive:
        for panel in range(1, 4):
            for suffix in ("svg", "dxf", "wkt"):
                name = f"geometry/panel-{panel:02d}.{suffix}"
                assert archive.read("frozen/" + name) == (directory / name).read_bytes()
        assert archive.read("reviews.json") == (directory / "reviews.json").read_bytes()
        assert archive.read("plan.pdf").startswith(b"%PDF-")
        assert not any(n.startswith("bending/") for n in archive.namelist())
    again = package.export(directory, ref["manifest_sha256"], str(tmp_path / "again.zip"))
    assert again["sha256"] == result["sha256"]
    assert before == {str(p.relative_to(directory)): file_digest(p) for p in directory.rglob("*") if p.is_file()}
    moved = tmp_path / "moved.zip"
    Path(result["file"]).rename(moved)
    root.rename(tmp_path / "hidden-project")
    shown = dispatch(
        {"operation": "inspect_workshop_package", "file": str(moved), "expected_archive_sha256": result["sha256"]}
    )
    assert shown == {**result, "file": str(moved)}
    assert shown["pages"] == shown["panels"] == 3 and shown["quantities_by_panel"] == [2, 2, 2]
    assert not shown["authorizes_export"] and shown["archive_verified"]
    assert cutting_package.inspect_package(moved)["purpose"] == frozen.PURPOSE


def test_required_bending_sheet_is_bound_to_the_approved_input_and_escaped(root, tmp_path):
    directory, _, result = exported(root, tmp_path, True)
    assert result["bending_panels"] == [1]
    manifest = package.inspect_manifest(result["file"])
    with zipfile.ZipFile(result["file"]) as archive:
        sheet = archive.read("bending/panel-01.html").decode()
        assert "Position (mm)" in sheet and "Angle déclaré" in sheet and "90" in sheet
        assert "&lt;script&gt;" in sheet and "<script>" not in sheet
        assert "unknown" not in sheet and "Vertical" in sheet and "À renseigner" in sheet
        assert "aucun développé" in sheet
    data = json.loads((directory / "inputs.json").read_text())
    row = data["dossier"]["inputs"]["bending"][0]
    assert manifest["bending"][0]["input_sha256"] == package.digest(row)
    update_file(
        directory,
        "inputs.json",
        lambda b: cutting_package.encoded(
            {
                **json.loads(b),
                "dossier": {
                    **json.loads(b)["dossier"],
                    "inputs": {
                        **json.loads(b)["dossier"]["inputs"],
                        "bending": [{**row, "spec": {**row["spec"], "angleDeg": 45}}],
                    },
                },
            }
        ),
    )
    with pytest.raises(InputError, match="Pliage différent"):
        frozen.inspect(directory)


@pytest.mark.parametrize("name", ["plan.pdf", "provenance.json", "workshop-profile.json", "reviews.json", "index.html"])
def test_derived_files_cannot_be_substituted_even_after_inventory_is_rehashed(root, tmp_path, name):
    _, _, result = exported(root, tmp_path)
    repack(result["file"], lambda m, f: f.__setitem__(name, f[name] + b"\nreplacement"), True)
    with pytest.raises(InputError):
        package.inspect(result["file"])


@pytest.mark.parametrize(
    "change",
    ["missing", "corrupt", "extra_file", "quantity", "plan_binding", "purpose", "future", "kind", "extra_field"],
)
def test_archive_inventory_relations_and_future_contracts_are_strict(root, tmp_path, change):
    _, _, result = exported(root, tmp_path)

    def edit(m, files):
        if change == "missing":
            files.pop("frozen/geometry/panel-02.dxf")
        if change == "corrupt":
            files["frozen/geometry/panel-01.svg"] += b"corrupt"
        if change == "extra_file":
            files["unexpected.txt"] = b"unexpected"
        if change == "quantity":
            m["quantities_by_panel"][0] = 7
        if change == "plan_binding":
            m["plan"]["source_manifest_sha256"] = "0" * 64
        if change == "purpose":
            m["purpose"] = "future_purpose"
        if change == "future":
            m["schema_version"] = 3
        if change == "kind":
            m["kind"] = "FuturePackage"
        if change == "extra_field":
            m["sent_confirmed"] = True

    repack(result["file"], edit, change in ("extra_file", "corrupt"))
    before = Path(result["file"]).read_bytes()
    with pytest.raises(FutureSchema if change == "future" else InputError):
        cutting_package.inspect_package(result["file"])
    assert Path(result["file"]).read_bytes() == before


def test_bending_sheet_missing_or_rehashed_replacement_is_rejected(root, tmp_path):
    _, _, result = exported(root, tmp_path, True)
    repack(result["file"], lambda m, f: f.__setitem__("bending/panel-01.html", b"other sheet"), True)
    with pytest.raises(InputError):
        package.inspect(result["file"])
    repack(result["file"], lambda m, f: f.pop("bending/panel-01.html"), True)
    with pytest.raises(InputError):
        package.inspect(result["file"])


@pytest.mark.parametrize("mode", ["duplicate", "traversal", "link", "drive"])
def test_unsafe_zip_entries_are_rejected_without_extraction(root, tmp_path, mode):
    _, _, result = exported(root, tmp_path)
    with zipfile.ZipFile(result["file"], "a") as archive:
        if mode == "duplicate":
            with pytest.warns(UserWarning):
                archive.writestr("plan.pdf", b"duplicate")
        elif mode == "traversal":
            archive.writestr("../escaped.txt", b"bad")
        elif mode == "drive":
            archive.writestr("C:/escaped.txt", b"bad")
        else:
            entry = zipfile.ZipInfo("link")
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(entry, "outside")
    with pytest.raises(InputError):
        package.inspect(result["file"])
    assert not (tmp_path.parent / "escaped.txt").exists()


def test_pinned_source_and_output_races_preserve_existing_files(root, tmp_path, monkeypatch):
    directory, ref = frozen_source(root)
    with pytest.raises(InputError):
        package.export(directory, "0" * 64, str(tmp_path / "wrong.zip"))
    destination = tmp_path / "race.zip"
    link = package.os.link

    def race(a, b):
        if Path(b) == destination:
            destination.write_bytes(b"other writer")
            raise FileExistsError("race")
        return link(a, b)

    monkeypatch.setattr(package.os, "link", race)
    with pytest.raises(InputError):
        package.export(directory, ref["manifest_sha256"], str(destination))
    assert destination.read_bytes() == b"other writer" and not list(tmp_path.glob(".acier-package-*"))
    existing = tmp_path / "existing.zip"
    existing.write_bytes(b"original")
    with pytest.raises(InputError):
        package.export(directory, ref["manifest_sha256"], str(existing))
    assert existing.read_bytes() == b"original"
    symlink = tmp_path / "link.zip"
    symlink.symlink_to(tmp_path / "absent.zip")
    with pytest.raises(InputError):
        package.export(directory, ref["manifest_sha256"], str(symlink))
    assert symlink.is_symlink() and not symlink.exists()


def test_capture_checks_bytes_replaced_after_initial_inspection(root, tmp_path, monkeypatch):
    directory, ref = frozen_source(root)
    initial = package.frozen.inspect

    def changed(*args):
        result = initial(*args)
        (directory / "geometry/panel-01.svg").write_bytes(b"changed")
        return result

    monkeypatch.setattr(package.frozen, "inspect", changed)
    with pytest.raises(InputError):
        package.export(directory, ref["manifest_sha256"], str(tmp_path / "race.zip"))
    assert not (tmp_path / "race.zip").exists()


def test_historical_copy_can_be_packaged_without_reactivating_reviews(root, tmp_path):
    directory, ref = frozen_source(root)
    copied = tmp_path / "frozen-copy"
    shutil.copytree(directory, copied)
    projects.save(root, projects.load(root)[1], force_revoke=True)
    result = package.export(copied, ref["manifest_sha256"], str(tmp_path / "historical.zip"))
    with pytest.raises(InputError):
        package.inspect(result["file"], "0" * 64)
    assert frozen.preparation(root)["state"] == "blocked"
    assert package.inspect(result["file"])["frozen_manifest_sha256"] == ref["manifest_sha256"]


@pytest.mark.parametrize("study", [False, True])
def test_selected_reports_and_their_inputs_remain_inspectable_in_the_zip(tmp_path, monkeypatch, study):
    from test_project_comparison import calculate
    from test_dossier_review import selected_report

    root = calculate(tmp_path, monkeypatch, study=study)
    prepare(root)
    selected_report(root)
    dossier_review.accept(root, *expected(examine_all(root)))
    offer = frozen.preparation(root)
    snapshot = frozen.freeze(root, offer["revision"], offer["approval_sha256"])
    directory = folder(root, snapshot)
    ref = snapshot["project"]["frozen_pieces"][-1]
    result = package.export(directory, ref["manifest_sha256"], str(tmp_path / "reports.zip"))
    record = projects.load(root)[1]["history"][-1]
    with zipfile.ZipFile(result["file"]) as archive:
        name = f"reports/{record['id']}/result/{'study.json' if study else 'run.json'}"
        assert archive.read("frozen/" + name) == (directory / name).read_bytes()
        assert json.loads(archive.read("provenance.json"))["reports"][0]["run_id"] == record["id"]
    root.rename(tmp_path / "unavailable")
    assert package.inspect(result["file"], result["sha256"])["archive_verified"]


def test_inspection_returns_the_digest_of_captured_archive_bytes_when_the_path_is_replaced(root, tmp_path, monkeypatch):
    _, _, result = exported(root, tmp_path)
    original = package.zipfile.ZipFile

    def replace(stream, *args, **kwargs):
        opened = original(stream, *args, **kwargs)
        if isinstance(stream, package.io.BytesIO):
            Path(result["file"]).write_bytes(b"replaced during inspection")
        return opened

    monkeypatch.setattr(package.zipfile, "ZipFile", replace)
    shown = package.inspect(result["file"], result["sha256"])
    assert shown["sha256"] == result["sha256"] and file_digest(result["file"]) != shown["sha256"]


def test_duplicate_json_header_is_rejected_even_if_its_last_value_is_valid(root, tmp_path):
    _, _, result = exported(root, tmp_path)
    with zipfile.ZipFile(result["file"]) as archive:
        files = {n: archive.read(n) for n in archive.namelist()}
    files["manifest.json"] = b'{"schema_version":2,' + files["manifest.json"][1:]
    with zipfile.ZipFile(result["file"], "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    with pytest.raises(InputError):
        package.inspect(result["file"])


def test_archive_cannot_add_annotations_or_other_files_to_its_frozen_source(root):
    directory, ref = frozen_source(root)
    with pytest.raises(InputError):
        package.export(directory, ref["manifest_sha256"], str(directory / "dossier.zip"))
    assert not (directory / "dossier.zip").exists()
    assert frozen.inspect(directory, ref["manifest_sha256"])["panels"] == 3


def test_quotation_is_in_the_inventory_with_all_other_attachment_hashes(root, tmp_path):
    _, _, result = exported(root, tmp_path)
    manifest = package.inspect_manifest(result["file"])
    with zipfile.ZipFile(result["file"]) as archive:
        sheet = json.loads(archive.read(quotation.JSON_NAME))
        assert archive.read(quotation.PDF_NAME).startswith(b"%PDF-")
        assert sheet["quantity"] == 6 and [p["quantity"] for p in sheet["panels"]] == [2, 2, 2]
        assert sheet["requester"] == "à préciser"  # No requester identity in frozen inputs.
        assert sheet["totals"]["mass_kg"] == sum(p["total_mass_kg"] for p in sheet["panels"])
        excluded = {"manifest.json", quotation.JSON_NAME, quotation.PDF_NAME}
        assert {item["file"] for item in sheet["attachments"]} == set(archive.namelist()) - excluded
        for item in sheet["attachments"]:
            assert item["sha256"] == manifest["files"][item["file"]]["sha256"]
            assert item["sha256"] == package.sha(archive.read(item["file"]))
        for name in (quotation.JSON_NAME, quotation.PDF_NAME):
            assert manifest["files"][name]["sha256"] == package.sha(archive.read(name))
        index = archive.read("index.html").decode()
        assert 'href="demande-de-devis.pdf">Demande de devis (PDF)' in index
        assert 'href="demande-de-devis.json"' in index


@pytest.mark.parametrize("name", [quotation.JSON_NAME, quotation.PDF_NAME])
@pytest.mark.parametrize("mode", ["missing", "replaced"])
def test_quotation_cannot_be_removed_or_replaced_even_with_rehashed_inventory(root, tmp_path, name, mode):
    _, _, result = exported(root, tmp_path)

    def change(manifest, files):
        if mode == "missing":
            files.pop(name)
        else:
            files[name] = b"{}" if name.endswith(".json") else b"%PDF-replacement"

    repack(result["file"], change, True)
    with pytest.raises(InputError):
        package.inspect(result["file"])


def test_legacy_analysis_without_one_panel_verdict_refuses_package_and_preserves_frozen_files(root, tmp_path):
    rewrite_report(root, lambda report: report["panels"][1].pop("verdict"))
    directory, ref = frozen_source(root)
    before = {str(p.relative_to(directory)): file_digest(p) for p in directory.rglob("*") if p.is_file()}
    destination = tmp_path / "legacy.zip"
    with pytest.raises(InputError, match="Réanalyser le projet") as caught:
        package.export(directory, ref["manifest_sha256"], str(destination))
    assert caught.value.code == "review_context"
    assert not destination.exists()
    assert before == {str(p.relative_to(directory)): file_digest(p) for p in directory.rglob("*") if p.is_file()}


def test_first_page_and_quotation_state_what_the_drawing_does_not_meet(root, tmp_path):
    """A cold reader took « Ponts ≥ 8 mm » for a limit that was met: 173 findings only stood in the JSON."""
    gap = {"measured_gap_mm": 0.625, "threshold_mm": 8.0, "rule_source": "default", "rule_status": "provisional"}

    def tight(report):
        for wide in (3.0, 0.625):
            report["panels"][0]["findings"].append(
                {"code": "CLOSE_CUTS", "severity": "warning", "message": "x", "position_mm": [1, 1],
                 "evidence": {**gap, "measured_gap_mm": wide}})

    rewrite_report(root, tight)
    _, _, result = exported(root, tmp_path)
    with zipfile.ZipFile(result["file"]) as archive:
        index = archive.read("index.html").decode()
        sheet = json.loads(archive.read(quotation.JSON_NAME))
    assert "découpes trop proches (2)" in index
    assert "Écart entre découpes : 0,62 mm au plus étroit, pour 8 mm demandés." in index
    assert "examinés, pas corrigés" in index and "Non renseigné : " in index
    assert sheet["panels"][0]["findings"]["narrowest"][0]["measured_mm"] == 0.625


def too_wide(report):
    report["panels"][0]["findings"].append(
        {"code": "SHEET_FORMAT", "severity": "warning", "message": "x", "position_mm": None, "evidence": {}}
    )


def test_the_dossier_never_prints_the_code_of_a_finding(root, tmp_path):
    rewrite_report(root, too_wide)
    _, _, result = exported(root, tmp_path)
    with zipfile.ZipFile(result["file"]) as archive:
        index = archive.read("index.html").decode()
        sheet = json.loads(archive.read(quotation.JSON_NAME))
    assert "panneau plus grand que la tôle (1)" in index and "SHEET_FORMAT" not in index
    assert {"code": "SHEET_FORMAT", "label": "panneau plus grand que la tôle", "count": 1} in sheet["panels"][0]["findings"]["kinds"]


@pytest.mark.parametrize("edition", [1, 2, 3])
def test_archives_published_in_a_former_wording_stay_valid(root, tmp_path, monkeypatch, edition):
    rewrite_report(root, too_wide)
    current = package.assemble
    monkeypatch.setattr(package, "assemble", lambda raw, inner, files, _=None: current(raw, inner, files, edition))
    _, _, result = exported(root, tmp_path)
    monkeypatch.undo()
    with zipfile.ZipFile(result["file"]) as archive:
        index = archive.read("index.html").decode()
        assert ("Constats sur le dessin" in index) == (edition >= 2) and ("au moment du gel" in index) == (edition < 3)
        # The bare code was printed until edition 4: such a dossier is still recognised.
        assert ("SHEET_FORMAT" in index) == (edition >= 2)
    assert package.inspect(result["file"])["archive_verified"] is True


@pytest.mark.parametrize(
    "named,expected_text",
    [
        ("S355J2WP", "Nuances différentes : S355J2WP dans le devis, S355J2W dans le calcul de tenue."),
        ("Corten", "Nuance exacte à préciser : aucune dans le devis, S355J2W dans le calcul de tenue."),
        ("S355J2W / Corten B", None),
    ],
)
def test_the_dossier_says_when_another_steel_was_assumed(root, tmp_path, named, expected_text):
    prepare(root, named)
    # The author reads it while reviewing the dossier, before the workshop does.
    material = next(item for item in dossier_review.describe(root)["items"] if item["id"] == "material")
    assert material["state"] == ("warning" if expected_text else "complete")
    assert material["message"].startswith(expected_text or named)
    dossier_review.accept(root, *expected(examine_all(root)))
    offer = frozen.preparation(root)
    snapshot = frozen.freeze(root, offer["revision"], offer["approval_sha256"])
    ref = snapshot["project"]["frozen_pieces"][-1]
    result = package.export(folder(root, snapshot), ref["manifest_sha256"], str(tmp_path / "workshop.zip"))
    with zipfile.ZipFile(result["file"]) as archive:
        index = archive.read("index.html").decode()
        sheet = json.loads(archive.read(quotation.JSON_NAME))
    if expected_text is None:
        assert "grade_notice" not in sheet and "Nuances différentes" not in index
        assert sheet["material_grade"]["value"] == "S355J2W ou Corten B"
    else:
        assert sheet["grade_notice"].startswith(expected_text) and expected_text in index


def test_the_first_page_uses_plain_words_and_gives_the_format(root, tmp_path):
    _, _, result = exported(root, tmp_path)
    with zipfile.ZipFile(result["file"]) as archive:
        index = archive.read("index.html").decode()
    assert "mm, épaisseur " in index and "Nuance demandée : S355 déclarée</p>" in index
    assert not [word for word in ("gel.", "kerf", "Provenance", "Décisions locales") if word in index]
