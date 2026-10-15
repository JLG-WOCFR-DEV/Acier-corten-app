"""Validate the task registry and generate its status table.

The registry is the single source of task status. ``--check`` fails when the
registry is inconsistent or when the committed table is out of date.
"""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs/product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json"
STATUSES = ("planned", "in_progress", "implemented", "verified")
GATES = (None, "native", "human", "external")
LABELS = {"planned": "à faire", "in_progress": "en cours", "implemented": "livrée, recette attendue", "verified": "vérifiée"}
GATE_LABELS = {None: "—", "native": "WebView native", "human": "session utilisateur", "external": "décision externe"}


def problems(registry):
    found = []
    tasks = registry["tasks"]
    ids = [t["id"] for t in tasks]
    known = set(ids) | {t["id"] for t in registry["acquired"]}
    decisions = {g["id"] for g in registry["external_gates"]}
    phases = {p["id"] for p in registry["phases"]}
    if len(ids) != len(set(ids)):
        found.append("duplicate task ids")
    for t in tasks:
        where = t["id"]
        if t["status"] not in STATUSES:
            found.append(f"{where}: unknown status {t['status']!r}")
        if t.get("gate", "missing") not in GATES:
            found.append(f"{where}: unknown gate {t.get('gate', 'missing')!r}")
        if t["status"] == "verified" and t.get("gate") is not None:
            found.append(f"{where}: verified task keeps a gate")
        if t["status"] == "verified" and not t["evidence"]:
            found.append(f"{where}: verified without evidence")
        if t["phase"] is None and t["status"] != "verified":
            found.append(f"{where}: unfinished task without phase")
        if t["phase"] is not None and t["phase"] not in phases:
            found.append(f"{where}: unknown phase {t['phase']!r}")
        for dep in t["depends"]:
            if dep not in known:
                found.append(f"{where}: unknown dependency {dep}")
        for gate in t["external_gates"]:
            if gate not in decisions:
                found.append(f"{where}: unknown decision {gate}")
        for key in ("actual_hours", "sessions"):
            if key not in t:
                found.append(f"{where}: missing {key}")
        for path in t["evidence"] + t.get("partial_evidence", []):
            if not (ROOT / path).exists():
                found.append(f"{where}: missing evidence {path}")
    for m in registry["milestones"]:
        for req in m["requires"]:
            if req not in known:
                found.append(f"{m['id']}: unknown requirement {req}")
    counts = {s: sum(t["status"] == s for t in tasks) for s in STATUSES}
    if registry["progress"]["by_status"] != counts:
        found.append(f"progress.by_status is stale: {counts}")
    if registry["totals"]["task_count"] != len(tasks):
        found.append("totals.task_count is stale")
    return found


def hours(pair):
    return f"{pair[0]}–{pair[1]}"


def evidence(task):
    paths = task["evidence"] or task.get("partial_evidence", [])
    if not paths:
        return ", ".join(f"`{c}`" for c in task.get("commits", [])) or "—"
    readme = next((p for p in paths if p.endswith("README.md")), paths[0])
    return f"[preuve](../../{readme})"


def row(task):
    actual = "—" if task["actual_hours"] is None else f"{task['actual_hours']:g}".replace(".", ",")
    return (
        f"| {task['id']} | {task['title']} | {LABELS[task['status']]} | {GATE_LABELS[task['gate']]} "
        f"| {hours(task['hours'])} | {actual} | {evidence(task)} |"
    )


def table(registry):
    tasks = registry["tasks"]
    by_id = {t["id"]: t for t in tasks}
    counts = registry["progress"]["by_status"]
    lines = [
        "# État du registre",
        "",
        "<!-- Généré par scripts/registry_status.py depuis ROADMAP_IA_EFFORT_2026-10-10.tasks.json ; ne pas modifier à la main. -->",
        "",
        f"Source : [registre](ROADMAP_IA_EFFORT_2026-10-10.tasks.json), ordre et règles : [roadmap du 14 octobre](ROADMAP_2026-10-14.md). "
        f"Prochaine tâche : **{registry['progress']['next_task']}**.",
        "",
        "| État | Tâches |",
        "|---|---|",
    ]
    lines += [f"| {LABELS[s]} | {counts[s]} |" for s in reversed(STATUSES)]
    lines += ["", "## Jalons", "", "| Jalon | Vérifiées | Livrées, recette attendue | Restantes |", "|---|---|---|---|"]
    for m in registry["milestones"]:
        req = [by_id[r] for r in m["requires"] if r in by_id]
        done = sum(t["status"] == "verified" for t in req)
        pending = sum(t["status"] == "implemented" for t in req)
        lines.append(f"| **{m['id']}** {m['title']} | {done}/{len(req)} | {pending} | {len(req) - done - pending} |")
    header = ["| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |", "|---|---|---|---|---|---|---|"]
    for phase in registry["phases"]:
        rows = [t for t in tasks if t["phase"] == phase["id"]]
        milestone = f" → {phase['milestone']}" if phase["milestone"] else ""
        lines += ["", f"## Phase {phase['id']} — {phase['title']}{milestone}", ""] + header + [row(t) for t in rows]
    done = [t for t in tasks if t["phase"] is None]
    lines += ["", "## Livré avant la roadmap du 14 octobre", ""] + header + [row(t) for t in done]
    pending = [g for g in registry["external_gates"] if g["status"] == "pending"]
    lines += ["", "## Décisions attendues", "", "| ID | Décision | Bloque |", "|---|---|---|"]
    lines += [f"| {g['id']} | {g['description']} | {', '.join(g['needed_for'])} |" for g in pending]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the registry or the table is stale")
    args = parser.parse_args(argv)
    registry = json.loads(REGISTRY.read_text())
    found = problems(registry)
    target = ROOT / registry["status_table"]
    text = table(registry)
    if args.check:
        if target.read_text() != text:
            found.append(f"{registry['status_table']} is stale; run python scripts/registry_status.py")
        for item in found:
            print(item, file=sys.stderr)
        return 1 if found else 0
    if found:
        for item in found:
            print(item, file=sys.stderr)
        return 1
    target.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
