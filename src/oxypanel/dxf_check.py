"""Named checks of a written DXF, read back from its own bytes and compared with the nominal piece.

`dxf.compare` says whether two shapes match; these checks say which property of the file fails and where,
because a workshop reads units, layers and directions that a shape comparison never sees. The nominal
contour is the reference: the application applies no kerf compensation, so a shifted contour is refused.
"""

import math

import numpy as np
import shapely
from shapely import STRtree, affinity
from shapely.errors import GEOSException

from .dxf import INNER_LAYER, OUTER_LAYER, compare, entity_counts, entity_ring, region
from .geometry import polygons
from .model import InputError

CHECKS = {
    "unit": "Unité",
    "entities": "Entités de découpe",
    "closed": "Contours fermés",
    "duplicates": "Traits en double",
    "crossings": "Croisements et tangences",
    "topology": "Pièces et ouvertures",
    "box": "Encombrement",
    "deviation": "Écart au dessin",
    "layers": "Calques",
    "direction": "Sens de parcours",
}
UNITS = {0: "sans unité", 1: "en pouces", 2: "en pieds", 5: "en centimètres", 6: "en mètres"}
UNNAMED = "Contrôle DXF non passé"


def _mm(value):
    return f"{value:.2f}".replace(".", ",")


def _size(width, height):
    return " × ".join(f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") for v in (width, height)) + " mm"


def _many(count, noun):
    return f"{count} {noun}{'s' if count > 1 else ''}"


def _place(point, height_mm):
    """A physical point (origin at the lower left) in the drawing's coordinates, y from the top."""
    return [round(float(point[0]), 3), round(float(height_mm - point[1]), 3)]


def _where(position):
    return f"près de x {position[0]:.0f}, y {position[1]:.0f} mm"


class _Checks:
    def __init__(self, height_mm):
        self.height_mm = height_mm
        self.found = {}

    def ok(self, key, detail):
        self.found.setdefault(key, {"id": key, "passed": True, "detail": detail})

    def fail(self, key, detail, point=None):
        entry = {"id": key, "passed": False, "detail": detail}
        if point is not None:
            entry["position_mm"] = _place(point, self.height_mm)
            entry["detail"] = f"{detail}, {_where(entry['position_mm'])}"
        if self.found.get(key, {"passed": True})["passed"]:
            self.found[key] = entry

    def result(self, roundtrip=None):
        rows = [self.found.get(key, {"id": key, "passed": None, "detail": "non contrôlé"}) for key in CHECKS]
        passed = all(row["passed"] for row in rows) and bool(roundtrip and roundtrip["passed"])
        return {**(roundtrip or {}), "passed": passed, "checks": rows}


def _closed(entities, checks):
    for entity in entities:
        if entity.dxftype() == "LWPOLYLINE" and not entity.closed:
            start = entity.get_points("xy")[0] if len(entity) else (0, 0)
            checks.fail("closed", "Contour ouvert", start)


def _contacts(rings, checks):
    """Duplicated, self-crossing and touching contours, each named for itself."""
    shapes = np.array([shapely.LinearRing(ring) for ring in rings], dtype=object)
    faces = shapely.polygons(shapes)
    for index in np.flatnonzero(~shapely.is_valid(faces) | (shapely.area(faces) <= 1e-10)):
        checks.fail("crossings", "Contour qui se croise ou sans surface", shapely.get_coordinates(shapes[index])[0])
    pairs = STRtree(shapes).query(shapes, predicate="intersects")
    for i, j in pairs.T[pairs[0] < pairs[1]]:
        meeting = shapely.intersection(shapes[i], shapes[j])
        point = shapely.get_coordinates(meeting)[0]
        if shapely.length(meeting) > 1e-6:
            same = shapely.equals(shapes[i], shapes[j])
            checks.fail("duplicates", "Contour tracé deux fois" if same else "Trait commun à deux contours", point)
        else:
            crossing = shapely.crosses(shapes[i], shapes[j]) and shapely.overlaps(faces[i], faces[j])
            checks.fail("crossings", "Deux contours se croisent" if crossing else "Deux contours se touchent", point)
    return faces


def _directions(entities, rings, faces, checks):
    """Openings clockwise on the inner layer, pieces counter-clockwise on the outer one: one constant kerf side."""
    starts = shapely.points([ring[0] for ring in rings])
    depth = np.zeros(len(rings), dtype=int)
    inside, _ = STRtree(faces).query(starts, predicate="within")
    np.add.at(depth, inside, 1)
    turning = [shapely.LinearRing(ring).is_ccw for ring in rings]
    counts = {INNER_LAYER: 0, OUTER_LAYER: 0}
    for entity, ring, level, ccw in zip(entities, rings, depth, turning, strict=True):
        outer = level % 2 == 0
        expected = OUTER_LAYER if outer else INNER_LAYER
        role = "Bord de pièce" if outer else "Ouverture"
        if entity.dxf.layer != expected:
            checks.fail("layers", f"{role} sur le calque « {entity.dxf.layer} » au lieu de « {expected} »", ring[0])
        else:
            counts[expected] += 1
        # A circle has no direction of its own in a DXF.
        if entity.dxftype() != "CIRCLE" and bool(ccw) != outer:
            checks.fail("direction", f"{role} parcouru{'' if outer else 'e'} dans le mauvais sens", ring[0])
    checks.ok("layers", f"{_many(counts[INNER_LAYER], 'intérieur')}, {_many(counts[OUTER_LAYER], 'extérieur')}")
    checks.ok("direction", "ouvertures horaires, bords antihoraires")


def _hidden_layers(doc, entities, checks):
    for name in {entity.dxf.layer for entity in entities}:
        if name in doc.layers and (doc.layers.get(name).is_off() or doc.layers.get(name).is_frozen()):
            checks.fail("layers", f"Calque « {name} » masqué")


def _box(nominal, reread, tolerance_mm, checks):
    before, after = np.array(nominal.bounds), np.array(reread.bounds)
    sizes = [(b[2] - b[0], b[3] - b[1]) for b in (before, after)]
    detail = _size(*sizes[1])
    if np.max(np.abs(before - after)) <= tolerance_mm:
        checks.ok("box", detail)
        return
    ratio = sizes[1][0] / sizes[0][0] if sizes[0][0] else 0
    wanted = _size(*sizes[0])
    if math.isclose(ratio, 1 / 25.4, rel_tol=1e-3) or math.isclose(ratio, 25.4, rel_tol=1e-3):
        checks.fail("box", f"Cotes en pouces : {detail} au lieu de {wanted}")
    elif max(abs(a - b) for a, b in zip(*sizes, strict=True)) <= tolerance_mm:
        checks.fail("box", f"Pièce déplacée de {_mm(np.max(np.abs(before - after)))} mm")
    else:
        checks.fail("box", f"{detail} au lieu de {wanted}")


def _topology(nominal, reread, checks):
    def count(shape):
        parts = polygons(shape)
        return len(parts), sum(len(p.interiors) for p in parts)

    before, after = count(nominal), count(reread)
    if before == after:
        checks.ok("topology", f"{_many(after[0], 'pièce')}, {_many(after[1], 'ouverture')}")
        return
    # The first opening of the drawing that the file no longer cuts, or the first one it adds.
    first, second = (nominal, reread) if before[1] >= after[1] else (reread, nominal)
    centres = [shapely.Polygon(ring).representative_point() for p in polygons(first) for ring in p.interiors]
    lost = next((point for point in centres if second.contains(point)), None)
    checks.fail(
        "topology",
        f"{_many(after[0], 'pièce')} et {_many(after[1], 'ouverture')} au lieu de {before[0]} et {before[1]}",
        (lost.x, lost.y) if lost else None,
    )


def _cause(nominal, reread, tolerance_mm):
    """What turns the drawing into this file, tried only once the contours are known to differ."""

    def same(shape):
        # The same tests as the comparison itself, on the candidate explanation.
        try:
            return compare(shape, reread, tolerance_mm)["passed"]
        except GEOSException:
            return False

    x0, y0, x1, y1 = nominal.bounds
    for factors, side in (((-1, 1), "gauche-droite"), ((1, -1), "haut-bas")):
        turned = affinity.scale(nominal, *factors, origin=((x0 + x1) / 2, (y0 + y1) / 2))
        # Turned about any axis: the box says where the piece went, this says that it was turned.
        if same(affinity.translate(turned, reread.bounds[0] - x0, reread.bounds[1] - y0)):
            return f"Dessin en miroir {side}"
    shift = (reread.area - nominal.area) / nominal.length
    if abs(shift) > tolerance_mm / 4 and same(nominal.buffer(shift, join_style="mitre")):
        return f"Contours décalés de {_mm(abs(shift))} mm sans consigne de l’atelier"
    return None


def inspect(path, geometry, height_mm, tolerance_mm, *, return_arcs=False):
    """Every named check of the file at `path` against the nominal `geometry`; never raises on a bad file.

    With `return_arcs`, also the entity counts of `dxf.dxf_arcs` (None for an unreadable file), without a second read.
    """
    import ezdxf

    checks = _Checks(height_mm)
    counts = None
    try:
        doc = ezdxf.readfile(path)
    except (OSError, ezdxf.DXFError) as error:
        checks.fail("entities", f"Fichier illisible ({type(error).__name__})")
        result = checks.result()
    else:
        result = _inspect(doc, checks, geometry, tolerance_mm)
        if return_arcs:
            counts = entity_counts(doc.modelspace())
    return (result, counts) if return_arcs else result


def _inspect(doc, checks, geometry, tolerance_mm):
    if doc.units == 4:
        checks.ok("unit", "millimètres")
    else:
        checks.fail("unit", f"Fichier {UNITS.get(doc.units, 'dans une autre unité')} au lieu de millimètres")
    audit = doc.audit()
    if audit.errors or audit.fixes:
        checks.fail("entities", "Anomalies relevées par l’audit du fichier")
        return checks.result()
    entities = list(doc.modelspace())
    _closed(entities, checks)
    if not checks.found.get("closed", {"passed": True})["passed"]:
        return checks.result()
    try:
        rings = [entity_ring(entity, tolerance_mm) for entity in entities]
    except InputError as error:
        checks.fail("entities", str(error).removeprefix("DXF : ").rstrip("."))
        return checks.result()
    if not rings:
        checks.fail("entities", "Aucun contour de découpe")
        return checks.result()
    checks.ok("entities", _many(len(rings), "contour"))
    checks.ok("closed", "tous fermés")
    _hidden_layers(doc, entities, checks)
    if any(len(ring) < 4 for ring in rings):
        checks.fail("crossings", "Contour sans surface", next(ring[0] for ring in rings if len(ring) < 4))
        return checks.result()
    faces = _contacts(rings, checks)
    for key, detail in (("duplicates", "aucun"), ("crossings", "aucun")):
        checks.ok(key, detail)
    try:
        reread = region(rings)
    except InputError:
        return checks.result()
    _directions(entities, rings, faces, checks)
    nominal = affinity.affine_transform(geometry, [1, 0, 0, -1, 0, checks.height_mm])
    _box(nominal, reread, tolerance_mm, checks)
    _topology(nominal, reread, checks)
    try:
        roundtrip = compare(nominal, reread, tolerance_mm)
    except GEOSException:
        checks.fail("deviation", "Contours non comparables")
        return checks.result()
    detail = f"{_mm(roundtrip['boundary_deviation_mm'])} mm pour {_mm(tolerance_mm)} mm admis"
    if roundtrip["passed"]:
        checks.ok("deviation", detail)
    else:
        checks.fail("deviation", _cause(nominal, reread, tolerance_mm) or detail)
    return checks.result(roundtrip)


def refusal(piece, result):
    """The message that names the piece and the first failed check, followed by the other failures."""
    failed = [row for row in result["checks"] if row["passed"] is False]
    reasons = " ; ".join(f"{CHECKS[row['id']].lower()} : {row['detail']}" for row in failed[:3]) or UNNAMED
    return f"{piece} : DXF non relu. {reasons[0].upper()}{reasons[1:]}."


def verified(path, geometry, height_mm, tolerance_mm, piece):
    """The proof kept with the piece, or a refusal that names the piece and the cause."""
    result = inspect(path, geometry, height_mm, tolerance_mm)
    if not result["passed"]:
        raise InputError(refusal(piece, result), code="dxf_check")
    return result


def proof(path, geometry, settings, piece, recorded):
    """Reread a file already granted by an analysis.

    A revision analysed before the named checks keeps the comparison that granted it: its file may predate
    the layers, and refusing it now would block a dossier whose contours are unchanged.
    """
    if isinstance(recorded, dict) and recorded.get("checks"):
        return verified(path, geometry, settings.panel_height_mm, settings.tolerance_mm, piece)
    from .dxf import read_dxf

    return compare(geometry, read_dxf(path, settings.panel_height_mm, settings.tolerance_mm), settings.tolerance_mm)
