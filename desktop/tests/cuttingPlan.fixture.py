"""Backend PDF/plan UI fixture, owned local review decisions only."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared
from test_dossier_review import accepted
from oxypanel import projects, dossier_inputs
from oxypanel.desktop_worker import dispatch

with redirect_stdout(io.StringIO()):
    temporary = Path(tempfile.mkdtemp(prefix="acier-plan-fixture-"))
    root = prepared.__wrapped__(temporary)
    accepted(root)
    before = projects.snapshot(root)
    offer = dispatch({"operation": "inspect_workshop_preparation", "path": str(root)})
    freeze_request = {
        "operation": "freeze_workshop_pieces",
        "path": str(root),
        "expected_revision": offer["revision"],
        "expected_approval_sha256": offer["approval_sha256"],
    }
    snapshot = dispatch(freeze_request)
    ref = snapshot["project"]["frozen_pieces"][0]
    pdf_request = {
        "operation": "export_frozen_plan",
        "directory": str(root / ref["directory"]),
        "expected_manifest_sha256": ref["manifest_sha256"],
        "destination": str(temporary / "plan.pdf"),
    }
    response = dispatch(pdf_request)
    inputs = dossier_inputs.describe(root)
    inputs["inputs"]["quantities"]["values"][0] = 7
    dossier_inputs.save(root, inputs["etag"], inputs["inputs"])
    changed = projects.snapshot(root)
value = {
    "before": before,
    "snapshot": snapshot,
    "offer": offer,
    "freezeRequest": freeze_request,
    "pdfRequest": pdf_request,
    "pdfResponse": response,
    "changed": changed,
}
Path(__file__).with_suffix(".json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
print(
    json.dumps(
        {"fixture_root": str(root), "pdf": response["file"], "native_ui_observed": False, "human_approval": False}
    )
)
