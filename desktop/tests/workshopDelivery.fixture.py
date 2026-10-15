"""Real dispatcher states for the simplified UI, from disposable API decisions."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared_root
from test_dossier_review import accepted
from oxypanel import projects, dossier_inputs
from oxypanel.desktop_worker import dispatch

with redirect_stdout(io.StringIO()):
    temporary = Path(tempfile.mkdtemp(prefix="acier-delivery-fixture-"))
    root = prepared_root.__wrapped__(temporary)
    accepted(root)
    before = projects.snapshot(root)
    offer = dispatch({"operation": "inspect_workshop_preparation", "path": str(root)})
    freeze_request = {
        "operation": "freeze_workshop_pieces",
        "path": str(root),
        "expected_revision": offer["revision"],
        "expected_approval_sha256": offer["approval_sha256"],
    }
    frozen = dispatch(freeze_request)
    ref = frozen["project"]["frozen_pieces"][-1]
    prepare_request = {
        "operation": "prepare_workshop_export",
        "path": str(root),
        "frozen_id": ref["id"],
        "expected_manifest_sha256": ref["manifest_sha256"],
    }
    prepared = dispatch(prepare_request)
    row = prepared["workshop_exports"]["entries"][-1]
    publish_request = {
        "operation": "publish_workshop_export",
        "path": str(root),
        "export_id": row["id"],
        "expected_record_sha256": row["record_sha256"],
        "destination": str(temporary / "download.zip"),
    }
    published = dispatch(publish_request)
    row = published["workshop_exports"]["entries"][-1]
    summary_request = {
        "operation": "workshop_delivery_summary",
        "path": str(root),
        "export_id": row["id"],
        "expected_archive_sha256": row["archive_sha256"],
    }
    summary = dispatch(summary_request)
    declare_request = {
        "operation": "declare_workshop_sent",
        "path": str(root),
        "export_id": row["id"],
        "expected_record_sha256": row["record_sha256"],
        "expected_archive_sha256": row["archive_sha256"],
        "recipient": "Atelier de recette",
        "channel": "email",
    }
    declared = dispatch(declare_request)
    d = dossier_inputs.describe(root)
    v = deepcopy(d["inputs"])
    v["quantities"]["values"][0] = 7
    dossier_inputs.save(root, d["etag"], v)
    stale = projects.snapshot(root)
value = {
    "before": before,
    "offer": offer,
    "freezeRequest": freeze_request,
    "frozen": frozen,
    "prepareRequest": prepare_request,
    "prepared": prepared,
    "publishRequest": publish_request,
    "published": published,
    "summaryRequest": summary_request,
    "summary": summary,
    "declareRequest": declare_request,
    "declared": declared,
    "stale": stale,
}
Path(__file__).with_suffix(".json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"fixture_root": str(root), "native_ui_observed": False, "human_approval": False}))
