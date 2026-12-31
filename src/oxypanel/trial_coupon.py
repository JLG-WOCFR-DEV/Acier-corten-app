"""Trial coupon: graded series on both sides of each provisional threshold, at full size.

Four separate pieces. The first holds plain figures to measure, with nothing near a limit, so a poor cut can be
told from a wrong scale. The others hold specimens that are sometimes below a threshold on purpose: they are
trials for the workshop to judge, and nothing here approves them. Identifiers live on the sheet, never in the
cutting contours; one clipped corner gives the orientation of each piece.
"""

import math
from html import escape

from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from .flatness import DEFAULTS
from .geometry import polygons
from .laser_zones import _cited, _rule
from .model import InputError

SERIES = ("bridges", "necks", "slots", "tips", "radii", "density", "bamboo")
STEPS = {"wide": (0.5, 0.75, 1.0, 1.25, 1.5), "narrow": (0.8, 0.9, 1.0, 1.1, 1.2)}
# A density window is a large patch: three of them already frame the threshold.
PATCH_STEPS = {"wide": (0.7, 1.0, 1.3), "narrow": (0.85, 1.0, 1.15)}
# Below this angle the analysis reports the tip of an opening as too fine to cut.
TIP_ANGLE_DEG = 30.0
FREE_MM = 40.0
CLIP_MM = 8.0
LABEL_MM = 4.0
NOTES = [
    "Repères provisoires sauf mention contraire : l’atelier peut remplacer toute valeur avant la découpe.",
    "Les éprouvettes sous le repère sont volontaires. Elles servent d’essai et ne valident rien.",
    "Un bon coupon ne vaut que pour sa nuance, son épaisseur, son ordre de coupe et sa fixation.",
    "Contours nominaux : aucune compensation du trait de coupe.",
]


def read_choices(value):
    if not isinstance(value, dict) or set(value) != {"series", "step"}:
        raise InputError("Choix du coupon : séries et écart attendus.")
    series = value["series"]
    if not isinstance(series, list) or not series or any(name not in SERIES for name in series) or len(set(series)) != len(series):
        raise InputError("Choix du coupon : au moins une série connue, sans doublon.")
    if value["step"] not in STEPS:
        raise InputError("Choix du coupon : écart « wide » ou « narrow » attendu.")
    return {"series": [name for name in SERIES if name in series], "step": value["step"]}


def _own(value, label):
    return value, {**_rule("default", "provisional"), "label": f"{label}, provisoire"}


def _threshold(rule):
    return float(rule["threshold_mm"]), _cited(rule)


class _Sheet:
    """What every piece needs: the clear sizes that keep one variable per specimen, and the specimens."""

    def __init__(self, rules, inner_radius, thickness_mm):
        self.rules = rules
        self.bridge, self.bridge_rule = _threshold(rules["bridges"])
        self.hole, self.hole_rule = _threshold(rules["holes"])
        # Metal and openings that are not under trial stay well clear of their own thresholds.
        self.metal = max(2 * self.bridge, 2 * float(rules["borders"]["threshold_mm"]), 12.0)
        self.clear = max(4 * self.hole, 14.0)
        self.inner_radius = inner_radius
        self.thickness_mm = thickness_mm
        self.pieces, self.series, self.specimens, self.omitted = [], [], [], []

    def piece(self, key, title, role, width, height, holes):
        plate = Polygon([(CLIP_MM, 0), (width, 0), (width, height), (0, height), (0, CLIP_MM)])
        shape = plate.difference(unary_union(holes))
        if len(polygons(shape)) != 1 or not shape.is_valid:
            raise InputError(f"Coupon : la pièce « {title} » n’est pas d’un seul tenant.")
        self.pieces.append({"key": key, "title": title, "role": role, "width_mm": width, "height_mm": height,
                            "geometry": shape})

    def add(self, key, code, title, quantity, unit, threshold, rule, piece):
        self.series.append({"key": key, "code": code, "title": title, "quantity": quantity, "unit": unit,
                            "threshold": threshold, "rule": rule, "piece": piece})

    def specimen(self, code, number, piece, nominal, unit, quantity, position, threshold=None, label=None):
        side = None
        if threshold is not None:
            side = "at" if abs(nominal - threshold) < 1e-6 else "below" if nominal < threshold else "above"
        self.specimens.append({"id": f"{code}{number}", "piece": piece, "quantity": quantity, "nominal": nominal,
                               "unit": unit, "side": side, "position_mm": [round(v, 3) for v in position],
                               "label_mm": [round(v, 3) for v in label or position]})


def _graded(threshold, step):
    return [threshold if factor == 1 else round(threshold * factor, 2) for factor in STEPS[step]]


def _references(sheet):
    m = sheet.metal
    width = 120 + 2 * m
    first, second = box(m, m, m + 20, m + 20), box(m + 40, m, m + 60, m + 20)
    disc = Point(m + 90, m + 10).buffer(10, quad_segs=32)
    y = m + 20 + m + 10
    left, right = Point(m + 10, y).buffer(5, quad_segs=32), Point(m + 110, y).buffer(5, quad_segs=32)
    height = y + 5 + m
    sheet.piece("references", "Références de mesure", "reference", width, height, [first, second, disc, left, right])
    for number, (nominal, quantity, position, label) in enumerate([
        (20.0, "Côté du carré ajouré", (m + 10, m + 10), (m + 10, m + 20 + LABEL_MM)),
        (20.0, "Métal entre les deux carrés", (m + 30, m + 10), None),
        (20.0, "Diamètre du cercle", (m + 90, m + 10), (m + 90, m + 20 + LABEL_MM)),
        (100.0, "Entraxe des deux petits trous", (m + 60, y), None),
        (width, "Largeur de la pièce", (width / 2, height - m / 2), None),
        (height, "Hauteur de la pièce", (width - m / 2, height / 2), None),
    ], 1):
        sheet.specimen("M", number, "references", nominal, "mm", quantity, position, label=label)


def _bridge_row(sheet, values, y):
    x, holes = sheet.metal, []
    for i in range(len(values) + 1):
        holes.append(box(x, y, x + sheet.clear, y + FREE_MM))
        x += sheet.clear
        if i < len(values):
            sheet.specimen("P", i + 1, "graded", values[i], "mm", "Largeur du pont", (x + values[i] / 2, y + FREE_MM / 2), sheet.bridge,
                           (x + values[i] / 2, y + FREE_MM + LABEL_MM))
            x += values[i]
    return holes, x, FREE_MM


def _neck_row(sheet, values, y):
    radius = max(9.0, sheet.clear / 2)
    x, holes = sheet.metal + radius, []
    for i in range(len(values) + 1):
        holes.append(Point(x, y + radius).buffer(radius, quad_segs=32))
        if i < len(values):
            sheet.specimen("C", i + 1, "graded", values[i], "mm", "Métal le plus étroit entre deux cercles",
                           (x + radius + values[i] / 2, y + radius), sheet.bridge,
                           (x + radius + values[i] / 2, y + 2 * radius + LABEL_MM))
            x += 2 * radius + values[i]
    return holes, x + radius, 2 * radius


def _slot_row(sheet, values, threshold, y):
    x, holes = sheet.metal, []
    for i, value in enumerate(values):
        holes.append(box(x, y, x + value, y + FREE_MM))
        sheet.specimen("F", i + 1, "graded", value, "mm", "Largeur de la fente", (x + value / 2, y + FREE_MM / 2), threshold,
                       (x + value / 2, y + FREE_MM + LABEL_MM))
        x += value + sheet.metal
    return holes, x - sheet.metal, FREE_MM


def _tip_row(sheet, values, y):
    x, holes = sheet.metal, []
    for i, value in enumerate(values):
        half = FREE_MM * math.tan(math.radians(value / 2))
        holes.append(Polygon([(x + half, y), (x + 2 * half, y + FREE_MM), (x, y + FREE_MM)]))
        sheet.specimen("T", i + 1, "graded", value, "°", "Angle de la pointe", (x + half, y), TIP_ANGLE_DEG,
                       (x + half, y + FREE_MM + LABEL_MM))
        x += 2 * half + sheet.metal
    return holes, x - sheet.metal, FREE_MM


def _radius_row(sheet, values, threshold, y):
    side, holes, x = max(24.0, 4 * max(values)), [], sheet.metal
    for i, value in enumerate(values):
        holes.append(box(x, y, x + side, y + side).buffer(-value).buffer(value, quad_segs=16))
        sheet.specimen("A", i + 1, "graded", value, "mm", "Rayon des quatre angles", (x, y), threshold,
                       (x + side / 2, y + side + LABEL_MM))
        x += side + sheet.metal
    return holes, x - sheet.metal, side


def _graded_piece(sheet, series, step):
    rows = []
    if "bridges" in series:
        sheet.add("bridges", "P", "Ponts", "Largeur", "mm", sheet.bridge, sheet.bridge_rule, "graded")
        rows.append(lambda y: _bridge_row(sheet, _graded(sheet.bridge, step), y))
    if "necks" in series:
        sheet.add("necks", "C", "Cols", "Largeur", "mm", sheet.bridge, sheet.bridge_rule, "graded")
        rows.append(lambda y: _neck_row(sheet, _graded(sheet.bridge, step), y))
    if "slots" in series:
        slot, rule = _threshold(sheet.rules["slots"]) if "slots" in sheet.rules else (sheet.hole, sheet.hole_rule)
        sheet.add("slots", "F", "Fentes", "Largeur", "mm", slot, rule, "graded")
        rows.append(lambda y: _slot_row(sheet, _graded(slot, step), slot, y))
    if "tips" in series:
        angle, rule = _own(TIP_ANGLE_DEG, "repère de l’application pour les pointes d’ouverture")
        sheet.add("tips", "T", "Pointes", "Angle", "°", angle, rule, "graded")
        rows.append(lambda y: _tip_row(sheet, _graded(angle, step), y))
    if "radii" in series:
        radius, rule = sheet.inner_radius or _own(sheet.thickness_mm / 2, "demi-épaisseur, hypothèse de l’application")
        sheet.add("radii", "A", "Rayons d’angle", "Rayon", "mm", radius, rule, "graded")
        rows.append(lambda y: _radius_row(sheet, _graded(radius, step), radius, y))
    if not rows:
        return
    y, width, holes = sheet.metal, 0, []
    for row in rows:
        found, right, height = row(y)
        holes += found
        width = max(width, right)
        y += height + sheet.metal
    sheet.piece("graded", "Séries graduées", "trial", width + sheet.metal, y, holes)


def _density_piece(sheet, step):
    rule = sheet.rules["cut_density"]
    if rule.get("value") is not None:
        limit, cited = float(rule["value"]), _cited(rule)
    else:
        limit, cited = _own(DEFAULTS["cut_density_m_per_m2_per_mm"] * sheet.thickness_mm, "repère de l’application selon l’épaisseur")
    window = float(rule.get("window_mm") or DEFAULTS["window_mm"])
    slot, gap = 1.5 * sheet.hole, 1.5 * sheet.bridge
    rows = max(1, math.ceil(window / 50))
    longest = window / rows - gap
    x, holes, number = sheet.metal, [], 0
    for factor in PATCH_STEPS[step]:
        target = round(limit * factor, 2)
        cut = target * window * window / 1000
        columns = math.ceil(cut / (2 * rows * (longest + slot))) if longest > slot else 0
        length = cut / (2 * rows * columns) - slot if columns else 0
        if length < slot or window / columns - slot < 1.1 * sheet.bridge:
            sheet.omitted.append({"series": "density", "nominal": target, "unit": "m/m²",
                                  "reason": "Ponts trop étroits pour isoler la densité : fenêtre non dessinée."})
            continue
        number += 1
        for i in range(columns):
            for j in range(rows):
                centre = (x + (i + 0.5) * window / columns, sheet.metal + (j + 0.5) * window / rows)
                holes.append(box(centre[0] - slot / 2, centre[1] - length / 2, centre[0] + slot / 2, centre[1] + length / 2))
        sheet.specimen("D", number, "density", target, "m/m²", f"Longueur de coupe dans la fenêtre de {window:.0f} mm",
                       (x + window / 2, sheet.metal + window / 2), limit,
                       (x + window / 2, sheet.metal + window + LABEL_MM))
        x += window + sheet.metal
    if holes:
        sheet.add("density", "D", "Fenêtres de densité", "Longueur de coupe par surface", "m/m²", limit, cited, "density")
        sheet.piece("density", "Fenêtres de densité", "trial", x, window + 2 * sheet.metal, holes)


def _leaf(length, width, stem, neck, side, angle):
    """A bamboo leaf held by one stem: two arcs meeting in a tip, turned upwards, base at the origin."""
    radius = (length**2 / 4 + width**2 / 4) / width
    lens = Point(0, radius - width / 2).buffer(radius, quad_segs=256).intersection(
        Point(0, width / 2 - radius).buffer(radius, quad_segs=256))
    # The stem runs into the leaf until the leaf is wider than any neck under trial.
    leaf = unary_union([affinity.translate(lens, stem + length / 2, 0), box(-neck, -neck / 2, stem + 0.4 * length, neck / 2)])
    leaf = affinity.rotate(leaf, -angle, origin=(0, 0))
    return leaf if side > 0 else affinity.scale(leaf, -1, 1, origin=(0, 0))


def _bamboo_piece(sheet, step):
    values = [sheet.bridge if f == 1 else round(sheet.bridge * f, 2) for f in STEPS[step][1:4]]
    culm = max(26.0, 1.5 * sheet.metal)
    leaf_width = max(18.0, 1.8 * max(values))
    leaf_length, stem, angle = 3.5 * leaf_width, max(14.0, 1.5 * max(values)), 35.0
    pitch = leaf_width + leaf_length * math.sin(math.radians(angle)) / 2 + sheet.clear
    leaves, middles = [], []
    for i, neck in enumerate(values):
        side, y = (1 if i % 2 == 0 else -1), i * pitch
        leaves.append(affinity.translate(_leaf(leaf_length, leaf_width, stem, neck, side, angle), side * culm / 2, y))
        run = 0.65 * stem  # clear of the culm's slanted joint, before the leaf widens
        middles.append((side * (culm / 2 + run * math.cos(math.radians(angle))), y - run * math.sin(math.radians(angle))))
    x0, y0, x1, y1 = unary_union(leaves).bounds
    half = math.ceil(max(-x0, x1) + sheet.clear)
    top, bottom = math.floor(y0 - sheet.clear), math.ceil(y1 + sheet.clear)
    metal = unary_union([box(-culm / 2, top - 5, culm / 2, bottom + 5), *leaves])
    # Rounded joints, as on the real drawing; the middle of each stem keeps its width.
    metal = metal.buffer(1.5, quad_segs=8).buffer(-1.5, quad_segs=8)
    opening = box(-half, top, half, bottom).difference(metal)
    dx, dy = half + sheet.metal, sheet.metal - top
    sheet.add("bamboo", "B", "Attaches de bambou à taille réelle", "Largeur de l’attache", "mm", sheet.bridge, sheet.bridge_rule, "bamboo")
    for i, (neck, (x, y)) in enumerate(zip(values, middles, strict=True), 1):
        sheet.specimen("B", i, "bamboo", neck, "mm", "Largeur de l’attache de la feuille", (x + dx, y + dy), sheet.bridge, (dx, y + dy))
    sheet.piece("bamboo", "Attache de bambou à taille réelle", "trial", 2 * dx, bottom - top + 2 * sheet.metal,
                [affinity.translate(p, dx, dy) for p in polygons(opening)])


def number(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _path(geometry):
    return " ".join(
        "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in list(ring.coords)[:-1]) + "Z"
        for part in polygons(geometry) for ring in (part.exterior, *part.interiors)
    )


def sheet_svg(plan):
    """The dimensioned sheet at scale 1: the pieces, and beside each specimen its identifier and nominal size."""
    width = max(piece["width_mm"] for piece in plan["pieces"]) + 20
    y, body = 8.0, []
    for number_, piece in enumerate(plan["pieces"], 1):
        body.append(f'<text x="10" y="{y + 5:.1f}" font-size="5" font-weight="700">Pièce {number_} · {escape(piece["title"])}'
                    f' · {number(piece["width_mm"])} × {number(piece["height_mm"])} mm</text>')
        y += 9
        body.append(f'<g transform="translate(10 {y:.1f})"><path d="{_path(piece["geometry"])}" fill="#d9d4cc" stroke="#2b2b2b"'
                    ' stroke-width="0.25" fill-rule="evenodd"/>')
        for row in plan["specimens"]:
            if row["piece"] != piece["key"]:
                continue
            x, top = row["label_mm"]
            text = f'{row["id"]} · {number(row["nominal"])}{"°" if row["unit"] == "°" else ""}'
            half = len(text) * 0.85 + 0.8
            body.append(f'<rect x="{x - half:.2f}" y="{top - 2.2:.2f}" width="{2 * half:.2f}" height="4.4" rx="1" fill="#fff"'
                        f' stroke="#7a3b1d" stroke-width="0.2"/><text x="{x:.2f}" y="{top + 1.05:.2f}" font-size="3"'
                        f' text-anchor="middle">{text}</text>')
        body.append("</g>")
        y += piece["height_mm"] + 8
    for note in NOTES:
        body.append(f'<text x="10" y="{y:.1f}" font-size="3.4">{escape(note)}</text>')
        y += 5.5
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.1f}mm" height="{y:.1f}mm" viewBox="0 0 {width:.1f} {y:.1f}"'
            f' font-family="sans-serif" fill="#1f1f1f"><rect width="100%" height="100%" fill="#fff"/>{"".join(body)}</svg>')


def build(rules, thickness_mm, density_kg_m3, choices, inner_radius=None):
    """The pieces, their specimens and the origin of each threshold. `inner_radius`: a declared (value, rule), or None."""
    choices = read_choices(choices)
    sheet = _Sheet(rules, inner_radius, thickness_mm)
    _references(sheet)
    _graded_piece(sheet, choices["series"], choices["step"])
    if "density" in choices["series"]:
        _density_piece(sheet, choices["step"])
    if "bamboo" in choices["series"]:
        _bamboo_piece(sheet, choices["step"])
    for piece in sheet.pieces:
        shape = piece["geometry"]
        piece["cut_length_mm"] = shape.length
        piece["mass_kg"] = shape.area * thickness_mm * density_kg_m3 * 1e-9
    return {"choices": choices, "pieces": sheet.pieces, "series": sheet.series, "specimens": sheet.specimens,
            "omitted": sheet.omitted, "notes": NOTES}
