"""The drawing traced from the black and white image imported with a brief, and the same drawing traced again.

Such a project keeps the traced contour, not only the image: a better tracing never reaches it by analysing it
again. Tracing again makes an ordinary correction proposal, so the drawing is compared before it is applied and
« Annuler » brings the former one back.
"""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from .mechanical_case import file_digest
from .model import InputError



def trace(archive, pixels, spec, settings, work, *, repair=False, workshop=None):
    """Successive drawings written from one image, each an SVG in `work`, and how they were obtained."""
    from .conformance import binarize, conform_trace, fit, repair_summary, vectorize_mask, without_specks
    from .cutting_workflow import required_metal
    from .raster import normalized_image
    from .svg import read_svg, write_svg

    work = Path(work)
    size = settings.panel_width_mm, settings.panel_height_mm
    raster = archive
    if pixels["orientation"] != 1:
        raster = work / "oriented.png"
        with normalized_image(archive) as picture:
            picture.save(raster)
    mw, mh, threshold, _ = binarize(raster, work / "mask.png")
    geometry, _, _, tracing = vectorize_mask(work / "mask.png", work)
    placed, placement = fit(geometry, mw, mh, spec)
    vector = work / "masque.svg"
    write_svg(vector, placed, *size)
    versions = [vector]
    nominal = required_metal(spec)
    added_area = nominal.difference(placed).area
    if added_area > 1e-6:
        placed = placed.union(nominal)
        framed = work / "masque-gabarit.svg"
        write_svg(framed, placed, *size)
        read_svg(framed, *size, settings.tolerance_mm)
        versions.append(framed)
    else:
        added_area = 0.0
    placed, specks = without_specks(placed, max(placement["scale_mm_per_px"]), nominal)
    if specks:
        cleaned = work / "masque-sans-poussieres.svg"
        write_svg(cleaned, placed, *size)
        versions.append(cleaned)
    summary = None
    if repair:
        _, repair_svg, _, report = conform_trace(
            placed, spec, max(placement["scale_mm_per_px"]), workshop, preserve_details=True
        )
        repair = not report.get("photo_review_required", False)
        summary = repair_summary(report)
        if repair:
            repaired = work / "masque-raccorde.svg"
            repaired.write_text(repair_svg, encoding="utf8")
            versions.append(repaired)
    return {
        "versions": versions,
        "traced_pixels": [mw, mh],
        "threshold": threshold,
        "vectorization": tracing,
        "placement": placement,
        "added_area_mm2": added_area,
        "specks": specks,
        "repaired": repair,
        "repair_summary": summary,
    }


def is_image_trace(source, brief):
    """Whether this source holds the contour as traced, whose finest details the image may not resolve."""
    return bool(source and brief and "image_mask" in brief) and (
        source.get("sha256") == brief.get("source_sha256")
        or source.get("retraced_from") is not None
        and source["retraced_from"] == brief["image_mask"].get("original_sha256")
    )


def available(project, brief):
    """What tracing again would replace: the image kept in the project and the later changes; None without one."""
    if not brief or "image_mask" not in brief or project["settings"]["panels"] != 1:
        return None
    versions = project.get("source_versions", [project["source"]])
    image = versions[0]
    if Path(image["path"]).suffix.lower() != ".png" or image["sha256"] != brief["image_mask"].get("original_sha256"):
        return None
    cursor = project.get("source_cursor", len(versions) - 1)
    traced = next((n for n in range(cursor, 0, -1) if is_image_trace(versions[n], brief)), cursor)
    return {"image_sha256": image["sha256"], "corrections": cursor - traced}


def offer(root, project):
    """`available` for display: an unreadable brief offers nothing."""
    from .cutting_workflow import load_project_brief

    try:
        return available(project, load_project_brief(root))
    except (InputError, OSError, ValueError, KeyError, TypeError):
        return None


def drawing(root, project, settings):
    """The panel as this version of the app traces it from the kept image, and the parameters of the proposal."""
    from . import projects, workshop_profile
    from .cutting_workflow import load_project_brief, validate_spec
    from .raster import image_metadata
    from .svg import read_svg

    root = Path(root)
    brief = load_project_brief(root)
    kept = available(project, brief)
    if kept is None:
        raise InputError("Ce projet ne garde pas d’image de départ à retracer.")
    mask, spec = brief["image_mask"], brief["spec"]
    repair = mask.get("local_attachments_requested") is True
    profile = workshop_profile.load(root)["profile"] if repair and brief.get("workshop_sha256") else None
    with TemporaryDirectory(prefix="acier-retrace-") as scratch:
        # Pin the bytes that are traced: the kept image is checked on the copy.
        archive = Path(scratch) / "original" / "image.png"
        archive.parent.mkdir()
        shutil.copyfile(projects.local_file(root, project["source_versions"][0]["path"]), archive)
        if file_digest(archive) != kept["image_sha256"]:
            raise InputError("L’image de départ a été modifiée : réimportez-la dans un nouveau projet.")
        traced = trace(
            archive, image_metadata(archive), spec, validate_spec(spec), scratch, repair=repair, workshop=profile
        )
        # Read as the analysis reads a source: a panel resized since the import stretches the drawing the same way.
        changed = read_svg(
            traced["versions"][-1], settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm
        )
    cleaning = traced["vectorization"].get("mask_repair")
    detail = cleaning["detail_px"] * max(traced["placement"]["scale_mm_per_px"]) if cleaning else None
    return changed, {**kept, "cleaned_detail_mm": detail}
