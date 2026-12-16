"""One-click repair of every cutting finding on the fifteen ChatGPT draws of the hybrid comparison.

Each draw becomes a project with the provisional Oxymax brief of the bench (400 x 400 x 3 mm), as in
``benchmark_reinforcement_search.py``. Every finding the analysis reports is then passed to
``finding_repair.repair_project`` on the unchanged drawing: either a proposal that lifts or reduces it
without adding a finding, or the reason no repair fits. No mechanical calculation and no Docker.

Run from the repository root with PYTHONPATH=src:
    python scripts/benchmark_finding_repair.py --work ~/.cache/constats --out <folder>
"""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from oxypanel import conformance, finding_repair, projects
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError

CAMPAIGN = Path("benchmarks/claustras-oxymax/raster/comparatif-hybride")
MOTIFS = ("bambou", "feuillage", "ramures", "treillis", "vagues")
SPEC = conformance.default_spec()


def project_for(svg, root):
    settings = {
        "panel_width_mm": 400.0,
        "panel_height_mm": 400.0,
        "thickness_mm": 3.0,
        "ligament_alert_mm": SPEC["bridge_mm"],
        "hole_alert_mm": SPEC["hole_mm"],
        "tolerance_mm": SPEC["tolerance_mm"],
    }
    projects.new_project(root, svg, settings)
    write_json(
        root / "cutting-brief.json",
        {
            "schema_version": 1,
            "kind": "CuttingBrief",
            "prompt": f"Banc de correction en un clic : {svg.parent.name}/{svg.stem}",
            "description": "Règles provisoires du banc, non confirmées par Oxymax.",
            "spec": SPEC,
            "source_sha256": file_digest(svg),
        },
    )
    projects.analyze_project(root)
    return root


def findings_of(root):
    project = projects.snapshot(root)
    panel = project["panels"][0]
    return [f for f in panel["findings"] if f["severity"] in ("error", "warning")]


def run_draw(svg, work):
    label = f"{svg.parent.name}-{svg.stem}"
    root = project_for(svg, work / label)
    rows = []
    for finding in findings_of(root):
        if finding["code"] in finding_repair.UNSUPPORTED or finding["code"] == "BRIEF_SETTINGS_CHANGED":
            continue
        started = time.perf_counter()
        row = {"code": finding["code"], "position_mm": finding.get("position_mm")}
        try:
            proposal = finding_repair.repair_project(root, 1, finding["code"], position_mm=finding.get("position_mm"))
        except InputError as exc:
            row.update(result="explained", reason=str(exc))
        else:
            report = proposal["finding_repair"]
            before = Counter(f["code"] for f in proposal["before"]["findings"])
            after = Counter(f["code"] for f in proposal["after"]["findings"])
            row.update(
                result="lifted" if report["lifted"] else "reduced",
                chosen=report["chosen"],
                added_mm2=round(proposal["added_metal_mm2"], 1),
                new_findings=sorted(c for c in after if after[c] > before[c]),
                candidates=len(report["candidates"]),
            )
        row["seconds"] = round(time.perf_counter() - started, 1)
        rows.append(row)
        print(f"[{label}] {row['code']}: {row['result']} ({row['seconds']} s)", flush=True)
    return {"draw": label, "sha256": file_digest(svg), "findings": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, required=True, help="Projects folder (heavy, outside the repository).")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    draws = [run_draw(CAMPAIGN / f"chatgpt-0{n}" / f"{motif}.svg", args.work) for n in (1, 2, 3) for motif in MOTIFS]
    rows = [row for draw in draws for row in draw["findings"]]
    summary = {
        "findings": len(rows),
        "by_result": dict(Counter(row["result"] for row in rows)),
        "by_code": {
            code: dict(Counter(row["result"] for row in rows if row["code"] == code))
            for code in sorted({row["code"] for row in rows})
        },
        "new_findings": sum(1 for row in rows if row.get("new_findings")),
        "median_seconds": sorted(row["seconds"] for row in rows)[len(rows) // 2] if rows else None,
    }
    write_json(args.out / "resultats.json", {"schema_version": 1, "summary": summary, "draws": draws})
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
