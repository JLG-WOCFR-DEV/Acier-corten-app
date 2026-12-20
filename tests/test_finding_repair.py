"""One-click repair of a cutting finding, judged by the cutting analysis alone."""

import pytest
from shapely import wkt
from shapely.geometry import box

from oxypanel import corrections, finding_repair, projects
from oxypanel.mechanical_case import read_json
from oxypanel.model import InputError, Settings

SETTINGS = Settings(panel_width_mm=200, panel_height_mm=300, thickness_mm=3, ligament_alert_mm=10, hole_alert_mm=3)


def _dumbbell_project(tmp_path, gap=12):
    """Two square openings `gap` mm apart joined by a 2 mm neck centred on x = 93: the analysis
    reports CUTOUT_NECK there. At 12 mm the metal between them stays above the 10 mm ligament."""
    left, right = 93 - gap / 2, 93 + gap / 2
    svg = tmp_path / "haltere.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        f'<path fill-rule="evenodd" d="M0 0H200V300H0Z M{left - 50:g} 100H{left:g}V124H{right:g}V100H{right + 50:g}'
        f'V150H{right:g}V126H{left:g}V150H{left - 50:g}Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / "projet"
    projects.new_project(
        root,
        svg,
        {
            "panel_width_mm": 200.0,
            "panel_height_mm": 300.0,
            "thickness_mm": 3.0,
            "ligament_alert_mm": 10.0,
            "hole_alert_mm": 3.0,
        },
    )
    projects.analyze_project(root)
    return root


def _panel(root):
    project = projects.snapshot(root)["project"]
    revision = next(r for r in project["revisions"] if r["id"] == project["active_revision"])
    return revision, wkt.loads((root / revision["directory"] / "panel-01.wkt").read_text())


def test_a_neck_is_repaired_in_one_click_without_a_calculation(tmp_path):
    root = _dumbbell_project(tmp_path)
    revision, original = _panel(root)
    proposal = finding_repair.repair_project(root, 1, "CUTOUT_NECK", position_mm=[93, 125])
    assert proposal["operation"] == "reinforcement_set" and proposal["purpose"] == "proposal_only_not_applied"
    report = proposal["finding_repair"]
    assert report["lifted"] is True and "CUTOUT_NECK" not in report["findings_after"]
    assert report["chosen"].startswith("Pont")
    assert "sans calcul mécanique" in report["notice"]
    assert proposal["removed_metal_mm2"] <= 0.01 and proposal["added_metal_mm2"] > 0
    # Nothing was calculated: no calculation folder, and the proposal is stored like any other.
    assert not (root / "calculations").exists() or not any((root / "calculations").iterdir())
    stored = read_json(root / "proposals" / proposal["id"] / "proposal.json")
    assert stored["finding_repair"]["chosen"] == report["chosen"]
    before = sorted(f["code"] for f in proposal["before"]["findings"])
    after = sorted(f["code"] for f in proposal["after"]["findings"])
    assert all(after.count(code) <= before.count(code) for code in set(after))
    applied = corrections.apply(root, proposal["id"])
    assert applied["project"]["active_revision"] != revision["id"]


def test_closing_a_neck_between_close_openings_is_refused_with_the_reason(tmp_path):
    # 6 mm apart, closing the neck leaves a 6 mm strip between two cuts: close cuts and erosion.
    root = _dumbbell_project(tmp_path, gap=6)
    with pytest.raises(InputError, match="Nouveaux constats de découpe : découpes trop proches, pont à vérifier"):
        finding_repair.repair_project(root, 1, "CUTOUT_NECK", position_mm=[93, 125])
    assert not (root / "proposals").exists() or not any((root / "proposals").iterdir())


def test_a_finding_without_a_fitting_repair_is_explained():
    shape = box(0, 0, 200, 300).difference(box(40, 40, 160, 260))

    def analyze(_geometry):
        # Every change keeps the finding and adds another one.
        findings = [{"code": "CUTOUT_TIP", "severity": "warning", "position_mm": [40, 40], "evidence": {}}]
        if not _geometry.equals(shape):
            findings.append({"code": "CUT_DENSITY", "severity": "warning", "position_mm": [10, 10], "evidence": {}})
        return {"findings": findings}

    with pytest.raises(InputError, match="Aucune correction automatique ne convient.*Nouveaux constats"):
        finding_repair.repair(shape, SETTINGS, analyze, "CUTOUT_TIP", position_mm=[40, 40])
    with pytest.raises(InputError, match="n’apparaît plus"):
        finding_repair.repair(shape, SETTINGS, analyze, "OPEN_AREA")
    with pytest.raises(InputError, match="Relier l’îlot"):
        finding_repair.repair(shape, SETTINGS, analyze, "DISCONNECTED_METAL")


def test_the_target_is_the_nearest_finding_of_that_code():
    analysis = {
        "findings": [
            {"code": "THIN_METAL", "severity": "warning", "position_mm": [10, 10]},
            {"code": "THIN_METAL", "severity": "warning", "position_mm": [150, 250]},
            {"code": "BRIEF_SETTINGS_CHANGED", "severity": "warning"},
        ]
    }
    assert finding_repair.pick_finding(analysis, "THIN_METAL", [140, 240])["position_mm"] == [150, 250]
    assert finding_repair.pick_finding(analysis, "THIN_METAL")["position_mm"] == [10, 10]
    assert finding_repair.pick_finding(analysis, "BRIEF_SETTINGS_CHANGED") is None


def test_protected_zones_are_kept_by_a_one_click_repair(tmp_path):
    root = _dumbbell_project(tmp_path)
    _, original = _panel(root)
    zone = [37.0, 100.0, 40.0, 50.0]  # the left opening keeps its exact contour
    proposal = finding_repair.repair_project(root, 1, "CUTOUT_NECK", position_mm=[93, 125], preserved_zones=[zone])
    changed = wkt.loads((root / "proposals" / proposal["id"] / "geometry.wkt").read_text())
    protected = box(37, 100, 77, 150)
    assert changed.symmetric_difference(original).intersection(protected).area < 1e-6
    assert proposal["parameters"]["preserved_zones"] == [zone]


def test_a_zone_over_the_finding_refuses_the_repair_the_desktop_asks_for(tmp_path):
    # Recette of 20 December 2026 (A1): the desktop sent no zones with repair_finding, so the engine bridged a
    # protected leaf of the bamboo. With the zone in the request every attempt is refused, and says why.
    from oxypanel import desktop_worker

    root = _dumbbell_project(tmp_path)
    revision, _ = _panel(root)
    before = (root / "project.json").read_bytes()
    request = {"operation": "repair_finding", "path": str(root), "panel": 1, "code": "CUTOUT_NECK", "position_mm": [93, 125]}
    with pytest.raises(InputError, match="zone de dessin protégée") as refusal:
        desktop_worker.dispatch({**request, "preserved_zones": [[83, 115, 20, 20]]})
    assert refusal.value.code == "finding_repair"
    assert (root / "project.json").read_bytes() == before
    assert not (root / "proposals").exists() or not any((root / "proposals").iterdir())
    # Without the zone, or with one away from the neck, the same request is answered.
    for zones in ({}, {"preserved_zones": [[10, 200, 20, 20]]}):
        assert desktop_worker.dispatch({**request, **zones})["finding_repair"]["lifted"] is True
    assert projects.snapshot(root)["project"]["active_revision"] == revision["id"]


def test_a_finding_no_drawing_change_can_lift_is_refused_before_any_search():
    # Recette 2.4: the stock availability warning was offered « Corriger ce constat ».
    calls = []
    with pytest.raises(InputError, match="ne se corrige pas en modifiant le dessin"):
        finding_repair.repair(None, None, lambda geometry: calls.append(geometry), "STOCK_TO_CONFIRM")
    assert calls == []
