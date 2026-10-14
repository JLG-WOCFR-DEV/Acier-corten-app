"""Real owned snapshots; local review decisions are API fixtures only."""

from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
from pytest import MonkeyPatch
from oxypanel import projects, dossier_choices, dossier_review
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import read_json, write_json

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_dossier_review import prepare, examine_all, expected, selected_report
from test_review_context import root as prepared_root
from test_project_comparison import calculate
import test_project_comparison


def complete_synthetic_result(out, case, geometry, mode):
    """Shape-complete numerical fixture; never a solver or resistance proof."""
    original_result(out, case, geometry, mode)
    files = sorted(out.rglob("run.json")) + sorted(out.rglob("study.json"))
    for path in files:
        value = read_json(path)
        rows = [value["results"]] if "results" in value else [row["results"] for row in value["runs"]]
        for result in rows:
            result.update(
                units="mm,N,MPa,s",
                coordinates="X right, Y up, Z normal",
                numerical_status="satisfactory",
                reaction_force_N=[-x for x in result["applied_force_N"]],
                applied_moment_Nmm=[0, 0, 0],
                reaction_moment_Nmm=[0, 0, 0],
                warnings=["Résultat synthétique de recette ; aucun solveur lancé."],
            )
        write_json(path, value)
    for path in sorted(out.rglob("manifest.json"), key=lambda p: len(p.parts), reverse=True):
        manifest(path.parent)


base = Path(tempfile.mkdtemp(prefix="acier-dossier-checklist-ui-"))
(base / "empty").mkdir()
root = prepared_root.__wrapped__(base / "empty")
states = {"empty": projects.snapshot(root)}
prepare(root)
states["ready"] = projects.snapshot(root)
current = dossier_choices.describe(projects.load(root)[1])
choices = deepcopy(current["choices"])
choices["pieces"][0]["bending_required"] = True
states["foldMissing"] = dossier_choices.save(root, current["etag"], choices)
states["choicesRequest"] = {
    "operation": "save_dossier_choices",
    "path": str(root),
    "expected_choices_sha256": current["etag"],
    "choices": choices,
}
dossier_choices.save(root, states["foldMissing"]["dossier_choices"]["etag"], current["choices"])
review = dossier_review.describe(root)
first = next(row for row in review["items"] if row["requires_examination"])
states["examineRequest"] = {
    "operation": "examine_dossier_item",
    "path": str(root),
    "review_context_sha256": review["context"]["context_sha256"],
    "review_epoch": review["epoch"],
    "journal_id": review["journal_id"],
    "item_id": first["id"],
    "examined": True,
}
states["beforeExam"] = projects.snapshot(root)
with redirect_stdout(io.StringIO()):
    states["examined"] = dispatch(states["examineRequest"])
review = examine_all(root)
states["allExamined"] = projects.snapshot(root)
states["accepted"] = dossier_review.accept(root, *expected(review))
current = dossier_choices.describe(projects.load(root)[1])
changed = deepcopy(current["choices"])
changed["pieces"][0]["bending_required"] = True
states["foreign"] = dossier_choices.save(root, current["etag"], changed)
with MonkeyPatch.context() as patch:
    original_result = test_project_comparison.write_result
    patch.setattr(test_project_comparison, "write_result", complete_synthetic_result)
    report_root = calculate(base / "reports", patch)
    prepare(report_root)
    selected_report(report_root)
    states["reportCurrent"] = projects.snapshot(report_root)
    project = projects.load(report_root)[1]
    project["mechanical"]["loads"]["pressure_MPa"] = 0.002
    projects.configure(report_root, project["settings"], project["mechanical"], project["raster"])
    states["reportOld"] = projects.snapshot(report_root)
Path(__file__).with_suffix(".json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"owned_base": str(base), "states": list(states), "native_ui_tested": False}))
