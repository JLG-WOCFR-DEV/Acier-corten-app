import json
from dataclasses import asdict

import numpy as np
import pytest
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from oxypanel.flatness import DEFAULTS, _edges, flatness, sections, stiffened_beam
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.mechanical_case import Material, grade_yield
from oxypanel.model import Settings
from oxypanel.site_conditions import default_site

PLATE = box(0, 0, 900, 1800)
SQUARE = Settings(panel_width_mm=2000, panel_height_mm=2000, thickness_mm=3)
# Provisional pressure coefficient and load factor of the site defaults.
DESIGN = 1.3 * 1.5
CALM = {"schema_version": 1, "wind_pressure_kN_m2": 0.6, "cp_net": 1.0, "load_factor": 1.0, "supports": "two_posts",
        "brackets_per_edge": None, "deflection_ratio": 100.0, "source": "Essai sans coefficients"}


def codes(findings):
    return {f["code"] for f in findings}


def test_solid_plate_matches_the_closed_form_beam():
    settings = Settings(thickness_mm=3)
    metrics, findings = flatness(PLATE, settings)
    # Stress under wind × cp_net × γ (provisional 1.3 and 1.5), deflection without γ.
    q = DEFAULTS["wind_pressure_kN_m2"] * 1.3 * 1e-3 * 1800  # N/mm along the 900 mm span
    inertia = 1800 * 3**3 / 12
    expected_deflection = 5 * q * 900**4 / (384 * DEFAULTS["E_MPa"] * inertia)
    expected_stress = 1.5 * q * 900**2 / 8 / (1800 * 3**2 / 6)
    posts = metrics["supports"]["vertical_edges"]
    assert posts["deflection_mm"] == pytest.approx(expected_deflection, rel=1e-3)
    assert posts["max_stress_MPa"] == pytest.approx(expected_stress, rel=1e-3)
    assert posts["critical_mm"] == pytest.approx(450, abs=5)
    assert metrics["max_local_open_percent"] == pytest.approx(0, abs=1e-9)
    assert findings == []


def test_vertical_stems_leave_only_the_borders_to_carry_the_wind():
    # 45 mm frame, then 10 mm vertical stems every 60 mm: between two posts the
    # bending moment crosses the plate through the top and bottom borders only.
    stems = unary_union([box(x, 45, x + 10, 1755) for x in range(75, 830, 60)])
    frame = PLATE.difference(box(45, 45, 855, 1755))
    metrics, findings = flatness(frame.union(stems), Settings(thickness_mm=3))
    posts = metrics["supports"]["vertical_edges"]
    assert posts["yield_ratio"] > 1
    assert "WIND_YIELD" in codes(findings)
    # Spanning top to bottom instead, the stems carry the load.
    assert metrics["supports"]["horizontal_edges"]["max_stress_MPa"] < posts["max_stress_MPa"] * 10


def test_thicker_plate_relieves_the_same_motif():
    stems = unary_union([box(x, 45, x + 10, 1755) for x in range(75, 830, 60)])
    shape = PLATE.difference(box(45, 45, 855, 1755)).union(stems)
    thin, _ = flatness(shape, Settings(thickness_mm=3))
    thick, findings = flatness(shape, Settings(thickness_mm=10))
    ratio = thin["supports"]["vertical_edges"]["max_stress_MPa"] / thick["supports"]["vertical_edges"]["max_stress_MPa"]
    assert ratio == pytest.approx((10 / 3) ** 2, rel=0.01)
    assert "WIND_YIELD" not in codes(findings)


def test_dense_cuts_on_thin_plate_risk_thermal_warping():
    holes = unary_union([Point(300 + 6 * i, 600 + 6 * j).buffer(2) for i in range(40) for j in range(40)])
    shape = PLATE.difference(holes)
    thin, thin_findings = flatness(shape, Settings(thickness_mm=2))
    assert "CUT_DENSITY" in codes(thin_findings)
    x, y = thin["max_local_cut_density_at_mm"]
    assert 300 <= x <= 540 and 600 <= y <= 840
    _, thick_findings = flatness(shape, Settings(thickness_mm=20))
    assert "CUT_DENSITY" not in codes(thick_findings)


def test_a_section_without_metal_reports_unbounded_values_as_json_null():
    # Two pieces side by side: no metal crosses x = 450.
    split = box(0, 0, 440, 1800).union(box(460, 0, 900, 1800))
    metrics, findings = flatness(split, Settings())
    posts = metrics["supports"]["vertical_edges"]
    assert posts["deflection_mm"] is None and posts["yield_ratio"] is None
    # Nothing bends there: nothing is carried. The message must not speak of the elastic limit.
    [gap] = [f for f in findings if f["code"] == "NO_LOAD_PATH"]
    assert "WIND_YIELD" not in codes(findings) and "limite élastique" not in gap["message"]
    json.dumps({"metrics": metrics, "findings": findings}, allow_nan=False)


@pytest.mark.parametrize(
    ("supports", "shape", "case", "edges", "gap_mm"),
    [
        ("two_posts", box(4, 0, 900, 1800), "vertical_edges", ["left"], 5),
        ("two_posts", box(4, 0, 890, 1800), "vertical_edges", ["left", "right"], 10),
        ("top_bottom_rails", box(0, 0, 900, 1790), "horizontal_edges", ["bottom"], 10),
    ],
)
def test_a_few_empty_millimetres_at_a_support_do_not_decide_the_stiffness(supports, shape, case, edges, gap_mm):
    # Pilot of 60 privacy screens, defect P4: one light column at the edge of an image blocked the panel.
    site = {**default_site(), "supports": supports}
    full, clean = flatness(PLATE, Settings(), site=site)
    metrics, findings = flatness(shape, Settings(), site=site)
    held, whole = metrics["supports"][case], full["supports"][case]
    # Whole span and whole load: never less severe than the closed panel.
    assert held["yield_ratio"] >= whole["yield_ratio"] * (1 - 1e-9)
    assert held["yield_ratio"] == pytest.approx(whole["yield_ratio"], rel=0.02)
    assert held["deflection_mm"] == pytest.approx(whole["deflection_mm"], rel=0.02)
    assert not codes(findings) & {"NO_LOAD_PATH", "WIND_YIELD"} and "EDGE_GAP" not in codes(clean)
    [gap] = [f for f in findings if f["code"] == "EDGE_GAP"]
    assert gap["evidence"]["edges"] == edges and gap["evidence"]["gap_mm"] == pytest.approx(gap_mm)
    report = analyze(shape, Settings(), analysis_rules(Settings(), site=site))
    [line] = [row for row in report["verdict"]["criteria"] if row["criterion"] == "stiffness"]
    assert line["status"] == "review"


def test_a_wide_gap_at_the_edge_still_means_that_nothing_is_carried():
    metrics, findings = flatness(box(20, 0, 900, 1800), Settings())
    assert metrics["supports"]["vertical_edges"]["yield_ratio"] is None
    assert "NO_LOAD_PATH" in codes(findings) and "EDGE_GAP" not in codes(findings)
    report = analyze(box(20, 0, 900, 1800), Settings())
    assert report["verdict"]["status"] == "blocked"
    # The tolerance follows the span: 4 mm out of 100 is not a detail.
    small = Settings(panel_width_mm=100, panel_height_mm=200)
    assert "NO_LOAD_PATH" in codes(flatness(box(4, 0, 100, 200), small)[1])


def test_a_gap_beside_a_traverse_is_not_an_edge_gap():
    # Three bands of 600 mm: the sheet is cut across at the first traverse.
    metal = np.full(360, 900.0)
    metal[120] = 0
    assert not np.isfinite(stiffened_beam(metal, 1800, 2, 900, 3, 1e-3, 210000)[1])
    metal[120], metal[0] = 900, 0
    assert np.isfinite(stiffened_beam(metal, 1800, 2, 900, 3, 1e-3, 210000)[1])


def test_an_empty_strip_at_the_free_top_of_a_planted_panel_changes_nothing():
    site = {**default_site(), "supports": "ground_stakes", "embedment_mm": 400}
    full = flatness(PLATE, Settings(), site=site)[0]["supports"]["ground"]
    metrics, findings = flatness(box(0, 6, 900, 1800), Settings(), site=site)
    assert metrics["supports"]["ground"]["yield_ratio"] == pytest.approx(full["yield_ratio"])
    assert not codes(findings) & {"EDGE_GAP", "NO_LOAD_PATH"}


def test_analysis_carries_flatness_metrics_on_dense_motifs():
    holes = unary_union([Point(15 + x * 21.75, 15 + y * 22.1).buffer(4) for x in range(40) for y in range(80)])
    shape = PLATE.difference(holes)
    metrics, _ = flatness(shape, Settings())
    assert metrics["raster_step_mm"] <= 2.1
    report = analyze(PLATE, Settings())
    assert report["metrics"]["flatness"]["handling"] == "two_people"
    assert report["metrics"]["flatness"]["mass_kg"] == pytest.approx(report["metrics"]["mass_kg"])
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("width,length", [(12, 400), (20, 600)])
def test_a_tongue_wider_than_the_bridge_rule_still_bends_by_hand(width, length):
    # Audit D1: wider than the 8 mm bridge, so not thin metal, yet 50 N at its tip bends it.
    tongue = PLATE.difference(box(100, 100, 800, 1700)).union(box(450 - width / 2, 100, 450 + width / 2, 100 + length))
    report = analyze(tongue, Settings())
    rows = [f for f in report["findings"] if f["code"] == "CANTILEVER"]
    assert len(rows) == 1 and "THIN_METAL" not in codes(report["findings"])
    evidence = rows[0]["evidence"]
    assert evidence["root_width_mm"] == pytest.approx(width, abs=0.5)
    assert evidence["stress_MPa"] == pytest.approx(6 * 50 * length / (width * 9), rel=0.05)


def test_overlapping_teeth_do_not_carry_the_wind_between_posts():
    # Audit D2: teeth overlap every column, but only the two 40 mm rails cross the span.
    frame = PLATE.difference(box(40, 40, 860, 1760))
    teeth = [box(x, 40, x + 30, 900) for x in range(60, 840, 40)] + [box(x + 20, 940, x + 50, 1760) for x in range(60, 820, 40)]
    metrics, findings = flatness(unary_union([frame, *teeth]), Settings())
    posts = metrics["supports"]["vertical_edges"]
    assert posts["yield_ratio"] > 2
    assert posts["all_metal_max_stress_MPa"] < 355 * DESIGN
    assert "WIND_YIELD" in codes(findings)


def test_tapered_leaf_tips_are_not_cantilever_alarms():
    leaves = unary_union([PLATE.difference(box(45, 45, 855, 1755))] +
                         [Polygon([(450, 45), (520, 300), (450, 400), (380, 300)])])
    _, findings = flatness(leaves, Settings(), thin_metal_mm=8)
    assert "CANTILEVER" not in codes(findings)


@pytest.mark.parametrize("y0", [1000.1, 1001.0])
def test_a_bridge_thinner_than_the_raster_step_keeps_its_exact_section(y0):
    # Audit D6: at 2 × 2 m the raster step is 3.16 mm, and a 3 mm bridge between two of its
    # rows used to read as a section without metal. Sections are now measured on the contours.
    halves = unary_union([box(0, 0, 990, 2000), box(1010, 0, 2000, 2000), box(985, y0, 1015, y0 + 3)])
    metrics, findings = flatness(halves, SQUARE)
    assert metrics["raster_step_mm"] > 3 and metrics["section_samples"] == 360
    posts = metrics["supports"]["vertical_edges"]
    q = DEFAULTS["wind_pressure_kN_m2"] * DESIGN * 1e-3 * 2000
    assert posts["max_stress_MPa"] == pytest.approx(q * 1000 * 1000 / 2 * 6 / (3**2 * 3), rel=1e-3)
    assert 990 < posts["critical_mm"] < 1010
    # The 3 mm bridge really yields: the finding is bounded, not the "no metal" case.
    [wind] = [f for f in findings if f["code"] == "WIND_YIELD"]
    assert wind["evidence"]["max_stress_MPa"] == pytest.approx(posts["max_stress_MPa"])


def test_a_bridge_across_the_other_span_raises_no_false_wind_alarm():
    halves = unary_union([box(0, 0, 2000, 990), box(0, 1010, 2000, 2000), box(1000.1, 985, 1003.1, 1015)])
    # Without cp_net and γ: a solid 2 m span of 3 mm steel would yield under the design wind anyway.
    report = analyze(halves, SQUARE, analysis_rules(SQUARE, site=CALM))
    flat = report["metrics"]["flatness"]
    assert flat["supports"]["vertical_edges"]["yield_ratio"] < 1
    assert flat["supports"]["horizontal_edges"]["yield_ratio"] is not None
    # 2 × 2 m does not fit the provisional sheet formats (1 500 × 3 000 mm at most).
    assert codes(report["findings"]) == {"EROSION_DISCONNECTION", "THIN_METAL", "SHEET_FORMAT"}


def test_exact_sections_preserve_carried_metal_on_a_dense_grid():
    holes = unary_union([Point(15 + i * 15.2, 15 + j * 15.2).buffer(5) for i in range(57) for j in range(117)])
    shape = PLATE.difference(holes)
    assert len(shape.interiors) == 6669
    edges = _edges(shape)
    carried, crossed = sections(edges, 900, 1800, 360, 60, 0.5)
    sections(edges[:, [1, 0, 3, 2]], 1800, 900, 360, 120, 0.5)
    # Sections through the holes still find metal running continuously across the span.
    assert crossed.min() < 1000 and (carried > 0).all() and (carried <= crossed + 1e-9).all()


STEMS = PLATE.difference(box(45, 45, 855, 1755)).union(unary_union([box(x, 45, x + 10, 1755) for x in range(75, 830, 60)]))


def material(**changes):
    strength = {key: value for key, value in grade_yield("S355J2W", 3).items() if key != "grade"}
    return Material(name="Corten du projet", **{**strength, **changes})


def test_the_project_yield_strength_replaces_the_provisional_default():
    # Audit D8: one material for the whole analysis.
    default, _ = flatness(STEMS, Settings())
    assert (default["yield_source"], default["yield_MPa"]) == ("provisional_default", 355)
    assert "provisoire" in default["yield_source_text"]
    project, findings = flatness(STEMS, Settings(), material=material(yield_strength_MPa=235.0))
    ratio = project["supports"]["vertical_edges"]["yield_ratio"] / default["supports"]["vertical_edges"]["yield_ratio"]
    assert ratio == pytest.approx(355 / 235) and round(ratio, 2) == 1.51
    assert (project["yield_source"], project["yield_MPa"]) == ("project_material", 235)
    assert project["yield_source_text"].startswith("EN 10025-5:2019, S355J2W")
    [wind] = [f for f in findings if f["code"] == "WIND_YIELD"]
    assert (wind["evidence"]["yield_MPa"], wind["evidence"]["rule_source"]) == (235, "project_material")


def test_without_a_yield_strength_the_stress_is_shown_but_judged_against_nothing():
    bare = Material(name="Acier sans limite")
    metrics, findings = flatness(STEMS, Settings(), material=bare)
    posts = metrics["supports"]["vertical_edges"]
    assert posts["max_stress_MPa"] > 355 and posts["yield_ratio"] is None
    assert metrics["yield_source"] == "missing_from_project_material" and metrics["yield_MPa"] is None
    assert metrics["yield_source_text"] == "Limite élastique non renseignée dans la matière du projet"
    tongue = PLATE.difference(box(100, 100, 800, 1700)).union(box(444, 100, 456, 500))
    report = analyze(tongue, Settings(), material=bare)
    assert not codes(findings) & {"WIND_YIELD", "CANTILEVER"}
    assert not codes(report["findings"]) & {"WIND_YIELD", "CANTILEVER"}
    assert report["metrics"]["flatness"]["cantilevers"] == 1
    # A section without any carrying metal exceeds every limit, known or not.
    split = box(0, 0, 440, 1800).union(box(460, 0, 900, 1800))
    assert "NO_LOAD_PATH" in codes(flatness(split, Settings(), material=bare)[1])


def test_a_thickness_outside_the_yield_source_is_reported():
    _, inside = flatness(PLATE, Settings(thickness_mm=3), material=material())
    assert "MATERIAL_THICKNESS_OUTSIDE_SOURCE" not in codes(inside)
    _, outside = flatness(PLATE, Settings(thickness_mm=20), material=material())
    [row] = [f for f in outside if f["code"] == "MATERIAL_THICKNESS_OUTSIDE_SOURCE"]
    assert row["severity"] == "warning"
    assert (row["evidence"]["minimum_mm"], row["evidence"]["maximum_mm"], row["evidence"]["thickness_mm"]) == (0.5, 16, 20)


def test_project_density_and_modulus_feed_the_mass_and_the_beam():
    light = material(density_kg_m3=7000.0, E_MPa=190000.0)
    settings = Settings(thickness_mm=3)  # settings keep 7850 kg/m³: the material decides
    report = analyze(STEMS, settings, analysis_rules(settings, material=light))
    flat = report["metrics"]["flatness"]
    assert report["rules"]["material"]["density_kg_m3"] == 7000
    assert report["metrics"]["mass_kg"] == flat["mass_kg"] == pytest.approx(STEMS.area * 3 * 7000e-9)
    default, _ = flatness(STEMS, settings)
    deflection = flat["supports"]["vertical_edges"]["deflection_mm"] / default["supports"]["vertical_edges"]["deflection_mm"]
    assert deflection == pytest.approx(210000 / 190000)
    assert (flat["E_MPa"], flat["density_kg_m3"], flat["material_name"]) == (190000, 7000, "Corten du projet")
    assert "Limite élastique : EN 10025-5:2019" in report["limitations"][3]


def test_grade_catalogue_cites_its_standard_per_thickness_band():
    assert grade_yield("S355J2W", 3)["yield_strength_MPa"] == 355
    band = grade_yield("S355J2W", 20)
    assert (band["yield_strength_MPa"], band["yield_thickness_min_mm"], band["yield_thickness_max_mm"]) == (345, 16, 40)
    assert "16 < t ≤ 40 mm" in band["yield_strength_source"] and "certificat" in band["yield_strength_source"]
    assert grade_yield("S235JR", 3)["yield_strength_source"].startswith("EN 10025-2:2019, S235JR")
    assert grade_yield("S355J2WP", 13) is None
    chosen = Material(name="Corten", **grade_yield("S355J2W", 3))
    assert chosen.grade == "S355J2W" and chosen.to_dict()["grade"] == "S355J2W"
    # The grade stays out of the digests of cases and frozen dossiers.
    assert "grade" not in asdict(chosen) and "grade" not in Material().to_dict()


def test_a_porous_panel_takes_the_lattice_coefficient_on_its_gross_area():
    # EN 1991-1-4 §7.4.3: below 80 % solid, the wall is a plane lattice loaded on its metal only.
    from oxypanel.flatness import pressure_coefficient
    assert pressure_coefficient(1.3, 1.0) == (1.3, "solid_wall")
    assert pressure_coefficient(1.3, 0.8) == (1.3, "solid_wall")
    assert pressure_coefficient(1.3, 0.7) == (1.3, "solid_wall")  # 2.0 × 0.7 = 1.4 > cp_net
    assert pressure_coefficient(1.3, 0.4) == (pytest.approx(0.8), "porous_lattice")
    metrics, _ = flatness(STEMS, Settings())
    assert metrics["pressure_coefficient_rule"] == "porous_lattice"
    assert metrics["pressure_coefficient"] == pytest.approx(2.0 * metrics["solidity"])
    assert metrics["design_pressure_kN_m2"] == pytest.approx(0.6 * metrics["pressure_coefficient"] * 1.5)
    solid, _ = flatness(PLATE, Settings())
    assert (solid["pressure_coefficient"], solid["pressure_coefficient_rule"]) == (1.3, "solid_wall")


def test_a_panel_open_beyond_half_warns_of_warping_at_the_most_open_zone():
    # One window: 700 × 1300 mm leaves 43.8 % of the plate open, 700 × 1300 + 100 × 200 more crosses 50 %.
    below, below_findings = flatness(PLATE.difference(box(100, 100, 800, 1100)), Settings(thickness_mm=2))
    assert below["open_percent"] == pytest.approx(100 * 700 * 1000 / (900 * 1800))
    assert below["max_open_percent"] == DEFAULTS["max_open_percent"] == 50
    assert "OPEN_AREA" not in codes(below_findings)
    above, above_findings = flatness(PLATE.difference(box(100, 100, 800, 1400)), Settings(thickness_mm=2))
    [warning] = [f for f in above_findings if f["code"] == "OPEN_AREA"]
    assert warning["severity"] == "warning"
    assert warning["evidence"]["open_area_percent"] == pytest.approx(100 * 700 * 1300 / (900 * 1800))
    assert warning["evidence"]["threshold_percent"] == 50
    assert (warning["evidence"]["rule_source"], warning["evidence"]["rule_status"]) == ("default", "provisional")
    x, y = warning["position_mm"]
    assert 100 <= x <= 800 and 100 <= y <= 1400


PLANTED = {**CALM, "cp_net": 1.3, "load_factor": 1.5, "supports": "ground_stakes", "embedment_mm": 200,
           "source": ""}


def test_a_planted_panel_is_a_cantilever_from_the_ground():
    # Solid 500 × 1 600 mm, 200 mm in the ground: q L² / 2 over the base section, q L⁴ / 8 E I at the top.
    settings = Settings(panel_width_mm=500, panel_height_mm=1600, thickness_mm=3)
    metrics, findings = flatness(box(0, 0, 500, 1600), settings, site=PLANTED)
    planted = metrics["supports"]["ground"]
    assert metrics["governing_support"] == "ground"
    q = 0.6 * 1.3 * 1e-3 * 500
    assert planted["max_stress_MPa"] == pytest.approx(1.5 * q * 1400**2 / 2 / (500 * 3**2 / 6), rel=5e-3)
    assert planted["deflection_mm"] == pytest.approx(q * 1400**4 / (8 * DEFAULTS["E_MPa"] * 500 * 3**3 / 12), rel=5e-3)
    assert planted["span_mm"] == 1400 and planted["deflection_limit_mm"] == pytest.approx(2 * 1400 / 100)
    assert planted["critical_mm"] == pytest.approx(1400, abs=10)
    [wind] = [f for f in findings if f["code"] == "WIND_YIELD"]
    assert "planté au sol" in wind["message"]
    assert metrics["site_supports"] == "ground_stakes" and "200 mm enterrés" in metrics["site_text"]


def test_only_the_metal_above_ground_carries_the_planted_panel():
    # Two 60 mm spikes in the ground carry nothing: the soil holds them. A thinner neck above it governs.
    spikes = box(60, 1400, 120, 1600).union(box(380, 1400, 440, 1600))
    panel = box(0, 0, 500, 1400).union(spikes)
    settings = Settings(panel_width_mm=500, panel_height_mm=1600, thickness_mm=3)
    deep, _ = flatness(panel, settings, site=PLANTED)
    shallow, _ = flatness(panel, settings, site={**PLANTED, "embedment_mm": 100})
    assert deep["supports"]["ground"]["max_stress_MPa"] < shallow["supports"]["ground"]["max_stress_MPa"] / 3


def test_a_planted_site_requires_its_depth_and_no_other_support_has_one():
    from oxypanel.model import InputError
    from oxypanel.site_conditions import validate
    assert validate(PLANTED)["embedment_mm"] == 200.0
    without = {k: v for k, v in PLANTED.items() if k != "embedment_mm"}
    for wrong in (without, {**CALM, "embedment_mm": 200}, {**PLANTED, "embedment_mm": 20}):
        with pytest.raises(InputError):
            validate(wrong)
    assert "embedment_mm" not in validate(CALM)


def test_horizontal_stiffeners_split_the_vertical_span_and_cut_stress_and_deflection():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
    rails = {**CALM, "supports": "top_bottom_rails"}
    bare, _ = flatness(PLATE, settings, site=rails)
    with_one, _ = flatness(
        PLATE,
        settings,
        site={**rails, "horizontal_stiffeners": {"count": 1, "profile": "Tube carré 40 × 40 × 3 mm", "section": TUBE_40}},
    )
    assert with_one["governing_support"] == "horizontal_stiffeners"
    stiff = with_one["supports"]["horizontal_stiffeners"]
    plain = bare["supports"]["horizontal_edges"]
    assert stiff["span_mm"] == pytest.approx(900.0)
    assert plain["max_stress_MPa"] / stiff["max_stress_MPa"] == pytest.approx(4.0, rel=1e-2)
    assert plain["deflection_mm"] / stiff["deflection_mm"] == pytest.approx(16.0, rel=2e-2)
    assert "1 traverse horizontale" in with_one["site_text"]
    assert with_one["horizontal_stiffeners"] == {"count": 1, "profile": "Tube carré 40 × 40 × 3 mm", "section": TUBE_40}
    assert stiff["stiffener"]["status"] == "verified"


TUBE_40 = {"shape": "tube", "depth_mm": 40.0, "breadth_mm": 40.0, "wall_mm": 3.0}


def test_a_stiffener_carries_the_wind_itself_before_it_counts_as_a_support():
    # Plaque pleine 2 000 × 2 000 × 3 mm entre deux poteaux : sans traverse, elle resterait pliée.
    settings = Settings(panel_width_mm=2000, panel_height_mm=2000, thickness_mm=3)
    plate = box(0, 0, 2000, 2000)

    def run(stiffener=None):
        declared = {"horizontal_stiffeners": {"count": 1, "profile": "essai", **stiffener}} if stiffener is not None else {}
        return flatness(plate, settings, site={**CALM, "wind_pressure_kN_m2": 1.2, **declared})

    bare, bare_findings = run()
    assert "WIND_YIELD" in {f["code"] for f in bare_findings}
    # Un tube 40 × 40 × 3 : poutre sur deux appuis, bande reprise de 1 000 mm, réaction 1,25.
    metrics, findings = run({"section": TUBE_40})
    check = metrics["supports"]["horizontal_stiffeners"]["stiffener"]
    inertia = (40**4 - 34**4) / 12
    load = metrics["design_pressure_kN_m2"] * 1e-3 * 1000 * 1.25
    assert check["inertia_mm4"] == pytest.approx(inertia)
    assert check["max_stress_MPa"] == pytest.approx(load * 2000**2 / 8 * 20 / inertia)
    assert check["deflection_mm"] == pytest.approx(5 * load / CALM["load_factor"] * 2000**4 / (384 * 210000 * inertia))
    assert check["effective"] and metrics["governing_support"] == "horizontal_stiffeners"
    assert not {"WIND_YIELD", "STIFFENER_INSUFFICIENT", "STIFFENER_UNVERIFIED"} & {f["code"] for f in findings}
    # Le même plat posé à plat, ou une traverse sans section : aucun crédit, le panneau reste jugé sans elle.
    for stiffener, code in (
        ({"section": {"shape": "flat", "depth_mm": 5.0, "breadth_mm": 40.0}}, "STIFFENER_INSUFFICIENT"),
        ({}, "STIFFENER_UNVERIFIED"),
    ):
        metrics, findings = run(stiffener)
        assert metrics["governing_support"] == "vertical_edges"
        assert {code, "WIND_YIELD"} <= {f["code"] for f in findings}
        assert metrics["supports"]["vertical_edges"]["max_stress_MPa"] == bare["supports"]["vertical_edges"]["max_stress_MPa"]


def test_horizontal_stiffeners_validation_and_ground_stakes_refusal():
    from oxypanel.model import InputError
    from oxypanel.site_conditions import validate

    valid = validate({**CALM, "horizontal_stiffeners": {"count": 2, "profile": "  Tube 40x40x3  "}})
    assert valid["horizontal_stiffeners"] == {"count": 2, "profile": "Tube 40x40x3"}
    sized = validate({**CALM, "horizontal_stiffeners": {"count": 1, "profile": "Tube", "section": {**TUBE_40, "wall_mm": 3}}})
    assert sized["horizontal_stiffeners"]["section"] == TUBE_40
    for wrong in (
        {"shape": "tube", "depth_mm": 40, "breadth_mm": 40},
        {"shape": "tube", "depth_mm": 40, "breadth_mm": 40, "wall_mm": 20},
        {"shape": "flat", "depth_mm": 5, "breadth_mm": 40, "wall_mm": 2},
        {"shape": "angle", "depth_mm": 40, "breadth_mm": 40},
        {"shape": "flat", "depth_mm": 0, "breadth_mm": 40},
    ):
        with pytest.raises(InputError):
            validate({**CALM, "horizontal_stiffeners": {"count": 1, "profile": "Tube", "section": wrong}})
    assert "horizontal_stiffeners" not in validate(CALM)
    for wrong in (
        {**PLANTED, "horizontal_stiffeners": {"count": 1, "profile": "Tube 40x40x3"}},
        {**CALM, "horizontal_stiffeners": {"count": 0, "profile": "Tube 40x40x3"}},
        {**CALM, "horizontal_stiffeners": {"count": 4, "profile": "Tube 40x40x3"}},
        {**CALM, "horizontal_stiffeners": {"count": 1, "profile": "   "}},
        {**CALM, "horizontal_stiffeners": {"count": 1, "profile": "x" * 121}},
    ):
        with pytest.raises(InputError):
            validate(wrong)
