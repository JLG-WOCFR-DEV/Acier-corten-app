"""Real read-only context builders; no worker operation, UI or approval click."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from oxypanel import projects, workshop_profile
from oxypanel.review_context import cutting_context, dossier_context, match_decision

with TemporaryDirectory(prefix="acier-review-context-") as directory:
    base = Path(directory)
    source = base / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 310"><path d="M0 0H620V310H0Z"/></svg>')
    root = base / "project"
    projects.new_project(root, source, {"panels": 3, "panel_width_mm": 200, "panel_height_mm": 310, "gap_mm": 10})
    projects.analyze_project(root)
    cutting = cutting_context(root)
    one = dossier_context(root, {1: 1, 2: 1, 3: 1})
    many = dossier_context(root, {1: 2, 2: 3, 3: 4})
    profile = workshop_profile.load(root)
    profile["profile"]["rules"]["finish"]["value"] = "Brut"
    workshop_profile.save(root, profile["etag"], profile["profile"])
    changed = dossier_context(root, {1: 1, 2: 1, 3: 1})
    binding = {
        "schema_version": 1,
        "kind": "ReviewDecisionBinding",
        "matrix_version": 1,
        "scope": "dossier",
        "status": "accepted",
        "context_sha256": one["context_sha256"],
    }
    print(
        json.dumps(
            {
                "contexts": [cutting, one, many, changed],
                "binding": binding,
                "matches": [
                    match_decision(one, binding),
                    match_decision(many, binding),
                    match_decision(one, None),
                    match_decision(one, {**binding, "schema_version": 2}),
                    match_decision(one, {**binding, "status": "rejected"}),
                ],
            },
            ensure_ascii=False,
        )
    )
