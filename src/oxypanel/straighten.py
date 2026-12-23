"""Straightening of a photograph taken at an angle: four corners of the panel, seen face on.

The photograph is never rewritten. The straightened picture is a new source version which keeps the corners,
so the rest of the import (reading, tracing, millimetres) sees an ordinary face-on image.
"""

from dataclasses import asdict
import math
import os
from pathlib import Path
import uuid

from .mechanical_case import file_digest, read_json, strict
from .model import IMAGE_SUFFIXES, InputError, Settings

DIMENSIONS = ("panel_width_mm", "panel_height_mm", "panels", "gap_mm")
# Shortest side of the panel on the photograph, in pixels: below, nothing can be read in it.
MIN_SIDE_PX = 32
# Enough for 0.7 mm per pixel on a 0.9 x 1.8 m panel, and small enough for a refused mask to be cleaned finer.
MAX_PIXELS = 4_000_000


def check_corners(value):
    """Top left, top right, bottom right, bottom left, as fractions of the photograph."""
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise InputError("Placez les quatre coins du panneau.", code="schema")
    corners = []
    for point in value:
        if (
            not isinstance(point, (list, tuple))
            or len(point) != 2
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in point)
        ):
            raise InputError("Un coin est hors de la photo.", code="straighten_corners")
        corners.append([float(v) for v in point])
    for i in range(4):
        a, b, c = corners[i], corners[(i + 1) % 4], corners[(i + 2) % 4]
        # Same turn at every corner: neither crossed, nor folded, nor seen from behind.
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) <= 1e-6:
            raise InputError(
                "Les coins se croisent ou sont alignés : placez-les dans l’ordre, sur les quatre coins du panneau.",
                code="straighten_corners",
            )
    return corners


def homography(points):
    """Coefficients (a..h) of the perspective that sends the unit square onto `points`."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = points
    dx1, dx2, sx = x1 - x2, x3 - x2, x0 - x1 + x2 - x3
    dy1, dy2, sy = y1 - y2, y3 - y2, y0 - y1 + y2 - y3
    area = dx1 * dy2 - dx2 * dy1
    g, h = (sx * dy2 - dx2 * sy) / area, (dx1 * sy - sx * dy1) / area
    return [x1 - x0 + g * x1, x3 - x0 + h * x3, x0, y1 - y0 + g * y1, y3 - y0 + h * y3, y0, g, h]


def _density(matrix, columns, rows):
    """Photograph pixels per straightened pixel where the photograph is coarsest."""
    a, b, c, d, e, f, g, h = matrix
    scales = []
    for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
        w = g * u + h * v + 1
        x, y = (a * u + b * v + c) / w, (d * u + e * v + f) / w
        p, q = (a - g * x) / (columns * w), (b - h * x) / (rows * w)
        r, s = (d - g * y) / (columns * w), (e - h * y) / (rows * w)
        # Smallest stretch of the local map [[p, q], [r, s]].
        total, area = p * p + q * q + r * r + s * s, abs(p * s - q * r)
        scales.append(math.sqrt(max(0.0, (total - math.sqrt(max(0.0, total**2 - 4 * area**2))) / 2)))
    return min(scales)


def straighten(picture, corners, ratio):
    """Face-on picture of the panel whose width is `ratio` times its height, and its record."""
    from PIL import Image

    points = [(x * picture.width, y * picture.height) for x, y in check_corners(corners)]
    top, right, bottom, left = (math.dist(points[i], points[(i + 1) % 4]) for i in range(4))
    if min(top, right, bottom, left) < MIN_SIDE_PX:
        raise InputError(
            "Le panneau est trop petit sur la photo pour être redressé : prenez une photo de plus près.",
            code="straighten_corners",
        )
    # Keep the finest side of the photograph, then bound the result.
    width = max(top, bottom, max(left, right) * ratio)
    reduction = min(1.0, math.sqrt(MAX_PIXELS / (width * width / ratio)))
    if reduction < 1:
        size = [max(1, round(side * reduction)) for side in picture.size]
        points = [(x * size[0] / picture.width, y * size[1] / picture.height) for x, y in points]
        picture = picture.resize(size, Image.Resampling.LANCZOS)
        width *= reduction
    columns, rows = round(width), round(width / ratio)
    if min(columns, rows) < MIN_SIDE_PX or max(columns, rows) > 8192:
        raise InputError("Dimensions du panneau incompatibles avec la photo.", code="straighten_corners")
    matrix = homography(points)
    a, b, c, d, e, f, g, h = matrix
    flat = picture.transform(
        (columns, rows),
        Image.Transform.PERSPECTIVE,
        (a / columns, b / rows, c, d / columns, e / rows, f, g / columns, h / rows),
        Image.Resampling.BICUBIC,
        fillcolor="white",
    )
    return flat, {"size_px": [columns, rows], "density": min(1.0, _density(matrix, columns, rows) / reduction)}


def placement(project):
    """What straightening replaces besides the source, kept so that undoing it gives it back."""
    return {
        "dimensions": {key: project["settings"][key] for key in DIMENSIONS},
        "import_framing": project.get("import_framing"),
    }


def _restore(project, saved):
    project["settings"] = {**project["settings"], **saved["dimensions"]}
    if saved["import_framing"] is None:
        project.pop("import_framing", None)
    else:
        project["import_framing"] = saved["import_framing"]


def _check_placement(saved):
    from .import_framing import validate as validate_framing

    if not isinstance(saved, dict) or set(saved) != {"dimensions", "import_framing"}:
        raise InputError("Redressement illisible.", code="schema")
    if not isinstance(saved["dimensions"], dict) or set(saved["dimensions"]) != set(DIMENSIONS):
        raise InputError("Redressement illisible.", code="schema")
    strict(Settings, saved["dimensions"])
    if saved["import_framing"] is not None:
        validate_framing(saved["import_framing"])


def validate(versions):
    """Every straightened version names the photograph it comes from."""
    for version in versions:
        record = version.get("straightening") if isinstance(version, dict) else None
        if record is None:
            continue
        if (
            not isinstance(record, dict)
            or type(record.get("schema_version")) is not int
            or record["schema_version"] != 1
            or record.get("photo_sha256") != versions[0].get("sha256")
            or not isinstance(record.get("size_px"), list)
            or len(record["size_px"]) != 2
            or any(type(v) is not int or v < 1 for v in record["size_px"])
            or not isinstance(record.get("density"), float)
            or not 0 < record["density"] <= 1
        ):
            raise InputError("Redressement illisible.", code="schema")
        check_corners(record.get("corners"))
        _check_placement(record.get("before"))
        if "after" in record:
            _check_placement(record["after"])


def step(project, cursor, target):
    """Follow a history step across a straightening. Returns whether the project can be analysed as it is."""
    versions = project.get("source_versions", [project["source"]])
    if target < cursor and versions[cursor].get("straightening"):
        record = versions[cursor]["straightening"]
        versions[cursor] = {**versions[cursor], "straightening": {**record, "after": placement(project)}}
        _restore(project, record["before"])
        return record["before"]["import_framing"] is not None or bool(versions[target].get("straightening"))
    if target > cursor and versions[target].get("straightening", {}).get("after"):
        _restore(project, versions[target]["straightening"]["after"])
    return True


def corner_spread(root, version, settings, framing, raster, rules):
    """What the stress of a straightened panel owes to the placement of its corners; None for another source."""
    record = (version or {}).get("straightening")
    if not record:
        return None
    from . import projects
    from .corner_placement import measure

    root = Path(root)
    photo = read_json(root / "project.json")["source_versions"][0]
    material = rules.get("material")
    columns, rows = record["size_px"]
    ratio = settings.width_mm / settings.panel_height_mm
    if round(columns / ratio) != rows:
        # The panel was resized since: keep the proportions the photograph was straightened to.
        ratio = columns / rows
    return measure(
        projects.local_file(root, photo["path"]),
        record["corners"],
        ratio,
        settings,
        framing,
        raster,
        site=rules.get("site"),
        E_MPa=material["E_MPa"] if isinstance(material, dict) else getattr(material, "E_MPa", None),
    )


def straighten_photo(root, expected_updated_utc, expected_source_sha256, corners, dimensions):
    from . import projects
    from .import_framing import Framing
    from .raster import normalized_image
    from .review_journal import _safe
    from .site_conditions import check_embedment

    corners = check_corners(corners)
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        if project.get("updated_utc") != expected_updated_utc or project["source"]["sha256"] != expected_source_sha256:
            raise InputError("Le projet a changé : rouvrez-le avant de redresser.", code="import_framing_conflict")
        versions = project.get("source_versions", [project["source"]])
        cursor = project.get("source_cursor", len(versions) - 1)
        photo = versions[0]
        if any(Path(item["path"]).suffix.lower() not in IMAGE_SUFFIXES for item in (photo, project["source"])):
            raise InputError(
                "Le redressement part de la photo importée : annulez d’abord les corrections du dessin.",
                code="straighten_source",
            )
        if not isinstance(dimensions, dict) or set(dimensions) != set(DIMENSIONS):
            raise InputError("Dimensions du panneau incomplètes.", code="schema")
        settings = strict(Settings, {**project["settings"], **dimensions})
        check_embedment(project.get("site"), settings.panel_height_mm)
        # Always from the photograph: straightening twice does not blur twice.
        picture = normalized_image(projects.local_file(root, photo["path"]))
        flat, record = straighten(picture, corners, settings.width_mm / settings.panel_height_mm)
        relative = "sources/straightened-" + uuid.uuid4().hex[:12] + ".png"
        target = _safe(root, relative)
        try:
            with target.open("xb") as stream:
                flat.save(stream, format="PNG")
                stream.flush()
                os.fsync(stream.fileno())
            sha = file_digest(target)
            version = {
                "path": relative,
                "original_name": photo["original_name"],
                "sha256": sha,
                "straightening": {
                    "schema_version": 1,
                    "photo_sha256": photo["sha256"],
                    "corners": corners,
                    **record,
                    "before": placement(project),
                },
            }
            project["source_versions"] = versions[: cursor + 1] + [version]
            project["source_cursor"] = cursor + 1
            project["source"] = version
            project["settings"] = asdict(settings)
            # Whole pixels leave a ratio within one pixel of the panel's: an explicit framing fills the plate.
            project["import_framing"] = {
                "schema_version": 1,
                "source_sha256": sha,
                "options": asdict(Framing("crop")),
            }
            project["dirty"] = True
            projects.save(root, project)
        except BaseException:
            # Nothing refers to the picture unless the project was saved.
            if read_json(root / "project.json")["source"]["path"] != relative:
                target.unlink(missing_ok=True)
            raise
        return projects.snapshot(root)
