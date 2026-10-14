"""Owned project snapshots for quantity persistence UI checks."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
from oxypanel import projects, dossier_inputs

base = Path(tempfile.mkdtemp(prefix="acier-dossier-ui-"))
source = base / "source.svg"
source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 310"><path d="M0 0H620V310H0Z"/></svg>')
root = base / "project"
projects.new_project(root, source, {"panels": 3, "panel_width_mm": 200, "panel_height_mm": 310, "gap_mm": 10})
projects.analyze_project(root)
states = {"missing": projects.snapshot(root)}
current = dossier_inputs.describe(root)
inputs = deepcopy(current["inputs"])
inputs["quantities"] = {"panel_count": 3, "values": [2, 4, 1], "unit": "piece"}
result = dossier_inputs.save(root, current["etag"], inputs)
states["saved"] = result["project_snapshot"]
states["response"] = result
inputs = deepcopy(result["inputs"])
inputs["quantities"]["values"] = [7, 8, 9]
states["foreign"] = dossier_inputs.save(root, result["etag"], inputs)["project_snapshot"]
inputs = deepcopy(result["inputs"])
inputs["quantities"]["values"] = [5, 5, 5]
current = dossier_inputs.describe(root)
raw = '{ "schema_version": 1, "quantity": 5 }'
states["importResponse"] = dossier_inputs.save(
    root, current["etag"], inputs, {"kind": "quantity", "key": "oxypanel.dossier-quantity:" + str(root), "raw": raw}
)
states["raw"] = raw
Path(__file__).with_suffix(".json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"owned_project": str(root), "states": list(states)}))
