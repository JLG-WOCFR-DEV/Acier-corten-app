"""Frozen source lineage and physical mapping; no inferred DPI or nonuniform scale."""

from dataclasses import asdict
import hashlib
import math
from pathlib import Path

from .mechanical_case import digest, file_digest, write_json
from .model import InputError


def uniform_mapping(viewport, width_mm, height_mm):
    x, y, width, height = viewport
    if (
        not all(math.isfinite(v) for v in (x, y, width, height, width_mm, height_mm))
        or min(width, height, width_mm, height_mm) <= 0
    ):
        raise InputError("Dimensions de source invalides.")
    scale = width_mm / width
    if not math.isclose(scale, height_mm / height, rel_tol=1e-9, abs_tol=0):
        raise InputError(
            "Rapport largeur/hauteur différent : recadrer explicitement l'image, sans déformation automatique."
        )
    return {
        "matrix": [scale, 0, 0, scale, -x * scale, -y * scale],
        "inverse": [1 / scale, 0, 0, 1 / scale, x, y],
        "mm_per_unit": scale,
    }


def orientation_mapping(orientation, width, height):
    matrices = {
        1: [1, 0, 0, 1, 0, 0],
        2: [-1, 0, 0, 1, width, 0],
        3: [-1, 0, 0, -1, width, height],
        4: [1, 0, 0, -1, 0, height],
        5: [0, 1, 1, 0, 0, 0],
        6: [0, 1, -1, 0, height, 0],
        7: [0, -1, -1, 0, height, width],
        8: [0, -1, 1, 0, 0, width],
    }
    applied = orientation if orientation in matrices else 1
    a, b, c, d, e, f = matrices[applied]
    det = a * d - b * c
    return {
        "orientation_applied": applied,
        "matrix": matrices[applied],
        "inverse": [d / det, -b / det, -c / det, a / det, (c * f - d * e) / det, (b * e - a * f) / det],
    }


def metadata(source):
    """Unknown dimensions are explicit. Importing bytes is not a geometry check."""
    source = Path(source)
    try:
        if source.suffix.lower() in (".png", ".jpg", ".jpeg"):
            from .raster import image_metadata

            image = image_metadata(source)
            raw_size, orientation = image["raw_pixels"], image["orientation"]
            size = [image["width"], image["height"]]
            return {
                "status": "known",
                "format": "raster",
                "units": "px",
                "width": size[0],
                "height": size[1],
                "raw_pixels": raw_size,
                "orientation": orientation,
                "physical_size_from_file": None,
                "note": "EXIF appliqué ; DPI non utilisé pour déduire les millimètres.",
            }
        if source.suffix.lower() == ".svg":
            from defusedxml import ElementTree as ET
            from .svg import svg_viewport

            root = ET.parse(source).getroot()
            from .svg_normalization import physical_size as svg_physical_size
            try:
                width_mm, height_mm = svg_physical_size(root)
                physical_size = {"width_mm": width_mm, "height_mm": height_mm}
            except InputError:
                physical_size = None
            try:
                viewport = svg_viewport(root)
            except InputError:
                if physical_size is None or root.get('viewBox') is not None:
                    raise
                viewport = [0, 0, width_mm * 96 / 25.4, height_mm * 96 / 25.4]
            return {
                "status": "known",
                "format": "svg",
                "units": "svg_user_unit",
                "width": viewport[2],
                "height": viewport[3],
                "viewport": viewport,
                "declared_width": root.get("width"),
                "declared_height": root.get("height"),
                "physical_size_from_file": physical_size,
                "note": "Dimensions physiques déclarées par le projet ; attributs SVG conservés.",
            }
        if source.suffix.lower() == ".dxf":
            import ezdxf

            doc = ezdxf.readfile(source)
            return {
                "status": "known" if doc.units == 4 else "missing",
                "format": "dxf",
                "units": "mm" if doc.units == 4 else None,
                "insunits": doc.units,
                "width": None,
                "height": None,
                "physical_size_from_file": None,
                "note": "Coordonnées DXF en mm ; le format utile est déclaré par le projet.",
            }
    except Exception as error:
        return {
            "status": "unreadable",
            "format": source.suffix.lower().lstrip("."),
            "units": None,
            "width": None,
            "height": None,
            "physical_size_from_file": None,
            "reason": str(error),
        }
    return {
        "status": "missing",
        "format": source.suffix.lower().lstrip("."),
        "units": None,
        "width": None,
        "height": None,
        "physical_size_from_file": None,
        "reason": "Format de source non pris en charge.",
    }


def file_record(path, base, scope):
    path, base = Path(path).resolve(), Path(base).resolve()
    return {
        "scope": scope,
        "path": str(path.relative_to(base)),
        "sha256": file_digest(path),
        "bytes": path.stat().st_size,
    }


def import_origin(root, source, provenance):
    body = {
        "schema_version": 1,
        "kind": "ImportOrigin",
        "original": file_record(source, root, "project"),
        "metadata": metadata(source),
        "provenance": provenance,
    }
    return {**body, "sha256": digest(body)}


def validate_origin(root, origin):
    if not isinstance(origin, dict) or origin.get("schema_version") != 1 or origin.get("kind") != "ImportOrigin":
        raise InputError("Origine d’import illisible", code="schema")
    if origin.get("sha256") != digest({k: v for k, v in origin.items() if k != "sha256"}):
        raise InputError("Origine d’import modifiée", code="schema")
    record = origin.get("original", {})
    relative = record.get("path")
    if not isinstance(relative, str) or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise InputError("Chemin de source originale refusé", code="schema")
    path = (Path(root) / relative).resolve()
    if not path.is_relative_to(Path(root).resolve()) or record != file_record(path, root, "project"):
        raise InputError("Source originale modifiée : réimporter dans un nouveau projet")


def validate_contract(root, folder, contract):
    if contract.get("sha256") != digest({k: v for k, v in contract.items() if k != "sha256"}):
        raise InputError("Contrat d’import modifié")
    for stage in ("original", "input", "normalized", "candidate"):
        record = contract[stage]
        base = Path(root) if record["scope"] == "project" else Path(folder)
        relative = record["path"]
        path = (base / relative).resolve()
        if Path(relative).is_absolute() or not path.is_relative_to(base.resolve()):
            raise InputError("Chemin de contrat d’import refusé")
        if not path.is_file() or file_digest(path) != record["sha256"] or path.stat().st_size != record["bytes"]:
            raise InputError("Pièce du contrat d’import modifiée : " + stage)


def record_contract(
    source,
    out,
    settings,
    raster,
    geometry,
    *,
    origin=None,
    source_root=None,
    input_version=None,
    vectorization=None,
    framing=None,
    cleanup=None,
):
    from .svg import write_svg
    from .import_framing import context as import_context

    source, out = Path(source), Path(out)
    source_root = Path(source_root) if source_root is not None else source.parent
    scope = "project" if origin is not None else "input_directory"
    current = file_record(source, source_root, scope)
    info = metadata(source)
    if info["status"] != "known":
        raise InputError("Échelle de source indisponible : vérifier ses dimensions et ses unités.")
    physical = {
        "units": "mm",
        "width_mm": settings.width_mm,
        "height_mm": settings.panel_height_mm,
        "panel_width_mm": settings.panel_width_mm,
        "panels": settings.panels,
        "gap_mm": settings.gap_mm,
    }
    if info["format"] == "dxf":
        mapping = {
            "matrix": [1, 0, 0, -1, 0, settings.panel_height_mm],
            "inverse": [1, 0, 0, -1, 0, settings.panel_height_mm],
            "mm_per_unit": 1,
        }
    elif framing is not None:
        from .import_framing import mapping as framing_mapping

        framed = framing_mapping(info, settings, framing)
        mapping = framed["physical_mapping"]
    else:
        viewport = info.get("viewport", [0, 0, info["width"], info["height"]])
        mapping = uniform_mapping(viewport, settings.width_mm, settings.panel_height_mm)
    candidate = out / "source-candidate.svg"
    write_svg(candidate, geometry, settings.width_mm, settings.panel_height_mm)
    candidate_record = file_record(candidate, out, "revision")
    normalized = candidate_record
    preprocessing = []
    if info["format"] == "raster":
        from .raster import normalized_image

        with normalized_image(source) as picture:
            normalized_path = out / "source-normalized.png"
            picture.save(normalized_path)
            normalized = {
                **file_record(normalized_path, out, "revision"),
                "pixels_sha256": hashlib.sha256(picture.tobytes()).hexdigest(),
                "width_px": picture.width,
                "height_px": picture.height,
                "mode": "RGB",
            }
        preprocessing = [
            {
                "operation": "exif_orientation",
                "orientation": info["orientation"],
                **orientation_mapping(info["orientation"], *info["raw_pixels"]),
                "raw_pixels": info["raw_pixels"],
                "normalized_pixels": [info["width"], info["height"]],
                "recovery": "original",
            },
            {"operation": "alpha_on_white_and_rgb", "reversible_pixels": False, "recovery": "original"},
            {"operation": "vectorization", **(vectorization or {}), "reversible_pixels": False, "recovery": "input"},
        ]
    windows = []
    for index in range(settings.panels):
        x = index * (settings.panel_width_mm + settings.gap_mm)
        windows.append(
            {
                "panel": index + 1,
                "bounds_mm": [x, 0, x + settings.panel_width_mm, settings.panel_height_mm],
                "to_panel": [1, 0, 0, 1, -x, 0],
                "to_composition": [1, 0, 0, 1, x, 0],
            }
        )
    body = {
        "schema_version": 1,
        "kind": "SourceImportContract",
        "original": origin["original"] if origin else current,
        "original_metadata": origin["metadata"] if origin else info,
        "provenance": origin["provenance"] if origin else {"kind": "imported", "reference": source.name},
        "input": current,
        "input_metadata": info,
        "input_version": input_version or {},
        "normalized": normalized,
        "candidate": candidate_record,
        "physical": physical,
        "physical_mapping": mapping,
        "preprocessing": preprocessing,
        "panel_windows": windows,
        "gap_policy": "remove_from_master",
        "gap_recovery": "candidate",
        "context_sha256": digest(import_context(asdict(settings), raster, framing)),
    }
    if framing is not None:
        body["framing"] = framed["framing"]
    if cleanup is not None:
        body["cleanup"] = cleanup
    contract = {**body, "sha256": digest(body)}
    if file_digest(source) != current["sha256"]:
        raise InputError("Source modifiée pendant l’import : recommencer avec un fichier stable.")
    write_json(out / "source-import.json", contract)
    return contract
