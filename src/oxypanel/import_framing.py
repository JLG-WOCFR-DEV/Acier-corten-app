"""Explicit uniform raster framing; source pixels are never resampled or rewritten."""

from dataclasses import asdict, dataclass
import math

from shapely.affinity import affine_transform
from shapely.geometry import box

from .mechanical_case import strict
from .model import InputError, Settings


@dataclass(frozen=True)
class Framing:
    mode: str
    position_x: float = 0.5
    position_y: float = 0.5
    zoom: float = 1
    margin: float = 0

    def __post_init__(self):
        if self.mode not in ("crop", "pad", "adapt"):
            raise InputError("Choix de cadrage inconnu.", code="schema")
        for key, value in asdict(self).items():
            if key == "mode":
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise InputError("Valeur de cadrage invalide.", code="schema")
        if (
            not 0 <= self.position_x <= 1
            or not 0 <= self.position_y <= 1
            or not 1 <= self.zoom <= 10
            or not 0 <= self.margin <= 0.45
            or (self.mode != "crop" and self.zoom != 1)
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


def mapping(info, settings, framing):
    options = validate(framing)
    if info["status"] != "known" or info["format"] != "raster" or info["units"] != "px":
        raise InputError("Cadrage disponible pour une image PNG/JPEG lisible.", code="raster_invalid")
    sw, sh = info["width"], info["height"]
    width, height = settings.width_mm, settings.panel_height_mm
    if not all(math.isfinite(v) and v > 0 for v in (sw, sh, width, height)):
        raise InputError("Dimensions de cadrage hors limites numériques.", code="schema")
    if options.mode == "adapt":
        scale = width / sw
        if not math.isclose(scale * sh, height, rel_tol=1e-9, abs_tol=1e-9):
            raise InputError("Le format adapté doit garder les proportions de l’image.", code="import_framing_ratio")
        x = y = 0
    elif options.mode == "crop":
        scale = max(width / sw, height / sh) * options.zoom
        x, y = (width - sw * scale) * options.position_x, (height - sh * scale) * options.position_y
    else:
        margin = options.margin
        scale = min(width * (1 - 2 * margin) / sw, height * (1 - 2 * margin) / sh)
        x = width * margin + (width * (1 - 2 * margin) - sw * scale) * options.position_x
        y = height * margin + (height * (1 - 2 * margin) - sh * scale) * options.position_y
    forward = [scale, 0, 0, scale, x, y]
    if not all(math.isfinite(v) for v in forward) or scale <= 0:
        raise InputError("Échelle de cadrage hors limites numériques.", code="schema")
    inverse = [1 / scale, 0, 0, 1 / scale, -x / scale, -y / scale]
    visible = [max(0, -x / scale), max(0, -y / scale), min(sw, (width - x) / scale), min(sh, (height - y) / scale)]
    return {
        "physical_mapping": {"matrix": forward, "inverse": inverse, "mm_per_unit": scale},
        "framing": {
            **framing,
            "kind": "ImportFraming",
            "source_bounds_mm": [x, y, x + sw * scale, y + sh * scale],
            "visible_input_box": visible,
            "clipped": any(abs(a - b) > 1e-8 for a, b in zip(visible, [0, 0, sw, sh])),
            "margin_fill": "void",
            "recovery": "input",
        },
    }


def transform(geometry, mapping_record, settings):
    a, b, c, d, e, f = mapping_record["physical_mapping"]["matrix"]
    transformed = affine_transform(geometry, [a, c, b, d, e, f])
    return transformed.intersection(box(0, 0, settings.width_mm, settings.panel_height_mm))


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
        info = metadata(projects.local_file(root, project["source"]["path"]))
        mapping(info, settings, framing)
        project["settings"] = asdict(settings)
        project["import_framing"] = framing
        project["dirty"] = True
        projects.save(root, project)
        return projects.snapshot(root)
