"""One drawing over a row of panels: repeated, mirrored, or continuous behind the posts (roadmap E4).

The drawing is laid on the canvas of the whole assembly, posts and play included, then cut piece by piece inside
the frame of each panel. What falls behind a post is lost, so the lines go on in the next piece. Every piece is a
whole plate: metal that went on behind a post now ends in the margins on both sides, which hold it.
"""

from dataclasses import replace

from shapely import affinity, wkt
from shapely.geometry import box
from shapely.ops import unary_union

from . import projects
from .format_adaptation import (
    CLOSE_MM,
    _box,
    _brief_for,
    _edge_distances,
    _frame,
    _openings,
    _summary,
    check_contours,
    clip,
    suggested_locks,
    to_edge,
)
from .mechanical_case import number, strict
from .model import InputError, Settings

LAYOUTS = ("repeat", "mirror", "panorama")
READINGS = ("left_to_right", "right_to_left")
ANCHORS = ("top", "center", "bottom")
KEYS = {"layout", "panels", "source_panel", "post_width_mm", "play_mm", "reading", "anchor"}


def _read(value, settings):
    if not isinstance(value, dict) or set(value) != KEYS:
        raise InputError("Série de panneaux : champs inconnus ou manquants.")
    if value["layout"] not in LAYOUTS or value["reading"] not in READINGS or value["anchor"] not in ANCHORS:
        raise InputError("Série de panneaux : disposition inconnue.")
    if type(value["panels"]) is not int or not 2 <= value["panels"] <= 3:
        raise InputError("Une série comporte 2 ou 3 panneaux.")
    if type(value["source_panel"]) is not int or not 1 <= value["source_panel"] <= settings.panels:
        raise InputError("Série de panneaux : panneau d’origine inconnu.")
    return {
        **value,
        "post_width_mm": float(number(value["post_width_mm"], "largeur du montant", 0, 500)),
        "play_mm": float(number(value["play_mm"], "jeu de montage", 0, 100)),
    }


def interval(post_width_mm, play_mm):
    """Between two panels: the post and its play on each side, or the play alone."""
    return post_width_mm + 2 * play_mm if post_width_mm else play_mm


def _laid(openings, field, series, target, fixed):
    """The openings of each panel, in its own coordinates, before they are cut, and the field that cuts them."""
    width = target.panel_width_mm
    centre = ((field[0] + field[2]) / 2, (field[1] + field[3]) / 2)
    flip = lambda shapes, middle: [affinity.scale(p, -1, 1, origin=middle) for p in shapes]  # noqa: E731
    count, step = series["panels"], target.panel_width_mm + target.gap_mm
    if series["layout"] != "panorama":
        # The unturned drawing is on the panel read first.
        first = 0 if series["reading"] == "left_to_right" else count - 1
        turned = [series["layout"] == "mirror" and (index - first) % 2 == 1 for index in range(count)]
        if fixed:
            # Holes and reserved metal stay where they are: the drawing turns inside the frame that holds them.
            mirrored = field
        else:
            # The whole piece is turned: a drawing open on one edge stays open, on the other edge.
            mirrored, centre = (width - field[2], field[1], width - field[0], field[3]), (width / 2, centre[1])
        return [(flip(openings, centre), mirrored) if turn else (openings, field) for turn in turned], 1.0
    left, right = field[0], (count - 1) * step + field[2]
    scale = (right - left) / (field[2] - field[0])
    height = field[3] - field[1]
    spare = {"top": 0, "center": 0.5, "bottom": 1}[series["anchor"]] * (height * scale - height)
    canvas = [
        affinity.translate(affinity.scale(p, scale, scale, origin=(field[0], field[1])), 0, -spare) for p in openings
    ]
    if series["reading"] == "right_to_left":
        canvas = flip(canvas, ((left + right) / 2, 0))
    return [([affinity.translate(p, -index * step) for p in canvas], field) for index in range(count)], scale


def prepare_series(root, request):
    from .cutting_workflow import load_project_brief, prepare_project_analysis

    if set(request) != {"series"}:
        raise InputError("Série de panneaux : champs inconnus.")
    root, project = projects.load(root)
    if project["dirty"]:
        raise InputError("Analysez le dessin avant de composer une série.")
    revision, folder, _ = projects.active(root, project)
    settings = strict(Settings, project["settings"])
    series = _read(request["series"], settings)
    target = replace(settings, panels=series["panels"], gap_mm=interval(series["post_width_mm"], series["play_mm"]))
    brief = load_project_brief(root)
    reserves = brief["spec"].get("protected_zones", []) if brief else []
    source = wkt.loads((folder / f"panel-{series['source_panel']:02d}.wkt").read_text())
    width, height = settings.panel_width_mm, settings.panel_height_mm
    # Holes and reserved metal are functional: they stay where they are on every piece, mirrored or not.
    rows = []
    for row in suggested_locks([source], settings, reserves):
        edges = _edge_distances(row["rect_mm"], width, height)
        rows.append({**row, "panel": None, "new_rect_mm": row["rect_mm"], "problem": None, "edges_before_mm": edges,
                     "edges_after_mm": edges, "clearance_before_mm": None, "clearance_after_mm": None})
    fixed = unary_union([_box(row["rect_mm"]) for row in rows]) if rows else box(0, 0, 0, 0)
    openings = [p for p in _openings(source, width, height) if not fixed.buffer(CLOSE_MM).covers(p)]
    frame = _frame(openings, width, height)
    if frame is None:
        raise InputError("Ce panneau n’a pas de dessin à disposer en série.")
    field = (frame["left"], frame["top"], width - frame["right"], height - frame["bottom"])
    laid, scale = _laid(openings, field, series, target, bool(rows))
    before = _summary(prepare_project_analysis(root, settings, project=project).analyze(source))
    analysis = prepare_project_analysis(root, target, project=project)
    analysis.brief = new_brief = _brief_for(brief, target, rows)
    pieces, described, marks = [], [], []
    for index, (shapes, window) in enumerate(laid, 1):
        kept, cut, dropped = clip(shapes, box(*window), settings.hole_alert_mm)
        kept = to_edge(kept, width, height)
        piece = box(0, 0, width, height).difference(unary_union(kept)) if kept else box(0, 0, width, height)
        for row in rows:
            piece = piece.difference(_box(row["rect_mm"])).union(source.intersection(_box(row["rect_mm"])))
        check_contours(piece)
        same = next((n for n, other in enumerate(pieces, 1) if other.symmetric_difference(piece).area < 1e-3), None)
        pieces.append(piece)
        marks.append({"mark": f"P{index}", "panel": index, "same_as": None if same is None else f"P{same}"})
        described.append({
            "panel": index,
            "before": before,
            "after": _summary(analysis.analyze(piece)),
            "drawing": {
                "frame_before_mm": frame,
                "frame_after_mm": _frame(kept, width, height),
                "scale": scale,
                "cut_openings": cut,
                "dropped_openings": dropped,
                "merged_openings": 0,
            },
        })
    return {
        "root": root,
        "project": project,
        "revision": revision,
        "settings": settings,
        "target": target,
        "mode": "crop",
        "before": [source],
        "after": pieces,
        "locks": rows,
        "panels": described,
        "brief": new_brief,
        "series": {**series, "gap_mm": target.gap_mm, "assembly_width_mm": target.width_mm, "pieces": marks},
    }
