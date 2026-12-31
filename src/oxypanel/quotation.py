"""Portable quotation sheets from analyzed panels and explicit workshop declarations.

The rectangular sheet allocation is a provisional grid estimate, without mixed-panel
nesting, cutting allowances or CAM margins. It never authorizes manufacturing.
"""

from copy import deepcopy
import hashlib
from html import escape
import io
import math
from pathlib import Path, PurePosixPath
import re

import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

from . import dossier_findings, dossier_grades, verdict, workshop_profile
from .cutting_package import encoded
from .dossier_findings import EDITION
from .model import InputError

UNSPECIFIED = "à préciser"
JSON_NAME = "demande-de-devis.json"
PDF_NAME = "demande-de-devis.pdf"
PROVISIONAL = "Estimation provisoire, à confirmer par Oxymax."
ALLOCATION_NOTE = (
    "Répartition provisoire en grille par type de panneau, avec rotation possible, sans mélange des types. "
    "Hors espacement, marges et trait de coupe FAO ; chute calculée sur les rectangles nominaux, "
    "hors évidements. Ce n'est pas une imbrication de fabrication."
)
DRAWINGS_NOTE = (
    "Les DXF et SVG des panneaux sont joints. La planche cotée SVG de l'interface "
    "n'est pas disponible dans cette fiche ; voir aussi le plan.pdf du paquet atelier."
)


def _text(value):
    """Do not export workstation paths through free text or PDF metadata."""
    if not isinstance(value, str) or not value.strip():
        return UNSPECIFIED
    scanned = re.sub(r"\bhttps?://\S+", "", value)
    if re.search(r"(?:^|[\s\"'(=:])(?:/|~[/\\]|[A-Za-z]:[/\\]|\\\\)", scanned):
        return UNSPECIFIED
    return " ".join(value.split())


def grade_text(value):
    """« S355J2W / Corten B » names a grade, not a path to keep out of the documents."""
    return _text(value.replace(" / ", " ou "))


def _portable(value):
    if isinstance(value, str):
        return _text(value)
    if isinstance(value, list):
        return [_portable(item) for item in value]
    if isinstance(value, dict):
        return {key: _portable(item) for key, item in value.items()}
    return value


def require_verdicts(report):
    panels = report.get("panels") or []
    for panel in panels:
        value = panel.get("verdict")
        lines = value.get("criteria") if isinstance(value, dict) else None
        if (
            not isinstance(lines, list)
            or len(lines) != len(verdict.CRITERIA)
            or any(not isinstance(line, dict) for line in lines)
            or {line.get("criterion") for line in lines} != set(verdict.CRITERIA)
            or any(
                line.get("status") not in verdict.STATUSES or line.get("source") not in verdict.SOURCES
                for line in lines
            )
        ):
            raise InputError(
                "Verdict par critère absent ou incomplet. Réanalyser le projet avant de préparer le dossier atelier.",
                code="review_context",
            )
    if not panels:
        raise InputError("Réanalyser le projet : aucun panneau analysé.", code="review_context")


def _qualified(value):
    lines = []
    for row in value["criteria"]:
        key, status, source = row["criterion"], row["status"], row["source"]
        lines.append(
            {
                "criterion": key,
                "label": verdict.CRITERIA[key],
                "status": status,
                "status_label": verdict._status_label(key, status, source),
                "source": source,
                "source_text": verdict.SOURCE_TEXTS[source],
                **{k: deepcopy(row[k]) for k in ("detail", "codes", "finding_indices") if k in row},
            }
        )
    result = verdict.summarize(lines)
    if "sheet" in value:
        result["sheet"] = deepcopy(value["sheet"])
    return _portable(result)


def _declaration(profile, key, value=None):
    row = profile["rules"][key]
    return {
        "value": _portable(row["value"] if value is None else value),
        "status": row["status"],
        "source": _text(row["source"]),
        "date": _text(row["date"]),
    }


def _allocation(panels, formats):
    allocations, groups = [], {}
    for panel in panels:
        width, height, quantity = (panel[k] for k in ("width_mm", "height_mm", "quantity"))
        candidates = []
        for sheet in formats:
            sw, sh = sheet["width_mm"], sheet["height_mm"]
            for w, h, orientation in ((width, height, "original"), (height, width, "rotated")):
                capacity = math.floor(sw / w) * math.floor(sh / h)
                if capacity:
                    count = math.ceil(quantity / capacity)
                    candidates.append((count * sw * sh, sw * sh, count, capacity, orientation, sheet))
        if not candidates:
            allocations.append({"panel": panel["panel"], "sheet_format": UNSPECIFIED, "status": "provisional"})
            continue
        _, _, count, capacity, orientation, sheet = min(candidates, key=lambda row: row[:2])
        used_area = quantity * width * height
        scrap = 100 * (1 - used_area / (count * sheet["width_mm"] * sheet["height_mm"]))
        allocations.append(
            {
                "panel": panel["panel"],
                "sheet_format": sheet,
                "orientation": orientation,
                "quantity": quantity,
                "panels_per_sheet": capacity,
                "sheet_count": count,
                "last_sheet_panels": quantity - (count - 1) * capacity,
                "scrap_percent": round(scrap, 4),
                "status": "provisional",
            }
        )
        key = (sheet["width_mm"], sheet["height_mm"])
        group = groups.setdefault(key, {"sheet_format": sheet, "sheet_count": 0, "panel_count": 0, "used_area_mm2": 0})
        group["sheet_count"] += count
        group["panel_count"] += quantity
        group["used_area_mm2"] += used_area
    for (width, height), group in groups.items():
        area = group.pop("used_area_mm2")
        group["scrap_percent"] = round(100 * (1 - area / (group["sheet_count"] * width * height)), 4)
        group["status"] = "provisional"
    return {"note": ALLOCATION_NOTE, "panels": allocations, "by_format": list(groups.values())}


def _attachments(files):
    result = []
    for name, value in sorted(files.items()):
        path = PurePosixPath(name)
        if (
            not name
            or path.is_absolute()
            or str(path) != name
            or ".." in path.parts
            or "\\" in name
            or ":" in name
            or any(ord(c) < 32 for c in name)
        ):
            raise InputError("Chemin de pièce jointe non portable.", code="review_context")
        result.append({"file": name, "bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()})
    return result


def _published(workshop):
    """Capacités du site d'Oxymax jointes à la demande : bornes publiées, puis ce qu'il reste à confirmer."""
    from . import oxymax_public

    if not oxymax_public.applies(workshop):
        return None
    data = oxymax_public.load()
    return {
        "verified": data["verified"],
        "status": "published_not_confirmed",
        "sources": [row["url"] for row in data["sources"].values()],
        "laser_tables_mm": [[t["width_mm"], t["height_mm"]] for t in data["laser"]["tables_mm"]],
        "steel_thickness_mm": [data["laser"]["thickness_minimum_mm"], data["laser"]["thickness_maximum_mm"]["steel"]],
        "published_grades": data["grades"]["published"],
        "to_confirm": data["not_published"],
    }


def build(report, profile, pieces, attachments, *, requester=None, edition=EDITION, grade_notice=None):
    """Build JSON data without reading a live project, OS account or filesystem path.

    Requester is an optional explicitly declared identity, never inferred from a
    reviewer, workshop name or operating-system account.
    """
    require_verdicts(report)
    profile = workshop_profile.upgrade(profile)
    if len(pieces) != len(report["panels"]) or {p["panel"] for p in pieces} != {p["index"] for p in report["panels"]}:
        raise InputError("Panneaux du devis différents de l'analyse.", code="review_context")
    scope = next((p["rules"]["scope"] for p in report["panels"] if "scope" in p.get("rules", {})), None)
    if scope is not None:
        profile = workshop_profile.scoped(profile, scope)
    measurements = {k: row["measurement"] for k, row in profile["rules"].items()}
    formats = (measurements["sheet_formats"] or {}).get("formats", [])
    finish = (measurements["finish"] or {}).get("finish")
    finish = {"raw": "brut", "pre_weathered": "pré-patiné"}.get(finish)
    if profile["schema_version"] >= 5 and any(p.get("rules", {}).get("stock_revision") != profile["revision"]
                                              for p in report["panels"]):
        raise InputError("Références de tôle modifiées. Réanalyser le projet avant le devis.", code="review_context")
    panels = []
    for piece in pieces:
        panel = next(p for p in report["panels"] if p["index"] == piece["panel"])
        metrics, quantity = panel["metrics"], piece["quantity"]
        panels.append(
            {
                **{key: piece[key] for key in ("panel", "width_mm", "height_mm", "thickness_mm", "quantity")},
                "mass_kg": metrics["mass_kg"],
                "total_mass_kg": metrics["mass_kg"] * quantity,
                "cut_length_mm": metrics["cut_length_mm"],
                "total_cut_length_mm": metrics["cut_length_mm"] * quantity,
                "closed_contours": metrics["closed_cut_contours"],
                "estimated_piercings": metrics["closed_cut_contours"],
                "total_closed_contours": metrics["closed_cut_contours"] * quantity,
                "total_estimated_piercings": metrics["closed_cut_contours"] * quantity,
                "estimates_status": "provisional",
                "verdict": _qualified(panel["verdict"]),
                **({"findings": dossier_findings.summary(panel, edition)} if edition >= 2 else {}),
            }
        )
    named = profile["rules"]["material"]["value"]
    material_grade = _declaration(profile, "material", grade_text(named) if edition >= 3 else named)
    if profile["schema_version"] >= 5:
        row, selected = dossier_grades.selected_stock(report, profile)
        if row is not None:
            material_grade = {"value":row["grade"], "source":_text(row["source"]), "date":row["date"],
                              "status":"confirmed" if all(r["availability"] == "confirmed" for r in selected) else "provisional"}
    stiffeners = next(
        (
            p.get("metrics", {}).get("flatness", {}).get("horizontal_stiffeners")
            for p in report["panels"]
            if p.get("metrics", {}).get("flatness", {}).get("horizontal_stiffeners")
        ),
        None,
    )
    # Worst check over the panels: a traverse that fails on one panel is not announced as a support.
    checks = [p["metrics"]["flatness"]["supports"]["horizontal_stiffeners"]["stiffener"]["status"]
              for p in report["panels"]
              if "stiffener" in p.get("metrics", {}).get("flatness", {}).get("supports", {}).get("horizontal_stiffeners", {})]
    stiffener_check = next((s for s in ("unverified", "insufficient", "verified") if s in checks), "unverified")
    return {
        "schema_version": 1,
        "kind": "OxymaxQuotationRequest",
        "authorizes_export": False,
        **({"stock_revision": profile["revision"], "stock": [
            {"panel": p["index"], "reference": p.get("rules", {}).get("stock_reference"), "options": p.get("rules", {}).get("stock_options", [])}
            for p in report["panels"]]} if profile["schema_version"] >= 5 else {}),
        **({
            "horizontal_stiffeners": {
                "count": stiffeners["count"],
                "profile": _text(stiffeners["profile"]),
                **({"section": stiffeners["section"]} if "section" in stiffeners else {}),
                "check": stiffener_check,
                "status": "provisional",
                "note": "Liaison panneau/traverse sans jeu supposée ; profil, fixation et fabrication à confirmer par l'atelier ou une étude.",
            }
        } if stiffeners else {}),
        "requester": _text(requester),
        "workshop": _text(profile["name"]),
        "material_grade": material_grade,
        **({"grade_notice": _text(grade_notice)} if grade_notice else {}),
        "finish": _declaration(profile, "finish", finish),
        "sheet_formats": _declaration(profile, "sheet_formats", formats or UNSPECIFIED),
        "thickness_mm": report["settings"]["thickness_mm"],
        "quantity": sum(p["quantity"] for p in panels),
        "panels": panels,
        "totals": {
            key: sum(p[field] for p in panels)
            for key, field in (
                ("mass_kg", "total_mass_kg"),
                ("cut_length_mm", "total_cut_length_mm"),
                ("closed_contours", "total_closed_contours"),
                ("estimated_piercings", "total_estimated_piercings"),
            )
        },
        "published_capacities": _published(profile["name"]),
        "estimates_note": PROVISIONAL + " Un amorçage estimé par contour fermé ; nombre réel choisi par la FAO.",
        "allocation": _allocation(panels, formats),
        "verdict": verdict.combine([p["verdict"] for p in panels]),
        "dxf": {
            "unit": "mm",
            "inner_layer": "DECOUPE_INTERIEURE",
            "outer_layer": "DECOUPE_EXTERIEURE",
            "direction": "Intérieurs horaires, extérieurs antihoraires, origine physique en bas à gauche.",
            "order": "Contours intérieurs avant les extérieurs.",
            "compensation": "compensation du trait de coupe par la FAO",
            "workshop_request": _declaration(profile, "dxf", measurements["dxf"]),
            "note": "Convention des fichiers joints ; compatibilité avec la demande atelier à confirmer par Oxymax.",
        },
        "drawings_note": DRAWINGS_NOTE,
        "attachments_scope": "Pièces du paquet hors fiche de devis et manifeste ; le manifeste porte aussi leurs empreintes.",
        "attachments": _attachments(attachments),
    }


def render(sheet, json_sha256, edition=EDITION):
    """Deterministic, paginated PDF with full attachment hashes and O2 source labels."""
    fonts = Path(reportlab.__file__).parent / "fonts"
    for name, filename in (("QuotationSans", "Vera.ttf"), ("QuotationBold", "VeraBd.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(fonts / filename)))
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("Quote", fontName="QuotationSans", fontSize=9, leading=13, spaceAfter=5))
    styles.add(
        ParagraphStyle(
            "QuoteHeading",
            parent=styles["Quote"],
            fontName="QuotationBold",
            fontSize=13,
            leading=17,
            spaceBefore=12,
            keepWithNext=True,
        )
    )
    styles.add(ParagraphStyle("QuoteHash", parent=styles["Quote"], fontSize=7, leading=10, wordWrap="CJK"))

    def paragraph(value, style="Quote"):
        # The bundled Vera font has no Greek gamma/phi glyphs. Spell these symbols
        # out in the PDF; retain the original O2 detail verbatim in the JSON.
        text = str(value).replace("γ", "gamma").replace("φ", "phi")
        return Paragraph(escape(text), styles[style])

    def display(value):
        if isinstance(value, (int, float)):
            return format(value, ".6g").replace(".", ",")
        if isinstance(value, (list, dict)):
            return encoded(value).decode().strip()
        return str(value)

    def amount(value):
        """A mass or a length of cut: two decimals are more than an estimate holds."""
        return display(value) if edition < 3 else f"{value:.2f}".replace(".", ",")

    story = [
        paragraph("Demande de devis Oxymax", "QuoteHeading"),
        paragraph("Pour revue et devis - autorisation de fabrication à obtenir."),
        paragraph(sheet["estimates_note"]),
    ]

    def heading(text):
        story.append(paragraph(text, "QuoteHeading"))

    def declaration(label, row):
        status = "confirmation déclarée" if row["status"] == "confirmed" else "provisoire"
        story.append(
            paragraph(f"{label} : {display(row['value'])} ({status}). Source : {row['source']} ; date : {row['date']}.")
        )

    story.append(paragraph(f"Demandeur : {sheet['requester']}"))
    story.append(paragraph(f"Atelier : {sheet['workshop']}"))
    declaration("Nuance", sheet["material_grade"])
    if "grade_notice" in sheet:
        story.append(paragraph(sheet["grade_notice"]))
    if "stock" in sheet:
        for panel in sheet["stock"]:
            options = panel["options"]
            labels = {"confirmed":"confirmée pour cette commande", "capacity":"capacité machine", "quote":"sur devis"}
            lines = [f"{o['reference']} · {o['grade']} · {o['thickness_mm']} mm · {labels[o['availability']]} · {o['source']} ({o['date']})"
                     for o in options]
            story.append(paragraph(f"Tôles du panneau {panel['panel']} · profil révision {sheet['stock_revision']} · "
                                   + (" / ".join(lines) or f"{panel.get('reference') or 'Tôle'} · disponibilité à confirmer")))
    published = sheet.get("published_capacities")
    if published:
        tables = ", ".join(f"{display(w)} x {display(h)}" for w, h in published["laser_tables_mm"])
        low, high = published["steel_thickness_mm"]
        story.append(paragraph(
            f"Capacités publiées par Oxymax (site, relevé du {published['verified']}, non confirmées pour cette commande) : "
            f"tables laser {tables} mm ; acier de {display(low)} à {display(high)} mm ; nuances citées : "
            f"{', '.join(published['published_grades'])}. À confirmer : {' ; '.join(published['to_confirm'])}."))
    units = "panneau" if edition >= 3 and sheet["quantity"] == 1 else "panneaux"
    story.append(
        paragraph(f"Épaisseur : {display(sheet['thickness_mm'])} mm ; quantité totale : {sheet['quantity']} {units}.")
    )
    if "horizontal_stiffeners" in sheet:
        stiff = sheet["horizontal_stiffeners"]
        noun = "traverse horizontale" if stiff["count"] == 1 else "traverses horizontales"
        story.append(
            paragraph(
                f"Raidisseurs déclarés : {stiff['count']} {noun} ({stiff['profile']}, provisoire). "
                + {"verified": "Traverse vérifiée comme poutre entre ses fixations sous le vent de calcul. ",
                   "insufficient": "Traverse insuffisante sous le vent de calcul : non comptée comme appui. ",
                   "unverified": "Section non renseignée : traverse non vérifiée, non comptée comme appui. "}[
                    stiff.get("check", "unverified")]
                + stiff["note"]
            )
        )
    declaration("Finition", sheet["finish"])
    declaration("Formats de tôle demandés (mm)", sheet["sheet_formats"])
    heading("Quantités et estimations provisoires")
    rows = [
        [
            paragraph(label)
            for label in (
                "Panneau / format mm",
                "Qté",
                "Masse kg / totale",
                "Coupe m / totale",
                "Contours / amorçages estimés par pièce",
            )
        ]
    ]
    for p in sheet["panels"]:
        rows.append(
            [
                paragraph(value)
                for value in (
                    f"P{p['panel']:02d} / {display(p['width_mm'])} x {display(p['height_mm'])}",
                    p["quantity"],
                    f"{amount(p['mass_kg'])} / {amount(p['total_mass_kg'])}",
                    f"{amount(p['cut_length_mm'] / 1000)} / {amount(p['total_cut_length_mm'] / 1000)}",
                    f"{p['closed_contours']} / {p['estimated_piercings']}",
                )
            ]
        )
    table = Table(rows, colWidths=[47 * mm, 12 * mm, 34 * mm, 35 * mm, 46 * mm], repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9edef")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#a3acb0")),
            ]
        )
    )
    story.append(table)
    totals = sheet["totals"]
    story.append(
        paragraph(
            f"Total provisoire : {amount(totals['mass_kg'])} kg ; {amount(totals['cut_length_mm'] / 1000)} m de coupe ; {totals['closed_contours']} contours ; {totals['estimated_piercings']} amorçages estimés."
        )
    )
    heading("Répartition par format de tôle")
    story.append(paragraph(sheet["allocation"]["note"]))
    for row in sheet["allocation"]["panels"]:
        sheet_format = row["sheet_format"]
        text = f"P{row['panel']:02d} : format de tôle {UNSPECIFIED} (aucun format déclaré compatible)."
        if isinstance(sheet_format, dict):
            text = f"P{row['panel']:02d} : {display(sheet_format['width_mm'])} x {display(sheet_format['height_mm'])} mm ; {row['panels_per_sheet']} panneau(x) par tôle ; {row['sheet_count']} tôle(s) ; dernière tôle : {row['last_sheet_panels']} panneau(x) ; chute {display(row['scrap_percent'])} % ({row['orientation']})."
        story.append(paragraph(text))
    for row in sheet["allocation"]["by_format"]:
        fmt = row["sheet_format"]
        story.append(
            paragraph(
                f"Total {display(fmt['width_mm'])} x {display(fmt['height_mm'])} mm : {row['panel_count']} panneaux sur {row['sheet_count']} tôles ; chute provisoire {display(row['scrap_percent'])} %."
            )
        )
    heading("Verdict du projet et sources")

    def criteria(value):
        story.append(paragraph(value["label"]))
        for row in value["criteria"]:
            story.append(
                KeepTogether(
                    [
                        paragraph(f"{row['label']} : {row['status_label']} - {row['source_text']}"),
                        paragraph(row.get("detail", "")),
                    ]
                )
            )

    criteria(sheet["verdict"])
    for panel in sheet["panels"]:
        heading(f"Panneau P{panel['panel']:02d} - verdict par critère")
        if "findings" in panel:
            for line in dossier_findings.sentences(panel["findings"], edition):
                story.append(paragraph(line))
        criteria(panel["verdict"])
    heading("Convention DXF et dessins joints")
    dxf = sheet["dxf"]
    story.append(paragraph(f"Couches : {dxf['inner_layer']} / {dxf['outer_layer']} ; unité : {dxf['unit']}."))
    for key in ("direction", "order", "compensation", "note"):
        story.append(paragraph(dxf[key]))
    declaration("Convention demandée par l'atelier", dxf["workshop_request"])
    story.append(paragraph(sheet["drawings_note"]))
    heading("Fichiers joints - empreintes SHA-256")
    story.append(paragraph(sheet["attachments_scope"]))
    for item in [*sheet["attachments"], {"file": JSON_NAME, "sha256": json_sha256}]:
        story.append(KeepTogether([paragraph(item["file"]), paragraph(item["sha256"], "QuoteHash"), Spacer(1, 2 * mm)]))

    stream = io.BytesIO()
    document = SimpleDocTemplate(
        stream,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title="Demande de devis Oxymax",
        author="Acier Corten",
        invariant=1,
        pageCompression=0,
    )

    def footer(canvas, doc):
        canvas.setFont("QuotationSans", 8)
        canvas.drawString(18 * mm, 10 * mm, "Pour devis - valeurs provisoires à confirmer par Oxymax")
        canvas.drawRightString(192 * mm, 10 * mm, str(doc.page))

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return stream.getvalue()


def documents(report, profile, pieces, attachments, *, requester=None, edition=EDITION, grade_notice=None):
    sheet = build(
        report, profile, pieces, attachments, requester=requester, edition=edition, grade_notice=grade_notice
    )
    data = encoded(sheet)
    return {JSON_NAME: data, PDF_NAME: render(sheet, hashlib.sha256(data).hexdigest(), edition)}
