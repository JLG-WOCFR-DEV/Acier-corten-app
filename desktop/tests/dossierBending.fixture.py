"""Owned backend snapshots for project bending and numeric workshop UI."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
from oxypanel import projects, dossier_inputs, workshop_profile
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest

base = Path(tempfile.mkdtemp(prefix="acier-bending-dossier-ui-"))
source = base / "source.svg"
source.write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 310"><path fill-rule="evenodd" d="M0 0H620V310H0Z M30 30H70V70H30Z"/></svg>'
)
root = base / "project"
projects.new_project(root, source, {"panels": 3, "panel_width_mm": 200, "panel_height_mm": 310, "gap_mm": 10})
projects.analyze_project(root)
states = {"empty": projects.snapshot(root), "view": dispatch({"operation": "view_3d", "path": str(root), "panel": 1})}
revision, folder, _ = projects.active(root, projects.load(root)[1])
study = {key: "" for key in dossier_inputs.TEXT_FIELDS}
study.update({key: None for key in dossier_inputs.NUMBER_FIELDS})
study.update(rolling="unknown", method="unknown", limitsApplicable=False, materialCurve=None)
row = {
    "panel": 1,
    "revision_id": revision["id"],
    "geometry_sha256": file_digest(folder / "panel-01.wkt"),
    "dimensions": {"width_mm": 200, "height_mm": 310, "thickness_mm": 3, "unit": "mm"},
    "spec": {"axis": "vertical", "positionMm": 100, "angleDeg": 90, "radiusMm": 6},
    "repeat": False,
    "study": study,
}
row["study"]["grade"] = "S355 recette"
current = dossier_inputs.describe(root)
value = deepcopy(current["inputs"])
value["bending"] = [row]
states["saveResponse"] = dossier_inputs.save(root, current["etag"], value)
states["saved"] = states["saveResponse"]["project_snapshot"]
legacy = deepcopy(study)
legacy.update(grade="S355 local", limitsApplicable=True, minRadiusMm=6, limitSource="Déclaration de recette")
raw = json.dumps({"schema_version": 2, "kind": "BendingStudyDraft", "study": legacy}, ensure_ascii=False)
key = "oxypanel:bending-study:v1:" + json.dumps([revision["id"], 1, 200, 310, 3], separators=(",", ":"))
value = deepcopy(states["saveResponse"]["inputs"])
value["bending"][0]["study"] = dossier_inputs._legacy_bending(raw)
states["migrationResponse"] = dossier_inputs.save(
    root, states["saveResponse"]["etag"], value, {"kind": "bending", "panel": 1, "key": key, "raw": raw}
)
states["raw"] = raw
states["localKey"] = key
current = dossier_inputs.describe(root)
value = deepcopy(current["inputs"])
value["quantities"] = {"panel_count": 3, "values": [9, 9, 9], "unit": "piece"}
states["foreign"] = dossier_inputs.save(root, current["etag"], value)["project_snapshot"]
states["workshopInitial"] = workshop_profile.load(root)
profile = deepcopy(states["workshopInitial"]["profile"])
profile["schema_version"] = 3
for k, r in profile["rules"].items():
    r["measurement"] = None
profile["rules"]["bridges"]["measurement"] = {"unit": "mm", "value": 8}
states["workshopResponse"] = dispatch(
    {
        "operation": "save_workshop_profile",
        "path": str(root),
        "expected": states["workshopInitial"]["etag"],
        "profile": profile,
    }
)
Path(__file__).with_suffix(".json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"owned_project": str(root), "states": list(states)}))
