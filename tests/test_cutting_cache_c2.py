"""Roadmap C2: prepared immutable project analysis, 16-entry LRU cache stats,
single-input invalidation across all 8 inputs and strict cross-project isolation.
"""
import copy
from shapely import wkt

from oxypanel import cutting_workflow as cw, finding_repair, geometry, projects, workshop_profile
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import Settings


def _make_project(tmp_path, name, *, neck_mm=4.0):
    svg = tmp_path / f"{name}.svg"
    half = neck_mm / 2.0
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="200mm" viewBox="0 0 200 200">'
        f'<path fill-rule="evenodd" d="M0 0H200V200H0Z M20 20H180V{100 - half:g}H20Z M20 {100 + half:g}H180V180H20Z"/>'
        "</svg>",
        encoding="utf-8",
    )
    root = tmp_path / name
    projects.new_project(
        root,
        svg,
        {
            "panel_width_mm": 200.0,
            "panel_height_mm": 200.0,
            "thickness_mm": 3.0,
            "ligament_alert_mm": 8.0,
            "hole_alert_mm": 3.0,
            "tolerance_mm": 0.15,
        },
    )
    write_json(
        root / "cutting-brief.json",
        {
            "schema_version": 1,
            "kind": "CuttingBrief",
            "prompt": "Claustra test C2",
            "description": "Test C2",
            "spec": {
                "width_mm": 200.0,
                "height_mm": 200.0,
                "thickness_mm": 3.0,
                "bridge_mm": 8.0,
                "hole_mm": 3.0,
                "border_mm": 18.0,
                "tolerance_mm": 0.15,
                "process": "laser",
                "material": "Acier Corten A",
                "supplier": "Oxymax",
                "stock_reference": "CORTEN-A-3-1250x2500",
            },
            "image_mask": {
                "target_percent": 45.0,
                "tolerance_points": 10.0,
                "placement": {"scale_mm_per_px": [0.25, 0.25]},
            },
            "source_sha256": file_digest(svg),
        },
    )
    projects.analyze_project(root)
    return root


def _panel_geom(root):
    _, project = projects.load(root)
    _, folder, _ = projects.active(root, project)
    return wkt.loads((folder / "panel-01.wkt").read_text())


def test_single_input_mutations_invalidate_cache_and_match_forced_recalculation(tmp_path):
    """C2 decision test: mutate one input at a time (source, thickness, site, profile,
    material, stock_reference, raster scale, brief) and verify exact parity with forced recalculation."""
    geometry.reset_analysis_cache()
    root = _make_project(tmp_path, "proj-c2")
    geom = _panel_geom(root)

    base_ctx = cw.prepare_project_analysis(root)
    base_res = base_ctx.analyze(geom)
    assert base_res == base_ctx.analyze(geom, force_recalculate=True)
    # Second call on the same prepared context hits the 16-entry cache.
    hit_res = base_ctx.analyze(geom)
    assert hit_res == base_res
    assert base_ctx.stats()["hits"] == 1
    assert base_ctx.stats()["misses"] == 1
    assert base_ctx.stats()["distinct_keys"] == 1

    seen_context_keys = {base_ctx.context_key}

    def verify_mutation(label, mutate_fn):
        before_misses = geometry.analysis_cache_stats()["misses"]
        mutate_fn()
        ctx = cw.prepare_project_analysis(root)
        assert ctx.context_key not in seen_context_keys, f"{label} did not change context_key"
        seen_context_keys.add(ctx.context_key)
        cached_val = ctx.analyze(geom)
        forced_val = ctx.analyze(geom, force_recalculate=True)
        assert cached_val == forced_val, f"{label}: cached result diverged from forced recalculation"
        assert geometry.analysis_cache_stats()["misses"] == before_misses + 1, f"{label}: expected fresh cache miss"

    # 1. Thickness
    def mut_thickness():
        _, p = projects.load(root)
        p["settings"]["thickness_mm"] = 5.0
        projects.save(root, p)

    verify_mutation("thickness", mut_thickness)

    # 2. Site
    def mut_site():
        from oxypanel.site_conditions import default_site

        _, p = projects.load(root)
        p["site"] = {**default_site(), "wind_pressure_kN_m2": 1.15}
        projects.save(root, p)

    verify_mutation("site", mut_site)

    # 3. Workshop profile
    def mut_profile():
        loaded = workshop_profile.load(root)
        prof = copy.deepcopy(loaded["profile"])
        prof["rules"]["bridges"]["value"] = "11 mm"
        workshop_profile.save(root, loaded["etag"], prof)

    verify_mutation("profile", mut_profile)

    # 4. Material
    def mut_material():
        _, p = projects.load(root)
        p["mechanical"]["material"]["E_MPa"] = 195000.0
        projects.save(root, p)

    verify_mutation("material", mut_material)

    # 5. Stock reference in brief
    def mut_stock_ref():
        brief = cw.load_project_brief(root)
        brief["spec"]["stock_reference"] = "CORTEN-A-5-1500x3000"
        write_json(root / "cutting-brief.json", brief)

    verify_mutation("stock_reference", mut_stock_ref)

    # 6. Raster scale (image_mask placement + project raster settings)
    def mut_raster_scale():
        _, p = projects.load(root)
        p["raster"]["threshold"] = 140
        projects.save(root, p)
        brief = cw.load_project_brief(root)
        brief["image_mask"]["placement"]["scale_mm_per_px"] = [0.6, 0.6]
        write_json(root / "cutting-brief.json", brief)

    verify_mutation("raster_scale", mut_raster_scale)

    # 7. Brief border / protected_zones
    def mut_brief():
        brief = cw.load_project_brief(root)
        brief["spec"]["border_mm"] = 22.0
        write_json(root / "cutting-brief.json", brief)

    verify_mutation("brief", mut_brief)

    # 8. Source (new SVG file with matching sha256)
    def mut_source():
        _, p = projects.load(root)
        new_src = root / "sources" / "source-v2.svg"
        new_src.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="200mm" viewBox="0 0 200 200">'
            '<path fill-rule="evenodd" d="M0 0H200V200H0Z M24 24H176V96H24Z M24 104H176V176H24Z"/></svg>',
            encoding="utf-8",
        )
        p["source"]["path"] = "sources/source-v2.svg"
        p["source"]["sha256"] = file_digest(new_src)
        projects.save(root, p)

    verify_mutation("source", mut_source)


def test_no_cache_entry_is_borrowed_across_projects_and_capacity_is_bounded(tmp_path):
    """C2 decision test: identical geometry & settings in two separate projects never share cache entries."""
    proj_a = _make_project(tmp_path, "proj-a")
    proj_b = _make_project(tmp_path, "proj-b")
    geom = _panel_geom(proj_a)
    geometry.reset_analysis_cache()

    ctx_a = cw.prepare_project_analysis(proj_a)
    ctx_b = cw.prepare_project_analysis(proj_b)
    assert ctx_a.context_key != ctx_b.context_key

    res_a = ctx_a.analyze(geom)
    stats_after_a = geometry.analysis_cache_stats()
    assert stats_after_a["misses"] == 1 and stats_after_a["hits"] == 0

    # Analyzing the identical geometry in proj_b must NOT borrow proj_a's cache entry.
    res_b = ctx_b.analyze(geom)
    stats_after_b = geometry.analysis_cache_stats()
    assert stats_after_b["misses"] == 2 and stats_after_b["hits"] == 0
    assert stats_after_b["distinct_keys"] == 2
    assert res_a == res_b

    # Re-analyzing inside proj_a hits proj_a's own cached entry.
    assert ctx_a.analyze(geom) == res_a
    assert geometry.analysis_cache_stats()["hits"] == 1

    # Verify LRU capacity stays bounded at CACHE_SIZE (16) even after 20 distinct keys.
    for idx in range(20):
        s = Settings(panel_width_mm=200.0, panel_height_mm=200.0, thickness_mm=2.0 + idx * 0.25)
        geometry.analyze(geom, s, scope=f"cap-test-{idx}")
    stats_end = geometry.analysis_cache_stats()
    assert stats_end["entries"] == geometry.CACHE_SIZE == 16
    assert stats_end["distinct_keys"] >= 22


def test_finding_repair_prepares_project_rules_once_per_search(tmp_path, monkeypatch):
    """C2: multi-candidate repair loads workshop profile once under the locked revision, not per candidate."""
    root = _make_project(tmp_path, "proj-repair", neck_mm=4.0)
    geometry.reset_analysis_cache()
    # Pick an actual repairable finding present on the panel (e.g. CLOSE_CUTS).
    initial_codes = [f["code"] for f in cw.prepare_project_analysis(root).analyze(_panel_geom(root))["findings"]]
    target_code = next(c for c in initial_codes if c in finding_repair.TITLES)
    geometry.reset_analysis_cache()

    calls = {"workshop_load": 0}
    real_load = workshop_profile.load

    def counting_load(path):
        calls["workshop_load"] += 1
        return real_load(path)

    monkeypatch.setattr(workshop_profile, "load", counting_load)
    prop = finding_repair.repair_project(root, 1, target_code)
    assert prop["operation"] == "reinforcement_set"
    # 1 call during prepare_project_analysis in repair_project + 1 call in corrections._propose = 2 total
    # (previously 15–30+ calls, once for every evaluated candidate!).
    assert calls["workshop_load"] <= 2
    stats = geometry.analysis_cache_stats()
    assert stats["misses"] >= 2
    assert stats["hits"] >= 1
