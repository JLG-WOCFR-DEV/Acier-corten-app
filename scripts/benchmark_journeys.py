#!/usr/bin/env python3
"""H1, machine side: replay five panels from the AI image to the reread workshop file, and time the engine alone.

No operator takes part. Reviews are ticked by the replay in throwaway projects, so the figures say how long the
engine makes someone wait, never how long the work takes.

    PYTHONPATH=src python scripts/benchmark_journeys.py OUTPUT.json [--repeats 3]

Point PYTHONPATH at the sources of another version to measure that one, with its --label and --revision.
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "benchmarks/claustras-oxymax/raster/chatgpt-2026-11-25"
FAMILIES = ("feuillage", "bambou", "vagues", "treillis", "ramures")
MAX_REPAIRS = 3  # the same short workload for every family: a dense drawing takes ~20 s per repair


def _expected(review):
    return review["context"]["context_sha256"], review["epoch"], review["journal_id"]


def fill_dossier(root):
    """Quantity, people, choices and a fictive workshop: enough for a complete dossier."""
    from oxypanel import dossier_choices, dossier_inputs, projects, review_people, workshop_profile

    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "create", "name": "Rejeu automatique"})
    current = dossier_inputs.describe(root)
    value = deepcopy(current["inputs"])
    value["quantities"] = {"panel_count": 1, "values": [1], "unit": "piece"}
    dossier_inputs.save(root, current["etag"], value)
    choices = dossier_choices.describe(projects.load(root)[1])
    dossier_choices.save(root, choices["etag"], choices["choices"])
    profile = workshop_profile.load(root)
    profile["profile"]["name"] = "Atelier fictif du banc"
    profile["profile"]["rules"]["material"].update(value="S355J2WP", source="Valeur fictive du script de mesure", date="2026-12-24")
    workshop_profile.save(root, profile["etag"], profile["profile"])


def tick_reviews(root):
    """Tick every item in place of a person. This measures time, it approves nothing.

    One answer per kind of finding, as the app offers; one per point with an engine that only knows that.
    Returns the points examined and the answers they took.
    """
    from oxypanel import cutting_review, dossier_review

    points = answers = 0
    together = "item_ids" in inspect.signature(cutting_review.examine).parameters
    for module, field in ((cutting_review, "cutting_review"), (dossier_review, "dossier_review")):
        current = module.describe(root)
        kinds = {}
        for item in current["items"]:
            if module is cutting_review or item["requires_examination"]:
                finding = item.get("finding") if together and module is cutting_review else None
                key = (item["panel"], finding["code"], finding["severity"]) if finding else item["id"]
                kinds.setdefault(key, []).append(item["id"])
        for identifiers in kinds.values():
            # As in the app: each answer carries the state the next tick is checked against.
            asked = identifiers if len(identifiers) > 1 else identifiers[0]
            current = module.examine(root, *_expected(current), asked, True)[field]
            points += len(identifiers)
            answers += 1
        module.accept(root, *_expected(current))
    return points, answers


def package(root, folder):
    """Freeze the pieces and publish the archive a workshop would receive."""
    from oxypanel import frozen_pieces, workshop_exports

    ready = frozen_pieces.preparation(root)
    frozen = frozen_pieces.freeze(root, ready["revision"], ready["approval_sha256"])
    ref = frozen["project"]["frozen_pieces"][-1]
    prepared = workshop_exports.prepare(root, ref["id"], ref["manifest_sha256"])
    row = prepared["workshop_exports"]["entries"][0]
    archive = Path(folder) / "dossier.zip"
    workshop_exports.publish(root, row["id"], row["record_sha256"], str(archive))
    return archive


def journey(image, folder):
    """One panel, one pass. Every refusal is a result: the journey stops there and says why."""
    from oxypanel import (
        conformance,
        corrections,
        cutting_workflow,
        dxf,
        finding_repair,
        geometry,
        panel_export,
        projects,
        workshop_package,
    )

    root = Path(folder) / "projet"
    phases, notes = {}, {"repairs": [], "refused_repairs": []}

    # The app starts one process per command: nothing stays in memory between two of them.
    forget = getattr(geometry, "_cutout_cache", {}).clear

    def timed(name, action):
        forget()
        start = time.perf_counter()
        try:
            return action()
        finally:
            phases[name] = round(phases.get(name, 0) + (time.perf_counter() - start) * 1000, 1)

    mask = {
        "spec": conformance.default_spec(),
        "prompt": "Rejeu automatique du banc",
        "description": image.stem,
        "target": 50,
        "tolerance": 25,
        "local_attachments": True,
    }
    outcome = {"family": image.stem, "phases_ms": phases, **notes}
    step = "import"
    try:
        timed("import", lambda: cutting_workflow.create_mask_project(root, image, mask))
        step = "analyse"
        snapshot = timed("analyse", lambda: projects.analyze_project(root))
        codes = lambda value: dict(sorted(Counter(f["code"] for f in value["panels"][0]["findings"]).items()))  # noqa: E731
        outcome["findings_before"] = codes(snapshot)

        # The only family whose compositions are generated here; timed apart, the main journey takes
        # none of them. Versions before lot D have no such module: nothing is recorded for them.
        if image.stem == "bambou" and importlib.util.find_spec("oxypanel.composition_variants"):
            variants = importlib.import_module("oxypanel.composition_variants")
            start = time.perf_counter()
            found = variants.propose_composition_variants(root, 1)
            outcome["alternatives"] = {
                "proposed": len(found["variants"]),
                "tried": found["tried_count"],
                "ms": round((time.perf_counter() - start) * 1000, 1),
            }

        step = "îlots"

        def link_islands(current):
            """All islands at once, as the app offers; one at a time first when there are more than 64."""
            while codes(current).get("DISCONNECTED_METAL", 0) > 64:
                proposal = corrections.suggest_bridge(root, 1)
                current = corrections.apply(root, proposal["id"])
                outcome["single_bridges"] = outcome.get("single_bridges", 0) + 1
            proposal = corrections.suggest_bridge(root, 1, all_islands=True)
            return corrections.apply(root, proposal["id"])

        if codes(snapshot).get("DISCONNECTED_METAL"):
            snapshot = timed("ilots", lambda: link_islands(snapshot))
            outcome["findings_linked"] = codes(snapshot)

        step = "correction"
        tried = set()
        for _ in range(MAX_REPAIRS):
            row = next((f for f in snapshot["panels"][0]["findings"] if f["code"] not in tried), None)
            if row is None:
                break
            try:
                proposal = timed("correction", lambda: finding_repair.repair_project(root, 1, row["code"]))
                snapshot = timed("correction", lambda: corrections.apply(root, proposal["id"]))
                outcome["repairs"].append(row["code"])
            except Exception as error:  # noqa: BLE001 - a refusal is part of the record
                tried.add(row["code"])
                outcome["refused_repairs"].append({"code": row["code"], "reason": str(error)[:200]})
        outcome["findings_after"] = codes(snapshot)

        step = "dxf"
        target = Path(folder) / "panneau.dxf"
        revision = projects.load(root)[1]["active_revision"]
        timed("dxf", lambda: panel_export.export_dxf(root, 1, str(target), revision))
        timed("dxf", lambda: dxf.read_dxf(target, 400))
        outcome["dxf_ms"] = round(sum(phases.values()), 1)

        step = "dossier"

        timed("dossier", lambda: fill_dossier(root))

        step = "relecture"
        outcome["reviewed_items"], outcome["review_answers"] = timed("relecture", lambda: tick_reviews(root))

        step = "archive"
        archive = timed("archive", lambda: package(root, folder))
        timed("archive", lambda: workshop_package.inspect(archive))
        outcome["archive_bytes"] = archive.stat().st_size
        outcome["result"] = "dossier relu"
    except Exception as error:  # noqa: BLE001 - the stop is the measure
        outcome.update(result="arrêté", stopped_at=step, reason=f"{type(error).__name__}: {str(error)[:300]}")
    outcome["total_ms"] = round(sum(phases.values()), 1)
    return outcome


def measure(repeats):
    rows = []
    for repeat in range(1, repeats + 1):
        for name in FAMILIES:
            with tempfile.TemporaryDirectory(prefix="acier-parcours-") as folder:
                rows.append({"repeat": repeat, **journey(IMAGES / f"{name}.png", folder)})
            row = rows[-1]
            print(name, repeat, row["result"], row["total_ms"], row.get("reason", ""), file=sys.stderr, flush=True)
    return {"rows": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--label", default="actuelle")
    parser.add_argument("--revision", default=None)
    args = parser.parse_args(argv)
    revision = (
        args.revision
        or subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    )
    value = {
        "schema_version": 1,
        "kind": "EngineJourneys",
        "label": args.label,
        "revision": revision,
        "operator": "non mesuré",
        "platform": platform.platform(),
        **measure(args.repeats),
    }
    args.output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
