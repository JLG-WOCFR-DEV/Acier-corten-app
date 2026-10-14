"""Preparatory declarations on owned projects; no material qualification."""

from copy import deepcopy
from hashlib import sha256
import signal
import subprocess
import sys

import pytest

from oxypanel import dossier_inputs as dossier, projects, review_journal as journal, project_backup
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError, FutureSchema
from oxypanel.worker_commands import run
from test_review_context import root as prepared_root


@pytest.fixture
def root(tmp_path):
    return prepared_root.__wrapped__(tmp_path)


def inputs(root):
    current = dossier.describe(root)
    value = deepcopy(current["inputs"])
    value["quantities"] = {"panel_count": 3, "values": [2, 4, 1], "unit": "piece"}
    return current, value


def bending(root):
    project = projects.load(root)[1]
    revision, folder, _ = projects.active(root, project)
    settings = project["settings"]
    study = {key: "" for key in dossier.TEXT_FIELDS}
    study.update({key: None for key in dossier.NUMBER_FIELDS})
    study.update(rolling="unknown", method="unknown", limitsApplicable=False, materialCurve=None)
    return {
        "panel": 1,
        "revision_id": revision["id"],
        "geometry_sha256": file_digest(folder / "panel-01.wkt"),
        "dimensions": {
            "width_mm": settings["panel_width_mm"],
            "height_mm": settings["panel_height_mm"],
            "thickness_mm": settings["thickness_mm"],
            "unit": "mm",
        },
        "spec": {"axis": "vertical", "positionMm": 100, "angleDeg": 90, "radiusMm": 6},
        "repeat": False,
        "study": study,
    }


def test_quantity_save_is_journalled_and_revokes_only_dossier(root):
    current, value = inputs(root)
    before = journal.inspect(root)
    assert current["quantity_state"] == "missing"
    response = dossier.save(root, current["etag"], value)
    assert response["quantity_state"] == "current" and response["qualification_status"] == "not_evaluated"
    assert response["project_snapshot"]["project"]["dossier"] == value
    after = journal.inspect(root)
    assert after["epochs"] == {"cutting": before["epochs"]["cutting"], "dossier": before["epochs"]["dossier"] + 1}
    assert not after["authorizes_export"]
    dossier.save(root, response["etag"], value)
    assert journal.inspect(root) == after


@pytest.mark.parametrize(
    "change",
    ["quantity_bool", "quantity_zero", "quantity_fraction", "quantity_count", "quantity_unit", "future", "extra"],
)
def test_invalid_declarations_never_replace_saved_project(root, change):
    current, value = inputs(root)
    if change == "quantity_bool":
        value["quantities"]["values"][0] = True
    if change == "quantity_zero":
        value["quantities"]["values"][0] = 0
    if change == "quantity_fraction":
        value["quantities"]["values"][0] = 1.5
    if change == "quantity_count":
        value["quantities"]["panel_count"] = 2
    if change == "quantity_unit":
        value["quantities"]["unit"] = "kg"
    if change == "future":
        value["schema_version"] = 2
    if change == "extra":
        value["approved"] = True
    before = (root / "project.json").read_bytes()
    with pytest.raises((InputError, FutureSchema)):
        dossier.save(root, current["etag"], value)
    assert (root / "project.json").read_bytes() == before


def test_stale_writer_keeps_previous_values(root):
    current, value = inputs(root)
    response = dossier.save(root, current["etag"], value)
    value["quantities"]["values"][0] = 5
    with pytest.raises(InputError, match="a changé"):
        dossier.save(root, current["etag"], value)
    assert dossier.describe(root)["inputs"] == response["inputs"]


def test_partial_bending_declarations_are_saved_without_inventing_confirmation(root):
    current, value = inputs(root)
    value["bending"] = [bending(root)]
    response = dossier.save(root, current["etag"], value)
    assert response["inputs"]["bending"][0]["study"]["grade"] == ""
    assert not response["inputs"]["bending"][0]["study"]["limitsApplicable"]
    assert response["qualification_status"] == "not_evaluated"


@pytest.mark.parametrize("change", ["geometry", "revision", "dimensions", "radius", "angle", "limits", "duplicate"])
def test_foreign_or_invalid_bending_context_is_refused(root, change):
    current, value = inputs(root)
    row = bending(root)
    value["bending"] = [row]
    if change == "geometry":
        row["geometry_sha256"] = "0" * 64
    if change == "revision":
        row["revision_id"] = "revision-other"
    if change == "dimensions":
        row["dimensions"]["width_mm"] += 1
    if change == "radius":
        row["spec"]["radiusMm"] = 1000
    if change == "angle":
        row["spec"]["angleDeg"] = 151
    if change == "limits":
        row["study"]["limitsApplicable"] = True
    if change == "duplicate":
        value["bending"].append(deepcopy(row))
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dossier.save(root, current["etag"], value)
    assert (root / "project.json").read_bytes() == before


def test_bending_history_is_retained_after_new_revision(root):
    current, value = inputs(root)
    value["bending"] = [bending(root)]
    dossier.save(root, current["etag"], value)
    projects.analyze_project(root)
    current = dossier.describe(root)
    updated = deepcopy(current["inputs"])
    updated["bending"].append(bending(root))
    response = dossier.save(root, current["etag"], updated)
    assert len(response["inputs"]["bending"]) == 2
    assert response["inputs"]["bending"][0] == value["bending"][0]


def test_raw_local_copy_is_carried_without_becoming_an_approval(root):
    current, value = inputs(root)
    raw = '{"schema_version":1,"quantity":4}'
    value["imports"] = [
        {
            "kind": "quantity",
            "key": "oxypanel.dossier-quantity:" + str(root),
            "raw": raw,
            "raw_sha256": sha256(raw.encode()).hexdigest(),
        }
    ]
    response = dossier.save(root, current["etag"], value)
    assert response["inputs"]["imports"][0]["raw"] == raw
    assert response["qualification_status"] == "not_evaluated"
    broken = deepcopy(response["inputs"])
    broken["imports"][0]["raw"] += " "
    with pytest.raises(InputError):
        dossier.save(root, response["etag"], broken)


def test_snapshot_quantities_become_stale_after_panel_count_change(root):
    current, value = inputs(root)
    dossier.save(root, current["etag"], value)
    project = projects.load(root)[1]
    project["settings"]["panels"] = 2
    projects.configure(root, project["settings"], project["mechanical"], project["raster"])
    response = projects.snapshot(root)["dossier_inputs"]
    assert response["quantity_state"] == "stale" and response["inputs"]["quantities"]["values"] == [2, 4, 1]


def test_backup_restore_and_directory_move_keep_declarations(root, tmp_path):
    current, value = inputs(root)
    value["bending"] = [bending(root)]
    dossier.save(root, current["etag"], value)
    archive = tmp_path / "saved.zip"
    project_backup.backup_project(root, archive)
    restored = tmp_path / "restored"
    project_backup.restore_project(archive, restored)
    restored.rename(tmp_path / "moved")
    assert dossier.describe(tmp_path / "moved")["inputs"] == value


def test_native_receipt_replays_saved_dossier_without_second_publication(root):
    current, value = inputs(root)
    request = {
        "operation": "save_dossier_inputs",
        "path": str(root),
        "expected_dossier_sha256": current["etag"],
        "inputs": value,
    }
    context = journal.inspect(root)["state_sha256"]
    response = run(request, "owned-dossier-save", context, dispatch)
    after = journal.inspect(root)
    assert run(request, "owned-dossier-save", context, dispatch) == response
    assert journal.inspect(root) == after


@pytest.mark.parametrize("phase", ["intent", "published:project.json"])
def test_sigkill_dossier_publication_resumes_once(root, phase):
    program = """
import os,signal,sys
from oxypanel import dossier_inputs as dossier,review_journal as journal
def stop(current):
    if current==sys.argv[2]:os.kill(os.getpid(),signal.SIGKILL)
journal._checkpoint=stop
value=dossier.describe(sys.argv[1]);inputs=value['inputs']
inputs['quantities']={'panel_count':3,'values':[2,4,1],'unit':'piece'}
dossier.save(sys.argv[1],value['etag'],inputs)
"""
    child = subprocess.run([sys.executable, "-I", "-c", program, str(root), phase], capture_output=True, timeout=25)
    assert child.returncode == -signal.SIGKILL
    assert journal.inspect(root)["state"] == "pending"
    projects.resume_pending(root)
    assert dossier.describe(root)["inputs"]["quantities"]["values"] == [2, 4, 1]


def test_explicit_legacy_quantity_import_preserves_raw_and_original(root):
    current, value = inputs(root)
    raw = '{ "schema_version": 1, "quantity": 3.0 }'
    value["quantities"]["values"] = [3, 3, 3]
    copy = {"kind": "quantity", "key": "oxypanel.dossier-quantity:" + str(root), "raw": raw}
    result = dossier.save(root, current["etag"], value, copy)
    assert result["inputs"]["imports"] == [{**copy, "raw_sha256": sha256(raw.encode()).hexdigest()}]
    assert copy["raw"] == raw
    assert result["inputs"]["quantities"]["values"] == [3, 3, 3]
    assert not journal.inspect(root)["authorizes_export"]
    repeated = dossier.save(root, result["etag"], result["inputs"], copy)
    assert repeated["etag"] == result["etag"]


@pytest.mark.parametrize(
    "raw",
    [
        "{",
        '{"schema_version":2,"quantity":3}',
        '{"schema_version":1,"quantity":true}',
        '{"schema_version":1,"quantity":1.5}',
        '{"schema_version":1,"quantity":null}',
        '{"schema_version":1,"quantity":0}',
    ],
)
def test_invalid_local_quantity_import_preserves_project(root, raw):
    current, value = inputs(root)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dossier.save(
            root,
            current["etag"],
            value,
            {"kind": "quantity", "key": "oxypanel.dossier-quantity:" + str(root), "raw": raw},
        )
    assert (root / "project.json").read_bytes() == before


def test_local_quantity_import_refuses_mismatch_and_foreign_key(root):
    current, value = inputs(root)
    copy = {
        "kind": "quantity",
        "key": "oxypanel.dossier-quantity:" + str(root),
        "raw": '{"schema_version":1,"quantity":3}',
    }
    with pytest.raises(InputError, match="correspond"):
        dossier.save(root, current["etag"], value, copy)
    value["quantities"]["values"] = [3, 3, 3]
    copy["key"] += "-other"
    with pytest.raises(InputError):
        dossier.save(root, current["etag"], value, copy)


def curve():
    return {
        "schema_version": 1,
        "kind": "MonotonicMaterialCurve",
        "units": {"stress": "MPa", "strain": "1"},
        "stress_measure": "cauchy",
        "strain_measure": "equivalent_plastic_logarithmic",
        "grade": "S355",
        "delivery_state": "Déclaré",
        "source": "Essai de test",
        "provenance": "declared_external",
        "E_MPa": 210000,
        "poisson": 0.3,
        "thickness_range_mm": [2, 6],
        "test_orientation": "unknown",
        "temperature_C": 20,
        "points": [[0, 355], [0.02, 420]],
    }


def test_declared_curve_survives_backup_without_becoming_qualified(root, tmp_path):
    current, value = inputs(root)
    row = bending(root)
    row["study"]["materialCurve"] = curve()
    value["bending"] = [row]
    saved = dossier.save(root, current["etag"], value)
    backup = project_backup.backup_project(root, str(tmp_path / "curve.zip"))
    restored = project_backup.restore_project(backup["archive"], str(tmp_path / "curve-restored"))
    copied = dossier.describe(restored["directory"])
    assert copied["inputs"] == saved["inputs"]
    assert copied["qualification_status"] == "not_evaluated"


@pytest.mark.parametrize(
    "change", ["units", "poisson", "order", "stress", "temperature", "thickness", "modulus", "boolean"]
)
def test_invalid_material_curve_refuses_project_write(root, change):
    current, value = inputs(root)
    row = bending(root)
    c = curve()
    row["study"]["materialCurve"] = c
    value["bending"] = [row]
    if change == "units":
        c["units"]["stress"] = "Pa"
    if change == "poisson":
        c["poisson"] = 0.5
    if change == "order":
        c["points"][1][0] = 0
    if change == "stress":
        c["points"][1][1] = 100
    if change == "temperature":
        c["temperature_C"] = -273.15
    if change == "thickness":
        c["thickness_range_mm"] = [6, 2]
    if change == "modulus":
        c["E_MPa"] = 0
    if change == "boolean":
        c["points"][0][0] = False
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dossier.save(root, current["etag"], value)
    assert (root / "project.json").read_bytes() == before


def test_saved_per_panel_quantities_are_used_by_review_archive(root, tmp_path):
    from oxypanel.cutting_package import export_package, inspect_package

    current, value = inputs(root)
    dossier.save(root, current["etag"], value)
    revision = projects.load(root)[1]["active_revision"]
    result = export_package(root, str(tmp_path / "quantities.zip"), revision, quantities=[2, 4, 1])
    manifest = inspect_package(result["file"])
    assert manifest["schema_version"] == 2
    assert result["quantity_per_panel"] is None
    assert result["quantities_by_panel"] == [2, 4, 1]
    assert [p["quantity"] for p in manifest["panels"]] == [2, 4, 1]
    assert manifest["purpose"] == "review_and_quote_not_manufacturing_authorization"
    for changed in ([2, 4, 2], [2, 4], [True, 4, 1]):
        with pytest.raises(InputError, match="quantités"):
            export_package(root, str(tmp_path / "refused.zip"), revision, quantities=changed)
        assert not (tmp_path / "refused.zip").exists()


def local_bending(project, row, raw):
    import json

    dims = row["dimensions"]
    return {
        "kind": "bending",
        "panel": row["panel"],
        "key": "oxypanel:bending-study:v1:"
        + json.dumps(
            [project["active_revision"], row["panel"], dims["width_mm"], dims["height_mm"], dims["thickness_mm"]],
            separators=(",", ":"),
        ),
        "raw": raw,
    }


@pytest.mark.parametrize("version", [1, 2])
def test_explicit_bending_import_archives_original_and_revokes_unbound_limits(root, version):
    import json

    current, value = inputs(root)
    row = bending(root)
    legacy = deepcopy(row["study"])
    legacy.update(grade="  S355  ", limitsApplicable=True, minRadiusMm=6, limitSource="  Déclaration atelier  ")
    if version == 1:
        del legacy["materialCurve"]
    else:
        legacy["materialCurve"] = curve()
    raw = json.dumps({"schema_version": version, "kind": "BendingStudyDraft", "study": legacy}, ensure_ascii=False)
    row["study"] = dossier._legacy_bending(raw)
    value["bending"] = [row]
    copy = local_bending(projects.load(root)[1], row, raw)
    before = journal.inspect(root)["epochs"]
    result = dossier.save(root, current["etag"], value, copy)
    assert result["inputs"]["bending"][0]["study"]["grade"] == "S355"
    assert not result["inputs"]["bending"][0]["study"]["limitsApplicable"]
    assert result["inputs"]["imports"][0] == {
        "kind": "bending",
        "key": copy["key"],
        "raw": raw,
        "raw_sha256": sha256(raw.encode()).hexdigest(),
    }
    assert journal.inspect(root)["epochs"] == {"cutting": before["cutting"], "dossier": before["dossier"] + 1}
    assert dossier.save(root, result["etag"], result["inputs"], copy)["etag"] == result["etag"]


@pytest.mark.parametrize(
    "change",
    ["panel", "revision", "dimensions", "study", "geometry", "malformed", "future", "missing", "extra", "long", "kind"],
)
def test_invalid_bending_import_never_replaces_project_or_original(root, change):
    import json

    current, value = inputs(root)
    row = bending(root)
    raw = json.dumps({"schema_version": 2, "kind": "BendingStudyDraft", "study": row["study"]})
    copy = local_bending(projects.load(root)[1], row, raw)
    value["bending"] = [row]
    if change == "panel":
        copy["panel"] = 2
    if change == "revision":
        copy["key"] = copy["key"].replace(row["revision_id"], "foreign")
    if change == "dimensions":
        copy["key"] = "oxypanel:bending-study:v1:" + json.dumps([row["revision_id"], 1, 201, 300, 3])
    if change == "study":
        row["study"]["grade"] = "Different"
    if change == "geometry":
        row["geometry_sha256"] = "0" * 64
    if change == "malformed":
        copy["raw"] = "{"
    if change == "future":
        copy["raw"] = copy["raw"].replace('"schema_version": 2', '"schema_version": 3')
    if change == "missing":
        del copy["raw"]
    if change == "extra":
        copy["unknown"] = True
    if change == "long":
        copy["raw"] = "x" * 100001
    if change == "kind":
        copy["kind"] = "other"
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dossier.save(root, current["etag"], value, copy)
    assert (root / "project.json").read_bytes() == before
    assert raw == json.dumps({"schema_version": 2, "kind": "BendingStudyDraft", "study": bending(root)["study"]})


def test_native_bending_import_replays_once_with_archived_original(root):
    import json

    current, value = inputs(root)
    row = bending(root)
    value["bending"] = [row]
    raw = json.dumps({"schema_version": 2, "kind": "BendingStudyDraft", "study": row["study"]})
    payload = {
        "operation": "save_dossier_inputs",
        "path": str(root),
        "expected_dossier_sha256": current["etag"],
        "inputs": value,
        "local_copy": local_bending(projects.load(root)[1], row, raw),
    }
    context = journal.inspect(root)["state_sha256"]
    response = run(payload, "bending-import-once", context, dispatch)
    after = (root / "project.json").read_bytes()
    assert run(payload, "bending-import-once", context, dispatch) == response
    assert (root / "project.json").read_bytes() == after
    assert response["inputs"]["imports"][0]["raw"] == raw
    assert response["project_snapshot"]["dossier_inputs"]["etag"] == response["etag"]
