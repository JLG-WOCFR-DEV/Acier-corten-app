"""Roadmap C3: candidate geometry deduplication, prepared-geometry & per-cutout cache reuse,
and strict parity verification across all 15 benchmark SVGs plus adverse cases.
"""
from pathlib import Path
from shapely.geometry import Polygon, box

from oxypanel import conformance, cutting_workflow as cw, finding_repair, geometry, projects, reinforcement_search as rs
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg

CAMPAIGN = Path("benchmarks/claustras-oxymax/raster/comparatif-hybride")
MOTIFS = ("bambou", "feuillage", "ramures", "treillis", "vagues")
SPEC = conformance.default_spec()


def _canonical_findings(analysis):
    """Exact comparison tuple: code, severity, position, message, evidence and geometry_status."""
    return (
        analysis["geometry_status"],
        [
            (
                f["code"],
                f["severity"],
                f.get("position_mm"),
                f.get("message"),
                f.get("evidence"),
            )
            for f in analysis["findings"]
        ],
        analysis["metrics"]["open_area_percent"],
        analysis["metrics"]["cut_length_mm"],
        analysis["metrics"]["mass_kg"],
    )


def test_c3_cutout_and_mask_reuse_matches_forced_recalculation_on_all_15_svgs(tmp_path):
    """C3 decision test: zero drift on code, severity, position, evidence, metrics across all 15 SVGs."""
    settings = Settings(
        panel_width_mm=400.0,
        panel_height_mm=400.0,
        thickness_mm=3.0,
        ligament_alert_mm=SPEC["bridge_mm"],
        hole_alert_mm=SPEC["hole_mm"],
        tolerance_mm=SPEC["tolerance_mm"],
    )
    checked = 0
    for n in (1, 2, 3):
        for motif in MOTIFS:
            svg = CAMPAIGN / f"chatgpt-0{n}" / f"{motif}.svg"
            if not svg.is_file():
                continue
            geom = read_svg(svg, 400.0, 400.0, SPEC["tolerance_mm"])
            # First run populates per-cutout & mask caches; compare against cold forced recalculation.
            geometry.reset_analysis_cache()
            cold = geometry.analyze(geom, settings, force_recalculate=True)
            warm = geometry.analyze(geom, settings)
            # Re-analyze a second time hitting both cutout and full caches.
            cached = geometry.analyze(geom, settings)
            assert _canonical_findings(warm) == _canonical_findings(cold), f"Drift on {svg}"
            assert _canonical_findings(cached) == _canonical_findings(cold), f"Cached drift on {svg}"
            checked += 1
    assert checked == 15


def test_c3_candidate_dedup_skips_redundant_analysis_while_preserving_exact_winner_and_records(monkeypatch):
    """Adverse case: two steps yielding identical geometry only call analyze() once and keep exact output."""
    settings = Settings(
        panel_width_mm=200.0,
        panel_height_mm=300.0,
        thickness_mm=3.0,
        ligament_alert_mm=10.0,
        hole_alert_mm=3.0,
    )
    # Same dumbbell cutout as test_finding_repair: two 50x50 openings 12 mm apart joined by a 2 mm neck.
    left, right = 87.0, 99.0
    cutout = Polygon(
        [
            (left - 50, 100),
            (left, 100),
            (left, 124),
            (right, 124),
            (right, 100),
            (right + 50, 100),
            (right + 50, 150),
            (right, 150),
            (right, 126),
            (left, 126),
            (left, 150),
            (left - 50, 150),
        ]
    )
    panel = box(0, 0, 200, 300).difference(cutout)

    real_candidates = rs.repair_candidates
    # Duplicate the first candidate to force two identical resulting geometries.
    monkeypatch.setattr(
        rs,
        "repair_candidates",
        lambda *a, **kw: (lambda cs: ([cs[0], cs[0], *cs[1:]] if cs else cs))(real_candidates(*a, **kw)),
    )

    calls = {"count": 0}

    def counting_analyze(geom):
        calls["count"] += 1
        return geometry.analyze(geom, settings, force_recalculate=True)

    res = finding_repair.repair(panel, settings, counting_analyze, "CUTOUT_NECK", position_mm=[93.0, 125.0])
    assert res["report"]["lifted"] is True
    # Deduplication skips the duplicate candidate's analyze() call while keeping both entries in records.
    valid_records = [r for r in res["report"]["candidates"] if r["findings_after"] is not None]
    assert len(valid_records) >= 2
    assert calls["count"] <= len(valid_records)  # strictly fewer than 1 (initial) + len(valid_records)!

    # Different threshold rule on the exact same hole must NOT collide in _cutout_cache!
    geometry.reset_analysis_cache()
    tight = Settings(panel_width_mm=200, panel_height_mm=300, thickness_mm=1.0, hole_alert_mm=6.0)
    loose = Settings(panel_width_mm=200, panel_height_mm=300, thickness_mm=1.0, hole_alert_mm=1.0)
    res_tight = geometry.analyze(panel, tight)
    res_loose = geometry.analyze(panel, loose)
    assert _canonical_findings(res_tight) == _canonical_findings(geometry.analyze(panel, tight, force_recalculate=True))
    assert _canonical_findings(res_loose) == _canonical_findings(geometry.analyze(panel, loose, force_recalculate=True))
    assert "CUTOUT_NECK" in [f["code"] for f in res_tight["findings"]]
    assert "CUTOUT_NECK" not in [f["code"] for f in res_loose["findings"]]


def test_c3_finding_repair_benchmark_parity_matches_uncached_on_every_finding(tmp_path):
    """Verify exact winner, lifted status, findings_after and steps on all findings across the 15 campaign SVGs."""
    tested_findings = 0
    for n in (1, 2, 3):
        for motif in MOTIFS:
            svg_rel = f"chatgpt-0{n}/{motif}.svg"
            svg = CAMPAIGN / svg_rel
            if not svg.is_file():
                continue
            root = tmp_path / svg_rel.replace("/", "-")
            projects.new_project(
                root,
                svg,
                {
                    "panel_width_mm": 400.0,
                    "panel_height_mm": 400.0,
                    "thickness_mm": 3.0,
                    "ligament_alert_mm": SPEC["bridge_mm"],
                    "hole_alert_mm": SPEC["hole_mm"],
                    "tolerance_mm": SPEC["tolerance_mm"],
                },
            )
            write_json(
                root / "cutting-brief.json",
                {
                    "schema_version": 1,
                    "kind": "CuttingBrief",
                    "prompt": "c3 parity",
                    "description": "c3 parity",
                    "spec": SPEC,
                    "source_sha256": file_digest(svg),
                },
            )
            projects.analyze_project(root)
            panel = projects.snapshot(root)["panels"][0]
            prepared = cw.prepare_project_analysis(root)
            geom = read_svg(svg, 400.0, 400.0, SPEC["tolerance_mm"])
            for f in panel["findings"]:
                if f["severity"] not in ("error", "warning") or f["code"] not in finding_repair.TITLES or f["code"] in finding_repair.UNSUPPORTED:
                    continue
                tested_findings += 1
                geometry.reset_analysis_cache()
                try:
                    opt = finding_repair.repair(geom, prepared.settings, prepared.analyze, f["code"], position_mm=f.get("position_mm"))
                    opt_sig = ("ok", opt["report"]["chosen"], opt["report"]["lifted"], opt["report"]["findings_after"], opt["steps"])
                except InputError as exc:
                    opt_sig = ("err", str(exc))

                geometry.reset_analysis_cache()
                try:
                    raw = finding_repair.repair(
                        geom,
                        prepared.settings,
                        lambda g: prepared.analyze(g, force_recalculate=True),
                        f["code"],
                        position_mm=f.get("position_mm"),
                    )
                    raw_sig = ("ok", raw["report"]["chosen"], raw["report"]["lifted"], raw["report"]["findings_after"], raw["steps"])
                except InputError as exc:
                    raw_sig = ("err", str(exc))

                assert opt_sig == raw_sig, f"Parity mismatch on {svg_rel} {f['code']}: {opt_sig} != {raw_sig}"
    assert tested_findings >= 5
