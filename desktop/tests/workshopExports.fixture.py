"""Real persisted export states from owned local API fixtures; no human agreement."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared_root
from test_workshop_exports import preparation
from oxypanel import projects
from oxypanel.desktop_worker import dispatch

with redirect_stdout(io.StringIO()):
    temporary = Path(tempfile.mkdtemp(prefix="acier-export-fixture-"))
    root = prepared_root.__wrapped__(temporary)
    prepare_request = preparation(root)
    prepared = dispatch(prepare_request)
    row = prepared["workshop_exports"]["entries"][0]
    publish_request = {
        "operation": "publish_workshop_export",
        "path": str(root),
        "export_id": row["id"],
        "expected_record_sha256": row["record_sha256"],
        "destination": str(temporary / "published.zip"),
    }
    published = dispatch(publish_request)
    second = dispatch(prepare_request)
    extra = second["workshop_exports"]["entries"][-1]
    cancel_request = {
        "operation": "cancel_workshop_export",
        "path": str(root),
        "export_id": extra["id"],
        "expected_record_sha256": extra["record_sha256"],
    }
    cancelled = dispatch(cancel_request)
    inspect_request = {"operation": "inspect_workshop_exports", "path": str(root)}
    inspection = dispatch(inspect_request)
    projects.save(root, projects.load(root)[1], force_revoke=True)
    stale = projects.snapshot(root)
value = {
    "prepareRequest": prepare_request,
    "prepared": prepared,
    "publishRequest": publish_request,
    "published": published,
    "cancelRequest": cancel_request,
    "cancelled": cancelled,
    "inspectRequest": inspect_request,
    "inspection": inspection,
    "stale": stale,
}
Path(__file__).with_suffix(".json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"fixture_root": str(root), "native_ui_observed": False, "human_approval": False}))
