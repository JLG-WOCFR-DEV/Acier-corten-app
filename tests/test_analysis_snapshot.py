"""Frozen analysis results: findings and flatness metrics must not move when the analysis gets faster.

The snapshot covers the whole motif catalogue (privacy trials included), the workshop demonstration
and a few hand-made shapes from the other tests. Regenerate it only for an intended change of the
results, never for a speed-up: `PYTHONPATH=src .venv/bin/python tests/test_analysis_snapshot.py`.
"""

import json
import math
import random
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from oxypanel.geometry import analysis_rules, analyze, split_panels
from oxypanel.motif_catalog import SOURCES, entry_site, read_catalog
from oxypanel.model import Settings
from oxypanel.svg import read_svg

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests/fixtures/analysis-snapshot.json"
PLATE = box(0, 0, 900, 1800)
WINDOW = box(200, 200, 700, 1000)
DEMO = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
# Floats are compared, not rounded: a value next to a rounding boundary would flip either way.
REL, ABS = 1e-7, 1e-6


def _catalog(entry):
    # Reference thickness and mounting: a stake panel is judged planted, at its 5 mm.
    settings = Settings(panels=entry["panels"], panel_width_mm=entry["panelWidthMm"],
                        panel_height_mm=entry["panelHeightMm"],
                        thickness_mm=(entry.get("reference") or {}).get("thicknessMm", 3))
    geometry = read_svg(SOURCES / entry["source"], settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
    site = entry_site(entry)
    rules = analysis_rules(settings, site=site) if site else None
    return [(piece, settings, rules) for piece in split_panels(geometry, settings)]


def _demo(settings=DEMO):
    geometry = read_svg(ROOT / "examples/demo-atelier-feuilles.svg", settings.width_mm, settings.panel_height_mm,
                        settings.tolerance_mm)
    return [(geometry, settings, None)]


def _alternate_comb():
    frame = PLATE.difference(box(40, 40, 860, 1760))
    teeth = [box(x, 40, x + 30, 900) for x in range(60, 840, 40)]
    teeth += [box(x + 20, 940, x + 50, 1760) for x in range(60, 820, 40)]
    return unary_union([frame, *teeth])


def _grid(jitter=0.0, seed=1):
    rng = random.Random(seed)
    holes = [Point(15 + i * 15.2 + rng.uniform(-jitter, jitter), 15 + j * 15.2 + rng.uniform(-jitter, jitter))
             .buffer(5 - rng.uniform(0, 3) * bool(jitter)) for i in range(57) for j in range(117)]
    return PLATE.difference(unary_union(holes))


def _thick():
    # Plasma at 10 mm: a 20 mm bridge rule, so a 10 mm opening radius.
    settings = Settings(thickness_mm=10)
    return [(_alternate_comb(), settings, analysis_rules(settings))]


SHAPES = {
    "alternate-comb": lambda: _alternate_comb(),
    "tongue-12x400": lambda: PLATE.difference(box(100, 100, 800, 1700)).union(box(444, 100, 456, 500)),
    "tongue-20x600": lambda: PLATE.difference(box(100, 100, 800, 1700)).union(box(440, 100, 460, 700)),
    "finger": lambda: PLATE.difference(WINDOW).union(box(449, 200, 451, 500)),
    "metal-spike": lambda: PLATE.difference(WINDOW).union(Polygon([(440, 200), (460, 200), (450, 600)])),
    "thin-bridge": lambda: unary_union([box(0, 0, 900, 890), box(0, 910, 900, 1800), box(440, 885, 443, 915)]),
    "hourglass": lambda: PLATE.difference(Polygon([(400, 800), (440, 800), (420.5, 840), (440, 880), (400, 880),
                                                   (419.5, 840)])),
    "bridges": lambda: PLATE.difference(unary_union([box(100 + 21 * k, 100, 112 + 21 * k, 200) for k in range(20)])),
    "grid-6669": lambda: _grid(),
    "grid-jittered": lambda: _grid(jitter=2),
}


def cases():
    out = {f"catalog/{entry['id']}": (lambda entry=entry: _catalog(entry))
           for entry in read_catalog()["entries"] if entry["source"].endswith(".svg")}
    out["demo"] = _demo
    out["demo-6mm"] = lambda: _demo(Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=6))
    out["comb-10mm"] = _thick
    out.update({f"shape/{name}": (lambda make=make: [(make(), Settings(), None)]) for name, make in SHAPES.items()})
    return out


def summary(report):
    """What a person reads: status, findings with their evidence, metrics and the verdict lines."""
    verdict = report["verdict"]
    return {"geometry_status": report["geometry_status"], "findings": report["findings"],
            "metrics": report["metrics"],
            "verdict": {"status": verdict["status"], "label": verdict["label"],
                        "criteria": [{key: line.get(key) for key in ("criterion", "status", "source", "codes")}
                                     for line in verdict["criteria"]]}}


def run(name):
    return [summary(analyze(geometry, settings, rules)) for geometry, settings, rules in cases()[name]()]


def same(actual, expected, path="$"):
    """Exact structure and text; floats within REL/ABS."""
    if isinstance(expected, float) or isinstance(actual, float):
        assert isinstance(actual, (int, float)) and isinstance(expected, (int, float)), path
        assert math.isclose(actual, expected, rel_tol=REL, abs_tol=ABS), f"{path}: {actual!r} != {expected!r}"
    elif isinstance(expected, dict):
        assert isinstance(actual, dict) and sorted(actual) == sorted(expected), (path, sorted(actual), sorted(expected))
        for key in expected:
            same(actual[key], expected[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected), (path, len(actual), len(expected))
        for k, (a, e) in enumerate(zip(actual, expected)):
            same(a, e, f"{path}[{k}]")
    else:
        assert actual == expected, f"{path}: {actual!r} != {expected!r}"


@pytest.fixture(scope="module")
def frozen():
    return json.loads(SNAPSHOT.read_text())


def test_the_snapshot_covers_every_case(frozen):
    assert sorted(frozen) == sorted(cases())


def tied_positions(actual, expected):
    """Accept another tightest member of a uniform CLOSE_CUTS zone.

    A zone finding reports the position of its tightest gap. When every gap of the zone is equal
    within ABS (max_gap_mm - min_gap_mm <= ABS, e.g. the 13164 gaps of grid-6669, all 5.2 mm to
    within 4e-13 mm and 627 of them bit-identical), the choice of one member is a floating-point
    tie-break that differs between platforms' GEOS/libm builds (the zone is the same on Linux x86
    and macOS arm64). There only membership of the zone is required; any other difference in the
    finding still fails in `same`."""
    for report, frozen_report in zip(actual, expected):
        for finding, frozen_finding in zip(report.get("findings", []), frozen_report.get("findings", [])):
            evidence = frozen_finding.get("evidence", {})
            if (finding.get("code") == frozen_finding.get("code") == "CLOSE_CUTS" and evidence.get("count", 1) > 1
                    and evidence["max_gap_mm"] - evidence["min_gap_mm"] <= ABS
                    and finding.get("position_mm") != frozen_finding.get("position_mm")):
                x0, y0, x1, y1 = frozen_finding["cluster_bounds_mm"]
                x, y = finding["position_mm"]
                assert x0 - ABS <= x <= x1 + ABS and y0 - ABS <= y <= y1 + ABS, (finding["position_mm"], x0, y0, x1, y1)
                finding["position_mm"] = frozen_finding["position_mm"]
    return actual


@pytest.mark.parametrize("name", sorted(cases()))
def test_analysis_results_are_unchanged(frozen, name):
    # JSON round trip: tuples become lists, as in the frozen file.
    same(tied_positions(json.loads(json.dumps(run(name))), frozen[name]), frozen[name])


def _write(results):
    SNAPSHOT.write_text(json.dumps(results, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    # Starts afresh; `--resume` keeps the cases already written by an interrupted run.
    import sys
    from concurrent.futures import ProcessPoolExecutor, as_completed
    results = json.loads(SNAPSHOT.read_text()) if "--resume" in sys.argv and SNAPSHOT.exists() else {}
    with ProcessPoolExecutor(6) as pool:
        pending = {pool.submit(run, name): name for name in sorted(cases()) if name not in results}
        for done in as_completed(pending):
            results[pending[done]] = json.loads(json.dumps(done.result()))
            _write(dict(sorted(results.items())))
            print(pending[done], flush=True)
