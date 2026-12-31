"""What the screen must hide, from where, and the last measurement of it.

A need is a list of named situations: an eye, a target behind the screen and, if the person sets one, a limit on the
visible share of that target. The need and its measurement are kept together in ``project.json`` with what the
measurement depends on: the active revision, the digest of every panel geometry and the scene settings (format,
thickness, gap between panels). It counts for the decision sheet only while all of them match.

A situation without a limit is measured and concludes nothing. A tolerance is the doubt the person puts on the
measured share (position of the eye, of the posts): within it, the verdict is to be reviewed, never met or missed.

Records of schema 1 hold one unnamed scene without a limit; they stay readable.
"""

import math

from shapely import wkt

from . import projects
from .mechanical_case import digest, file_digest, number, strict
from .model import InputError, Settings
from .occlusion import privacy_sightlines

SCENE_SETTINGS = ("panel_width_mm", "panel_height_mm", "thickness_mm", "gap_mm")
BINDING_KEYS = {"revision_id", "panels_sha256", "scene_sha256"}
MAX_SITUATIONS = 8
SENSES = ("at_most", "at_least")
# Name, bounds; a target without a width is as wide as the assembly.
SITUATION_NUMBERS = {
    "observer_distance_mm": ("distance observateur", 100, 50000),
    "observer_eye_mm": ("hauteur des yeux observateur", 100, 15000),
    "observer_offset_mm": ("décalage de l’observateur", -20000, 20000),
    "walk_mm": ("longueur du passage", 0, 20000),
    "target_distance_mm": ("distance cible", 100, 50000),
    "target_bottom_mm": ("bas de la cible", 0, 10000),
    "target_top_mm": ("haut de la cible", 10, 15000),
    "target_offset_mm": ("décalage de la cible", -20000, 20000),
}
INSTALLATION = {
    "post_width_mm": ("largeur de poteau", 0, 500),
    "ground_clearance_mm": ("garde au sol", 0, 3000),
}
WALK_STEP_MM = 25
MAX_POSITIONS = 161
VERDICTS = ("undefined", "met", "review", "missed")


def _keys(value, expected, what):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise InputError(f"{what} : champs manquants ou inconnus.")


def _limit(value):
    if value is None:
        return None
    _keys(value, ("sense", "visible_percent", "tolerance_points"), "Limite de visibilité")
    if value["sense"] not in SENSES:
        raise InputError("Limite de visibilité : « au plus » ou « au moins » attendu.")
    return {
        "sense": value["sense"],
        "visible_percent": number(value["visible_percent"], "part visible limite", 0, 100),
        "tolerance_points": number(value["tolerance_points"], "tolérance de mesure", 0, 50),
    }


def read_need(value):
    """The checked need, or a refusal that names the situation at fault."""
    _keys(value, (*INSTALLATION, "situations"), "Besoin d’intimité")
    rows = value["situations"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_SITUATIONS:
        raise InputError(f"Besoin d’intimité : de 1 à {MAX_SITUATIONS} situations attendues.")
    situations = []
    for row in rows:
        _keys(row, ("name", *SITUATION_NUMBERS, "target_width_mm", "limit"), "Situation")
        name = row["name"].strip() if isinstance(row["name"], str) else ""
        if not 1 <= len(name) <= 80:
            raise InputError("Situation : nom de 1 à 80 caractères attendu.")
        if any(name.casefold() == other["name"].casefold() for other in situations):
            raise InputError(f"Deux situations portent le nom « {name} ».")
        try:
            read = {key: number(row[key], *bounds) for key, bounds in SITUATION_NUMBERS.items()}
            if read["target_top_mm"] <= read["target_bottom_mm"]:
                raise InputError("Le haut de la cible doit être supérieur à son bas.")
            width = row["target_width_mm"]
            read["target_width_mm"] = None if width is None else number(width, "largeur de la cible", 50, 20000)
            read["limit"] = _limit(row["limit"])
        except InputError as error:
            raise InputError(f"Situation « {name} » : {error}") from error
        situations.append({"name": name, **read})
    return {
        **{key: number(value[key], *bounds) for key, bounds in INSTALLATION.items()},
        "situations": situations,
    }


def judge(limit, visible_fraction):
    """(verdict, margin): percentage points left before the limit, negative beyond it."""
    if limit is None:
        return "undefined", None
    margin = limit["visible_percent"] - 100 * visible_fraction
    if limit["sense"] == "at_least":
        margin = -margin
    # Digits lost in the areas never turn an equality into a failure.
    margin = round(margin, 6)
    if margin >= limit["tolerance_points"]:
        return "met", margin
    return ("missed" if margin < -limit["tolerance_points"] else "review"), margin


def least_favourable(rows):
    """Index of the row that decides: the smallest margin, or without any limit the most visible target."""
    limited = [i for i, row in enumerate(rows) if row["margin_points"] is not None]
    if limited:
        return min(limited, key=lambda i: rows[i]["margin_points"])
    return max(range(len(rows)), key=lambda i: rows[i]["visible_fraction"])


def _measure_situation(geometries, settings, need, situation):
    """The situation's result, at the worst place of the passage when the observer walks along the screen."""
    centre = (len(geometries) * settings.panel_width_mm + (len(geometries) - 1) * settings.gap_mm) / 2

    def seen(offset):
        return privacy_sightlines(
            geometries,
            settings.panel_width_mm,
            settings.panel_height_mm,
            settings.thickness_mm,
            gap_mm=settings.gap_mm,
            **{key: need[key] for key in INSTALLATION},
            **{key: situation[key] for key in (
                "observer_distance_mm", "observer_eye_mm", "target_distance_mm",
                "target_width_mm", "target_bottom_mm", "target_top_mm",
            )},
            observer_x_mm=centre + offset,
            target_x_mm=centre + situation["target_offset_mm"],
        )

    middle, walk = situation["observer_offset_mm"], situation["walk_mm"]
    if not walk:
        return seen(middle)
    sign = -1 if situation["limit"] and situation["limit"]["sense"] == "at_least" else 1
    count = min(MAX_POSITIONS, 2 * math.ceil(walk / WALK_STEP_MM / 2) + 1)
    step = walk / (count - 1)
    offsets = [middle - walk / 2 + i * step for i in range(count)]
    # A joint shows most from the place where eye, joint and target line up, which may lie between two steps.
    pitch = settings.panel_width_mm + settings.gap_mm
    for i in range(1, len(geometries)):
        joint = i * pitch - settings.gap_mm / 2 - centre
        aligned = joint + (joint - situation["target_offset_mm"]) * situation["observer_distance_mm"] / situation["target_distance_mm"]
        if abs(aligned - middle) <= walk / 2:
            offsets.append(aligned)
    results = {offset: seen(offset) for offset in offsets}

    def ranked():
        # The same share from several places: the one nearest the middle.
        return sorted(results, key=lambda o: (-round(sign * results[o]["visible_fraction"], 9), abs(o - middle)))

    for _ in range(3):
        step /= 2
        for place in ranked()[:3]:
            for offset in (place - step, place + step):
                if abs(offset - middle) <= walk / 2 and offset not in results:
                    results[offset] = seen(offset)
    return results[ranked()[0]]


def _binding(project, folder, report):
    return {
        "revision_id": project["active_revision"],
        "panels_sha256": [file_digest(folder / f"panel-{panel['index']:02d}.wkt") for panel in report["panels"]],
        "scene_sha256": digest({key: project["settings"].get(key) for key in SCENE_SETTINGS}),
    }


def measure(root, need):
    """Measure every situation on the active revision and record them. Refuses a configuration not yet analysed."""
    need = read_need(need)
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        if project.get("dirty") or not project.get("active_revision"):
            raise InputError("Analysez la version actuelle du panneau avant de mesurer le vis-à-vis.")
        _, folder, report = projects.active(root, project)
        settings = strict(Settings, project["settings"])
        geometries = [wkt.loads((folder / f"panel-{p['index']:02d}.wkt").read_text()) for p in report["panels"]]
        project["privacy"] = {
            "schema_version": 2,
            "measured_utc": projects.stamp(),
            **_binding(project, folder, report),
            "need": need,
            "results": [_measure_situation(geometries, settings, need, row) for row in need["situations"]],
        }
        projects.save(root, project)
    snapshot = projects.snapshot(root)
    return {
        "schema_version": 2,
        "purpose": "geometric_privacy_sightlines",
        "recorded_revision": project["privacy"]["revision_id"],
        "measurement": snapshot["privacy_measurement"],
        "project_snapshot": snapshot,
    }


def validate(record):
    error = InputError("Mesure de vis-à-vis enregistrée invalide.")
    if not isinstance(record, dict) or not isinstance(record.get("revision_id"), str) or not isinstance(
        record.get("panels_sha256"), list
    ):
        raise error
    common = {"schema_version", "measured_utc", *BINDING_KEYS}
    if record.get("schema_version") == 1:
        result = record.get("result")
        if (
            set(record) != common | {"result"}
            or not isinstance(result, dict)
            or result.get("purpose") != "geometric_privacy_sightlines"
        ):
            raise error
        return
    if record.get("schema_version") != 2 or set(record) != common | {"need", "results"}:
        raise error
    need = read_need(record["need"])
    results = record["results"]
    if not isinstance(results, list) or len(results) != len(need["situations"]):
        raise error
    for result in results:
        if not isinstance(result, dict) or set(result) != {
            "metal_ratio", "visible_fraction", "occluded_fraction", "breakdown", "by_panel", "scene",
        }:
            raise error
        number(result["visible_fraction"], "part visible mesurée", 0, 1)


def _first_schema(result):
    """A schema 1 record read as one situation: measured, with no limit to compare it to."""
    scene = result["scene"]
    centre = scene["assembly_width_mm"] / 2
    situation = {
        "name": "Vis-à-vis mesuré",
        **{key: scene[key] for key in SITUATION_NUMBERS if key in scene},
        "observer_offset_mm": scene["observer_x_mm"] - centre,
        "walk_mm": 0.0,
        "target_offset_mm": scene["target_x_mm"] - centre,
        "target_width_mm": None if scene["target_width_mm"] == scene["assembly_width_mm"] else scene["target_width_mm"],
        "limit": None,
    }
    by_panel = [{**row, "target_share": row["rays_intersecting"] / result["rays_count"]} for row in result["by_panel"]]
    for row in by_panel:
        del row["rays_intersecting"]
    need = {**{key: scene[key] for key in INSTALLATION}, "situations": [situation]}
    return need, [{**result, "by_panel": by_panel}]


def status(root, project, folder=None, report=None):
    """The need, its recorded measurement and whether it still describes the active revision, or None."""
    record = project.get("privacy")
    if record is None:
        return None
    need, results = (
        _first_schema(record["result"]) if record["schema_version"] == 1 else (record["need"], record["results"])
    )
    reason = None
    if project.get("dirty"):
        reason = "Configuration modifiée depuis la mesure : réanalysez puis remesurez."
    elif record["revision_id"] != project.get("active_revision"):
        reason = "Dessin modifié depuis la mesure (nouvelle révision) : remesurez le vis-à-vis."
    elif folder is not None and report is not None:
        current = _binding(project, folder, report)
        if current["panels_sha256"] != record["panels_sha256"]:
            reason = "Géométrie des panneaux différente de celle mesurée : remesurez le vis-à-vis."
        elif current["scene_sha256"] != record["scene_sha256"]:
            reason = "Format, épaisseur ou intervalle modifié depuis la mesure : remesurez le vis-à-vis."
    rows = []
    for situation, result in zip(need["situations"], results):
        verdict, margin = judge(situation["limit"], result["visible_fraction"])
        rows.append(
            {
                **situation,
                "verdict": verdict,
                "margin_points": margin,
                **{key: result[key] for key in ("visible_fraction", "breakdown", "by_panel")},
                "seen_from_offset_mm": result["scene"]["observer_x_mm"] - result["scene"]["assembly_width_mm"] / 2,
            }
        )
    worst = least_favourable(rows)
    return {
        "current": reason is None,
        "stale_reason": reason,
        "revision_id": record["revision_id"],
        "measured_utc": record["measured_utc"],
        "verdict": max((row["verdict"] for row in rows), key=VERDICTS.index),
        "least_favourable": worst,
        **{key: need[key] for key in INSTALLATION},
        "situations": rows,
        **{key: results[worst][key] for key in ("visible_fraction", "occluded_fraction", "metal_ratio", "scene")},
    }
