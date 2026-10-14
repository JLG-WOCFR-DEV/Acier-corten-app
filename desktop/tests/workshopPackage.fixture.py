"""Real dispatcher ZIP fixture, owned local API declarations, no human approval."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared
from test_workshop_package import frozen_source
from oxypanel.desktop_worker import dispatch

with redirect_stdout(io.StringIO()):
    temporary = Path(tempfile.mkdtemp(prefix="acier-package-fixture-"))
    root = prepared.__wrapped__(temporary)
    directory, ref = frozen_source(root, True)
    output = (
        Path(__file__).resolve().parents[2] / "docs/verification/implementation-d503-2026-10-13/dossier-recette.zip"
    )
    request = {
        "operation": "export_frozen_package",
        "directory": str(directory),
        "expected_manifest_sha256": ref["manifest_sha256"],
        "destination": str(output),
    }
    response = dispatch(request)
    moved = temporary / "moved-workshop.zip"
    moved.write_bytes(output.read_bytes())
    root.rename(temporary / "source-unavailable")
    inspect_request = {
        "operation": "inspect_workshop_package",
        "file": str(moved),
        "expected_archive_sha256": response["sha256"],
    }
    inspection = dispatch(inspect_request)
value = {"request": request, "response": response, "inspectRequest": inspect_request, "inspection": inspection}
Path(__file__).with_suffix(".json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
print(
    json.dumps(
        {
            "fixture_root": str(root),
            "source_moved_before_inspection": True,
            "archive": str(output),
            "native_ui_observed": False,
            "human_approval": False,
        }
    )
)
