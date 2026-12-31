"""Tests for P1.4 real-size mechanical solutions comparator."""

from shapely.geometry import box

from oxypanel.mechanical_comparison import compare_mechanical_solutions
from oxypanel.model import Settings
from oxypanel.site_conditions import default_site


def _bamboo_like_panel(width=900.0, height=1800.0):
    """Perforated rectangular panel with vertical ribs and continuous frame."""
    outer = box(0, 0, width, height)
    holes = []
    # Vertical slots creating ~35% open area while keeping vertical & horizontal load paths
    for col in range(5):
        x0 = 60.0 + col * 165.0
        for row in range(6):
            y0 = 60.0 + row * 285.0
            holes.append(box(x0, y0, x0 + 115.0, y0 + 235.0))
    geom = outer
    for h in holes:
        geom = geom.difference(h)
    return geom


def test_traverse_comparison_4mm_and_5mm_europe_and_usa_at_600_pa():
    """Roadmap P1.4 recipe: compare 4 & 5 mm, with & without traverse, on Europe and USA formats."""
    for width, height in ((900.0, 1800.0), (914.4, 1828.8)):
        geom = _bamboo_like_panel(width, height)
        settings = Settings(panel_width_mm=width, panel_height_mm=height, thickness_mm=4.0)
        res = compare_mechanical_solutions(
            geom,
            settings,
            thicknesses_mm=[4.0, 5.0],
            benchmark_pressure_Pa=600.0,
        )
        assert res["schema_version"] == 1
        assert res["purpose"] == "mechanical_solutions_comparison"
        assert res["benchmark_pressure_Pa"] == 600.0
        assert res["thicknesses_mm"] == [4.0, 5.0]
        assert len(res["validity_guards"]) >= 4

        # Mountings must explicitly report FEA coverage before comparison
        by_id = {m["id"]: m for m in res["mountings"]}
        assert by_id["two_posts"]["fea_covered"] is False
        assert by_id["two_posts_mid_traverse"]["fea_covered"] is False
        assert by_id["four_edges"]["fea_covered"] is True

        # Check all rows separate handling self-weight, installed self-weight, 600 Pa benchmark, and site wind
        rows = {(r["mounting_id"], r["thickness_mm"]): r for r in res["rows"]}
        assert ("two_posts", 4.0) in rows and ("two_posts", 5.0) in rows
        assert ("two_posts_mid_traverse", 4.0) in rows and ("two_posts_mid_traverse", 5.0) in rows
        for r in res["rows"]:
            assert r["method"] == "rapid_estimate"
            assert r["physical_measurement"] == "absent"
            assert r["benchmark_normal"]["is_site_load"] is False
            assert r["benchmark_normal"]["pressure_Pa"] == 600.0
            assert r["handling_self_weight"]["mass_kg"] > 0
            assert r["installed_self_weight"]["buckling_assessed"] is False
            assert r["site_wind"]["design_pressure_kN_m2"] > 0

        # Thicker plate (5 mm vs 4 mm) at constant mounting reduces deflection & stress significantly
        d4 = rows[("two_posts", 4.0)]["benchmark_normal"]["out_of_plane_mm"]
        d5 = rows[("two_posts", 5.0)]["benchmark_normal"]["out_of_plane_mm"]
        assert d5 < d4 * 0.6

        # Traverse section (40x40x3 tube) is verified and effective on 900 mm span at 600 Pa
        for gain in res["traverse_gain"]:
            assert gain["stiffener_effective"] is True
            assert gain["stiffener_status"] == "verified"
            assert gain["deflection_with_traverse_mm"] <= gain["deflection_without_traverse_mm"]


def test_undersized_traverse_is_flagged_insufficient_and_never_counted_as_support():
    geom = _bamboo_like_panel(900.0, 1800.0)
    settings = Settings(panel_width_mm=900.0, panel_height_mm=1800.0, thickness_mm=3.0)
    weak_flat = {"shape": "flat", "depth_mm": 2.0, "breadth_mm": 10.0}
    res = compare_mechanical_solutions(
        geom,
        settings,
        thicknesses_mm=[3.0],
        stiffener_section=weak_flat,
        stiffener_profile="Plat faible 10 × 2 mm",
        benchmark_pressure_Pa=600.0,
    )
    rows = {(r["mounting_id"], r["thickness_mm"]): r for r in res["rows"]}
    without = rows[("two_posts", 3.0)]["benchmark_normal"]
    with_weak = rows[("two_posts_mid_traverse", 3.0)]["benchmark_normal"]
    assert with_weak["stiffener"]["status"] == "insufficient"
    assert with_weak["stiffener"]["effective"] is False
    # Weak traverse does not relieve the plate: deflection falls back to two_posts alone
    assert with_weak["out_of_plane_mm"] == without["out_of_plane_mm"]


def test_links_matching_fea_runs_and_marks_stale_revisions():
    geom = _bamboo_like_panel(900.0, 1800.0)
    settings = Settings(panel_width_mm=900.0, panel_height_mm=1800.0, thickness_mm=4.0)
    fake_runs = [
        {
            "id": "run-old",
            "panel": 1,
            "solver": "calculix",
            "revision": "rev-0001",
            "execution_status": "completed",
            "qualification_status": "not_evaluated",
            "current": False,
            "results": {
                "min_uz_mm": -12.4,
                "max_uz_mm": 0.2,
                "max_displacement_mm": 12.5,
                "max_von_mises_MPa": 145.0,
                "numerical_status": "satisfactory",
            },
            "data": {"case": {"support": "simply_supported_perimeter", "thickness_mm": 4.0}},
        },
        {
            "id": "run-current",
            "panel": 1,
            "solver": "aster",
            "revision": "rev-0002",
            "execution_status": "completed",
            "qualification_status": "not_evaluated",
            "current": True,
            "results": {
                "min_uz_mm": -6.1,
                "max_uz_mm": 0.1,
                "max_displacement_mm": 6.2,
                "max_von_mises_MPa": 92.0,
                "numerical_status": "satisfactory",
            },
            "data": {"case": {"support": "clamped_perimeter", "thickness_mm": 5.0}},
        },
    ]
    res = compare_mechanical_solutions(
        geom,
        settings,
        thicknesses_mm=[4.0, 5.0],
        panel_index=1,
        revision_id="rev-0002",
        runs=fake_runs,
    )
    rows = {(r["mounting_id"], r["thickness_mm"]): r for r in res["rows"]}
    # two_posts is never falsely linked to a perimeter FEA run
    assert rows[("two_posts", 4.0)]["fea_match"] is None
    assert rows[("two_posts", 5.0)]["fea_match"] is None
    # four_edges 4mm links the stale run and clearly flags stale_reason
    m4 = rows[("four_edges", 4.0)]["fea_match"]
    assert m4["run_id"] == "run-old"
    assert m4["current"] is False
    assert "rev-0001" in m4["stale_reason"]
    assert m4["out_of_plane_mm"] == 12.4
    assert m4["total_displacement_mm"] == 12.5
    # four_edges 5mm links the current run
    m5 = rows[("four_edges", 5.0)]["fea_match"]
    assert m5["run_id"] == "run-current"
    assert m5["current"] is True
    assert m5["stale_reason"] is None


def test_includes_declared_nonstandard_site_mounting():
    geom = _bamboo_like_panel(900.0, 1800.0)
    settings = Settings(panel_width_mm=900.0, panel_height_mm=1800.0, thickness_mm=4.0)
    site = {**default_site(), "supports": "ground_stakes", "embedment_mm": 250.0}
    res = compare_mechanical_solutions(geom, settings, site=site, thicknesses_mm=[4.0])
    ids = [m["id"] for m in res["mountings"]]
    assert "ground_stakes" in ids
    assert any(r["mounting_id"] == "ground_stakes" for r in res["rows"])
