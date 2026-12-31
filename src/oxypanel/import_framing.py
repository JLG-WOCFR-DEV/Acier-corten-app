"""Explicit uniform framing of an image or SVG; the source is never resampled or rewritten."""

from dataclasses import asdict, dataclass
import math

from shapely.affinity import affine_transform
from shapely.geometry import box

from .geometry import surfaces
from .mechanical_case import strict
from .model import InputError, Settings
from .site_conditions import check_embedment


MIN_PLACE_ZOOM = 0.02


@dataclass(frozen=True)
class Framing:
    mode: str
    position_x: float = 0.5
    position_y: float = 0.5
    zoom: float = 1
    margin: float = 0
    motif: str = "metal"

    def __post_init__(self):
        if self.mode not in ("crop", "pad", "adapt", "place"):
            raise InputError("Choix de cadrage inconnu.", code="schema")
        if self.motif not in ("metal", "cut"):
            raise InputError("Rôle du motif inconnu.", code="schema")
        for key, value in asdict(self).items():
            if key in ("mode", "motif"):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise InputError("Valeur de cadrage invalide.", code="schema")
        if (
            not 0 <= self.position_x <= 1
            or not 0 <= self.position_y <= 1
            or not (MIN_PLACE_ZOOM if self.mode == "place" else 1) <= self.zoom <= 10
            or not 0 <= self.margin <= 0.45
            or (self.mode not in ("crop", "place") and self.zoom != 1)
            or (self.mode != "pad" and self.margin != 0)
            or (self.mode == "adapt" and (self.position_x != 0.5 or self.position_y != 0.5))
        ):
            raise InputError("Cadrage hors limites.", code="schema")


def validate(value):
    if not isinstance(value, dict) or set(value) != {"schema_version", "source_sha256", "options"}:
        raise InputError("Cadrage incomplet.", code="schema")
    sha = value["source_sha256"]
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or not isinstance(sha, str)
        or len(sha) != 64
        or any(c not in "0123456789abcdef" for c in sha)
    ):
        raise InputError("Identité de cadrage invalide.", code="schema")
    return strict(Framing, value["options"])


def active(project):
    value = project.get("import_framing")
    return value if value and value["source_sha256"] == project["source"]["sha256"] else None


def context(settings, raster, framing=None):
    value = {"settings": settings, "raster": raster}
    if framing is not None:
        value["import_framing"] = framing
    return value


def source_box(info):
    """Source extent in its own units: pixels for an image, user units of the viewBox for an SVG."""
    if info.get("status") == "known" and info.get("format") == "raster" and info.get("units") == "px":
        return 0, 0, info["width"], info["height"]
    if info.get("status") == "known" and info.get("format") == "svg" and info.get("viewport"):
        return tuple(info["viewport"])
    raise InputError("Cadrage disponible pour une image PNG, JPEG ou WebP, ou un SVG lisible.", code="raster_invalid")


def mapping(info, settings, framing):
    options = validate(framing)
    vx, vy, sw, sh = source_box(info)
    width, height = settings.width_mm, settings.panel_height_mm
    if not all(math.isfinite(v) and v > 0 for v in (sw, sh, width, height)) or not all(map(math.isfinite, (vx, vy))):
        raise InputError("Dimensions de cadrage hors limites numériques.", code="schema")
    if options.mode == "adapt":
        scale = width / sw
        if not math.isclose(scale * sh, height, rel_tol=1e-9, abs_tol=1e-9):
            raise InputError("Le format adapté doit garder les proportions de l’image.", code="import_framing_ratio")
        x = y = 0
    elif options.mode == "crop":
        scale = max(width / sw, height / sh) * options.zoom
        x, y = (width - sw * scale) * options.position_x, (height - sh * scale) * options.position_y
    elif options.mode == "place":
        scale = min(width / sw, height / sh) * options.zoom
        x, y = width * options.position_x - sw * scale / 2, height * options.position_y - sh * scale / 2
    else:
        margin = options.margin
        scale = min(width * (1 - 2 * margin) / sw, height * (1 - 2 * margin) / sh)
        x = width * margin + (width * (1 - 2 * margin) - sw * scale) * options.position_x
        y = height * margin + (height * (1 - 2 * margin) - sh * scale) * options.position_y
    local = [scale, 0, 0, scale, x, y]
    forward = [scale, 0, 0, scale, x - vx * scale, y - vy * scale]
    if not all(math.isfinite(v) for v in forward) or scale <= 0:
        raise InputError("Échelle de cadrage hors limites numériques.", code="schema")
    inverse = [1 / scale, 0, 0, 1 / scale, vx - x / scale, vy - y / scale]
    visible = [max(0, -x / scale), max(0, -y / scale), min(sw, (width - x) / scale), min(sh, (height - y) / scale)]
    if visible[0] >= visible[2] or visible[1] >= visible[3]:
        raise InputError("Le motif est entièrement hors de la plaque.", code="import_framing_outside")
    return {
        "physical_mapping": {"matrix": forward, "inverse": inverse, "mm_per_unit": scale},
        "source_matrix": local,
        "framing": {
            **framing,
            "kind": "ImportFraming",
            "source_bounds_mm": [x, y, x + sw * scale, y + sh * scale],
            "visible_input_box": visible,
            "clipped": any(abs(a - b) > 1e-8 for a, b in zip(visible, [0, 0, sw, sh])),
            "margin_fill": "metal" if options.motif == "cut" else "void",
            "recovery": "input",
        },
    }


def transform(geometry, mapping_record, settings):
    """Map geometry read relative to the source box onto the composition, then clip it to the plate."""
    a, b, c, d, e, f = mapping_record.get("source_matrix", mapping_record["physical_mapping"]["matrix"])
    transformed = affine_transform(geometry, [a, c, b, d, e, f])
    plate = box(0, 0, settings.width_mm, settings.panel_height_mm)
    if mapping_record.get("framing", {}).get("options", {}).get("motif") == "cut":
        return plate.difference(transformed)
    return surfaces(transformed.intersection(plate))


def read_framed(traced, info, settings, framing):
    """The drawing traced from an image, placed on the plate, with its mapping."""
    from .svg import read_svg

    record = mapping(info, settings, framing)
    return transform(read_svg(traced, info["width"], info["height"], 0.001), record, settings), record


def set_framing(root, expected_updated_utc, expected_source_sha256, options, dimensions):
    from . import projects
    from .source_import import metadata

    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        if project.get("updated_utc") != expected_updated_utc or project["source"]["sha256"] != expected_source_sha256:
            raise InputError("Le projet a changé : rouvrez-le avant de cadrer.", code="import_framing_conflict")
        if not isinstance(dimensions, dict) or set(dimensions) != {
            "panel_width_mm",
            "panel_height_mm",
            "panels",
            "gap_mm",
        }:
            raise InputError("Dimensions de cadrage incomplètes.", code="schema")
        if (
            any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in dimensions.values()
            )
            or type(dimensions["panels"]) is not int
        ):
            raise InputError("Dimensions de cadrage invalides.", code="schema")
        framing = {
            "schema_version": 1,
            "source_sha256": expected_source_sha256,
            "options": asdict(strict(Framing, options)),
        }
        settings = strict(Settings, {**project["settings"], **dimensions})
        check_embedment(project.get("site"), settings.panel_height_mm)
        info = metadata(projects.local_file(root, project["source"]["path"]))
        mapping(info, settings, framing)
        project["settings"] = asdict(settings)
        project["import_framing"] = framing
        project["dirty"] = True
        projects.save(root, project)
        return projects.snapshot(root)
