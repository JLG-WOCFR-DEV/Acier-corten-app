"""Review contracts on real source/revision files, without approval or solvers."""

from copy import deepcopy
import shutil
from pathlib import Path

import pytest

from oxypanel import projects, workshop_profile
from oxypanel.mechanical_case import digest, file_digest, read_json, write_json
from oxypanel.model import InputError
from oxypanel.review_context import MATRIX_VERSION, SCHEMA_VERSION, cutting_context, dossier_context, match_decision


@pytest.fixture
def root(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 310">'
        '<path fill-rule="evenodd" d="M0 0H620V310H0Z M30 30H70V70H30Z"/></svg>'
    )
    root = tmp_path / "project"
    projects.new_project(root, source, {"panels": 3, "panel_width_mm": 200, "panel_height_mm": 310, "gap_mm": 10})
    projects.analyze_project(root)
    return root


def decision(context, **overrides):
    return {
        "schema_version": 1,
        "kind": "ReviewDecisionBinding",
        "matrix_version": 1,
        "scope": context["scope"],
        "status": "accepted",
        "context_sha256": context["context_sha256"],
        **overrides,
    }


def rewrite_report(root, edit):
    """Explicit test authoring, not a production mutation or repair mechanism."""
    _, project = projects.load(root)
    revision = next(r for r in project["revisions"] if r["id"] == project["active_revision"])
    path = root / revision["directory"] / "report.json"
    report = read_json(path)
    edit(report)
    write_json(path, report)
    revision["report_sha256"] = file_digest(path)
    projects.save(root, project)


def test_contexts_read_real_all_panel_files_without_writing(root):
    before = {str(f.relative_to(root)): file_digest(f) for f in root.rglob("*") if f.is_file()}
    cutting = cutting_context(root)
    dossier = dossier_context(root, {1: 1, 2: 2, 3: 3})
    assert cutting["geometry_eligible"] and dossier["geometry_eligible"]
    assert [p["panel"] for p in cutting["bindings"]["panels"]] == [1, 2, 3]
    assert [p["quantity"] for p in dossier["bindings"]["pieces"]] == [1, 2, 3]
    assert dossier["bindings"]["cutting_context_sha256"] == cutting["context_sha256"]
    assert before == {str(f.relative_to(root)): file_digest(f) for f in root.rglob("*") if f.is_file()}
    assert match_decision(cutting, decision(cutting)) == {
        "state": "matched",
        "context_matches": True,
        "authorizes_export": False,
    }


@pytest.mark.parametrize(
    "state,change",
    [
        ("missing", None),
        ("future", {"schema_version": 2}),
        ("rejected", {"status": "rejected"}),
        ("revoked", {"status": "revoked"}),
        ("stale", {"context_sha256": "0" * 64}),
        ("invalid", {"status": "approved"}),
        ("invalid", {"schema_version": True}),
        ("invalid", {"matrix_version": 2}),
        ("invalid", {"scope": "dossier"}),
        ("invalid", {"context_sha256": None}),
        ("invalid", {"extra": "unknown"}),
    ],
)
def test_missing_future_rejected_stale_and_unknown_bindings_close(root, state, change):
    cutting = cutting_context(root)
    actual = match_decision(cutting, None if change is None else decision(cutting, **change))
    assert actual == {"state": state, "context_matches": False, "authorizes_export": False}


def test_camera_theme_hdpi_name_and_project_timestamp_do_not_invalidate(root):
    cutting = cutting_context(root)
    dossier = dossier_context(root, {1: 1, 2: 1, 3: 1})
    _, project = projects.load(root)
    project.update(name="Nouveau nom", display={"camera": [9, 8, 7], "theme": "dark", "hdpi": 200})
    projects.save(root, project)
    assert cutting_context(root) == cutting
    assert dossier_context(root, {1: 1, 2: 1, 3: 1}) == dossier
    # Paths and local UI preferences are not an approval authority either.
    moved = root.parent / "moved"
    shutil.copytree(root, moved)
    assert cutting_context(moved) == cutting
    assert dossier_context(moved, {1: 1, 2: 1, 3: 1}) == dossier


def test_quantity_alone_changes_only_dossier_and_never_publishes(root):
    cutting = cutting_context(root)
    one = dossier_context(root, {1: 1, 2: 1, 3: 1})
    two = dossier_context(root, {1: 1, 2: 2, 3: 1})
    assert cutting_context(root) == cutting
    assert one["context_sha256"] != two["context_sha256"]
    assert one["bindings"]["material_sha256"] == two["bindings"]["material_sha256"]
    assert match_decision(two, decision(one))["state"] == "stale"


@pytest.mark.parametrize(
    "quantities",
    [
        None,
        {},
        {1: 1},
        {1: 1, 2: 1, 3: 1, 4: 1},
        {1: True, 2: 1, 3: 1},
        {1: 1.5, 2: 1, 3: 1},
        {1: 0, 2: 1, 3: 1},
        {1: 10001, 2: 1, 3: 1},
        {"1": 1, "2": 1, "3": 1},
    ],
)
def test_quantities_are_complete_finite_integer_saved_input_candidates(root, quantities):
    with pytest.raises(InputError, match="Quantités"):
        dossier_context(root, quantities)


def test_what_the_analysis_reads_of_the_material_closes_both_reviews_until_analysed(root):
    cutting = cutting_context(root)
    _, project = projects.load(root)
    project["mechanical"]["material"]["E_MPa"] = 190000
    projects.configure(root, project["settings"], project["mechanical"], project["raster"])
    with pytest.raises(InputError, match="Analyser"):
        cutting_context(root)
    with pytest.raises(InputError, match="Analyser"):
        dossier_context(root, {1: 1, 2: 1, 3: 1})
    projects.analyze_project(root)
    assert cutting_context(root)["bindings"]["revision_id"] != cutting["bindings"]["revision_id"]


def test_material_data_the_analysis_ignores_and_workshop_profile_change_only_dossier(root):
    cutting = cutting_context(root)
    before = dossier_context(root, {1: 1, 2: 1, 3: 1})
    _, project = projects.load(root)
    project["mechanical"]["material"]["poisson"] = 0.29
    projects.configure(root, project["settings"], project["mechanical"], project["raster"])
    material = dossier_context(root, {1: 1, 2: 1, 3: 1})
    assert cutting_context(root) == cutting
    assert material["bindings"]["material_sha256"] != before["bindings"]["material_sha256"]
    profile = workshop_profile.load(root)
    profile["profile"]["rules"]["finish"]["value"] = "Brut"
    workshop_profile.save(root, profile["etag"], profile["profile"])
    changed = dossier_context(root, {1: 1, 2: 1, 3: 1})
    assert cutting_context(root) == cutting
    assert changed["bindings"]["workshop_profile_sha256"] != material["bindings"]["workshop_profile_sha256"]
    assert match_decision(changed, decision(before))["state"] == "stale"


@pytest.mark.parametrize("artifact", ["source", "panel-03.wkt", "panel-02.svg", "panel-02.dxf", "report.json"])
def test_changed_source_or_any_panel_artifact_closes(root, artifact):
    _, project = projects.load(root)
    revision = next(r for r in project["revisions"] if r["id"] == project["active_revision"])
    path = root / project["source"]["path"] if artifact == "source" else root / revision["directory"] / artifact
    path.write_text("tampered")
    with pytest.raises(InputError):
        cutting_context(root)


@pytest.mark.parametrize("status", [None, "future_status", "rejected", ["future"], {"future": True}])
def test_missing_future_or_rejected_geometry_status_is_never_eligible(root, status):
    rewrite_report(root, lambda r: r["panels"][1].update(geometry_status=status))
    context = cutting_context(root)
    assert not context["geometry_eligible"]
    assert "panel:2:geometry_not_supported" in context["reasons"]
    assert match_decision(context, decision(context))["state"] == "blocked"


def test_error_observation_and_failed_roundtrip_close(root):
    rewrite_report(
        root,
        lambda r: r["panels"][2]["findings"].append(
            {"code": "TEST_ERROR", "severity": "error", "message": "Explicit test finding"}
        ),
    )
    context = cutting_context(root)
    assert "panel:3:geometry_error" in context["reasons"]
    assert not match_decision(context, decision(context))["context_matches"]
    rewrite_report(root, lambda r: r["panels"][0]["dxf_roundtrip"].update(passed=False))
    assert "panel:1:dxf_not_verified" in cutting_context(root)["reasons"]


def test_observation_text_position_and_control_metrics_are_bound(root):
    before = cutting_context(root)
    rewrite_report(
        root,
        lambda r: r["panels"][0]["findings"].append(
            {"code": "TEST_WARNING", "severity": "warning", "message": "Review this", "position_mm": [17.25, 29.5]}
        ),
    )
    observation = cutting_context(root)
    assert observation["bindings"]["observations_sha256"] != before["bindings"]["observations_sha256"]
    assert observation["bindings"]["geometry_sha256"] == before["bindings"]["geometry_sha256"]
    rewrite_report(root, lambda r: r["panels"][1]["metrics"].update(mass_kg=999))
    controls = cutting_context(root)
    assert controls["bindings"]["controls_sha256"] != observation["bindings"]["controls_sha256"]
    assert match_decision(controls, decision(before))["state"] == "stale"


def test_settings_changed_outside_ui_cannot_reuse_clean_revision(root):
    _, project = projects.load(root)
    project["raster"]["threshold"] = 180
    assert not project["dirty"]
    projects.save(root, project)
    with pytest.raises(InputError, match="paramètres"):
        cutting_context(root)


def test_missing_contract_and_future_report_close(root):
    rewrite_report(root, lambda r: r.update(schema_version=2))
    with pytest.raises(InputError, match="Version"):
        cutting_context(root)
    rewrite_report(root, lambda r: (r.update(schema_version=1), r.pop("source_import")))
    with pytest.raises(InputError, match="Contrat"):
        cutting_context(root)


def test_dirty_context_cannot_be_reviewed_then_new_revision_is_stale(root):
    before = cutting_context(root)
    _, project = projects.load(root)
    project["settings"]["tolerance_mm"] = 0.1
    projects.configure(root, project["settings"], project["mechanical"], project["raster"])
    with pytest.raises(InputError):
        cutting_context(root)
    projects.analyze_project(root)
    assert match_decision(cutting_context(root), decision(before))["state"] == "stale"


def test_unreadable_and_tampered_contexts_never_authorize(root):
    context = cutting_context(root)
    for key in ["bindings", "scope", "matrix_version", "geometry_eligible", "context_sha256"]:
        bad = deepcopy(context)
        del bad[key]
        assert match_decision(bad, decision(context))["state"] == "invalid"
    bad = deepcopy(context)
    bad["bindings"]["controls_sha256"] = "0" * 64
    assert match_decision(bad, decision(context))["state"] == "invalid"
    # A content digest is no trusted signature or journal consistency proof.
    body = {k: v for k, v in context.items() if k != "context_sha256"}
    assert digest(body) == context["context_sha256"]


def test_no_analysis_closes_without_creating_a_review(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path / "unanalysed"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    with pytest.raises(InputError):
        cutting_context(root)
    assert not (root / "reviews").exists()


def test_changed_brief_cannot_reuse_historical_border_observations(root):
    spec = dict(
        width_mm=620,
        height_mm=310,
        thickness_mm=3,
        bridge_mm=8,
        hole_mm=3,
        border_mm=20,
        tolerance_mm=0.15,
        process="laser",
        material="Corten",
        supplier="À confirmer",
    )
    brief = {"schema_version": 1, "kind": "CuttingBrief", "spec": spec, "prompt": "Example prompt"}
    write_json(root / "cutting-brief.json", brief)
    with pytest.raises(InputError, match="brief"):
        cutting_context(root)
    projects.analyze_project(root)
    context = cutting_context(root)
    spec["border_mm"] = 25
    write_json(root / "cutting-brief.json", brief)
    with pytest.raises(InputError, match="brief"):
        cutting_context(root)
    assert context["geometry_eligible"]


def test_real_rejected_middle_panel_blocks_whole_composition(tmp_path):
    source = tmp_path / "island.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 310">'
        '<rect width="620" height="310" fill="black"/>'
        '<rect x="220" y="20" width="180" height="270" fill="white"/>'
        '<rect x="250" y="60" width="60" height="120" fill="black"/></svg>'
    )
    root = tmp_path / "rejected"
    projects.new_project(root, source, {"panels": 3, "panel_width_mm": 200, "panel_height_mm": 310, "gap_mm": 10})
    projects.analyze_project(root)
    context = cutting_context(root)
    assert not context["geometry_eligible"]
    assert "panel:2:geometry_not_supported" in context["reasons"]
    assert context["bindings"]["panels"][1]["dxf_sha256"] is None
    assert match_decision(context, decision(context))["state"] == "blocked"


@pytest.mark.parametrize("scope", ["cutting", "dossier"])
def test_even_rehashed_malformed_context_rows_are_refused(root, scope):
    context = cutting_context(root) if scope == "cutting" else dossier_context(root, {1: 1, 2: 1, 3: 1})
    rows = context["bindings"]["panels" if scope == "cutting" else "pieces"]
    rows[0]["panel"] = True
    context["bindings"]["geometry_sha256" if scope == "cutting" else "pieces_sha256"] = digest(rows)
    context["context_sha256"] = digest({k: v for k, v in context.items() if k != "context_sha256"})
    assert match_decision(context, decision(context))["state"] == "invalid"


def test_versioned_invalidation_matrix_matches_contracts():
    matrix = read_json(Path(__file__).parents[1] / "docs/implementation/REVIEW_INVALIDATION_V1.json")
    assert matrix["matrix_version"] == MATRIX_VERSION
    assert matrix["context_schema_version"] == SCHEMA_VERSION
    rules = {row["change"]: (row["cutting"], row["dossier"]) for row in matrix["rules"]}
    assert rules["per_panel_quantities"] == (False, True)
    assert rules["camera_theme_hdpi_selection_zoom"] == (False, False)
    assert rules["source_or_import_contract"] == (True, True)
    assert set(matrix["closed_states"]) == {"missing", "future", "rejected", "revoked", "stale", "invalid", "blocked"}
    assert matrix["export_authority"] is False
