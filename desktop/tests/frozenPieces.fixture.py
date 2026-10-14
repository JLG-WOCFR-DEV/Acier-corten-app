"""Real preparation/freeze snapshots; owned fixtures only, no human approval."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared
from test_dossier_review import accepted
from oxypanel.desktop_worker import dispatch
from oxypanel import frozen_pieces, dossier_inputs, projects

with redirect_stdout(io.StringIO()):
    temporary = Path(tempfile.mkdtemp(prefix="acier-frozen-fixture-"))
    root = prepared.__wrapped__(temporary)
    blocked = dispatch({"operation": "inspect_workshop_preparation", "path": str(root)})
    accepted(root)
    ready = dispatch({"operation": "inspect_workshop_preparation", "path": str(root)})
    request = {
        "operation": "freeze_workshop_pieces",
        "path": str(root),
        "expected_revision": ready["revision"],
        "expected_approval_sha256": ready["approval_sha256"],
    }
    snapshot = dispatch(request)
    reference = snapshot["project"]["frozen_pieces"][0]
    inspection = dispatch({"operation": "inspect_frozen_pieces", "directory": str(root / reference["directory"])})
    quantities = dossier_inputs.describe(root)
    quantities["inputs"]["quantities"]["values"][0] = 5
    dossier_inputs.save(root, quantities["etag"], quantities["inputs"])
    changed = projects.snapshot(root)
    historical = frozen_pieces.inspect(root / reference["directory"])
value = {
    "blocked": blocked,
    "ready": ready,
    "request": request,
    "snapshot": snapshot,
    "inspection": inspection,
    "changed": changed,
    "historical": historical,
}
Path(__file__).with_suffix(".json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"fixture_root": str(root), "native_ui_observed": False, "human_approval": False}))
