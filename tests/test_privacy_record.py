"""The need and its measurement are recorded with the revision, and judged in the sheet until the drawing changes."""

import json

import pytest

from oxypanel import corrections, privacy_record, projects
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError

SEATED = dict(name="Voisin debout", observer_distance_mm=3000, observer_eye_mm=1650, observer_offset_mm=0, walk_mm=0,
              target_distance_mm=2000, target_width_mm=None, target_bottom_mm=450, target_top_mm=1200,
              target_offset_mm=0, limit=None)


def _need(*situations, post=0, clearance=0):
    return dict(post_width_mm=post, ground_clearance_mm=clearance, situations=list(situations or [SEATED]))


def _at_most(percent, tolerance=0, sense="at_most"):
    return dict(sense=sense, visible_percent=percent, tolerance_points=tolerance)


MEASURE = dict(need=_need({**SEATED, "limit": _at_most(100)}))


def _project(tmp_path):
    svg = tmp_path / "ecran.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="400mm" height="1200mm" viewBox="0 0 400 1200">'
        '<path fill-rule="evenodd" d="M0 0H400V1200H0Z M50 50H350V500H50Z M50 700H350V1150H50Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / "projet"
    projects.new_project(root, svg, {"panel_width_mm": 400.0, "panel_height_mm": 1200.0})
    projects.analyze_project(root)
    return root


def _usage(snapshot):
    return next(q for q in snapshot["decision_sheet"]["questions"] if q["id"] == "usage_fit")


def test_a_measurement_is_recorded_and_read_by_the_decision_sheet(tmp_path):
    root = _project(tmp_path)
    assert "privacy_measurement" not in projects.snapshot(root)
    measured = dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    snapshot = measured["project_snapshot"]
    assert measured["recorded_revision"] == snapshot["project"]["active_revision"]
    recorded = snapshot["privacy_measurement"]
    assert recorded["current"] is True and recorded["stale_reason"] is None
    assert recorded == measured["measurement"]
    usage = _usage(snapshot)
    assert usage["status"] == "ready"
    assert any("de la cible visible, au plus 100 % demandés, besoin tenu" in line for line in usage["evidence"])
    # Reopening the project reads the same record.
    assert projects.snapshot(root)["privacy_measurement"] == recorded


def test_a_new_revision_makes_the_measurement_stale(tmp_path):
    root = _project(tmp_path)
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    proposal = corrections.propose(root, 1, "bridge", {"start": [200, 50], "end": [200, 500], "width_mm": 20})
    corrections.apply(root, proposal["id"])
    snapshot = projects.snapshot(root)
    recorded = snapshot["privacy_measurement"]
    assert recorded["current"] is False and "nouvelle révision" in recorded["stale_reason"]
    usage = _usage(snapshot)
    assert usage["status"] == "review" and "nouvelle révision" in usage["missing_proof"]
    assert not any("de la cible visible" in line for line in usage["evidence"])
    # Measuring again binds it to the new revision.
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    assert projects.snapshot(root)["privacy_measurement"]["current"] is True


def test_an_unanalysed_configuration_is_not_measured(tmp_path):
    root = _project(tmp_path)
    _, project = projects.load(root)
    settings = {**project["settings"], "thickness_mm": project["settings"]["thickness_mm"] + 1}
    projects.configure(root, settings, project["mechanical"], project["raster"])
    with pytest.raises(InputError, match="Analysez la version actuelle"):
        dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})


def test_a_tampered_record_is_refused(tmp_path):
    root = _project(tmp_path)
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    path = root / "project.json"
    data = json.loads(path.read_text())
    data["privacy"]["extra"] = 1
    path.write_text(json.dumps(data))
    with pytest.raises(InputError):
        projects.snapshot(root)


def test_the_limit_the_tolerance_and_the_sense_decide_the_verdict():
    judged = lambda visible, *limit: privacy_record.judge(_at_most(*limit), visible)  # noqa: E731
    assert judged(0.16, 15) == ("missed", -1)
    assert judged(0.15, 15) == ("met", 0)
    assert judged(0.14, 15) == ("met", 1)
    # Within the declared doubt on either side, nothing is concluded.
    assert [judged(v, 15, 2)[0] for v in (0.12, 0.13, 0.14, 0.16, 0.17, 0.171)] == [
        "met", "met", "review", "review", "review", "missed"]
    assert judged(0.16, 15, 0, "at_least") == ("met", 1)
    assert judged(0.14, 15, 0, "at_least") == ("missed", -1)
    assert privacy_record.judge(None, 0.5) == ("undefined", None)


def test_the_sheet_never_concludes_without_a_limit_and_names_the_situation_that_fails(tmp_path):
    root = _project(tmp_path)
    seen = dispatch({"operation": "measure_privacy", "path": str(root), "need": _need()})["measurement"]
    usage = _usage(projects.snapshot(root))
    assert seen["verdict"] == "undefined"
    assert usage["status"] == "review" and usage["summary"].startswith("Mesuré, objectif non défini")
    share = 100 * seen["visible_fraction"]
    for limit, verdict, status in [
        (_at_most(share + 1), "met", "ready"),
        (_at_most(share + 1, 2), "review", "review"),
        (_at_most(share - 1), "missed", "blocked"),
    ]:
        need = _need({**SEATED, "name": "Rue", "limit": limit}, {**SEATED, "name": "Étage"})
        recorded = dispatch({"operation": "measure_privacy", "path": str(root), "need": need})["measurement"]
        usage = _usage(projects.snapshot(root))
        assert recorded["verdict"] == verdict and usage["status"] == status
        # The situation without a limit is shown, and never decides against one that has a limit.
        assert recorded["least_favourable"] == 0
        assert any(line.startswith("Étage") and line.endswith("objectif non défini") for line in usage["evidence"])
    assert "Rue" in usage["summary"] and usage["missing_proof"].startswith("Densifier le motif devant la cible (« Rue »)")
    # Seen above the screen, a denser drawing would change nothing.
    above = {**SEATED, "name": "Étage", "observer_eye_mm": 6000, "limit": _at_most(5)}
    dispatch({"operation": "measure_privacy", "path": str(root), "need": _need(above)})
    assert "à côté du panneau" in _usage(projects.snapshot(root))["missing_proof"]


@pytest.mark.parametrize("change", [
    {"thickness_mm": 5.0}, {"panels": 2, "gap_mm": 60.0}, {"panel_height_mm": 1500.0, "panel_width_mm": 500.0},
])
def test_a_changed_joint_format_or_thickness_makes_the_measurement_stale(tmp_path, change):
    root = _project(tmp_path)
    if "panels" in change:
        # The same two panels, then a wider joint.
        svg = tmp_path / "ecran.svg"
        root = tmp_path / "deux"
        projects.new_project(root, svg, {"panel_width_mm": 190.0, "panel_height_mm": 1200.0, "panels": 2, "gap_mm": 20.0})
        projects.analyze_project(root)
        change = {"panel_width_mm": 170.0, "gap_mm": 60.0}
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    _, project = projects.load(root)
    projects.configure(root, {**project["settings"], **change}, project["mechanical"], project["raster"])
    recorded = projects.snapshot(root)["privacy_measurement"]
    assert recorded["current"] is False and "Configuration modifiée" in recorded["stale_reason"]
    assert _usage(projects.snapshot(root))["status"] != "ready"
    projects.analyze_project(root)
    recorded = projects.snapshot(root)["privacy_measurement"]
    assert recorded["current"] is False and _usage(projects.snapshot(root))["status"] == "review"
    # The need itself is kept, to be measured again as it is.
    assert recorded["situations"][0]["limit"]["visible_percent"] == 100


def test_the_least_favourable_situation_and_the_worst_place_of_a_passage_decide(tmp_path):
    svg = tmp_path / "pleins.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="840mm" height="1200mm" viewBox="0 0 840 1200">'
                   '<path d="M0 0H400V1200H0Z M440 0H840V1200H440Z"/></svg>', encoding="utf8")
    root = tmp_path / "deux"
    projects.new_project(root, svg, {"panel_width_mm": 400.0, "panel_height_mm": 1200.0, "panels": 2, "gap_mm": 40.0})
    projects.analyze_project(root)
    narrow = {**SEATED, "target_width_mm": 50, "observer_distance_mm": 2000, "target_distance_mm": 1000,
              "observer_eye_mm": 900}
    aside = {**narrow, "name": "De biais", "observer_offset_mm": 600, "limit": _at_most(5)}
    walking = {**aside, "name": "En passant", "observer_offset_mm": 400, "walk_mm": 1000}
    recorded = dispatch({"operation": "measure_privacy", "path": str(root), "need": _need(aside, walking)})["measurement"]
    still, moving = recorded["situations"]
    assert still["visible_fraction"] == 0 and still["verdict"] == "met"
    # Straight ahead of the joint, all of the narrow target shows: the passage goes by that place.
    assert moving["breakdown"]["through_gap"] == pytest.approx(1, abs=1e-6) and moving["verdict"] == "missed"
    assert abs(moving["seen_from_offset_mm"]) < 20
    assert _usage(projects.snapshot(root))["missing_proof"].startswith("Fermer les joints")
    assert recorded["least_favourable"] == 1
    closed = _need(aside, walking, post=40)
    recorded = dispatch({"operation": "measure_privacy", "path": str(root), "need": closed})["measurement"]
    assert recorded["verdict"] == "met" and recorded["situations"][1]["visible_fraction"] == 0


@pytest.mark.parametrize("change, message", [
    (dict(situations=[]), "de 1 à 8"),
    (dict(situations=[SEATED, {**SEATED, "name": " voisin DEBOUT "}]), "portent le nom"),
    (dict(situations=[{**SEATED, "name": " "}]), "nom de 1 à 80"),
    (dict(situations=[{**SEATED, "target_top_mm": 400}]), "« Voisin debout » : Le haut de la cible"),
    (dict(situations=[{**SEATED, "limit": _at_most(120)}]), "part visible limite"),
    (dict(situations=[{**SEATED, "limit": _at_most(10, 0, "about")}]), "au plus"),
    (dict(situations=[{**SEATED, "extra": 1}]), "champs manquants ou inconnus"),
    (dict(post_width_mm=-1), "largeur de poteau"),
])
def test_an_unreadable_need_is_refused_and_nothing_is_recorded(tmp_path, change, message):
    root = _project(tmp_path)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError, match=message):
        dispatch({"operation": "measure_privacy", "path": str(root), "need": {**_need(), **change}})
    assert (root / "project.json").read_bytes() == before


def test_a_measurement_of_the_first_schema_stays_readable_without_a_limit(tmp_path):
    root = _project(tmp_path)
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    path = root / "project.json"
    data = json.loads(path.read_text())
    result = data["privacy"].pop("results")[0]
    del data["privacy"]["need"]
    for row in result["by_panel"]:
        del row["target_share"]
        row["rays_intersecting"] = 1200
    data["privacy"].update(schema_version=1, result={
        **result, "schema_version": 1, "purpose": "geometric_privacy_sightlines", "sample_grid": [60, 40], "rays_count": 2400})
    path.write_text(json.dumps(data))
    recorded = projects.snapshot(root)["privacy_measurement"]
    assert recorded["current"] is True and recorded["verdict"] == "undefined"
    assert [row["name"] for row in recorded["situations"]] == ["Vis-à-vis mesuré"]
    assert recorded["situations"][0]["by_panel"][0]["target_share"] == 0.5
    assert _usage(projects.snapshot(root))["status"] == "review"
    # Its situation is a need that can be measured again as it reads.
    row = recorded["situations"][0]
    need = _need({key: row[key] for key in SEATED})
    assert privacy_record.read_need(need) == need
