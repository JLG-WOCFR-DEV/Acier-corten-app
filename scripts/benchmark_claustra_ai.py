"""Compare local design attempts on the pilot briefs and retain nominal DXF round trips."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import monotonic

from oxypanel.dxf import compare, read_dxf, write_dxf
from oxypanel.local_generation import generate
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.svg import read_svg

BRIEFS = {
    "feuillage": "Une feuille large reliée au cadre.",
    "bambou": "Trois tiges de bambou verticales.",
    "vagues": "Trois vagues horizontales continues.",
    "treillis": "Un réseau de losanges reliés aux quatre côtés.",
    "ramures": "Un tronc se divisant en branches.",
    "galets": "Des galets arrondis irréguliers.",
    "ajours": "Des ajours décalés en diagonale.",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--draws", type=int, default=3)
    args = parser.parse_args()
    args.destination.mkdir(exist_ok=False)
    spec = dict(
        width_mm=400,
        height_mm=400,
        thickness_mm=3,
        bridge_mm=8,
        hole_mm=3,
        border_mm=20,
        tolerance_mm=0.15,
        process="laser",
        supplier="Oxymax à confirmer",
        material="Acier autopatinable provisoire",
    )
    report = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "target_pct": 30,
        "tolerance_points": 5,
        "spec": spec,
        "cost_external": 0,
        "trials": [],
    }
    for repetition in range(args.draws):
        for name, brief in BRIEFS.items():
            start = monotonic()
            response = generate(brief, spec, None, 30, 5)
            trial = {
                "brief": name,
                "text": brief,
                "draw": repetition + 1,
                "holdout": name in ("galets", "ajours"),
                "failure": response["failure"],
                "candidates": [],
            }
            with TemporaryDirectory() as tmp:
                for row in response["candidates"]:
                    checked = row["check"]
                    candidate = {k: row[k] for k in ("variant", "attempt", "model", "seconds")}
                    candidate.update(
                        raw=row["raw"], model_output=row.get("model_output"), reason=row["reason"], dxf_checked=False
                    )
                    if checked and checked["geometry_status"] != "rejected":
                        svg = Path(tmp) / "plate.svg"
                        svg.write_text(row["raw"])
                        geometry = read_svg(svg, 400, 400, 0.15)
                        dxf = Path(tmp) / "plate.dxf"
                        write_dxf(dxf, geometry, 400, arc_tolerance_mm=0.15 / 4)
                        opacity = 100 - checked["metrics"]["open_area_percent"]
                        candidate.update(
                            dxf_checked=compare(geometry, read_dxf(dxf, 400), 0.15)["passed"],
                            svg_sha256=file_digest(svg),
                            dxf_sha256=file_digest(dxf),
                            occultation_pct=opacity,
                            target_met=abs(opacity - 30) <= 5,
                            mass_kg=checked["metrics"]["mass_kg"],
                            findings=[f["code"] for f in checked["findings"]],
                        )
                    trial["candidates"].append(candidate)
            trial["total_seconds"] = monotonic() - start
            report["trials"].append(trial)
            write_json(args.destination / "trials.json", report)


if __name__ == "__main__":
    main()
