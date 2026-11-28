"""Time strict import, net mass and laser checks on the pilot and a dense fixture."""

import argparse
from datetime import datetime, timezone
from dataclasses import replace
from pathlib import Path
import shapely
import json
import math
import platform
import resource
from statistics import median
import subprocess
from time import perf_counter

from oxypanel.geometry import analyze
from oxypanel.model import Settings
from oxypanel.svg import read_svg


def timings(source, settings):
    start = perf_counter()
    metal = read_svg(source, settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
    imported = perf_counter()
    mass = metal.area * settings.thickness_mm * settings.density_kg_m3 * 1e-9
    weighed = perf_counter()
    result = analyze(metal, settings)
    assert math.isclose(result["metrics"]["mass_kg"], mass)
    return {"import_s": imported - start, "mass_s": weighed - imported, "analysis_s": perf_counter() - weighed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    pilot = root / "benchmarks/claustras-oxymax"
    sources = [
        (p, Settings(panel_width_mm=400, panel_height_mm=400, thickness_mm=3, ligament_alert_mm=8))
        for p in sorted(pilot.glob("feuille-*.svg"))
    ]
    from oxypanel.motif_catalog import SOURCES, read_catalog

    dense = max(
        (e for e in read_catalog()["entries"] if e["source"].endswith(".svg") and e["panels"] == 1),
        key=lambda e: (SOURCES / e["source"]).stat().st_size,
    )
    sources.append(
        (
            SOURCES / dense["source"],
            Settings(panel_width_mm=dense["panelWidthMm"], panel_height_mm=dense["panelHeightMm"]),
        )
    )
    report = {
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "machine": platform.platform(),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "scope": "Processus Python local. Le premier passage peut bénéficier du cache disque du système.",
        "cases": {},
    }
    from oxypanel import geometry
    from oxypanel.mechanical_case import file_digest

    report.update(
        working_tree="modified" if subprocess.check_output(["git", "status", "--porcelain"], cwd=root) else "clean",
        python=platform.python_version(),
        shapely=shapely.__version__,
        geos=shapely.geos_version_string,
        geometry_module_sha256=file_digest(Path(geometry.__file__)),
    )
    for path, settings in sources:
        first = timings(path, settings)
        measured = {}
        for scenario in ("cold_analysis", "identical_cached", "changed_thickness"):
            samples = []
            for i in range(20):
                if scenario == "cold_analysis":
                    with geometry._analyses_lock:
                        geometry._analyses.clear()
                effective = (
                    replace(settings, thickness_mm=settings.thickness_mm + (i + 1) / 100)
                    if scenario == "changed_thickness"
                    else settings
                )
                samples.append(timings(path, effective))
            measured[scenario] = {
                "samples": samples,
                "summary": {
                    k: {"p50": median(row[k] for row in samples), "p95": sorted(row[k] for row in samples)[18]}
                    for k in first
                },
            }
        report["cases"][path.name] = {"source_sha256": file_digest(path), "first": first, **measured}
    report["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
