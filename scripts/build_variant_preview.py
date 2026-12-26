"""Build a read-only browser fixture from an existing, verified thickness batch. No solves."""

import argparse
from itertools import permutations
import json
from pathlib import Path
from oxypanel import projects
from oxypanel.variant_study import compare_summary, variant_view

parser = argparse.ArgumentParser()
parser.add_argument("--project", required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args()
snapshot = projects.snapshot(args.project)
comparisons = []
views = {}
for study in snapshot["variant_studies"]:
    indices = [
        row["index"] for row in study["variants"] if row["status"] == "completed" and not row.get("missing_reason")
    ]
    for index in indices:
        views[f"{study['id']}:{index}"] = variant_view(args.project, study["id"], index)
    for a, b in permutations(indices, 2):
        comparisons.append(compare_summary(study, a, b))
# Fixture is a read-only rendering input; omit local locations and source bytes.
snapshot["path"] = "Démonstration — lot d’épaisseurs préalablement calculé, lecture seule"
snapshot["project"]["name"] = "Comparaison d’épaisseurs — panneau ajouré"
for row in snapshot["runs"]:
    row["report_path"] = ""
for row in snapshot["panels"]:
    row["report_path"] = ""
snapshot["preview_variant_comparisons"] = comparisons
snapshot["preview_variant_views"] = views
Path(args.out).write_text(json.dumps(snapshot, ensure_ascii=False, allow_nan=False))
print(
    json.dumps(
        {
            "studies": len(snapshot["variant_studies"]),
            "views": len(views),
            "pairs": len(comparisons),
            "new_solver_runs": 0,
        }
    )
)
