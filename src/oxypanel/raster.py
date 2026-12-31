"""Bounded VTracer adapter. Only verified staged outputs are published."""

from dataclasses import asdict, dataclass
from contextlib import contextmanager
import importlib.metadata
import json
import math
import os
import signal
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

from PIL import Image, ImageOps, UnidentifiedImageError
from .image_reading import READINGS, channel, validate as validate_reading
from .mechanical_case import file_digest
from .model import InputError

VTRACER_VERSION = "0.6.15"

# Tried in this order, only after the strict reader refused the exact mask. A finer grid (`scale`) comes
# before smoothing, which erases thin metal. Sizes are in image pixels, except `smoothing_px` (traced grid).
# `detail_px`: strokes and dots at least this wide survive; narrower ones may vanish or fill up.
MASK_REPAIRS = tuple(
    {"version": 1, "scale": scale, "smoothing_px": smoothing, "fragment_px": 6, "detail_px": 3}
    for scale, smoothing in ((1, 0), (2, 0), (3, 0), (2, 3), (1, 3))
)
MAX_REPAIR_PIXELS = 9_000_000


@dataclass(frozen=True)
class RasterLimits:
    max_pixels: int = 16_777_216
    max_dimension: int = 8192
    max_input_bytes: int = 64 * 1024 * 1024
    max_output_bytes: int = 10 * 1024 * 1024
    max_protocol_bytes: int = 64 * 1024
    timeout_seconds: float = 90

    def __post_init__(self):
        ceilings = {
            "max_pixels": 16_777_216,
            "max_dimension": 8192,
            "max_input_bytes": 64 * 1024 * 1024,
            "max_output_bytes": 10 * 1024 * 1024,
            "max_protocol_bytes": 64 * 1024,
        }
        for name, value in asdict(self).items():
            if name == "timeout_seconds":
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or not 0 < value <= 90
                ):
                    raise InputError("Délai de conversion invalide.", code="schema")
            elif type(value) is not int or not 0 < value <= ceilings[name]:
                raise InputError("Limite de conversion invalide.", code="schema")


DEFAULT_LIMITS = RasterLimits()


@dataclass(frozen=True)
class VTracerParameters:
    colormode: str = "binary"
    hierarchical: str = "stacked"
    mode: str = "polygon"
    filter_speckle: int = 0
    color_precision: int = 6
    layer_difference: int = 16
    corner_threshold: int = 60
    length_threshold: float = 4.0
    max_iterations: int = 10
    splice_threshold: int = 45
    path_precision: int = 5


PARAMETERS = VTracerParameters()


def _parameters(threshold, black_is_metal):
    if type(threshold) is not int or not 1 <= threshold <= 254 or type(black_is_metal) is not bool:
        raise InputError("Seuil entier de 1 à 254 et polarité explicite requis.", code="schema")


def _check_header(raw, limits):
    width, height = raw.size
    if width * height > limits.max_pixels or max(width, height) > limits.max_dimension:
        raise InputError(
            f"Image trop grande : au plus {limits.max_pixels} pixels et {limits.max_dimension} pixels par côté.",
            code="raster_limit",
        )
    if raw.format not in ("PNG", "JPEG", "WEBP") or getattr(raw, "n_frames", 1) != 1:
        raise InputError("Image PNG, JPEG ou WebP fixe requise.", code="raster_invalid")


def image_metadata(source, limits=DEFAULT_LIMITS):
    source = Path(source)
    if source.stat().st_size > limits.max_input_bytes:
        raise InputError(f"Image trop volumineuse : {limits.max_input_bytes} octets maximum.", code="raster_limit")
    try:
        with Image.open(source) as raw:
            _check_header(raw, limits)
            width, height = raw.size
            orientation = raw.getexif().get(274, 1)
            if type(orientation) is not int:
                raise InputError("Orientation de l’image illisible.", code="raster_invalid")
            return {
                "raw_pixels": [width, height],
                "orientation": orientation,
                "width": height if orientation in (5, 6, 7, 8) else width,
                "height": width if orientation in (5, 6, 7, 8) else height,
            }
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
        if isinstance(error, InputError):
            raise
        raise InputError("Image illisible : réenregistrez-la en PNG.", code="raster_invalid") from error


def normalized_image(source, limits=DEFAULT_LIMITS):
    """Detached, bounded RGB pixels in EXIF orientation on a white background."""
    image_metadata(source, limits)
    try:
        with Image.open(source) as raw:
            _check_header(raw, limits)
            rgba = ImageOps.exif_transpose(raw).convert("RGBA")
            canvas = Image.new("RGBA", rgba.size, "white")
            canvas.alpha_composite(rgba)
            return canvas.convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
        if isinstance(error, InputError):
            raise
        raise InputError("Pixels de l’image illisibles.", code="raster_invalid") from error


def positional_vtracer(source, target):
    version = importlib.metadata.version("vtracer")
    if version != VTRACER_VERSION:
        raise InputError("Version du moteur de conversion incompatible.", code="vectorization_version")
    import vtracer

    p = PARAMETERS
    # 0.6.15 / CPython 3.14 macOS: keyword extraction crashes in PyO3.
    # Keep this tested positional order; no silent keyword fallback on upgrade.
    vtracer.convert_image_to_svg_py(
        str(source),
        str(target),
        p.colormode,
        p.hierarchical,
        p.mode,
        p.filter_speckle,
        p.color_precision,
        p.layer_difference,
        p.corner_threshold,
        p.length_threshold,
        p.max_iterations,
        p.splice_threshold,
        p.path_precision,
    )


def _sized(path, limits):
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= limits.max_output_bytes:
        raise InputError("Sortie de conversion absente ou trop volumineuse.", code="vectorization_output")


def _normalize_svg(raw, target, width, height, limits, mask=None, scale=1):
    """`raw` and `mask` are on a grid `scale` times finer than the `width` × `height` image."""
    from defusedxml import ElementTree as ET
    from .dxf import boundary_deviation
    from .geometry import polygons
    from .svg import read_svg, svg_viewport, write_svg

    _sized(raw, limits)
    try:
        root = ET.parse(raw).getroot()
        if svg_viewport(root) != [0, 0, width * scale, height * scale]:
            raise InputError("Dimensions de sortie incompatibles.")
        # VTracer emits M0,0 Z for isolated black pixels. Recover only this exact
        # case, from the frozen binary mask, without relaxing the public SVG reader.
        recovered = 0
        pixels = None
        for element in root:
            if (element.tag.rsplit('}', 1)[-1] != 'path' or element.get('d', '').strip() != 'M0,0 Z'
                    or element.get('fill') != '#000000'):
                continue
            import re
            position = re.fullmatch(r'translate\((\d+),(\d+)\)', element.get('transform', ''))
            if mask is None or position is None or scale != 1:
                raise InputError('Contour d’un pixel non vérifiable.')
            x, y = map(int, position.groups())
            if pixels is None:
                with Image.open(mask) as binary:
                    if binary.size != (width, height):
                        raise InputError('Masque de conversion incompatible.')
                    pixels = binary.convert('L').tobytes()
            if not (0 <= x < width and 0 <= y < height):
                raise InputError('Contour d’un pixel hors image.')
            black = sum(pixels[j * width + i] == 0 for j in range(max(0, y - 1), min(height, y + 2))
                        for i in range(max(0, x - 1), min(width, x + 2)))
            if pixels[y * width + x] != 0 or black != 1:
                raise InputError('Contour d’un pixel non isolé.')
            element.set('d', 'M0,0 L1,0 L1,1 L0,1 Z')
            recovered += 1
        repaired = target.with_suffix('.normalization.svg')
        try:
            if recovered:
                repaired.write_bytes(ET.tostring(root, encoding='utf-8'))
            geometry = read_svg(repaired if recovered else raw, width, height, 0.001)
        finally:
            repaired.unlink(missing_ok=True)

        def topology(g):
            return len(polygons(g)), sum(len(p.interiors) for p in polygons(g))

        def publish(shape):
            """Write the drawing, read it again strictly, and measure what writing changed."""
            write_svg(target, shape, width, height, units="px")
            _sized(target, limits)
            reread = read_svg(target, width, height, 0.001)
            difference = shape.symmetric_difference(reread).area
            deviation = 0 if shape.is_empty and reread.is_empty else boundary_deviation(shape, reread, 1e-7)
            if (
                not math.isfinite(deviation)
                or deviation > 1e-7
                or difference > max(1e-7, shape.area * 1e-10)
                or topology(shape) != topology(reread)
            ):
                raise InputError("La normalisation modifie les contours.")
            return {
                "version": 1,
                "units": "px",
                "reader": "strict_svg",
                "passed": True,
                "boundary_deviation_px": deviation,
                "area_difference_px2": difference,
                "components": topology(reread)[0],
                "holes": topology(reread)[1],
            }

        receipt = None
        if mask is not None and not geometry.is_empty:
            import numpy as np
            from .raster_centering import center

            with Image.open(mask) as binary:
                metal = np.asarray(binary.convert("L")) == 0
            centred, moved = center(geometry, metal, scale)
            # Centring never costs an image: a drawing it would change otherwise keeps its trace.
            if moved["vertices_kept"] < moved["vertices"] and topology(centred) == topology(geometry):
                try:
                    receipt = {**publish(centred), "centering": moved}
                except InputError:
                    receipt = None
        if receipt is None:
            receipt = publish(geometry)
        if recovered:
            receipt['isolated_pixels_recovered'] = recovered
        return receipt
    except AssertionError as error:
        raise InputError('Contour d’un pixel non vérifiable : utilisez une image de meilleure résolution.',
                         code='vectorization_output') from error
    except InputError as error:
        if error.code == "vectorization_output":
            raise
        raise InputError("Dessin converti non vérifié : " + str(error), code="vectorization_output") from error
    except Exception as error:
        raise InputError("Dessin converti illisible.", code="vectorization_output") from error


def repair_mask(metal, smoothing_px, fragment_px):
    """Copy of a metal mask without the pixel patterns the tracer turns into degenerate contours."""
    import numpy as np
    from scipy import ndimage

    metal = ndimage.median_filter(metal, smoothing_px) if smoothing_px else metal.copy()
    for value in (True, False):
        # Metal pixels touching by a corner belong together; void ones do not.
        labels, _ = ndimage.label(metal == value, np.ones((3, 3)) if value else None)
        small = np.bincount(labels.ravel()) < fragment_px
        small[0] = False
        metal[small[labels]] = not value
    # Corner contacts have no width to cut: join the metal. Each pass only adds metal, so this ends.
    while True:
        a, b, c, d = metal[:-1, :-1], metal[:-1, 1:], metal[1:, :-1], metal[1:, 1:]
        y, x = np.nonzero((a & d & ~b & ~c) | (b & c & ~a & ~d))
        if not len(y):
            return metal
        metal[y, x] = metal[y, x + 1] = metal[y + 1, x] = metal[y + 1, x + 1] = True


def _trace(paths, width, height, limits, scale=1):
    _sized(paths["mask"], limits)
    positional_vtracer(paths["mask"], paths["raw_svg"])
    return _normalize_svg(paths["raw_svg"], paths["svg"], width, height, limits, paths["mask"], scale)


def _trace_repaired(paths, gray, threshold, limits, refusal):
    """Trace the lightest repaired mask the strict reader accepts; raise the first refusal otherwise."""
    import numpy as np

    width, height = gray.size
    for step in MASK_REPAIRS:
        scale = step["scale"]
        if scale > 1 and width * height * scale**2 > min(MAX_REPAIR_PIXELS, limits.max_pixels):
            continue
        finer = gray.resize((width * scale, height * scale), Image.Resampling.BICUBIC) if scale > 1 else gray
        exact = np.asarray(finer) < threshold
        metal = repair_mask(exact, step["smoothing_px"], step["fragment_px"] * scale**2)
        if not metal.any():
            break
        for path in paths.values():
            path.unlink(missing_ok=True)
        Image.fromarray(np.where(metal, 0, 255).astype(np.uint8)).convert("1").save(paths["mask"])
        try:
            normalization = _trace(paths, width, height, limits, scale)
        except InputError as error:
            if error.code != "vectorization_output":
                raise
            continue
        return normalization, {
            **step,
            # On the traced grid, against the same grid before the clean-up.
            "metal_added_px": int((metal & ~exact).sum()),
            "metal_removed_px": int((exact & ~metal).sum()),
        }
    raise refusal


def _oversized(path, limits):
    """Size of a file the child may be replacing: cleaning a mask removes one trace before writing the next."""
    try:
        return path.stat().st_size > limits.max_output_bytes
    except FileNotFoundError:
        return False


def _outputs(target):
    return {"svg": target, "raw_svg": target.with_suffix(".raw.svg"), "mask": target.with_suffix(".binary.png")}


def _vectorize(
    source, target, threshold=128, black_is_metal=True, *, limits=DEFAULT_LIMITS, repair=False, reading="light"
):
    """Private child entry; target is always inside the parent's staging directory."""
    source, target = Path(source), Path(target)
    _parameters(threshold, black_is_metal)
    info = image_metadata(source, limits)
    original_sha = file_digest(source)
    paths = _outputs(target)
    with normalized_image(source, limits) as picture:
        gray = channel(picture, reading)
        if not black_is_metal:
            gray = ImageOps.invert(gray)
        binary = gray.point(lambda value: 0 if value < threshold else 255, mode="1")
        binary.save(paths["mask"])
        width, height = binary.size
    repaired = {}
    try:
        normalization = _trace(paths, width, height, limits)
    except InputError as error:
        if not repair or error.code != "vectorization_output":
            raise
        normalization, repaired["mask_repair"] = _trace_repaired(paths, gray, threshold, limits, error)
    if file_digest(source) != original_sha:
        raise InputError("Source modifiée pendant la conversion.", code="raster_invalid")
    return {
        "schema_version": 1,
        "kind": "RasterVectorization",
        "engine": "vtracer",
        "version": VTRACER_VERSION,
        "parameters": asdict(PARAMETERS),
        "limits": asdict(limits),
        "source_sha256": original_sha,
        "threshold": threshold,
        "source_black_is_metal": black_is_metal,
        "width_px": width,
        "height_px": height,
        "orientation": info["orientation"],
        "normalization": normalization,
        **repaired,
        **({} if reading == "light" else {"reading": reading}),
        "artifacts": {
            name: {"path": path.name, "sha256": file_digest(path), "bytes": path.stat().st_size}
            for name, path in paths.items()
        },
        "note": "La précision physique de l'image source ne constitue pas une tolérance de fabrication.",
    }


def _stop(child):
    if child.poll() is None:
        child.kill()
    child.wait()


@contextmanager
def _spawn_interrupt_guard():
    pending = []
    if (
        threading.current_thread() is not threading.main_thread()
        or signal.getsignal(signal.SIGINT) != signal.default_int_handler
    ):
        yield pending
        return

    def defer(*_args):
        pending.append(True)

    signal.signal(signal.SIGINT, defer)
    try:
        yield pending
    finally:
        signal.signal(signal.SIGINT, signal.default_int_handler)


def _repair_consistent(proof, pixels):
    counts = [proof.get("metal_added_px"), proof.get("metal_removed_px")]
    return {k: v for k, v in proof.items() if k not in ("metal_added_px", "metal_removed_px")} in MASK_REPAIRS and all(
        type(count) is int and 0 <= count <= pixels * proof["scale"] ** 2 for count in counts
    )


def _centering_consistent(proof):
    from .raster_centering import MAX_SHIFT_PX

    return (
        set(proof) == {"version", "vertices", "vertices_kept", "max_shift_px"}
        and proof["version"] == 1
        and all(type(proof[key]) is int for key in ("version", "vertices", "vertices_kept"))
        and 0 <= proof["vertices_kept"] < proof["vertices"]
        and type(proof["max_shift_px"]) in (int, float)
        and 0 <= proof["max_shift_px"] <= MAX_SHIFT_PX
    )


def _decode_result(
    stdout, child, paths, source_sha, info, threshold, black_is_metal, limits, repair=False, reading="light"
):
    try:
        event = json.loads(stdout)
        if child.returncode != 0 or event.get("event") != "result":
            data = event.get("data", {})
            if event.get("event") == "error" and data.get("code") in (
                "raster_invalid",
                "raster_limit",
                "vectorization_version",
                "vectorization_output",
                "schema",
            ):
                raise InputError(data["message"], code=data["code"])
            raise InputError("Conversion interrompue ; aucun dessin vérifié.", code="vectorization_failed")
        result = event["data"]
        proof = result["normalization"]
        if (
            type(result["schema_version"]) is not int
            or type(result["width_px"]) is not int
            or type(result["height_px"]) is not int
            or proof["reader"] != "strict_svg"
            or type(proof["version"]) is not int
            or proof["version"] != 1
            or any(
                isinstance(proof[key], bool)
                or not isinstance(proof[key], (int, float))
                or not math.isfinite(proof[key])
                or proof[key] < 0
                for key in ("boundary_deviation_px", "area_difference_px2")
            )
            or proof["boundary_deviation_px"] > 1e-7
            or any(type(proof[key]) is not int or proof[key] < 0 for key in ("components", "holes"))
            or ('isolated_pixels_recovered' in proof and
                (type(proof['isolated_pixels_recovered']) is not int
                 or not 1 <= proof['isolated_pixels_recovered'] <= proof['components']))
            or ("centering" in proof and not _centering_consistent(proof["centering"]))
        ):
            raise ValueError("invalid normalization proof")
        if "mask_repair" in result and not (
            repair and _repair_consistent(result["mask_repair"], info["width"] * info["height"])
        ):
            raise ValueError("invalid mask repair")
        if (
            result["schema_version"] != 1
            or result["kind"] != "RasterVectorization"
            or result["engine"] != "vtracer"
            or result["version"] != VTRACER_VERSION
            or result["parameters"] != asdict(PARAMETERS)
            or result["limits"] != asdict(limits)
            or result["source_sha256"] != source_sha
            or result["width_px"] != info["width"]
            or result["height_px"] != info["height"]
            or type(result["orientation"]) is not int
            or result["orientation"] != info["orientation"]
            or result["threshold"] != threshold
            or type(result["threshold"]) is not int
            or result["source_black_is_metal"] is not black_is_metal
            or result.get("reading", "light") != reading
            or result["normalization"]["passed"] is not True
            or result["normalization"]["units"] != "px"
            or set(result["artifacts"]) != set(paths)
        ):
            raise ValueError("inconsistent receipt")
        for name, path in paths.items():
            _sized(path, limits)
            if result["artifacts"][name] != {
                "path": path.name,
                "sha256": file_digest(path),
                "bytes": path.stat().st_size,
            }:
                raise ValueError("inconsistent artifact")
        return result
    except InputError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise InputError(
            "Réponse de conversion incompatible ; aucun dessin accepté.", code="vectorization_protocol"
        ) from error


def vectorize(
    source, target, threshold=128, black_is_metal=True, *, limits=DEFAULT_LIMITS, repair=False, reading="light"
):
    """With `repair`, a refused mask is cleaned as little as needed and `mask_repair` says how much changed.
    `reading` is the thresholded channel (image_reading.READINGS), recorded only when it is not the grey level."""
    _parameters(threshold, black_is_metal)
    source, target = Path(source).resolve(), Path(target).absolute()
    info = image_metadata(source, limits)
    source_sha = file_digest(source)
    outputs = _outputs(target)
    if target.suffix.lower() != ".svg" or any(p.exists() or p.is_symlink() for p in outputs.values()):
        raise InputError("Choisir un nouveau fichier SVG de conversion.", code="vectorization_output")
    target.parent.mkdir(parents=True, exist_ok=True)
    child = None
    with tempfile.TemporaryDirectory(prefix=".vectorization-", dir=target.parent) as directory:
        staged = _outputs(Path(directory) / "output.svg")
        with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
            try:
                with _spawn_interrupt_guard() as interrupted:
                    child = subprocess.Popen(
                        [
                            sys.executable,
                            "-I",
                            "-u",
                            "-m",
                            "oxypanel.raster",
                            str(source),
                            str(staged["svg"]),
                            str(threshold),
                            "black" if black_is_metal else "white",
                            json.dumps(asdict(limits)),
                            "repair" if repair else "exact",
                            validate_reading(reading),
                        ],
                        stdout=stdout,
                        stderr=stderr,
                    )
                if interrupted:
                    raise KeyboardInterrupt
                deadline = time.monotonic() + limits.timeout_seconds
                while child.poll() is None:
                    if time.monotonic() >= deadline:
                        raise InputError(
                            "Délai de conversion dépassé ; aucun dessin accepté.", code="vectorization_timeout"
                        )
                    if any(_oversized(path, limits) for path in staged.values()):
                        raise InputError("Dessin converti trop volumineux.", code="vectorization_output")
                    if (
                        max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size)
                        > limits.max_protocol_bytes
                    ):
                        raise InputError("Sortie du moteur trop volumineuse.", code="vectorization_protocol")
                    time.sleep(0.02)
                if time.monotonic() >= deadline:
                    raise InputError(
                        "Délai de conversion dépassé ; aucun dessin accepté.", code="vectorization_timeout"
                    )
                if (
                    max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size)
                    > limits.max_protocol_bytes
                ):
                    raise InputError("Sortie du moteur trop volumineuse.", code="vectorization_protocol")
                stdout.seek(0)
                raw = stdout.read(limits.max_protocol_bytes + 1)
                if len(raw) > limits.max_protocol_bytes:
                    raise InputError("Réponse trop volumineuse.", code="vectorization_protocol")
                result = _decode_result(
                    raw, child, staged, source_sha, info, threshold, black_is_metal, limits, repair, reading
                )
                if file_digest(source) != source_sha:
                    raise InputError("Source modifiée pendant la conversion.", code="raster_invalid")
                for name, path in outputs.items():
                    os.link(staged[name], path)
                    result["artifacts"][name]["path"] = path.name
                return result
            except BaseException:
                if child is not None:
                    _stop(child)
                for name, path in outputs.items():
                    try:
                        if not path.is_symlink() and path.samefile(staged[name]):
                            path.unlink()
                    except FileNotFoundError:
                        pass
                raise


def main():
    try:
        if (
            len(sys.argv) != 8
            or sys.argv[4] not in ("black", "white")
            or sys.argv[6] not in ("exact", "repair")
            or sys.argv[7] not in READINGS
        ):
            raise InputError("Requête de conversion invalide.", code="schema")
        result = _vectorize(
            Path(sys.argv[1]),
            Path(sys.argv[2]),
            int(sys.argv[3]),
            sys.argv[4] == "black",
            limits=RasterLimits(**json.loads(sys.argv[5])),
            repair=sys.argv[6] == "repair",
            reading=sys.argv[7],
        )
        print(json.dumps({"event": "result", "data": result}, allow_nan=False))
        return 0
    except KeyboardInterrupt:
        return 130
    except InputError as error:
        print(json.dumps({"event": "error", "data": {"code": error.code or "raster_invalid", "message": str(error)}}))
        return 2
    except BaseException as error:
        print("Vectorization failed: " + type(error).__name__, file=sys.stderr)
        print(
            json.dumps(
                {
                    "event": "error",
                    "data": {
                        "code": "vectorization_failed",
                        "message": "Conversion interrompue ; aucun dessin vérifié.",
                    },
                }
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
