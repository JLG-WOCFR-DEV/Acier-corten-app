"""Densify a drawing only where a target is seen through it (roadmap E5).

Starting from a recorded privacy need that is not held, three ways add metal in the useful band: the part of the
plates crossed by the sight lines to the target. The rest of the drawing is untouched, and metal is never removed:

- `shrink` narrows each opening of the band by the same margin;
- `bars` crosses the openings with evenly spaced horizontal bars, all of the same width;
- `close` fills the openings that show most of the target, one after the other.

Each variant stops at the least change that holds the need. When the target also shows through the joints or
around the screen, no drawing can hold it: the answer names that limit instead of offering a useless variant.
"""

import math
from collections import Counter
from pathlib import Path
import tempfile
import uuid

from shapely import wkt
from shapely.affinity import translate
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from . import corrections, privacy_record, projects, verdict
from .format_adaptation import _summary, fixing_holes
from .geometry import polygons
from .mechanical_case import strict
from .model import InputError, Settings
from .svg import write_svg

REFUSALS = {
    "shrink": "Les ajours compris pour l’essentiel dans la bande ne suffisent pas ; ceux qui en débordent restent intacts.",
    "bars": "Même avec les fentes les plus étroites que l’atelier accepte, la cible reste trop visible.",
    "close": "Les ajours compris pour l’essentiel dans la bande ne suffisent pas ; ceux qui en débordent restent intacts.",
}
KINDS = {
    "shrink": "Resserrer les ajours",
    "bars": "Ajouter des barres",
    "close": "Fermer des ajours",
}
# A little more than the sight lines of the middle plane: the front and back faces are seen slightly aside.
BAND_MARGIN_MM = 5
SHRINK_STEP_MM = 0.1
# About one bar in 60 mm: wide enough to be cut fast and to stay stiff, close enough to hide a seated person.
BAR_PITCH_MM = 60
MAX_ROUNDS = 3


class _Scene:
    """The recorded need on the current drawing, and the cheap measure used while searching."""

    def __init__(self, root):
        root, project = projects.load(root)
        if project["dirty"]:
            raise InputError("Analysez le dessin avant de chercher à le densifier.")
        record = project.get("privacy")
        state = privacy_record.status(root, project, *projects.active(root, project)[1:]) if record else None
        if state is None or not state["current"]:
            raise InputError("Mesurez d’abord le vis-à-vis sur le dessin actuel.")
        if record["schema_version"] != 2:
            raise InputError("Mesurez de nouveau le vis-à-vis avec une limite.")
        self.root, self.project, self.state = root, project, state
        self.need, self.settings = record["need"], strict(Settings, project["settings"])
        self.revision, folder, report = projects.active(root, project)
        self.before = [
            wkt.loads((folder / f"panel-{p['index']:02d}.wkt").read_text()) for p in report["panels"]
        ]
        self.openings = [
            polygons(box(0, 0, self.settings.panel_width_mm, self.settings.panel_height_mm).difference(g)) for g in self.before
        ]
        self.wanted = [
            i
            for i, row in enumerate(state["situations"])
            if row["limit"] and row["limit"]["sense"] == "at_most" and row["verdict"] in ("missed", "review")
        ]
        if not self.wanted:
            raise InputError("Aucune situation « au plus » n’est en défaut : il n’y a rien à densifier.")
        self.centre = self.settings.width_mm / 2
        self.places = {i: {state["situations"][i]["seen_from_offset_mm"]} for i in self.wanted}

    def full(self, geometries):
        """Every situation, each at its worst place, as the measurement records it."""
        rows = []
        for row in self.need["situations"]:
            result = privacy_record._measure_situation(geometries, self.settings, self.need, row)
            judged, _ = privacy_record.judge(row["limit"], result["visible_fraction"])
            rows.append({"name": row["name"], "limit": row["limit"], "verdict": judged,
                         "visible_fraction": result["visible_fraction"], "breakdown": result["breakdown"],
                         "offset": result["scene"]["observer_x_mm"] - self.centre})
        return rows

    def held(self, geometries):
        """Are the wanted situations held, seen from the places known to be the worst so far?"""
        for i in self.wanted:
            row = self.need["situations"][i]
            for offset in self.places[i]:
                still = {**row, "observer_offset_mm": offset, "walk_mm": 0}
                result = privacy_record._measure_situation(geometries, self.settings, self.need, still)
                if privacy_record.judge(row["limit"], result["visible_fraction"])[0] != "met":
                    return False
        return True

    def bands(self):
        """The useful band on each panel, in its own coordinates."""
        settings, high = self.settings, self.need["ground_clearance_mm"] + self.settings.panel_height_mm
        found = []
        for i in self.wanted:
            row = self.need["situations"][i]
            share = row["observer_distance_mm"] / (row["observer_distance_mm"] + row["target_distance_mm"])
            half = (row["target_width_mm"] or settings.width_mm) / 2
            target = self.centre + row["target_offset_mm"]
            eyes = [self.centre + row["observer_offset_mm"] + side * row["walk_mm"] / 2 for side in (-1, 1)]
            xs = [eye + (x - eye) * share for eye in eyes for x in (target - half, target + half)]
            zs = [row["observer_eye_mm"] + (z - row["observer_eye_mm"]) * share
                  for z in (row["target_bottom_mm"], row["target_top_mm"])]
            found.append(box(min(xs), high - max(zs), max(xs), high - min(zs)).buffer(BAND_MARGIN_MM, join_style="mitre"))
        plate = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
        step = settings.panel_width_mm + settings.gap_mm
        return [unary_union([translate(b, -n * step) for b in found]).intersection(plate) for n in range(settings.panels)]


def _touched(scene, bands, panel, preserved):
    """The openings of the drawing crossed by the band of each panel, by index; fixing holes and protected zones are left out."""
    rows = []
    for index, (openings, band) in enumerate(zip(scene.openings, bands), 1):
        # Shapely geometries compare by value; the list of holes holds these very objects.
        holes = {id(p) for p in fixing_holes(openings)}
        keep = preserved if index == panel else None
        rows.append({
            i: p for i, p in enumerate(openings)
            if id(p) not in holes and p.intersection(band).area > 1 and not (keep is not None and p.intersects(keep))
        })
    return rows


def _rebuilt(scene, panel, changed):
    """The panel with some of its openings replaced (by index). Rebuilt from its openings rather than by adding
    metal along their edges, where nearly coincident contours defeat the geometry engine."""
    if not changed:
        return scene.before[panel]
    openings = [part for i, p in enumerate(scene.openings[panel]) for part in polygons(changed.get(i, p))]
    plate = box(0, 0, scene.settings.panel_width_mm, scene.settings.panel_height_mm)
    return plate.difference(unary_union(openings)) if openings else plate


def _wide(shape, narrowest):
    return [p for p in polygons(shape) if not p.buffer(-narrowest / 2).is_empty]


def _mostly(opening, band):
    return opening.intersection(band).area >= opening.area / 2


def _shrunk(scene, bands, touched, margin):
    """Openings mostly inside the band, narrowed. One that would get too narrow to cut is filled."""
    result, count = [], 0
    for n, (band, openings) in enumerate(zip(bands, touched)):
        changed = {
            i: unary_union(_wide(p.buffer(-margin, join_style="mitre"), scene.settings.hole_alert_mm))
            for i, p in openings.items() if _mostly(p, band)
        }
        count += len(changed)
        result.append(_rebuilt(scene, n, changed))
    return result, count


def _is_filled(scene, bands, touched, panel, geometry):
    """Did narrowing leave nothing of the openings?"""
    return not any(_mostly(p, bands[panel]) and p.difference(geometry).area > 1 for p in touched[panel].values())


def _pitch(band):
    """(number of bars, pitch): the band is divided evenly, so that none is cut by its edge."""
    height = band.bounds[3] - band.bounds[1]
    count = max(1, round(height / BAR_PITCH_MM))
    return count, height / count


def _barred(scene, bands, touched, bar):
    """Horizontal bars within the height of the band. Each one crosses the openings from side to side, so that
    none ends in the air."""
    result, count = [], 0
    for n, (band, openings) in enumerate(zip(bands, touched)):
        changed = {}
        if openings:
            number, pitch = _pitch(band)
            middles = [band.bounds[1] + (k + 0.5) * pitch for k in range(number)]
            metal = unary_union([box(-1, y - bar / 2, scene.settings.panel_width_mm + 1, y + bar / 2) for y in middles])
            for i, p in openings.items():
                if p.intersects(metal):
                    # What remains too narrow to cut between a bar and the edge of the opening is filled too.
                    changed[i] = unary_union(_wide(p.difference(metal), scene.settings.hole_alert_mm))
        count += len(changed)
        result.append(_rebuilt(scene, n, changed))
    return result, count


def _closed(scene, bands, touched, number):
    """The openings showing most of the target, filled first."""
    order = sorted(
        (-p.intersection(band).area, n, i) for n, (band, openings) in enumerate(zip(bands, touched))
        for i, p in openings.items() if _mostly(p, band)
    )[:number]
    return [_rebuilt(scene, n, {i: Polygon() for _, m, i in order if m == n}) for n in range(len(touched))], len(order)


def _least(low, high, holds):
    """Smallest integer in [low, high] that holds, or None. More always adds metal, so hides more."""
    if not holds(high):
        return None
    while low < high:
        middle = (low + high) // 2
        if holds(middle):
            high = middle
        else:
            low = middle + 1
    return high


def _search(scene, bands, touched, kind):
    """(geometries, count of openings, parameters) for the least change of this kind, or a reason."""
    settings = scene.settings
    if kind == "shrink":
        widest = max((min(b[2] - b[0], b[3] - b[1]) for t in touched for b in (p.bounds for p in t.values())), default=0)
        top = math.ceil(widest / 2 / SHRINK_STEP_MM)
        make = lambda n: _shrunk(scene, bands, touched, n * SHRINK_STEP_MM)  # noqa: E731
        describe = lambda n: {"margin_mm": round(n * SHRINK_STEP_MM, 1)}  # noqa: E731
    elif kind == "bars":
        first = math.ceil(settings.ligament_alert_mm)
        pitch = max((_pitch(b)[1] for b, t in zip(bands, touched) if t), default=0)
        top = math.floor(pitch - settings.hole_alert_mm) - first + 1
        make = lambda n: _barred(scene, bands, touched, first + n - 1)  # noqa: E731
        describe = lambda n: {"bar_mm": first + n - 1, "pitch_mm": round(pitch, 1)}  # noqa: E731
    else:
        top = sum(len(t) for t in touched)
        make = lambda n: _closed(scene, bands, touched, n)  # noqa: E731
        describe = lambda n: {"closed": n}  # noqa: E731
    if top < 1:
        return None
    for _ in range(MAX_ROUNDS):
        found = _least(1, top, lambda n: scene.held(make(n)[0]))
        if found is None:
            return None
        geometries, count = make(found)
        rows = scene.full(geometries)
        if all(rows[i]["verdict"] == "met" for i in scene.wanted):
            return geometries, count, describe(found), rows
        # The worst place moved with the drawing: search again with it in sight.
        for i in scene.wanted:
            scene.places[i].add(rows[i]["offset"])
    return None


def _floor(scene, bands, touched):
    """What stays visible with every opening of the band closed, and what lets it through."""
    solid = [_rebuilt(scene, n, dict.fromkeys(t, Polygon())) for n, t in enumerate(touched)]
    rows = scene.full(solid)
    for i in scene.wanted:
        if rows[i]["verdict"] != "met":
            parts = rows[i]["breakdown"]
            return {
                "name": rows[i]["name"],
                "visible_percent": 100 * rows[i]["visible_fraction"],
                "limit_percent": rows[i]["limit"]["visible_percent"],
                "through_gap_percent": 100 * parts["through_gap"],
                "around_frame_percent": 100 * parts["around_frame"],
                "through_cutout_percent": 100 * parts["through_cutout"],
            }
    return None


def _conflicts(before, after, rows, was):
    """What the added metal turns against the user: rules newly broken, points newly to examine, views closed.
    A blocking one leaves a need or a rule unmet; the others are for the workshop to look at."""
    found = []
    for old, new in zip(before, after):
        gained = Counter(f["code"] for f in new["findings"]) - Counter(f["code"] for f in old["findings"])
        for code, count in gained.items():
            finding = next(f for f in new["findings"] if f["code"] == code)
            text = f"{finding['message']} ({count} fois)" if count > 1 else finding["message"]
            found.append({"message": text, "blocking": finding["severity"] == "error" or code in verdict.BLOCKING})
    for old, new in zip(was, rows):
        if new["limit"] and new["limit"]["sense"] == "at_least" and old["verdict"] == "met" != new["verdict"]:
            text = f"« {new['name']} » demande une vue ouverte, qui n’est plus tenue."
            found.append({"message": text, "blocking": True})
    unique = {row["message"]: row for row in found}
    return sorted(unique.values(), key=lambda row: not row["blocking"])


def _prepare(root, panel, preserved_zones):
    scene = _Scene(root)
    settings = scene.settings
    if type(panel) is not int or not 1 <= panel <= settings.panels:
        raise InputError("Panneau inconnu.")
    _, preserved = corrections._preserved_rects(preserved_zones, settings)
    bands = scene.bands()
    return scene, bands, _touched(scene, bands, panel, preserved), preserved


def propose(root, *, panel=1, preserved_zones=None):
    """The variants that hold the need, measured and analysed. Writes nothing."""
    from .cutting_workflow import prepare_project_analysis

    scene, bands, touched, preserved = _prepare(root, panel, preserved_zones)
    settings, was = scene.settings, scene.state["situations"]
    step = settings.panel_width_mm + settings.gap_mm
    answer = {
        "schema_version": 1,
        "purpose": "privacy_variants_not_applied",
        "base_revision": scene.revision["id"],
        "wanted": [was[i]["name"] for i in scene.wanted],
        # In the coordinates of the whole assembly, as the drawings below.
        "assembly_mm": [settings.width_mm, settings.panel_height_mm],
        "bands_mm": [
            [b.bounds[0] + n * step, b.bounds[1], b.bounds[2] - b.bounds[0], b.bounds[3] - b.bounds[1]]
            for n, b in enumerate(bands) if not b.is_empty
        ],
        "limiting": _floor(scene, bands, touched),
        "variants": [],
        "refused": [],
    }
    if answer["limiting"]:
        return answer
    analysis = prepare_project_analysis(scene.root, settings, project=scene.project)
    before = [_summary(analysis.analyze(g)) for g in scene.before]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "assembly.svg"
        for kind, label in KINDS.items():
            found = _search(scene, bands, touched, kind)
            if found is None:
                answer["refused"].append({"kind": kind, "label": label, "reason": REFUSALS[kind]})
                continue
            geometries, count, parameters, rows = found
            if kind == "shrink" and all(_is_filled(scene, bands, touched, n, g) for n, g in enumerate(geometries)):
                answer["refused"].append({"kind": kind, "label": label, "reason": "Il faudrait les resserrer jusqu’à les fermer."})
                continue
            corrections.check_preserved(scene.before[panel - 1], geometries[panel - 1], preserved, "apply")
            reports = [analysis.analyze(g) for g in geometries]
            overall, after = verdict.combine([r["verdict"] for r in reports]), [_summary(r) for r in reports]
            total = lambda reports, key: sum(r[key] for r in reports)  # noqa: E731
            answer["variants"].append({
                "kind": kind,
                "label": label,
                "parameters": parameters,
                "openings_changed": count,
                "mass_delta_kg": total(after, "mass_kg") - total(before, "mass_kg"),
                "cut_length_delta_mm": total(after, "cut_length_mm") - total(before, "cut_length_mm"),
                "added_metal_mm2": total(after, "metal_area_mm2") - total(before, "metal_area_mm2"),
                # The verdict the application will give, wind included: more metal also takes more wind.
                "verdict": {key: overall[key] for key in ("status", "label")},
                "conflicts": _conflicts(before, after, rows, was),
                "situations": [{"name": new["name"], "verdict": new["verdict"], "before_percent": 100 * old["visible_fraction"],
                                "after_percent": 100 * new["visible_fraction"]} for old, new in zip(was, rows)],
                "assembly_svg": write_svg(
                    path, unary_union([translate(g, n * step) for n, g in enumerate(geometries)]),
                    settings.width_mm, settings.panel_height_mm,
                ),
            })
    # Those that hold both the need and the rules come first.
    answer["variants"].sort(key=lambda v: any(row["blocking"] for row in v["conflicts"]))
    return answer


def apply(root, kind, expected_revision, *, panel=1, preserved_zones=None):
    """Make one variant the drawing, analyse it and measure the same need again. Undone like any correction."""
    if kind not in KINDS:
        raise InputError("Variante de densification inconnue.")
    with projects.project_writer(root) as root:
        scene, bands, touched, preserved = _prepare(root, panel, preserved_zones)
        if scene.revision["id"] != expected_revision:
            raise InputError("Le dessin a changé : comparez de nouveau les variantes.")
        found = _search(scene, bands, touched, kind)
        if found is None:
            raise InputError("Cette variante ne tient plus le besoin.")
        corrections.check_preserved(scene.before[panel - 1], found[0][panel - 1], preserved, "apply")
        corrections.store_drawing(scene.root, scene.project, scene.settings, found[0], "privacy-" + uuid.uuid4().hex[:12])
        projects.analyze_project(scene.root)
        return privacy_record.measure(scene.root, scene.need)["project_snapshot"]

