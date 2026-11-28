"""Workshop profile schema 4 (process, sheets, factors) and the per-project site block."""

from copy import deepcopy

import pytest
from shapely.geometry import box
from shapely.ops import unary_union

from oxypanel import journal_recovery, projects, workshop_profile as workshop
from oxypanel.cutting_workflow import analyze_project_geometry, project_rules
from oxypanel.flatness import flatness
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.model import InputError, Settings
from oxypanel.site_conditions import default_site, resolve
from test_workshop_numeric import numeric
from test_workshop_profile import confirmed, project as prepared_project

PLATE = box(0, 0, 900, 1800)
V4_MEASUREMENTS = {
    "process": {"process": "laser_fibre"},
    "sheet_formats": {"unit": "mm", "formats": [{"width_mm": 1250, "height_mm": 2500}]},
    "inner_radius": {"unit": "mm", "value": 1.5},
    "lead_in": {"unit": "mm", "value": 3},
    "thickness_factors": {"bridges": 1.2, "holes": 1.0, "borders": 1.2},
    "cut_density": {"unit": "m/m2", "value": 45},
    "dxf": {
        "outer_layer": "DECOUPE_EXTERIEURE",
        "inner_layer": "DECOUPE_INTERIEURE",
        "direction": "outer_ccw_inner_cw",
    },
    "finish": {"finish": "raw"},
}


@pytest.fixture
def project(tmp_path):
    return prepared_project.__wrapped__(tmp_path)


def complete_v4(status="confirmed"):
    profile = workshop.upgrade(numeric(confirmed()))
    for key, row in profile["rules"].items():
        row.update(
            value="Donnée fictive, ne pas fabriquer",
            source="Fixture <document>",
            date="2026-10-19",
            confirmed_by="Opérateur fictif",
            status=status,
        )
        if key in V4_MEASUREMENTS:
            row["measurement"] = deepcopy(V4_MEASUREMENTS[key])
    return profile


def test_a_v3_profile_opens_unchanged_and_upgrades_without_loss(project):
    saved = workshop.save(project, workshop.load(project)["etag"], numeric(confirmed()))
    assert workshop.load(project) == saved and saved["profile"]["schema_version"] == 3
    assert len(saved["fields"]) == 10
    upgraded = workshop.upgrade(saved["profile"])
    assert upgraded["schema_version"] == 4 and upgraded["revision"] == saved["profile"]["revision"]
    assert {k: upgraded["rules"][k] for k in workshop.FIELDS} == saved["profile"]["rules"]
    assert all(
        upgraded["rules"][k]["measurement"] is None and upgraded["rules"][k]["status"] == "provisional"
        for k in workshop.V4_FIELDS
    )
    stored = workshop.save(project, saved["etag"], upgraded)
    assert stored["profile"]["schema_version"] == 4 and len(stored["fields"]) == 16
    assert stored["confirmed_count"] == 10 and stored["status"] == "provisional"
    assert set(stored["missing"]) == set(workshop.V4_FIELDS)
    assert workshop.load(project) == stored
    # The journal still reads the project after a schema 4 profile.
    assert journal_recovery.describe(project) is None or isinstance(journal_recovery.describe(project), dict)


def test_a_v2_upgrade_reopens_measured_confirmations():
    upgraded = workshop.upgrade(confirmed())
    assert upgraded["rules"]["material"]["status"] == "confirmed"
    assert upgraded["rules"]["bridges"]["status"] == "provisional"


def test_a_complete_v4_profile_is_confirmed(project):
    saved = workshop.save(project, workshop.load(project)["etag"], complete_v4())
    assert saved["status"] == "confirmed" and saved["confirmed_count"] == 16 and saved["missing"] == []


@pytest.mark.parametrize(
    "key,value",
    [
        ("process", {"process": "laser"}),
        ("process", {"process": "plasma", "extra": 1}),
        ("sheet_formats", {"unit": "mm", "formats": []}),
        ("sheet_formats", {"unit": "cm", "formats": [{"width_mm": 1000, "height_mm": 2000}]}),
        ("sheet_formats", {"unit": "mm", "formats": [{"width_mm": 0, "height_mm": 2000}]}),
        ("thickness_factors", {"bridges": 1, "holes": 1}),
        ("thickness_factors", {"bridges": 11, "holes": 1, "borders": 1}),
        ("cut_density", {"unit": "mm", "value": 40}),
        ("inner_radius", {"unit": "mm", "value": -1}),
        ("dxf", {"outer_layer": "A", "inner_layer": "A", "direction": "any"}),
        ("dxf", {"outer_layer": "A B", "inner_layer": "C", "direction": "any"}),
        ("finish", {"finish": "painted"}),
        ("material", {"unit": "mm", "value": 3}),
    ],
)
def test_invalid_v4_measurements_are_refused(key, value):
    profile = complete_v4("provisional")
    profile["rules"][key]["measurement"] = value
    with pytest.raises(InputError):
        workshop.validate(profile)


@pytest.mark.parametrize("key", sorted(workshop.V4_FIELDS))
def test_a_v4_rule_needs_its_measurement_before_confirmation(key):
    profile = complete_v4()
    profile["rules"][key]["measurement"] = None
    with pytest.raises(InputError, match="chiffrée"):
        workshop.validate(profile)


def test_dxf_and_finish_can_be_confirmed_as_text():
    profile = complete_v4()
    profile["rules"]["dxf"]["measurement"] = profile["rules"]["finish"]["measurement"] = None
    assert workshop.describe(profile)["status"] == "confirmed"


def test_confirmed_factors_keep_the_confirmed_profile_when_the_thickness_governs():
    profile = complete_v4()
    for key in ("bridges", "holes", "borders"):
        profile["rules"][key]["measurement"] = {"unit": "mm", "value": 2}
    rules = analysis_rules(Settings(thickness_mm=4), workshop=profile)
    bridges = rules["bridges"]
    assert (bridges["threshold_mm"], bridges["governing_term"], bridges["source"], bridges["status"]) == (
        pytest.approx(4.8),
        "thickness",
        "workshop_profile",
        "confirmed",
    )
    result = analyze(PLATE, Settings(thickness_mm=4), rules)
    assert result["limitations"][0] == "Seuils du profil atelier confirmé, sans accord de fabrication."
    # Provisional factors: the limitation says so, the profile stays confirmed.
    profile["rules"]["thickness_factors"]["status"] = "provisional"
    result = analyze(PLATE, Settings(thickness_mm=4), analysis_rules(Settings(thickness_mm=4), workshop=profile))
    assert result["limitations"][0].startswith("Seuils du profil atelier confirmé ; facteurs d'épaisseur provisoires")


def test_process_conflict_uses_provisional_brief_and_unknown_is_strictest():
    brief = {"process": "laser"}
    profile = complete_v4("provisional")
    profile["rules"]["process"]["measurement"] = {"process": "plasma"}
    profile["rules"]["thickness_factors"]["measurement"] = None
    rules = analysis_rules(Settings(thickness_mm=6), workshop=profile, brief={**brief, "bridge_mm": 8, "hole_mm": 3})
    assert rules["workshop_conflict"] is True
    assert (rules["process"], rules["process_source"], rules["bridges"]["threshold_mm"]) == (
        "laser_fibre", "cutting_brief", 12,
    )
    rules = analysis_rules(Settings(thickness_mm=6), brief={**brief, "bridge_mm": 8, "hole_mm": 3})
    assert (rules["process"], rules["bridges"]["threshold_mm"]) == ("laser_fibre", 8)
    profile["rules"]["process"]["measurement"] = {"process": "to_confirm"}
    rules = analysis_rules(Settings(thickness_mm=6), workshop=profile)
    assert (rules["process"], rules["bridges"]["thickness_factor"]) == ("to_confirm", 2.0)


def test_sheet_formats_and_cut_density_come_from_the_profile():
    profile = complete_v4()
    big = Settings(panel_width_mm=1300, panel_height_mm=2600)
    result = analyze(box(0, 0, 1300, 2600), big, analysis_rules(big, workshop=profile))
    [row] = [f for f in result["findings"] if f["code"] == "SHEET_FORMAT"]
    assert row["evidence"]["largest_sheet_mm"] == [1250, 2500]
    assert (row["evidence"]["rule_source"], row["evidence"]["rule_status"]) == ("workshop_profile", "confirmed")
    # Default formats are provisional: 900 × 1800 fits 1 000 × 2 000 with its 10 mm margin.
    assert "SHEET_FORMAT" not in {f["code"] for f in analyze(PLATE, Settings())["findings"]}
    flat = analyze(PLATE, Settings(), analysis_rules(Settings(), workshop=profile))["metrics"]["flatness"]
    assert (flat["cut_density_limit_m_per_m2"], flat["cut_density_source"]) == (45, "workshop_profile")


def site(**changes):
    return {**default_site(), "source": "", **changes}


def test_site_defaults_are_provisional_and_validated():
    resolved = resolve(None)
    assert resolved["design_pressure_kN_m2"] == pytest.approx(0.6 * 1.3 * 1.5)
    assert set(resolved["origins"].values()) == {"provisional_default"}
    declared = resolve(site(wind_pressure_kN_m2=0.9))
    assert declared["origins"]["wind_pressure_kN_m2"] == "project_site"
    assert declared["origins"]["cp_net"] == "provisional_default"
    assert set(resolve(site(source="Étude de vent fictive"))["origins"].values()) == {"project_site"}
    for bad in (
        site(cp_net=0),
        site(load_factor=0.5),
        site(supports="glue"),
        site(brackets_per_edge=3),
        site(supports="posts_with_brackets"),
        site(wind_pressure_kN_m2=float("nan")),
        {**site(), "extra": 1},
        site(source="x" * 1001),
    ):
        with pytest.raises(InputError):
            resolve(bad)


def test_flatness_reflects_wind_cp_and_load_factor():
    def stress(s):
        return flatness(PLATE, Settings(), site=s)[0]["supports"]["vertical_edges"]

    base = stress(site())
    doubled = stress(site(wind_pressure_kN_m2=1.2))
    calm = stress(site(cp_net=1.0, load_factor=1.0))
    assert doubled["max_stress_MPa"] == pytest.approx(2 * base["max_stress_MPa"])
    assert base["max_stress_MPa"] == pytest.approx(1.95 * calm["max_stress_MPa"])
    # The deflection is read without the load factor.
    assert base["deflection_mm"] == pytest.approx(1.3 * calm["deflection_mm"])
    metrics, _ = flatness(PLATE, Settings(), site=site(deflection_ratio=200))
    assert metrics["supports"]["vertical_edges"]["deflection_limit_mm"] == 4.5
    assert "cp_net 1,3 (mur isolé plein, EN 1991-1-4 §7.4.1, à confirmer)" in metrics["site_text"]


def test_declared_supports_choose_the_governing_beam():
    # Horizontal slots: the bars carry the wind between posts, not between rails.
    slots = PLATE.difference(unary_union([box(45, y, 855, y + 20) for y in range(60, 1740, 40)]))
    on_posts = flatness(slots, Settings(), site=site())
    on_rails = flatness(slots, Settings(), site=site(supports="top_bottom_rails"))
    framed = flatness(slots, Settings(), site=site(supports="four_edges"))
    assert "WIND_YIELD" not in {f["code"] for f in on_posts[1]}
    [wind] = [f for f in on_rails[1] if f["code"] == "WIND_YIELD"]
    assert wind["evidence"]["supports"] == "top_bottom_rails" and wind["position_mm"][0] == 450
    assert "rails haut et bas" in wind["message"]
    # On four edges, the stiffer of the two beams bounds the plate.
    assert framed[0]["governing_support"] == "vertical_edges" and not framed[1]
    brackets = flatness(PLATE, Settings(), site=site(supports="posts_with_brackets", brackets_per_edge=3))[0]
    assert brackets["bracket_force_N"] == pytest.approx(0.6 * 1.95 * 900 * 1800 / 6 * 1e-3)


def test_the_project_site_is_stored_and_drives_the_analysis(project):
    state = projects.snapshot(project)["project"]
    assert "site" not in state
    assert project_rules(project, Settings())["site"]["declared"] is False
    windy = site(wind_pressure_kN_m2=1.2, source="Carte de vent fictive")
    changed = projects.configure(project, state["settings"], state["mechanical"], state["raster"], windy)
    assert changed["project"]["site"] == {**windy, "wind_pressure_kN_m2": 1.2} and changed["project"]["dirty"]
    flat = analyze_project_geometry(project, PLATE, Settings())["metrics"]["flatness"]
    assert flat["wind_pressure_kN_m2"] == 1.2 and flat["site_origins"]["wind_pressure_kN_m2"] == "project_site"
    # Saving the parameters without a site keeps the stored one.
    kept = projects.configure(project, state["settings"], state["mechanical"], state["raster"])
    assert kept["project"]["site"]["wind_pressure_kN_m2"] == 1.2
    before = (project / "project.json").read_bytes()
    with pytest.raises(InputError):
        projects.configure(project, state["settings"], state["mechanical"], state["raster"], site(cp_net=-1))
    assert (project / "project.json").read_bytes() == before


def test_a_planted_depth_must_leave_part_of_the_panel_above_ground(project, tmp_path):
    state = projects.snapshot(project)["project"]
    height = 600
    settings = {**state["settings"], "panel_height_mm": height}
    configure = lambda settings, chosen=None: projects.configure(  # noqa: E731
        project, settings, state["mechanical"], state["raster"], chosen)
    planted = site(supports="ground_stakes", embedment_mm=height - 1)
    assert configure(settings, planted)["project"]["site"]["embedment_mm"] == height - 1
    before = (project / "project.json").read_bytes()
    for depth in (height, height + 1):
        with pytest.raises(InputError, match="partie hors sol"):
            configure(settings, site(supports="ground_stakes", embedment_mm=depth))
    # Lowering the panel below the saved depth is refused too, rather than analysed with a negative span.
    with pytest.raises(InputError, match="partie hors sol"):
        configure({**settings, "panel_height_mm": height - 1})
    assert (project / "project.json").read_bytes() == before
    # A new project refuses it before writing anything; an analysis refuses it instead of a negative span.
    source = tmp_path / "plein.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="500" height="500"><rect width="500" height="500"/></svg>')
    with pytest.raises(InputError, match="partie hors sol"):
        projects.new_project(tmp_path / "planted", source, {"panel_width_mm": 500, "panel_height_mm": 500},
                             site=site(supports="ground_stakes", embedment_mm=1000))
    assert not (tmp_path / "planted").exists()
    with pytest.raises(InputError, match="partie hors sol"):
        flatness(box(0, 0, 500, 500), Settings(panel_width_mm=500, panel_height_mm=500, thickness_mm=3),
                 site=site(supports="ground_stakes", embedment_mm=1000))


def test_density_window_and_citation_apply_only_to_the_calibrated_domain():
    profile = complete_v4()
    row = profile["rules"]["cut_density"]
    row.update(source="Fiche pilote 21",date="2026-11-23")
    process = profile["rules"]["process"]["measurement"]["process"]
    row["measurement"] = dict(unit="m/m2",value=1,domain=dict(grade="S355J2W",thickness_mm=3,window_mm=50,process=process))
    from oxypanel.mechanical_case import Material
    settings = Settings(panel_width_mm=400,panel_height_mm=400,thickness_mm=3)
    material = Material(grade="S355J2W")
    rules = analysis_rules(settings,workshop=profile,material=material)
    assert rules["cut_density"]["window_mm"] == 50
    report = analyze(box(0,0,400,400),settings,rules)
    f = next(f for f in report["findings"] if f["code"] == "CUT_DENSITY")
    assert f["evidence"]["rule_reference"] == "Fiche pilote 21" and f["evidence"]["rule_date"] == "2026-11-23"
    assert f["evidence"]["window_width_mm"] == pytest.approx(50,abs=1)
    assert analysis_rules(Settings(thickness_mm=4),profile,material=material)["cut_density"]["value"] is None

    from shapely.geometry import Point
    from shapely.ops import unary_union
    holes = unary_union([Point(offset+10*i,offset+10*j).buffer(2.5) for offset in (45,240) for i in range(8) for j in range(8)])
    plate = box(0,0,400,400).difference(holes)
    row["measurement"]["value"] = 75
    findings = analyze(plate,settings,analysis_rules(settings,profile,material=material))["findings"]
    densest = [f for f in findings if f["code"] == "CUT_DENSITY"]
    assert len(densest) == 2
    assert abs(densest[0]["position_mm"][0] - densest[1]["position_mm"][0]) > 100
    other = analyze(plate,settings,analysis_rules(settings,profile,material=Material(grade="S235J2W")))
    assert any(f["code"] == "CUT_DENSITY_OUTSIDE_DOMAIN" for f in other["findings"])
