"""Carry a drawing to another panel format without stretching what must keep its size.

The frame, the fixing holes, the metal reserved by the brief and the zones named by the user keep their
dimensions and their distance to the edges they are tied to. Only the drawing between them changes:

- `redistribute` keeps every opening as it is and spreads them over the new field;
- `crop` keeps the drawing at its size, or enlarges it evenly to fill the field, and cuts what goes past.

Nothing is applied here to the project shown: the adapted drawing goes to an independent copy.
"""

from dataclasses import asdict, replace
from math import isclose, isfinite, pi

import numpy as np
import shapely
from shapely import affinity, wkt
from shapely.geometry import box
from shapely.ops import unary_union

from . import projects, verdict
from .geometry import polygons, rings_to_region
from .mechanical_case import strict
from .model import InputError, Settings

MODES = ("redistribute", "crop")
SIDES = {"x": ("left", "center", "right"), "y": ("top", "center", "bottom")}
KINDS = ("hole", "reserve", "zone")
MAX_LOCKS = 64
LARGEST_HOLE_MM = 20
MAX_HOLES = 12
SMALLEST_AREA_MM2 = 1e-3
CLOSE_MM = 1e-6


def _openings(geometry, width, height):
    return [p for p in polygons(box(0, 0, width, height).difference(geometry)) if p.area > SMALLEST_AREA_MM2]


def _round(opening):
    x0, y0, x1, y1 = opening.bounds
    across = max(x1 - x0, y1 - y0)
    if across > LARGEST_HOLE_MM or opening.interiors:
        return False
    return 4 * pi * opening.area / opening.length**2 > 0.97


def fixing_holes(openings):
    """Small round openings outside the field of the drawing. A drawing made of holes has none: beyond a few,
    they are the drawing, as in a gradient whose dots shrink towards the edges."""
    others = [p for p in openings if not _round(p)]
    if not others:
        return []
    field = box(*unary_union(others).bounds)
    found = [p for p in openings if _round(p) and not p.intersects(field)]
    return found if len(found) <= MAX_HOLES else []


def _nearest_sides(rect, width, height):
    x, y, w, h = rect
    sides = {}
    for axis, start, size, total in (("x", x, w, width), ("y", y, h, height)):
        before, after = start, total - start - size
        names = SIDES[axis]
        sides[axis] = names[1] if isclose(before, after, abs_tol=0.5) else names[0] if before < after else names[2]
    return sides


def _rect(bounds):
    x0, y0, x1, y1 = bounds
    return [round(value, 6) for value in (x0, y0, x1 - x0, y1 - y0)]


def suggested_locks(panels, settings, reserves):
    width, height = settings.panel_width_mm, settings.panel_height_mm
    rows = [
        {"panel": None, "kind": "reserve", "rect_mm": [float(value) for value in zone], "position_mm": None}
        for zone in reserves
    ]
    for index, geometry in enumerate(panels, 1):
        for hole in fixing_holes(_openings(geometry, width, height)):
            rows.append({"panel": index, "kind": "hole", "rect_mm": _rect(hole.bounds), "position_mm": None})
    return [{**row, **_nearest_sides(row["rect_mm"], width, height)} for row in rows]


def _numbers(value, count, label):
    if (
        not isinstance(value, (list, tuple))
        or len(value) != count
        or any(type(item) not in (int, float) or not isfinite(item) for item in value)
    ):
        raise InputError(f"{label} : {count} nombres en millimètres attendus.")
    return [float(item) for item in value]


def _read_locks(value, settings, reserves):
    if not isinstance(value, list) or len(value) > MAX_LOCKS:
        raise InputError(f"Éléments fixes : liste de {MAX_LOCKS} au plus attendue.")
    width, height = settings.panel_width_mm, settings.panel_height_mm
    rows = []
    for item in value:
        if not isinstance(item, dict) or set(item) != {"panel", "kind", "rect_mm", "x", "y", "position_mm"}:
            raise InputError("Élément fixe illisible.")
        if item["kind"] not in KINDS or item["x"] not in SIDES["x"] or item["y"] not in SIDES["y"]:
            raise InputError("Élément fixe : nature ou bord de référence inconnu.")
        panel = item["panel"]
        if panel is not None and (type(panel) is not int or not 1 <= panel <= settings.panels):
            raise InputError("Élément fixe : panneau inconnu.")
        x, y, w, h = rect = _numbers(item["rect_mm"], 4, "Élément fixe")
        if min(w, h) <= 0 or min(x, y) < -CLOSE_MM or x + w > width + CLOSE_MM or y + h > height + CLOSE_MM:
            raise InputError("Élément fixe hors du panneau actuel.")
        position = item["position_mm"]
        rows.append(
            {**item, "rect_mm": rect, "position_mm": None if position is None else _numbers(position, 2, "Position")}
        )
    kept = [row["rect_mm"] for row in rows if row["kind"] == "reserve" and row["panel"] is None]
    if any([float(value) for value in zone] not in kept for zone in reserves):
        raise InputError("Une réserve de métal du brief manque aux éléments fixes.")
    return rows


def _target(value, settings):
    from .mechanical_case import number

    width = float(number(value.get("width_mm"), "nouvelle largeur", 50, 10000))
    height = float(number(value.get("height_mm"), "nouvelle hauteur", 50, 10000))
    if width == settings.panel_width_mm and height == settings.panel_height_mm:
        raise InputError("Le nouveau format est celui du projet.")
    return replace(settings, panel_width_mm=width, panel_height_mm=height)


def _place(lock, settings, target):
    """The rectangle of a fixed element on the new format, its size unchanged."""
    x, y, w, h = lock["rect_mm"]
    if lock["position_mm"] is not None:
        return [*lock["position_mm"], w, h]
    grown = (target.panel_width_mm - settings.panel_width_mm, target.panel_height_mm - settings.panel_height_mm)
    moved = [{"left": 0, "top": 0, "center": grown[i] / 2}.get(lock[axis], grown[i]) for i, axis in enumerate("xy")]
    return [x + moved[0], y + moved[1], w, h]


def _box(rect):
    x, y, w, h = rect
    return box(x, y, x + w, y + h)


def _frame(openings, width, height):
    """Metal left on each side of the drawing, or None without a drawing."""
    if not openings:
        return None
    x0, y0, x1, y1 = unary_union(openings).bounds
    return {"left": x0, "top": y0, "right": width - x1, "bottom": height - y1}


def _spread(opening, field, new_field):
    """Move an opening so that the two frame widths hold whatever its size."""
    moves = []
    x0, y0, x1, y1 = opening.bounds
    for low, high, i in ((x0, x1, 0), (y0, y1, 1)):
        free, new_free = (f[i + 2] - f[i] - (high - low) for f in (field, new_field))
        share = 0.5 if free <= CLOSE_MM else (low - field[i]) / free
        moves.append(new_field[i] + share * new_free - low)
    return affinity.translate(opening, *moves)


def to_edge(openings, width, height):
    """Openings that end on the edge of the plate, up to rounding, put exactly on it. Moved or turned, one can stop
    a hair short: it would be a hole touching the outline, which no drawing file may hold."""

    def snap(points):
        points = points.copy()
        for axis, size in enumerate((width, height)):
            for edge in (0, size):
                points[abs(points[:, axis] - edge) < CLOSE_MM, axis] = edge
        return points

    return [shapely.transform(p, snap) for p in openings]


def check_contours(geometry):
    """Refuse at the preview what the copy could not be read back from: contours that meet, once written to a file."""
    rings = [
        [tuple(point) for point in np.round(np.asarray(ring.coords)[:, :2], 9).tolist()]
        for part in polygons(geometry)
        for ring in (part.exterior, *part.interiors)
    ]
    try:
        rings_to_region(rings)
    except InputError as error:
        raise InputError(
            "Un ajour toucherait le bord de la plaque ou un autre ajour en un point : rien n’y tiendrait à la découpe. "
            "Choisissez une autre disposition, un autre format ou l’autre façon d’adapter.",
            code="format_contact",
        ) from error


def clip(openings, window, narrowest):
    """Openings cut by a field, how many are cut, and how many become too narrow to keep.

    A sliver narrower than the smallest opening of the workshop would only be a burn mark."""
    kept, cut, dropped = [], 0, 0
    for opening in openings:
        inside = polygons(opening.intersection(window))
        if not inside:
            continue
        wide = [p for p in inside if not p.buffer(-narrowest / 2).is_empty]
        # By area: the same contour can come back from the other end.
        if opening.area - sum(p.area for p in inside) > SMALLEST_AREA_MM2:
            cut += bool(wide)
        dropped += not wide
        kept.extend(wide)
    return kept, cut, dropped


def _adapt_panel(geometry, locks, settings, target, mode):
    """The panel on its new format, and what the change did to the drawing."""
    width, height = settings.panel_width_mm, settings.panel_height_mm
    new_width, new_height = target.panel_width_mm, target.panel_height_mm
    fixed = unary_union([_box(lock["rect_mm"]) for lock in locks]) if locks else box(0, 0, 0, 0)
    openings = [p for p in _openings(geometry, width, height) if not fixed.buffer(CLOSE_MM).covers(p)]
    frame = _frame(openings, width, height)
    scale, touching, dropped, moved = 1.0, 0, 0, []
    if frame:
        field = (frame["left"], frame["top"], width - frame["right"], height - frame["bottom"])
        new_field = (frame["left"], frame["top"], new_width - frame["right"], new_height - frame["bottom"])
        if min(new_field[2] - new_field[0], new_field[3] - new_field[1]) <= 0:
            raise InputError(
                "Le cadre conservé ne laisse aucune place au dessin sur ce format.", code="format_no_room"
            )
        if mode == "redistribute":
            moved = [_spread(p, field, new_field) for p in openings]
            if any(p.bounds[i] < new_field[i] - CLOSE_MM or p.bounds[i + 2] > new_field[i + 2] + CLOSE_MM
                   for p in moved for i in (0, 1)):
                raise InputError(
                    "Un ajour est plus grand que la place laissée par le cadre : choisissez le recadrage.",
                    code="format_opening_too_large",
                )
        else:
            # Never below 1: metal bars would become thinner than those already checked.
            ratios = [(new_field[i + 2] - new_field[i]) / (field[i + 2] - field[i]) for i in (0, 1)]
            scale = max(1.0, *ratios)
            centre = ((field[0] + field[2]) / 2, (field[1] + field[3]) / 2)
            shift = [(new_field[i] + new_field[i + 2]) / 2 - centre[i] for i in (0, 1)]
            window = box(*new_field)
            moved, touching, dropped = clip(
                [affinity.translate(affinity.scale(p, scale, scale, origin=centre), *shift) for p in openings],
                window,
                settings.hole_alert_mm,
            )
    moved = to_edge(moved, new_width, new_height)
    joined = unary_union(moved) if moved else box(0, 0, 0, 0)
    merged = max(0, len(moved) - len(polygons(joined))) if mode == "redistribute" else 0
    changed = box(0, 0, new_width, new_height).difference(joined)
    for lock in locks:
        x, y, *_ = lock["rect_mm"]
        nx, ny, *_ = lock["new_rect_mm"]
        content = affinity.translate(geometry.intersection(_box(lock["rect_mm"])), nx - x, ny - y)
        changed = changed.difference(_box(lock["new_rect_mm"])).union(content)
    if not changed.is_valid or changed.is_empty:
        raise InputError("Le dessin adapté n’est pas valide.")
    check_contours(changed)
    left = [
        p
        for p in _openings(changed, new_width, new_height)
        if not any(_box(lock["new_rect_mm"]).buffer(CLOSE_MM).covers(p) for lock in locks)
    ]
    return changed, {
        "frame_before_mm": frame,
        "frame_after_mm": _frame(left, new_width, new_height),
        "scale": scale,
        "cut_openings": touching,
        "dropped_openings": dropped,
        "merged_openings": merged,
    }


def _clearance(geometry, rect, width, height):
    """Smallest metal width between a fixing hole and the nearest opening or edge."""
    hole = _box(rect).buffer(CLOSE_MM)
    mine = [p for p in _openings(geometry, width, height) if hole.covers(p)]
    if len(mine) != 1:
        return None
    others = [p for p in _openings(geometry, width, height) if not hole.covers(p)]
    return min([mine[0].distance(box(0, 0, width, height).exterior), *(mine[0].distance(p) for p in others)])


def _edge_distances(rect, width, height):
    x, y, w, h = rect
    return {"left": x, "top": y, "right": width - x - w, "bottom": height - y - h}


def _problems(rows, settings, target):
    for index, row in enumerate(rows):
        x, y, w, h = row["new_rect_mm"]
        out = min(x, y) < -CLOSE_MM or x + w > target.panel_width_mm + CLOSE_MM or y + h > target.panel_height_mm + CLOSE_MM
        row["problem"] = "outside" if out else None
        for other in rows[:index]:
            together = row["panel"] is None or other["panel"] is None or row["panel"] == other["panel"]
            before = _box(row["rect_mm"]).intersection(_box(other["rect_mm"])).area
            if together and _box(row["new_rect_mm"]).intersection(_box(other["new_rect_mm"])).area > before + CLOSE_MM:
                row["problem"] = row["problem"] or "overlap"


def _brief_for(brief, target, rows):
    if brief is None:
        return None
    moved = [row["new_rect_mm"] for row in rows if row["kind"] == "reserve"]
    spec = {**brief["spec"], "width_mm": target.panel_width_mm, "height_mm": target.panel_height_mm}
    if "protected_zones" in spec:
        spec["protected_zones"] = moved
    # The archive of the generation and the first check describe the drawing of the original format.
    return {**{key: value for key, value in brief.items() if key not in ("generation", "preflight")}, "spec": spec}


def _summary(report):
    """Figures of one analysed panel, with the verdict the application gives it: wind and sheet included."""
    metrics = report["metrics"]
    return {
        "metal_area_mm2": metrics["metal_area_mm2"],
        "mass_kg": metrics["mass_kg"],
        "cut_length_mm": metrics["cut_length_mm"],
        "geometry_status": report["geometry_status"],
        "verdict": {key: report["verdict"][key] for key in ("status", "label")},
        "findings": [
            {
                "code": f["code"],
                "severity": f["severity"],
                "message": f["message"],
                "blocking": f["severity"] == "error" or f["code"] in verdict.BLOCKING,
            }
            for f in report["findings"]
        ],
    }


def prepare(root, request):
    """Everything about the adapted drawing. Reads the project, writes nothing."""
    from .cutting_workflow import load_project_brief, prepare_project_analysis

    if isinstance(request, dict) and "series" in request:
        from .panel_series import prepare_series

        return prepare_series(root, request)
    if not isinstance(request, dict) or set(request) - {"width_mm", "height_mm", "mode", "locks"}:
        raise InputError("Adaptation au format : champs inconnus.")
    if request.get("mode") not in MODES:
        raise InputError("Adaptation au format : mode inconnu.")
    root, project = projects.load(root)
    if project["dirty"]:
        raise InputError("Analysez le dessin avant de l’adapter à un autre format.")
    revision, folder, report = projects.active(root, project)
    settings = strict(Settings, project["settings"])
    target = _target(request, settings)
    brief = load_project_brief(root)
    reserves = brief["spec"].get("protected_zones", []) if brief else []
    panels = [wkt.loads((folder / f"panel-{index:02d}.wkt").read_text()) for index in range(1, settings.panels + 1)]
    locks = request.get("locks")
    rows = suggested_locks(panels, settings, reserves) if locks is None else _read_locks(locks, settings, reserves)
    rows = [{**row, "new_rect_mm": _place(row, settings, target)} for row in rows]
    _problems(rows, settings, target)
    before_analysis = prepare_project_analysis(root, settings, project=project)
    after_analysis = prepare_project_analysis(root, target, project=project)
    after_analysis.brief = new_brief = _brief_for(brief, target, rows)
    changed, described = [], []
    blocked = any(row["problem"] for row in rows)
    for index, geometry in enumerate(panels, 1):
        mine = [row for row in rows if row["panel"] in (None, index)]
        before = _summary(before_analysis.analyze(geometry))
        if blocked:
            described.append({"panel": index, "before": before, "after": None, "drawing": None})
            continue
        adapted, drawing = _adapt_panel(geometry, mine, settings, target, request["mode"])
        changed.append(adapted)
        described.append(
            {"panel": index, "before": before, "after": _summary(after_analysis.analyze(adapted)), "drawing": drawing}
        )
    for row in rows:
        at = (row["panel"] or 1) - 1
        old, new = (
            (settings.panel_width_mm, settings.panel_height_mm),
            (target.panel_width_mm, target.panel_height_mm),
        )
        row["edges_before_mm"] = _edge_distances(row["rect_mm"], *old)
        row["edges_after_mm"] = _edge_distances(row["new_rect_mm"], *new)
        hole = row["kind"] == "hole"
        row["clearance_before_mm"] = _clearance(panels[at], row["rect_mm"], *old) if hole else None
        row["clearance_after_mm"] = _clearance(changed[at], row["new_rect_mm"], *new) if hole and changed else None
    return {
        "root": root,
        "project": project,
        "revision": revision,
        "settings": settings,
        "target": target,
        "mode": request["mode"],
        "before": panels,
        "after": changed,
        "locks": rows,
        "panels": described,
        "brief": new_brief,
    }


def preview(root, request):
    import tempfile
    from pathlib import Path

    from .svg import write_svg

    ready = prepare(root, request)
    old, new = ready["settings"], ready["target"]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "panel.svg"
        for index, row in enumerate(ready["panels"]):
            before = ready["before"][0 if "series" in ready else index]
            row["before_svg"] = write_svg(path, before, old.panel_width_mm, old.panel_height_mm)
            row["after_svg"] = (
                write_svg(path, ready["after"][index], new.panel_width_mm, new.panel_height_mm) if ready["after"] else None
            )
        extra = {}
        if "series" in ready:
            extra["series"] = ready["series"]
            extra["assembly_svg"] = write_svg(path, assembled(ready), new.width_mm, new.panel_height_mm)
    return {
        "schema_version": 1,
        "purpose": "format_preview_not_applied",
        "base_revision": ready["revision"]["id"],
        "mode": ready["mode"],
        "before_mm": [old.panel_width_mm, old.panel_height_mm],
        "after_mm": [new.panel_width_mm, new.panel_height_mm],
        "applicable": bool(ready["after"]),
        "locks": ready["locks"],
        "panels": ready["panels"],
        **extra,
    }


def assembled(ready):
    """The pieces side by side at their interval, as they are mounted."""
    step = ready["target"].panel_width_mm + ready["target"].gap_mm
    return unary_union([affinity.translate(g, xoff=i * step) for i, g in enumerate(ready["after"])])


def build_copy(source, request, destination):
    """Write the adapted drawing as a new project in `destination`. The original is only read."""
    import tempfile
    from pathlib import Path

    from .mechanical_case import file_digest
    from .svg import write_svg
    from . import workshop_profile

    ready = prepare(source, request)
    if not ready["after"]:
        raise InputError("Un élément fixe sort du nouveau format ou en recouvre un autre : repositionnez-le.")
    target, original = ready["target"], ready["project"]
    whole = assembled(ready)
    with tempfile.TemporaryDirectory() as folder:
        drawing = Path(folder) / f"{Path(original['source']['original_name']).stem[:80]}-adapte.svg"
        write_svg(drawing, whole, target.width_mm, target.panel_height_mm)
        digest = file_digest(drawing)
        projects.new_project(
            destination,
            drawing,
            asdict(target),
            source_provenance={"kind": "imported", "reference": f"Adapté de {original['name']}"[:160]},
            site=original.get("site"),
        )
    _, project = projects.load(destination)
    project["mechanical"] = original["mechanical"]
    project["format_adaptation"] = {
        "schema_version": 1,
        "mode": ready["mode"],
        "before_mm": [ready["settings"].panel_width_mm, ready["settings"].panel_height_mm],
        "after_mm": [target.panel_width_mm, target.panel_height_mm],
        "locks": [
            {key: row[key] for key in ("panel", "kind", "rect_mm", "new_rect_mm", "x", "y", "position_mm")}
            for row in ready["locks"]
        ],
        **({"series": ready["series"]} if "series" in ready else {}),
    }
    sidecars = {}
    profile = workshop_profile.load(ready["root"])["profile"]
    if (ready["root"] / workshop_profile.FILENAME).exists():
        sidecars[workshop_profile.FILENAME] = workshop_profile.new_order(profile)
    if ready["brief"]:
        sidecars["cutting-brief.json"] = {
            **ready["brief"],
            "source_sha256": digest,
            **(
                {"workshop_sha256": workshop_profile.brief_signature(profile)}
                if ready["brief"].get("workshop_sha256") == workshop_profile.digest(profile)
                else {}
            ),
        }
    projects.save(destination, project, sidecars=sidecars)
    return project
