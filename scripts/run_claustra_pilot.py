"""Replay the native pilot with immutable per-case outputs in a fresh directory."""

import argparse
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
import platform
import subprocess

from oxypanel import projects
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import Loads, MeshSettings, file_digest, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--local-mm", type=float)
    parser.add_argument("--refine-distance-mm", type=float, default=20)
    parser.add_argument("--poses", choices=("both", "upright", "horizontal"), default="both")
    args = parser.parse_args()
    pilot = Path(__file__).resolve().parents[1] / "benchmarks/claustras-oxymax"
    work = args.destination.resolve()
    work.mkdir(exist_ok=False)
    report = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "machine": platform.platform(),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=pilot, text=True).strip(),
        "working_tree": "modified" if subprocess.check_output(["git","status","--porcelain"],cwd=pilot) else "clean",
        "poses": args.poses,
        "local_mm": args.local_mm,
        "refine_distance_mm": args.refine_distance_mm,
        "results": [],
    }
    for svg in sorted(pilot.glob("feuille-*.svg")):
        root = work / svg.stem
        projects.new_project(root, svg, {"panel_width_mm": 400, "panel_height_mm": 400, "thickness_mm": 3})
        projects.analyze_project(root)
        for pose, support, g in (
            ("horizontal", "simply_supported_perimeter", (0, 0, -9.80665)),
            ("upright", "clamped_bottom", (0, -9.80665, 0)),
        ):
            if args.poses not in ("both", pose):
                continue
            case = replace(
                projects.build_case(root, 1)["case"],
                support=support,
                loads=Loads(0, g),
                mesh=MeshSettings(
                    size_mm=6,
                    local_size_mm=args.local_mm,
                    refine_distance_mm=args.refine_distance_mm,
                    size_source_policy="background_field" if args.local_mm else "legacy",
                ),
            )
            folder = work / f"{svg.stem}-{pose}"
            casefile = folder.with_suffix(".json")
            write_json(casefile, case.to_dict())
            run = run_case(casefile, "calculix", folder)
            report["results"].append(
                {
                    "piece": svg.name,
                    "svg_sha256": file_digest(svg),
                    "pose": pose,
                    "run_sha256": file_digest(folder / "run.json"),
                    "manifest_sha256": file_digest(folder / "manifest.json"),
                    **{
                        k: run.get(k)
                        for k in ("execution_status", "numerical_status", "results", "timings", "mesh", "reason")
                    },
                }
            )
            write_json(work / "summary.json", report)


if __name__ == "__main__":
    main()
