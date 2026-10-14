"""Explicit per-panel dossier scope, independent of exploratory bending studies."""

from copy import deepcopy
from . import projects
from .mechanical_case import digest
from .model import InputError, FutureSchema

FIELD = "dossier_review_choices"


def default(count):
    return {
        "schema_version": 1,
        "kind": "DossierReviewChoices",
        "panel_count": count,
        "pieces": [{"panel": i, "bending_required": False, "selected_report_id": None} for i in range(1, count + 1)],
    }


def validate(value):
    if isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] > 1:
        raise FutureSchema("Choix du dossier futurs conservés")
    if (
        not isinstance(value, dict)
        or set(value) != {"schema_version", "kind", "panel_count", "pieces"}
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or value["kind"] != "DossierReviewChoices"
        or type(value["panel_count"]) is not int
        or not 1 <= value["panel_count"] <= 3
        or not isinstance(value["pieces"], list)
        or len(value["pieces"]) != value["panel_count"]
    ):
        raise InputError("Choix du dossier incompatibles ; copie conservée.", code="dossier_inputs")
    for index, row in enumerate(value["pieces"], 1):
        if (
            not isinstance(row, dict)
            or set(row) != {"panel", "bending_required", "selected_report_id"}
            or type(row["panel"]) is not int
            or row["panel"] != index
            or type(row["bending_required"]) is not bool
            or (
                row["selected_report_id"] is not None
                and (
                    not isinstance(row["selected_report_id"], str)
                    or not row["selected_report_id"].strip()
                    or len(row["selected_report_id"]) > 160
                    or any(ord(c) < 32 or ord(c) == 127 for c in row["selected_report_id"])
                )
            )
        ):
            raise InputError("Pièces du dossier incompatibles ; copie conservée.", code="dossier_inputs")
    return value


def describe(project):
    value = deepcopy(validate(project.get(FIELD, default(project["settings"]["panels"]))))
    return {
        "choices": value,
        "etag": digest(value),
        "state": "missing"
        if FIELD not in project
        else "current"
        if value["panel_count"] == project["settings"]["panels"]
        else "stale",
    }


def save(root, expected, choices):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        current = describe(project)
        if expected != current["etag"]:
            raise InputError("Le contenu du dossier a changé. Votre saisie reste conservée.", code="dossier_conflict")
        choices = deepcopy(validate(choices))
        if choices["panel_count"] != project["settings"]["panels"]:
            raise InputError("Reprenez les choix pour les panneaux courants.", code="dossier_conflict")
        history = {run["id"]: run for run in project["history"]}
        for row in choices["pieces"]:
            selected = row["selected_report_id"]
            if selected is not None and (selected not in history or history[selected]["panel"] != row["panel"]):
                raise InputError(
                    "Ce rapport concerne un autre panneau ou ne figure plus dans le projet.", code="dossier_inputs"
                )
        if project.get(FIELD) != choices:
            project[FIELD] = choices
            projects.save(root, project)
        return projects.snapshot(root)
