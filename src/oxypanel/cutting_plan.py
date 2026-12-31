"""Print-only annotations from pinned, frozen flat pieces; no cutting file edits."""

import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth, registerFont
from reportlab.pdfbase.ttfonts import TTFont
import reportlab
from shapely import wkt, affinity
from . import frozen_pieces as frozen
from .dossier_findings import EDITION
from .geometry import polygons
from .model import InputError
from .mechanical_case import file_digest

PAGE_SIZE = landscape(A4)
_fonts = Path(reportlab.__file__).parent / "fonts"
registerFont(TTFont("PlanSans", str(_fonts / "Vera.ttf")))
registerFont(TTFont("PlanSansBold", str(_fonts / "VeraBd.ttf")))


def number(value):
    text = format(value, ".12g")
    return text.replace(".", ",")


def scale_for(width, height):
    required = max(width / 95, height / 103, 1)
    for exponent in range(0, 309):
        for value in (1, 2, 5):
            denominator = value * 10.0**exponent
            if denominator >= required:
                return denominator
    raise InputError("Dimensions trop grandes pour le plan.", code="review_context")


def _text(c, x, y, value, size=10, bold=False):
    c.setFont("PlanSansBold" if bold else "PlanSans", size)
    c.setFillColorRGB(0.12, 0.14, 0.17)
    c.drawString(x * mm, y * mm, value)


def _center(c, x, y, value, size=9):
    c.setFont("PlanSans", size)
    c.setFillColorRGB(0.12, 0.14, 0.17)
    c.drawCentredString(x * mm, y * mm, value)


def _dimension(c, x1, y1, x2, y2, label, vertical=False):
    c.setStrokeColorRGB(0.18, 0.23, 0.28)
    c.setFillColorRGB(0.18, 0.23, 0.28)
    c.setLineWidth(0.18 * mm)
    c.line(x1 * mm, y1 * mm, x2 * mm, y2 * mm)
    for x, y, sign in [(x1, y1, 1), (x2, y2, -1)]:
        p = c.beginPath()
        p.moveTo(x * mm, y * mm)
        if vertical:
            p.lineTo((x - 0.8) * mm, (y + sign * 2.1) * mm)
            p.lineTo((x + 0.8) * mm, (y + sign * 2.1) * mm)
        else:
            p.lineTo((x + sign * 2.1) * mm, (y - 0.8) * mm)
            p.lineTo((x + sign * 2.1) * mm, (y + 0.8) * mm)
        p.close()
        c.drawPath(p, stroke=0, fill=1)
    if vertical:
        c.saveState()
        c.translate((x1 - 2.5) * mm, (y1 + y2) / 2 * mm)
        c.rotate(90)
        c.setFont("PlanSans", 9)
        c.drawCentredString(0, 0, label)
        c.restoreState()
    else:
        _center(c, (x1 + x2) / 2, y1 - 4, label)


def _view(c, geometry, settings, x0, reverse, denominator):
    width = settings["panel_width_mm"]
    height = settings["panel_height_mm"]
    scale = 1 / denominator
    w = width * scale
    h = height * scale
    x = x0 + (110 - w) / 2
    y = 41 + (103 - h) / 2
    label = "VERSO - miroir horizontal" if reverse else "FACE - dessin de référence"
    _center(c, x0 + 55, 153, label, 11)
    c.setStrokeColorRGB(0.65, 0.68, 0.71)
    c.setLineWidth(0.13 * mm)
    c.setDash(1.5 * mm, 1 * mm)
    c.rect(x * mm, y * mm, w * mm, h * mm, stroke=1, fill=0)
    c.setDash()
    shown = affinity.affine_transform(geometry, [-1, 0, 0, 1, width, 0]) if reverse else geometry
    c.setFillColorRGB(0.87, 0.89, 0.91)
    c.setStrokeColorRGB(0.08, 0.10, 0.13)
    c.setLineWidth(0.2 * mm)
    path = c.beginPath()
    for polygon in polygons(shown):
        for ring in [polygon.exterior, *polygon.interiors]:
            points = list(ring.coords)
            path.moveTo((x + points[0][0] * scale) * mm, (y + points[0][1] * scale) * mm)
            for px, py in points[1:]:
                path.lineTo((x + px * scale) * mm, (y + py * scale) * mm)
            path.close()
    c.drawPath(path, stroke=1, fill=1, fillMode=0)
    c.setStrokeColorRGB(0.35, 0.39, 0.42)
    c.setLineWidth(0.13 * mm)
    for xx in [x, x + w]:
        c.line(xx * mm, (y - 1) * mm, xx * mm, (y - 7) * mm)
    for yy in [y, y + h]:
        c.line((x - 1) * mm, yy * mm, (x - 7) * mm, yy * mm)
    _dimension(c, x, y - 5.5, x + w, y - 5.5, number(width) + " mm")
    _dimension(c, x - 5.5, y, x - 5.5, y + h, number(height) + " mm", True)


def render(stream, files, manifest, edition=EDITION):
    inputs = json.loads(files["inputs.json"])
    reviews = json.loads(files["reviews.json"])
    settings = inputs["settings"]
    pieces = reviews["approval"]["dossier"]["context"]["bindings"]["pieces"]
    revision = manifest["revision"]
    if not isinstance(revision, str) or len(revision) > 120 or any(ord(ch) < 32 or ord(ch) > 255 for ch in revision):
        raise InputError("Révision incompatible avec un plan lisible.", code="review_context")
    c = canvas.Canvas(stream, pagesize=PAGE_SIZE, invariant=1, pageCompression=1)
    c.setTitle("Plans cotés - " + revision)
    c.setAuthor("Acier Corten")
    approved = "approuvées" if edition >= 3 else "gelées"
    c.setSubject(f"Pièces {approved} - " + hashlib.sha256(frozen.encoded(manifest)).hexdigest())
    denominators = []
    for piece in pieces:
        index = piece["panel"]
        denominator = scale_for(piece["width_mm"], piece["height_mm"])
        denominators.append(denominator)
        _text(c, 15, 190, f"Panneau P{index:02d}", 20, True)
        _text(c, 15, 181, "Révision : " + revision, 9)
        if stringWidth("Révision : " + revision, "PlanSans", 9) > 267 * mm:
            raise InputError("Révision trop longue pour le plan.", code="review_context")
        c.setStrokeColorRGB(0.75, 0.78, 0.81)
        c.setLineWidth(0.2 * mm)
        c.line(15 * mm, 174 * mm, 282 * mm, 174 * mm)
        for x, label, value in [
            (15, "FORMAT NOMINAL", number(piece["width_mm"]) + " × " + number(piece["height_mm"]) + " mm"),
            (112, "ÉPAISSEUR", number(piece["thickness_mm"]) + " mm"),
            (177, "QUANTITÉ", str(piece["quantity"])),
            (229, "ÉCHELLE", "1:" + number(denominator)),
        ]:
            _text(c, x, 167, label, 8)
            _text(c, x, 160, value, 11, True)
        geometry = wkt.loads(files[f"geometry/panel-{index:02d}.wkt"].decode())
        if not all(math.isfinite(value) for value in geometry.bounds):
            raise InputError("Géométrie de plan illisible.", code="review_context")
        _view(c, geometry, settings, 27, False, denominator)
        _view(c, geometry, settings, 163, True, denominator)
        _text(c, 15, 24, "Pointillés : format nominal. Cotes en mm. Imprimer à 100 % sans ajustement.", 9)
        bending = inputs["choices"]["choices"]["pieces"][index - 1]["bending_required"]
        _text(
            c,
            15,
            18,
            "Pliage prévu : voir la fiche dédiée. Une vue 3D ne constitue pas un développé."
            if bending
            else f"Vues à plat des pièces {approved}. Une vue 3D ne constitue pas un développé de pliage.",
            9,
        )
        _text(c, 15, 10, "Plan pour revue - autorisation de fabrication à obtenir.", 9)
        _text(c, 257, 10, f"{index} / {len(pieces)}", 9)
        c.showPage()
    c.save()
    return len(pieces), denominators


def export(directory, expected_manifest, destination):
    if not isinstance(expected_manifest, str) or len(expected_manifest) != 64:
        raise InputError("Empreinte de pièces approuvées requise.", code="review_context")
    inspected = frozen.inspect(directory, expected_manifest)
    directory = Path(directory).resolve()
    raw = frozen._read(frozen._path(directory, "manifest.json"))
    if hashlib.sha256(raw).hexdigest() != expected_manifest:
        raise InputError("Les pièces approuvées ont changé.", code="review_context_conflict")
    manifest = json.loads(raw)
    files = {}
    for name in ["inputs.json", "reviews.json"] + [
        f"geometry/panel-{i:02d}.wkt" for i in range(1, inspected["panels"] + 1)
    ]:
        value = frozen._read(frozen._path(directory, name))
        expected = manifest["files"][name]
        if len(value) != expected["bytes"] or hashlib.sha256(value).hexdigest() != expected["sha256"]:
            raise InputError("Pièce remplacée pendant la préparation du plan.", code="review_context_conflict")
        files[name] = value
    if not isinstance(destination, str) or not destination.strip():
        raise InputError("Destination PDF requise.")
    requested = Path(destination).expanduser()
    if requested.is_symlink():
        raise InputError("Destination PDF déjà présente ; lien conservé.")
    target = requested.resolve()
    if target.suffix.lower() != ".pdf":
        raise InputError("Destination PDF requise.")
    if target.is_relative_to(directory):
        raise InputError("Enregistrez le plan hors des pièces approuvées.")
    if target.exists():
        raise InputError("Destination déjà présente ; aucun fichier remplacé.")
    if not target.parent.is_dir():
        raise InputError("Dossier de destination absent.")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".acier-plan-", suffix=".pdf", dir=target.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            count, denominators = render(stream, files, manifest)
            stream.flush()
            os.fsync(stream.fileno())
        result = {
            "schema_version": 1,
            "kind": "FrozenCuttingPlan",
            "purpose": frozen.PURPOSE,
            "source_manifest_sha256": expected_manifest,
            "revision": inspected["revision"],
            "file": str(target),
            "sha256": file_digest(temporary),
            "panels": count,
            "pages": count,
            "views_per_panel": 2,
            "unit": "mm",
            "paper": "A4_landscape",
            "scale_denominators": denominators,
            "authorizes_export": False,
        }
        os.link(temporary, target)
        handle = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(handle)
        finally:
            os.close(handle)
        return result
    except OSError as error:
        raise InputError("Enregistrement du plan interrompu ; aucun fichier existant remplacé.") from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
