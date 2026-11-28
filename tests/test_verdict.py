"""Per-criterion verdict (verdict.py): the worst criterion decides, sources are cited, and no line
says « Découpable » or « Conforme » without a qualifier while a source is not confirmed."""

from pathlib import Path

import pytest
from shapely.affinity import rotate
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from oxypanel import verdict
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.mechanical_case import Material
from oxypanel.model import Settings
from oxypanel.svg import read_svg
from test_workshop_v4 import complete_v4

ROOT = Path(__file__).resolve().parents[1]
PLATE = box(0, 0, 900, 1800)
DEMO = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)


def lines(result):
    return {line["criterion"]: line for line in result["criteria"]}


def judged(geometry, settings=DEMO, rules=None):
    return analyze(geometry, settings, rules)["verdict"]


def alternate_comb():
    # Audit D2: teeth overlap every column, but only the two 40 mm rails cross the span.
    frame = PLATE.difference(box(40, 40, 860, 1760))
    teeth = [box(x, 40, x + 30, 900) for x in range(60, 840, 40)]
    teeth += [box(x + 20, 940, x + 50, 1760) for x in range(60, 820, 40)]
    return unary_union([frame, *teeth])


def test_analysis_carries_six_criteria_in_a_fixed_order():
    result = judged(PLATE)
    assert result["schema_version"] == 1
    assert [line["criterion"] for line in result["criteria"]] == list(verdict.CRITERIA)
    assert all(line["status"] in verdict.STATUSES and line["source"] in verdict.SOURCES for line in result["criteria"])


def test_the_workshop_demo_needs_a_cutting_review_and_stays_stiff():
    geometry = read_svg(ROOT / "examples/demo-atelier-feuilles.svg", DEMO.width_mm, DEMO.panel_height_mm, DEMO.tolerance_mm)
    analysis = analyze(geometry, DEMO)
    result, rows = analysis["verdict"], lines(analysis["verdict"])
    assert rows["cutting"]["status"] == "review"
    assert sorted(rows["cutting"]["codes"]) == ["CLOSE_CUTS", "THIN_METAL"]
    assert [analysis["findings"][i]["code"] for i in rows["cutting"]["finding_indices"]] == rows["cutting"]["codes"]
    assert rows["stiffness"]["status"] == "ok"
    assert result["status"] == "review" and result["label"] == "À faire valider"
    assert analysis["geometry_status"] == "review_required"


def test_an_alternate_comb_is_blocked_on_stiffness_only():
    rows = lines(judged(alternate_comb()))
    assert rows["stiffness"]["status"] == "blocked"
    assert "WIND_YIELD" in rows["stiffness"]["codes"]
    assert rows["cutting"]["status"] == "ok"


def test_a_panel_larger_than_the_profile_sheets_is_blocked_on_format():
    settings = Settings(panel_width_mm=1300, panel_height_mm=2600, thickness_mm=3)
    rules = analysis_rules(settings, workshop=complete_v4())
    analysis = analyze(box(0, 0, 1300, 2600), settings, rules)
    rows = lines(analysis["verdict"])
    assert rows["format"]["status"] == "blocked" and rows["format"]["codes"] == ["SHEET_FORMAT"]
    assert "Aucun format du profil atelier" in rows["format"]["detail"]
    assert analysis["verdict"]["status"] == "blocked"
    # Handling keeps its provisional 25 kg per person, so the whole stays qualified.
    assert analysis["verdict"]["label"] == "Non découpable" + verdict.QUALIFIER
    # A finding the workshop cannot waive does not turn the cutting line red.
    assert rows["cutting"]["status"] == "ok"


def test_a_panel_that_fits_a_rotated_sheet_names_it():
    settings = Settings(panel_width_mm=2400, panel_height_mm=1200, thickness_mm=3)
    rules = analysis_rules(settings, workshop=complete_v4())
    result = analyze(box(0, 0, 2400, 1200), settings, rules)["verdict"]
    assert lines(result)["format"]["status"] == "ok"
    assert result["sheet"]["orientation"] == "rotated"
    assert "panneau tourné" in lines(result)["format"]["detail"]


def test_without_a_profile_every_source_is_provisional_and_every_label_says_so():
    result = judged(PLATE)
    assert result["source"] == "default"
    assert all(line["source"] != "confirmed" for line in result["criteria"])
    for line in result["criteria"]:
        if line["status"] != "review":
            assert line["status_label"].endswith(verdict.QUALIFIER), line
    if result["status"] == "ok":
        assert result["label"] == "Découpable" + verdict.QUALIFIER


def test_a_confirmed_profile_drops_the_qualifier_on_the_cutting_line():
    # Rules saved before the long-bridge check: every cutting threshold comes from the confirmed profile.
    settings = DEMO
    rules = analysis_rules(settings, workshop=complete_v4())
    del rules["long_bridges"]
    rows = lines(analyze(PLATE, settings, rules)["verdict"])
    assert rows["cutting"]["source"] == "confirmed"
    assert rows["cutting"]["status_label"] == "Découpable"
    assert "procédé laser_fibre" in rows["cutting"]["detail"]


def test_the_provisional_long_bridge_rule_qualifies_a_confirmed_cutting_line():
    # Bilan du 28/10, B1: with or without a LONG_BRIDGE finding, the line keeps its weakest rule.
    profile = complete_v4()
    profile["rules"]["cut_density"]["measurement"]["domain"] = dict(grade="S355J2W",thickness_mm=3,process="laser_fibre",window_mm=150)
    rules = analysis_rules(DEMO, workshop=profile, material=Material(grade="S355J2W"))
    solid = lines(analyze(PLATE, DEMO, rules)["verdict"])["cutting"]
    assert (solid["status"], solid["source"]) == ("ok", "default")
    assert solid["status_label"] == "Découpable" + verdict.QUALIFIER
    assert solid["source_text"] == verdict.SOURCE_TEXTS["default"]
    assert "(profil atelier confirmé), ponts de plus de 100 mm ≥" in solid["detail"]
    assert solid["detail"].endswith("mm (provisoire) ; procédé laser_fibre.")
    analysis = analyze(_two_slots(10), DEMO, rules)
    [finding] = [f for f in analysis["findings"] if f["code"] == "LONG_BRIDGE"]
    assert finding["evidence"]["rule_status"] == "provisional"
    row = lines(analysis["verdict"])["cutting"]
    assert (row["status"], row["source"]) == ("review", "default")
    assert row["source_text"] == verdict.SOURCE_TEXTS["default"]


def test_the_provisional_open_area_mark_qualifies_a_confirmed_flatness_line():
    # Bilan du 28/10, B1: the 50 % mark is provisional whether or not the panel exceeds it.
    profile = complete_v4()
    profile["rules"]["cut_density"]["measurement"]["domain"] = dict(grade="S355J2W",thickness_mm=3,process="laser_fibre",window_mm=150)
    rules = analysis_rules(DEMO, workshop=profile, material=Material(grade="S355J2W"))
    solid = lines(analyze(PLATE, DEMO, rules)["verdict"])["flatness"]
    assert (solid["status"], solid["source"]) == ("ok", "default")
    assert solid["status_label"] == "Conforme" + verdict.QUALIFIER
    assert "m/m² (profil atelier confirmé)" in solid["detail"] and "(repère provisoire 50 %)" in solid["detail"]
    open_row = lines(analyze(PLATE.difference(box(100, 100, 800, 1400)), DEMO, rules)["verdict"])["flatness"]
    assert open_row["codes"] == ["OPEN_AREA"]
    assert (open_row["status"], open_row["source"]) == ("review", "default")
    assert open_row["source_text"] == verdict.SOURCE_TEXTS["default"]


def test_a_finding_rule_weaker_than_the_thresholds_weakens_its_line():
    rules = analysis_rules(DEMO, workshop=complete_v4())
    del rules["long_bridges"]
    analysis = analyze(PLATE, DEMO, rules)
    assert lines(analysis["verdict"])["cutting"]["source"] == "confirmed"
    analysis["findings"].append({"code": "THIN_METAL", "severity": "warning", "message": "Essai",
                                 "evidence": {"rule_source": "brief", "rule_status": "provisional"}})
    analysis["findings"].append({"code": "BRIEF_SETTINGS_CHANGED", "severity": "warning", "message": "Sans seuil"})
    assert lines(verdict.attach(analysis, (900, 1800))["verdict"])["cutting"]["source"] == "default"


def test_declared_but_unconfirmed_values_stay_qualified():
    rules = analysis_rules(DEMO, workshop=complete_v4(status="to_confirm"))
    rows = lines(analyze(PLATE, DEMO, rules)["verdict"])
    assert "bords ≥ 8 mm (déclaré, non confirmé)" in rows["cutting"]["detail"]
    assert rows["cutting"]["status_label"] == "Découpable" + verdict.QUALIFIER
    del rules["long_bridges"]
    assert lines(analyze(PLATE, DEMO, rules)["verdict"])["cutting"]["source"] == "declared"


@pytest.mark.parametrize(("profile_status", "source"), [
    ("confirmed", "confirmed"),
    ("to_confirm", "declared"),
    ("provisional", "declared"),
])
@pytest.mark.parametrize(("density_limit", "status"), [(45, "ok"), (1, "review")])
def test_flatness_cites_the_confirmation_of_the_applied_workshop_threshold(profile_status, source, density_limit, status):
    profile = complete_v4(profile_status)
    profile["rules"]["cut_density"]["measurement"].update(value=density_limit, domain=dict(grade="S355J2W",thickness_mm=3,process="laser_fibre",window_mm=150))
    rules = analysis_rules(DEMO, workshop=profile, material=Material(grade="S355J2W"))
    row = lines(analyze(PLATE, DEMO, rules)["verdict"])["flatness"]
    assert row["status"] == status
    assert f"m/m² ({verdict.CITED[source]})" in row["detail"]
    # The provisional 50 % open-area mark keeps the line itself provisional.
    assert row["source"] == "default"
    assert row["source_text"] == verdict.SOURCE_TEXTS["default"]
    if status == "ok":
        assert row["status_label"] == "Conforme" + verdict.QUALIFIER


def test_uncalculated_indicators_do_not_claim_stiffness_or_flatness_compliance():
    rows = lines(analyze(Polygon(), DEMO)["verdict"])
    assert rows["cutting"]["status"] == "blocked"
    for criterion in ("stiffness", "flatness"):
        assert rows[criterion]["status"] == "review"
        assert rows[criterion]["status_label"] == "À faire valider"
        assert "non calculés" in rows[criterion]["detail"]


def test_the_weakest_source_and_the_worst_status_decide_the_whole():
    criteria = [
        {"criterion": "cutting", "status": "ok", "source": "confirmed"},
        {"criterion": "stiffness", "status": "review", "source": "declared"},
        {"criterion": "format", "status": "ok", "source": "default"},
    ]
    result = verdict.summarize(criteria)
    assert (result["status"], result["source"], result["label"]) == ("review", "default", "À faire valider")
    criteria[1]["status"] = "blocked"
    assert verdict.summarize(criteria)["label"] == "Non découpable" + verdict.QUALIFIER
    confirmed = [dict(line, status="ok", source="confirmed") for line in criteria]
    assert verdict.summarize(confirmed)["label"] == "Découpable"


def test_an_error_finding_blocks_cutting():
    detached = unary_union([PLATE.difference(box(100, 100, 800, 1700)), box(400, 800, 500, 900)])
    analysis = analyze(detached, DEMO)
    rows = lines(analysis["verdict"])
    assert analysis["geometry_status"] == "rejected"
    assert rows["cutting"]["status"] == "blocked" and "DISCONNECTED_METAL" in rows["cutting"]["codes"]
    assert rows["cutting"]["status_label"] == "Non découpable" + verdict.QUALIFIER


def test_a_thickness_outside_the_profile_range_is_blocked():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=12)
    rules = analysis_rules(settings, workshop=complete_v4())
    if not rules["thicknesses"] or rules["thicknesses"]["maximum_mm"] >= 12:
        pytest.skip("the fixture profile declares no range that excludes 12 mm")
    rows = lines(analyze(PLATE, settings, rules)["verdict"])
    assert rows["thickness"]["status"] == "blocked"
    assert rows["thickness"]["codes"] == ["THICKNESS_OUTSIDE_PROFILE"]


def test_a_material_without_yield_strength_asks_for_review_on_stiffness():
    material = Material(name="Acier sans limite", yield_strength_MPa=None)
    analysis = analyze(alternate_comb().buffer(0), DEMO, analysis_rules(DEMO, material=material))
    rows = lines(analysis["verdict"])
    assert rows["stiffness"]["status"] == "review"
    assert "Limite élastique non renseignée" in rows["stiffness"]["detail"]
    assert rows["stiffness"]["source"] == "default"


@pytest.mark.parametrize(("mass", "status", "text"), [
    (20.0, "ok", "une personne"),
    (40.0, "ok", "deux personnes"),
    (60.0, "review", "moyen de levage"),
])
def test_handling_counts_people_from_the_provisional_limit(mass, status, text):
    analysis = analyze(PLATE, DEMO)
    analysis["metrics"]["mass_kg"] = mass
    rows = lines(verdict.panel_verdict(analysis, (900, 1800)))
    assert rows["handling"]["status"] == status
    assert text in rows["handling"]["detail"]


def test_attach_recomputes_after_findings_are_added():
    analysis = analyze(PLATE, DEMO)
    assert analysis["verdict"]["status"] != "blocked"
    analysis["findings"].append({"code": "BORDER_INTERRUPTED", "severity": "error", "message": "Bordure coupée."})
    verdict.attach(analysis, (900, 1800))
    rows = lines(analysis["verdict"])
    assert rows["cutting"]["status"] == "blocked"
    assert rows["cutting"]["finding_indices"] == [len(analysis["findings"]) - 1]


def test_combine_keeps_the_worst_panel_and_names_it():
    calm = analyze(PLATE, DEMO)["verdict"]
    comb = analyze(alternate_comb(), DEMO)["verdict"]
    result = verdict.combine([calm, comb])
    rows = lines(result)
    assert rows["stiffness"]["status"] == "blocked" and rows["stiffness"]["panels"] == [2]
    assert rows["cutting"]["panels"] == []
    assert result["status"] == "blocked"
    assert verdict.combine([]) is None


def test_a_panel_open_beyond_half_asks_for_a_flatness_review():
    rows = lines(judged(PLATE.difference(box(100, 100, 800, 1400))))
    assert rows["flatness"]["status"] == "review"
    assert "OPEN_AREA" in rows["flatness"]["codes"]
    assert "ajour global 56 % (repère provisoire 50 %)" in rows["flatness"]["detail"]
    assert "ajour global" in lines(judged(PLATE))["flatness"]["detail"]


def _two_slots(gap, length=300):
    # Two parallel slots leave one bridge `gap` mm wide and `length` mm long.
    return PLATE.difference(box(300, 600, 300 + 40, 600 + length)).difference(
        box(340 + gap, 600, 380 + gap, 600 + length))


@pytest.mark.parametrize(("gap", "length", "expected"), [
    (10, 300, {"LONG_BRIDGE"}),  # wider than the 8 mm bridge, narrower than 12 mm, long
    (10, 80, set()),  # short: the minimum bridge is enough
    (14, 300, set()),  # wide enough even when long
    (5, 300, {"CLOSE_CUTS"}),  # already below the minimum: only the gap is reported
])
def test_a_long_bridge_needs_one_and_a_half_times_the_minimum(gap, length, expected):
    analysis = analyze(_two_slots(gap, length), DEMO)
    assert {f["code"] for f in analysis["findings"]} & {"LONG_BRIDGE", "CLOSE_CUTS"} == expected
    rule = analysis["rules"]["long_bridges"]
    assert (rule["threshold_mm"], rule["length_mm"], rule["status"]) == (12, 100, "provisional")
    if expected == {"LONG_BRIDGE"}:
        [row] = [f for f in analysis["findings"] if f["code"] == "LONG_BRIDGE"]
        assert row["evidence"]["mean_width_mm"] == pytest.approx(gap, abs=0.5)
        assert row["evidence"]["length_mm"] == pytest.approx(length, abs=2)
        assert lines(analysis["verdict"])["cutting"]["status"] == "review"
        assert "ponts de plus de 100 mm ≥ 12 mm" in lines(analysis["verdict"])["cutting"]["detail"]


@pytest.mark.parametrize("geometry", [
    PLATE.difference(box(10, 600, 50, 900)),  # along the outer edge
    PLATE.difference(rotate(PLATE.difference(_two_slots(10)), 30, origin=(450, 900))),  # slanted slots
], ids=["outer-edge", "slanted"])
def test_a_long_bridge_is_found_between_any_two_long_contours(geometry):
    # Only contours as long as the bridge can border it; the outer edge and slanted slots both are.
    [row] = [f for f in analyze(geometry, DEMO)["findings"] if f["code"] == "LONG_BRIDGE"]
    assert row["evidence"]["mean_width_mm"] == pytest.approx(10, abs=0.5)
    assert row["evidence"]["length_mm"] == pytest.approx(300, abs=5)
