"""Owned real identity/action snapshots; decisions authored by API for UI fixtures."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
from oxypanel import projects, review_actions
from oxypanel.desktop_worker import dispatch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared_root
from test_review_people import accepted, request

base = Path(tempfile.mkdtemp(prefix="acier-review-people-ui-"))
root = prepared_root.__wrapped__(base)
states = {"unnamed": projects.snapshot(root)}
states["nameRequest"] = {
    "operation": "update_review_people",
    "path": str(root),
    "expected_identity_sha256": states["unnamed"]["review_people"]["etag"],
    "change": {"action": "create", "name": "Alice"},
}
with redirect_stdout(io.StringIO()):
    states["named"] = dispatch(states["nameRequest"])
    states["awaiting"] = accepted(root, policy=True)
    states["awaitingHistory"] = review_actions.inspect_history(root, "dossier")
    person = states["awaiting"]["review_people"]["value"]["active_id"]
    states["renameRequest"] = {
        "operation": "update_review_people",
        "path": str(root),
        "expected_identity_sha256": states["awaiting"]["review_people"]["etag"],
        "change": {"action": "rename", "id": person, "name": "Alicia"},
    }
    states["renamed"] = dispatch(states["renameRequest"])
    states["createReviewerRequest"] = {
        "operation": "update_review_people",
        "path": str(root),
        "expected_identity_sha256": states["renamed"]["review_people"]["etag"],
        "change": {"action": "create", "name": "Bob"},
    }
    states["reviewer"] = dispatch(states["createReviewerRequest"])
    states["secondRequest"] = request(states["reviewer"])
    states["reread"] = dispatch(states["secondRequest"])
    states["rereadHistory"] = review_actions.inspect_history(root, "dossier")
    states["revokeRequest"] = request(states["reread"], "revoke_review")
    states["revoked"] = dispatch(states["revokeRequest"])
    states["revokedHistory"] = review_actions.inspect_history(root, "dossier")
    states["cuttingRevokeRequest"] = request(states["revoked"], "revoke_review", "cutting")
    states["cuttingRevoked"] = dispatch(states["cuttingRevokeRequest"])
    states["cuttingHistory"] = review_actions.inspect_history(root, "cutting")
    long_person = states["cuttingRevoked"]["review_people"]["value"]["active_id"]
    states["longName"] = dispatch(
        {
            "operation": "update_review_people",
            "path": str(root),
            "expected_identity_sha256": states["cuttingRevoked"]["review_people"]["etag"],
            "change": {"action": "rename", "id": long_person, "name": "N" * 120},
        }
    )
Path(__file__).with_suffix(".json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"owned_project": str(root), "states": list(states), "approval_ui_clicked": False}))
