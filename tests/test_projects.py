from pathlib import Path
import pytest
from oxypanel import projects
from oxypanel.mechanical_case import read_json
from oxypanel.model import InputError


def source(tmp_path):
    p = tmp_path / "input.svg"
    p.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M40 50H60V150H40Z"/></svg>'
    )
    return p


def test_project_reopens_without_original_and_preserves_revisions(tmp_path):
    src = source(tmp_path)
    root = tmp_path / "project"
    first = projects.new_project(root, src, {"panel_width_mm": 100, "panel_height_mm": 200})
    src.unlink()
    assert first["project"]["dirty"]
    with pytest.raises(InputError):
        projects.calculate_project(root, 1, "aster")
    analyzed = projects.analyze_project(root)
    assert not analyzed["project"]["dirty"]
    assert analyzed["panels"][0]["metrics"]["holes"] == 1
    reopened = projects.snapshot(root)
    assert reopened["project"] == analyzed["project"]
    p = reopened["project"]
    p["settings"]["thickness_mm"] = 4
    changed = projects.configure(root, p["settings"], p["mechanical"], p["raster"])
    assert changed["project"]["dirty"]
    assert changed["project"]["revisions"][0]["settings"]["thickness_mm"] == 3
    again = projects.analyze_project(root)
    assert len(again["project"]["revisions"]) == 2
    target = tmp_path / "review"
    projects.export_review(root, target)
    assert (target / "panel-01.dxf").is_file()
    assert read_json(target / "review.json")["purpose"].startswith("review_only")
    with pytest.raises(InputError):
        projects.export_review(root, target)


def stiffness(snapshot):
    flat = snapshot["panels"][0]["metrics"]["flatness"]
    return flat["supports"][flat["governing_support"]]


@pytest.mark.parametrize(
    "change,key,factor",
    [
        ({"E_MPa": 105000.0}, "deflection_mm", 2),
        ({"yield_strength_MPa": 177.5}, "yield_ratio", 2),
    ],
)
def test_changing_what_the_analysis_reads_of_the_material_requires_a_new_analysis(tmp_path, change, key, factor):
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    before = projects.analyze_project(root)
    p = before["project"]
    material = {
        **p["mechanical"]["material"],
        "yield_strength_source": p["mechanical"]["material"].get("yield_strength_source") or "Essai",
        "yield_strength_MPa": 355.0,
        "yield_thickness_min_mm": 1.0,
        "yield_thickness_max_mm": 16.0,
    }
    mechanical = {**p["mechanical"], "material": material}
    first = projects.configure(root, p["settings"], mechanical, p["raster"])
    assert first["project"]["dirty"]
    reference = projects.analyze_project(root)
    assert not reference["project"]["dirty"]
    mechanical = {**mechanical, "material": {**material, **change}}
    changed = projects.configure(root, p["settings"], mechanical, p["raster"])
    assert changed["project"]["dirty"]
    with pytest.raises(InputError, match="Analyser"):
        projects.calculate_project(root, 1, "aster")
    after = projects.analyze_project(root)
    assert not after["project"]["dirty"]
    assert stiffness(after)[key] == pytest.approx(stiffness(reference)[key] * factor)


def test_renaming_the_material_requires_a_new_analysis_since_the_report_cites_it(tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    p = projects.analyze_project(root)["project"]
    material = {**p["mechanical"]["material"], "name": "Autre désignation"}
    assert projects.configure(root, p["settings"], {**p["mechanical"], "material": material}, p["raster"])["project"][
        "dirty"
    ]
    flat = projects.analyze_project(root)["panels"][0]["metrics"]["flatness"]
    assert flat["material_name"] == "Autre désignation"


def test_finite_element_material_data_keeps_the_analysis(tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    p = projects.analyze_project(root)["project"]
    material = {**p["mechanical"]["material"], "poisson": 0.29}
    assert not projects.configure(root, p["settings"], {**p["mechanical"], "material": material}, p["raster"])[
        "project"
    ]["dirty"]


def test_project_detects_changed_artifacts_and_path_escape(tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    snapshot = projects.analyze_project(root)
    revision = root / snapshot["project"]["revisions"][0]["directory"]
    (revision / "panel-01.wkt").write_text("tampered")
    with pytest.raises(InputError, match="modifié"):
        projects.export_review(root, tmp_path / "export")
    with pytest.raises(InputError, match="hors"):
        projects.local_file(root, "../private.txt")


@pytest.mark.docker
def test_project_complete_calculation_and_invalidated_history(tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    result = projects.calculate_project(root, 1, "calculix", study=False)
    assert result["runs"][0]["execution_status"] == "completed"
    assert result["runs"][0]["current"]
    projects.export_review(root, tmp_path / "calculated-review")
    p = result["project"]
    p["mechanical"]["loads"]["pressure_MPa"] *= 2
    changed = projects.configure(root, p["settings"], p["mechanical"], p["raster"])
    assert not changed["runs"][0]["current"]
    assert (Path(result["runs"][0]["report_path"])).is_file()


def test_simulated_cancel_keeps_the_previous_result(tmp_path, monkeypatch):
    """KeyboardInterrupt inside run_case. This is not a native window cancellation."""
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    _, project = projects.load(root)
    kept = root / "calculations" / "calculation-kept"
    (kept / "result").mkdir(parents=True)
    marker = kept / "result" / "run.json"
    marker.write_text('{"execution_status":"completed","kept":true}\n')
    project["history"].append(
        {
            "id": "calculation-kept",
            "directory": str(kept.relative_to(root)),
            "revision": project["active_revision"],
            "panel": 1,
            "solver": "aster",
            "study": False,
            "created_utc": projects.stamp(),
            "configuration_sha256": projects.digest(
                {"settings": project["settings"], "mechanical": project["mechanical"]}
            ),
            "execution_status": "completed",
        }
    )
    projects.save(root, project)
    before = marker.read_bytes()

    def interrupt(case_path, solver, out, override=None):
        out.mkdir(parents=True, exist_ok=True)
        (out / "partial.txt").write_text("incomplete")
        raise KeyboardInterrupt

    monkeypatch.setattr(projects, "run_case", interrupt)
    snapshot = projects.calculate_project(root, 1, "aster", study=False)
    _, stored = projects.load(root)
    kept_record = next(item for item in stored["history"] if item["id"] == "calculation-kept")
    assert kept_record["execution_status"] == "completed"
    assert marker.read_bytes() == before
    runs = {run["id"]: run for run in snapshot["runs"]}
    assert runs["calculation-kept"]["execution_status"] == "unreadable"
    assert runs["calculation-kept"]["read_error"]
    cancelled = next(run for run in snapshot["runs"] if run["id"] != "calculation-kept")
    assert cancelled["execution_status"] == "cancelled"
    assert cancelled["numerical_status"] != "satisfactory"
    assert (root / cancelled["directory"] / "result" / "partial.txt").read_text() == "incomplete"
    assert not (kept / "result" / "partial.txt").exists()
    review = tmp_path / "review"
    projects.export_review(root, review)
    refused = {item["id"] for item in read_json(review / "review.json")["refused_results"]}
    assert cancelled["id"] in refused
    assert marker.read_bytes() == before


def test_cancelled_attempt_survives_reopen_and_relaunch_is_new(tmp_path, monkeypatch):
    """Two KeyboardInterrupt returns. This is not a native window cancellation."""
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    _, project = projects.load(root)
    kept = root / "calculations" / "calculation-kept"
    (kept / "result").mkdir(parents=True)
    marker = kept / "result" / "run.json"
    marker.write_text('{"execution_status":"completed","kept":true}\n')
    project["history"].append(
        {
            "id": "calculation-kept",
            "directory": str(kept.relative_to(root)),
            "revision": project["active_revision"],
            "panel": 1,
            "solver": "aster",
            "study": False,
            "created_utc": projects.stamp(),
            "configuration_sha256": projects.digest(
                {"settings": project["settings"], "mechanical": project["mechanical"]}
            ),
            "execution_status": "completed",
        }
    )
    projects.save(root, project)
    before = marker.read_bytes()

    def interrupt(case_path, solver, out, override=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(projects, "run_case", interrupt)
    first = projects.calculate_project(root, 1, "aster", study=False)
    cancelled_id = next(run["id"] for run in first["runs"] if run["id"] != "calculation-kept")
    _, stored = projects.load(root)
    cancelled = next(item for item in stored["history"] if item["id"] == cancelled_id)
    assert cancelled["execution_status"] == "cancelled"
    assert cancelled["reason"] == "Annulation utilisateur"
    reopened = projects.snapshot(root)
    shown = next(run for run in reopened["runs"] if run["id"] == cancelled_id)
    assert shown["execution_status"] == "cancelled"
    assert shown["reason"] == "Annulation utilisateur"
    _, reread = projects.load(root)
    assert next(item for item in reread["history"] if item["id"] == cancelled_id)["execution_status"] == "cancelled"
    assert (
        next(item for item in reread["history"] if item["id"] == "calculation-kept")["execution_status"] == "completed"
    )
    assert marker.read_bytes() == before
    second = projects.calculate_project(root, 1, "aster", study=False)
    _, final = projects.load(root)
    identities = [item["id"] for item in final["history"]]
    relaunched = next(item["id"] for item in final["history"] if item["id"] not in ("calculation-kept", cancelled_id))
    assert relaunched != cancelled_id
    assert next(item for item in final["history"] if item["id"] == cancelled_id)["execution_status"] == "cancelled"
    assert next(item for item in final["history"] if item["id"] == cancelled_id)["reason"] == "Annulation utilisateur"
    assert next(item for item in final["history"] if item["id"] == relaunched)["execution_status"] == "cancelled"
    assert next(run["id"] for run in second["runs"] if run["id"] == relaunched)
    assert marker.read_bytes() == before
    assert identities.count(cancelled_id) == 1


def test_interrupted_review_export_is_not_published(tmp_path, monkeypatch):
    """OSError while writing the review index. This is not a native folder-dialog failure."""
    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    original = (root / "project.json").read_bytes()
    destination = tmp_path / "revue"

    def fail(dest, review):
        raise OSError("disque plein")

    monkeypatch.setattr("oxypanel.review_package.write_index", fail)
    with pytest.raises(InputError, match="interrompu"):
        projects.export_review(root, destination)
    assert not destination.exists()
    assert (root / "project.json").read_bytes() == original
    preparing = list(tmp_path.glob(".revue.preparing-*"))
    assert len(preparing) == 1 and not (preparing[0] / "manifest.json").is_file()
    from oxypanel.cli import main

    assert main(["review-inspect", "--package", str(preparing[0])]) == 2
    monkeypatch.undo()
    projects.export_review(root, tmp_path / "revue-suivante")
    assert (tmp_path / "revue-suivante" / "review.json").is_file()
    assert not destination.exists()
    assert (root / "project.json").read_bytes() == original


@pytest.mark.docker
def test_worker_cancellation_preserves_project(tmp_path):
    import json
    import signal
    import subprocess
    import sys
    import time

    root = tmp_path / "project"
    projects.new_project(root, source(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    child = subprocess.Popen(
        [sys.executable, "-m", "oxypanel.desktop_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    child.stdin.write(
        json.dumps({"operation": "calculate", "path": str(root), "panel": 1, "solver": "aster", "study": True}) + "\n"
    )
    child.stdin.flush()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        paths = list(root.glob("calculations/*/result/level-*/decks/aster/run.json"))
        if paths and read_json(paths[0])["execution_status"] == "running":
            break
        time.sleep(0.05)
    child.send_signal(signal.SIGINT)
    stdout, stderr = child.communicate(timeout=25)
    assert child.returncode == 0, (stdout, stderr)
    snapshot = projects.snapshot(root)
    assert snapshot["runs"][0]["execution_status"] == "cancelled"
    assert snapshot["runs"][0]["numerical_status"] != "satisfactory"
    assert Path(snapshot["runs"][0]["report_path"]).is_file()


def test_new_project_proposes_s355j2w_with_its_cited_provisional_yield(tmp_path):
    material = projects.new_project(tmp_path / "p", source(tmp_path), {"thickness_mm": 3})["project"]["mechanical"][
        "material"
    ]
    assert material["name"] == "S355J2W (nuance proposée par défaut, à confirmer avec Oxymax)"
    assert (material["yield_strength_MPa"], material["yield_thickness_min_mm"], material["yield_thickness_max_mm"]) == (
        355,
        0.5,
        16,
    )
    assert material["yield_strength_source"].startswith(
        "Nuance proposée par défaut, à confirmer avec Oxymax. EN 10025-5:2019, S355J2W"
    )
    assert "certificat" in material["yield_strength_source"] and material["qualification"] == "experimental"
    # The Matière form recognises the proposed grade by this prefix.
    form = Path(__file__).resolve().parents[1] / "desktop" / "src" / "configurationForm.ts"
    assert f"DEFAULT_GRADE_NOTE = '{projects.DEFAULT_GRADE_NOTE}'" in form.read_text()
    thick = projects.new_project(tmp_path / "q", source(tmp_path), {"thickness_mm": 20})["project"]["mechanical"][
        "material"
    ]
    assert (thick["yield_strength_MPa"], thick["yield_thickness_min_mm"], thick["yield_thickness_max_mm"]) == (
        345,
        16,
        40,
    )


def test_new_project_beyond_the_standard_bands_keeps_the_generic_material(tmp_path):
    material = projects.new_project(tmp_path / "p", source(tmp_path), {"thickness_mm": 120})["project"]["mechanical"][
        "material"
    ]
    assert material["name"] == "Acier élastique générique expérimental" and material["yield_strength_MPa"] is None


def test_an_existing_project_keeps_its_material_without_yield(tmp_path):
    # Projects saved before the default grade keep the generic material: no silent migration.
    from dataclasses import asdict
    from oxypanel.mechanical_case import Material

    root = tmp_path / "p"
    state = projects.new_project(root, source(tmp_path))["project"]
    legacy = {**state["mechanical"], "material": asdict(Material())}
    projects.configure(root, state["settings"], legacy, state["raster"])
    for _ in range(2):
        state = projects.snapshot(root)["project"]
        assert state["mechanical"]["material"] == asdict(Material())
        projects.configure(
            root, {**state["settings"], "gap_mm": state["settings"]["gap_mm"] + 1}, state["mechanical"], state["raster"]
        )
    assert read_json(root / "project.json")["mechanical"]["material"] == asdict(Material())
