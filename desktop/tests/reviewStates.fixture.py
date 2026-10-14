"""Real dispatcher snapshots for versioned review projection contracts; no UI approval."""

import fcntl
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_review_context import root as prepared_root
from test_dossier_review import prepare, examine_all, expected
from oxypanel import projects, dossier_review, dossier_inputs, review_people, review_actions, review_journal
from oxypanel.desktop_worker import dispatch

with contextlib.redirect_stdout(io.StringIO()):
    folder = Path(tempfile.mkdtemp(prefix="acier-review-states-"))
    root = prepared_root.__wrapped__(folder)
    states = {}

    def capture(key):
        states[key] = dispatch({"operation": "open_project", "path": str(root)})

    capture("missing")
    prepare(root)
    examine_all(root)
    capture("reviewing")
    dossier_review.accept(root, *expected(dossier_review.describe(root)))
    capture("accepted")
    with (root / ".writer.lock").open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        capture("busy")
    original = folder / "original"
    shutil.copytree(root, original)
    q = dossier_inputs.describe(root)
    q["inputs"]["quantities"]["values"][0] = 4
    dossier_inputs.save(root, q["etag"], q["inputs"])
    capture("stale")
    root = folder / "second"
    shutil.copytree(original, root)
    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "policy", "required": True})
    shown = examine_all(root)
    dossier_review.accept(root, *expected(shown))
    capture("awaiting")
    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "create", "name": "Autre personne"})
    shown = dossier_review.describe(root)
    people = review_people.describe(projects.load(root)[1])
    review_actions.act(root, "dossier", "second_review", *expected(shown), shown["record_sha256"], people["etag"])
    capture("reread")
    shown = dossier_review.describe(root)
    review_actions.act(root, "dossier", "revoke", *expected(shown), shown["record_sha256"], people["etag"])
    capture("revoked")
    root = folder / "invalid"
    shutil.copytree(original, root)
    p = projects.load(root)[1]
    p[dossier_review.FIELD][-1]["publication_sequence"] = 1
    projects.save(root, p)
    capture("invalid")
    root = folder / "inconsistent"
    shutil.copytree(original, root)
    p = root / "project.json"
    p.write_text(p.read_text() + " ")
    capture("inconsistent")
    root = folder / "unreadable"
    shutil.copytree(original, root)
    p = sorted((root / review_journal.FOLDER / "events").glob("*.json"))[-1]
    p.write_text("broken")
    capture("unreadable")
Path(__file__).with_suffix(".json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n")
print(
    json.dumps(
        {"fixture_root": str(folder), "states": list(states), "native_ui_observed": False, "solver_executed": False}
    )
)
