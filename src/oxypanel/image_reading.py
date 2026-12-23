"""How an image is read as metal and void: which channel is thresholded, and how sure that reading is."""

import base64
import io
import math

from PIL import Image, ImageOps

from .model import InputError

# "light" is the grey level. The two others compare colours whatever the light: rust stands out from foliage
# on the first, warm metal or wood from grey, white or blue on the second. Dark is the red or warm side.
READINGS = ("light", "red_green", "red_blue")
_CHROMA = {"red_green": (1, 3.0), "red_blue": (2, 1.5)}
_MIN_LIGHT = 60  # Sum of the three channels under which a colour is mostly noise.

# Measured on the 60 marketed screens of 2026-12-22, see docs/verification/photos-en-situation-2026-12-23.
DOUBT_SHARE = 0.05  # Share of plain areas whose level is too close to the threshold to be sure.
DOUBT_BAND = 20  # Grey levels around the threshold, less when metal and void are themselves close.
CONFLICT_SHARE = 0.1  # Share of plain areas that a clear colour reading gives the other way round.
EVIDENCE_DOUBT = 0.12  # Doubt above which a colour reading is no evidence against the light.
MIN_CONTRAST = 30  # Grey levels between metal and void under which a colour reading is not evidence.
MAX_SIDE = 1024
THUMBNAIL = 320


def validate(reading):
    if reading not in READINGS:
        raise InputError("Lecture d’image inconnue.", code="schema")
    return reading


def channel(picture, reading="light"):
    """8-bit image in which metal is expected dark; "light" is exactly Pillow's grey level."""
    if validate(reading) == "light":
        return picture.convert("L")
    import numpy as np
    from scipy import ndimage

    colour = np.asarray(picture.convert("RGB")).astype(np.float32)
    other, gain = _CHROMA[reading]
    share = (colour[..., 0] - colour[..., other]) / np.maximum(colour.sum(axis=2), _MIN_LIGHT)
    level = np.round(127.5 * (1 - np.clip(share * gain, -1, 1))).astype(np.uint8)
    # JPEG stores colour more coarsely than light: the median removes that noise and keeps the edges.
    return Image.fromarray(ndimage.median_filter(level, 3))


def automatic_threshold(level):
    """Otsu's threshold, or None for a uniform image."""
    import numpy as np

    count = np.bincount(level.ravel(), minlength=256).astype(float)
    weight, total = count.cumsum(), (count * np.arange(256)).cumsum()
    inside = (weight > 0) & (weight < weight[-1])
    if not inside.any():
        return None
    spread = np.zeros(256)
    spread[inside] = (total[-1] * weight - total * weight[-1])[inside] ** 2 / (weight * (weight[-1] - weight))[inside]
    # Between two well separated tints every threshold is as good: stand in the middle, away from both.
    best = np.flatnonzero(spread >= 0.999 * spread.max())
    return min(254, max(2, int(round((best[0] + best[-1]) / 2)) + 1))


def _measure(level, threshold):
    """Contrast and doubt of one reading, in plain areas: edges are always in between."""
    import numpy as np
    from scipy import ndimage

    metal = level < threshold
    share = float(metal.mean())
    if not 0 < share < 1:
        return None
    value = level.astype(np.float32)
    contrast = float(value[~metal].mean() - value[metal].mean())
    plain = ndimage.binary_erosion(metal, iterations=2, border_value=1) | ndimage.binary_erosion(
        ~metal, iterations=2, border_value=1
    )
    band = min(DOUBT_BAND, contrast / 4)
    doubt = float((np.abs(value - threshold) < band)[plain].mean()) if plain.any() else 1.0
    return {"metal": metal, "plain": plain, "share": share, "contrast": contrast, "doubt": doubt}


def _reduced(picture, box):
    if box is not None:
        left, top, right, bottom = box
        picture = picture.crop((math.floor(left), math.floor(top), math.ceil(right), math.ceil(bottom)))
    if max(picture.size) > MAX_SIDE:
        picture = picture.copy()
        picture.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.BOX)
    return picture


def assess(picture, options, box=None):
    """Is this reading trustworthy inside the framed part of the image? None when nothing suggests otherwise."""
    return _assess(_reduced(picture, box), options)


def _assess(picture, options):
    import numpy as np

    reading = options.get("reading", "light")
    level = channel(picture, reading)
    level = np.asarray(ImageOps.invert(level) if options["invert"] else level)
    current = _measure(level, options["threshold"])
    if current is None:
        return None
    reasons = ["close_levels"] if current["doubt"] >= DOUBT_SHARE else []
    conflict = 0.0
    if reading == "light":
        for other in READINGS[1:]:
            colour = np.asarray(channel(picture, other))
            threshold = automatic_threshold(colour)
            seen = threshold and _measure(colour, threshold)
            if (
                not seen
                or seen["contrast"] < MIN_CONTRAST
                or seen["doubt"] >= EVIDENCE_DOUBT
                or not 0.1 <= seen["share"] <= 0.9
            ):
                continue
            both = seen["plain"] & current["plain"]
            if both.any():
                differs = float((seen["metal"] != current["metal"])[both].mean())
                # The colour does not say which side is metal: keep the closest way round.
                conflict = max(conflict, min(differs, 1 - differs))
        if conflict >= CONFLICT_SHARE:
            reasons.append("colour_conflict")
    if not reasons:
        return None
    return {
        "reading": reading,
        "reasons": reasons,
        "doubt_percent": round(100 * current["doubt"], 1),
        "conflict_percent": round(100 * conflict, 1),
        "contrast_levels": round(current["contrast"], 1),
    }


def candidates(picture, box=None):
    """Every plausible reading of the framed image, best first, each with its thumbnail. Nothing is applied."""
    import numpy as np
    from scipy import ndimage

    picture = _reduced(picture, box)
    found = []
    for order, reading in enumerate(READINGS):
        level = np.asarray(channel(picture, reading))
        threshold = automatic_threshold(level)
        seen = threshold and _measure(level, threshold)
        if not seen or (reading != "light" and seen["contrast"] < DOUBT_BAND):
            continue
        doubtful = reading == "light" and bool(_assess(picture, {"threshold": threshold, "invert": False}))
        for invert in (False, True):
            metal = seen["metal"] != invert
            labels, _ = ndimage.label(metal, np.ones((3, 3)))
            sizes = np.bincount(labels.ravel())[1:]
            # A panel is one piece of metal that holds its own border.
            joined = float(sizes.max() / sizes.sum())
            sides = (metal[:3], metal[-3:], metal[:, :3], metal[:, -3:])
            border = float(np.concatenate([side.ravel() for side in sides]).mean())
            found.append(
                {
                    "reading": reading,
                    "threshold": 256 - threshold if invert else threshold,
                    "invert": invert,
                    "doubt_percent": round(100 * seen["doubt"], 1),
                    "detached_percent": round(100 * (1 - joined), 1),
                    "metal_percent": round(100 * float(metal.mean()), 1),
                    "_penalty": 2 * seen["doubt"]
                    + 2 * (1 - joined)
                    + 0.5 * (1 - border)
                    + (0.3 if doubtful else 0.05 if order else 0),
                    "_metal": metal,
                }
            )
    found.sort(key=lambda item: item["_penalty"])
    return found


def doubt_message(doubt):
    if "close_levels" in doubt["reasons"]:
        cause = (
            f"Le métal et le fond ont presque la même teinte sur {doubt['doubt_percent']:.0f} % "
            "des zones unies de l’image."
        )
    else:
        cause = (
            f"La couleur et la luminosité donnent deux dessins différents sur {doubt['conflict_percent']:.0f} % "
            "des zones unies de l’image."
        )
    return cause + " Le dessin lu peut être faux : comparez les contours à l’image et essayez une autre lecture."


def _thumbnail(metal):
    import numpy as np

    image = Image.fromarray(np.where(metal, 0, 255).astype(np.uint8))
    image.thumbnail((THUMBNAIL, THUMBNAIL), Image.Resampling.BOX)
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()


def project_candidates(root, expected_source_sha256, settings):
    """Readings of a project's image inside its current framing; read-only."""
    from . import projects
    from .import_framing import active, mapping
    from .mechanical_case import strict
    from .model import Settings
    from .raster import normalized_image
    from .source_import import metadata

    root, project = projects.load(root)
    if project["source"]["sha256"] != expected_source_sha256:
        raise InputError("Le projet a changé. Actualisez la comparaison.", code="import_preview_conflict")
    source = projects.local_file(root, project["source"]["path"])
    info = metadata(source)
    if info["status"] != "known" or info["format"] != "raster":
        raise InputError("Lecture disponible pour une image seulement.", code="raster_invalid")
    framing = active(project)
    box = mapping(info, strict(Settings, settings), framing)["framing"]["visible_input_box"] if framing else None
    with normalized_image(source) as picture:
        found = candidates(picture, box)
    return {
        "schema_version": 1,
        "kind": "ImageReadings",
        "source_sha256": expected_source_sha256,
        "readings": [
            {
                **{key: value for key, value in item.items() if not key.startswith("_")},
                "thumbnail": _thumbnail(item["_metal"]),
            }
            for item in found
        ],
    }
