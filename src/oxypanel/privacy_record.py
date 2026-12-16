"""Privacy measurement recorded with the revision it measured.

``measure_privacy`` used to return its sightlines and forget them, so the decision sheet never
read a measurement. The last measurement is now kept in ``project.json`` with what it depends
on: the active revision, the digest of every panel geometry and the scene settings (format,
thickness, gap between panels). It counts for the decision sheet only while all three match;
a new revision or a changed drawing makes it stale, and the sheet says so.
"""

from shapely import wkt

from . import projects
from .mechanical_case import digest, file_digest, strict
from .model import InputError, Settings
from .occlusion import privacy_sightlines

OPTIONS = (
    "post_width_mm",
    "ground_clearance_mm",
    "observer_distance_mm",
    "observer_eye_mm",
    "observer_x_mm",
    "target_distance_mm",
    "target_width_mm",
    "target_bottom_mm",
    "target_top_mm",
    "target_x_mm",
    "grid_x",
    "grid_z",
)
SCENE_SETTINGS = ("panel_width_mm", "panel_height_mm", "thickness_mm", "gap_mm")
RECORD_KEYS = {"schema_version", "measured_utc", "revision_id", "panels_sha256", "scene_sha256", "result"}


def _binding(project, folder, report):
    return {
        "revision_id": project["active_revision"],
        "panels_sha256": [file_digest(folder / f"panel-{panel['index']:02d}.wkt") for panel in report["panels"]],
        "scene_sha256": digest({key: project["settings"].get(key) for key in SCENE_SETTINGS}),
    }


def measure(root, options):
    """Measure the active revision and record the result. Refuses a configuration not yet analysed."""
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        if project.get("dirty") or not project.get("active_revision"):
            raise InputError("Analysez la version actuelle du panneau avant de mesurer le vis-à-vis.")
        _, folder, report = projects.active(root, project)
        settings = strict(Settings, project["settings"])
        geometries = [wkt.loads((folder / f"panel-{p['index']:02d}.wkt").read_text()) for p in report["panels"]]
        chosen = {key: options[key] for key in OPTIONS if options.get(key) is not None}
        result = privacy_sightlines(
            geometries,
            settings.panel_width_mm,
            settings.panel_height_mm,
            settings.thickness_mm,
            gap_mm=settings.gap_mm,
            **chosen,
        )
        project["privacy"] = {
            "schema_version": 1,
            "measured_utc": projects.stamp(),
            **_binding(project, folder, report),
            "result": result,
        }
        projects.save(root, project)
    return {**result, "recorded_revision": project["privacy"]["revision_id"], "project_snapshot": projects.snapshot(root)}


def validate(record):
    if (
        not isinstance(record, dict)
        or set(record) != RECORD_KEYS
        or record["schema_version"] != 1
        or not isinstance(record["revision_id"], str)
        or not isinstance(record["panels_sha256"], list)
        or not isinstance(record["result"], dict)
        or record["result"].get("purpose") != "geometric_privacy_sightlines"
    ):
        raise InputError("Mesure de vis-à-vis enregistrée invalide.")


def status(root, project, folder=None, report=None):
    """The recorded measurement and whether it still describes the active revision, or None."""
    record = project.get("privacy")
    if record is None:
        return None
    result = record["result"]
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
    return {
        "current": reason is None,
        "stale_reason": reason,
        "revision_id": record["revision_id"],
        "measured_utc": record["measured_utc"],
        "visible_fraction": result["visible_fraction"],
        "occluded_fraction": result["occluded_fraction"],
        "metal_ratio": result["metal_ratio"],
        "scene": result["scene"],
    }
