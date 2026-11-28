"""Quotation content, provisional allocation, portable PDFs and legacy refusal."""

from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest
from shapely.geometry import box

from oxypanel import quotation, verdict, workshop_profile
from oxypanel.geometry import analyze
from oxypanel.model import InputError, Settings
from test_workshop_v4 import complete_v4


@pytest.fixture
def analyzed():
    settings = Settings(panels=2)
    analysis = analyze(box(0, 0, 900, 1800).difference(box(100, 100, 200, 200)), settings)
    report = {"settings": asdict(settings), "panels": [{"index": i, **deepcopy(analysis)} for i in (1, 2)]}
    report["verdict"] = verdict.combine([p["verdict"] for p in report["panels"]])
    pieces = [{"panel": i, "width_mm": 900, "height_mm": 1800, "thickness_mm": 3, "quantity": 1} for i in (1, 2)]
    profile = complete_v4("provisional")
    profile["rules"]["material"]["value"] = "S355J2W (déclaration provisoire)"
    attachments = {f"frozen/geometry/panel-{i:02d}.{ext}": b"fixture" for i in (1, 2) for ext in ("svg", "dxf")}
    return report, profile, pieces, attachments


def _literal(value):
    """Bytes of a PDF literal string body: \\n, \\(, \\\\ and \\ddd escapes."""
    out, k = bytearray(), 0
    while k < len(value):
        if value[k] != "\\":
            out.append(ord(value[k]))
            k += 1
            continue
        octal = re.match(r"[0-7]{1,3}", value[k + 1:])
        if octal:
            out.append(int(octal.group(), 8))
            k += 1 + len(octal.group())
        else:
            out.append(ord({"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f"}.get(value[k + 1], value[k + 1])))
            k += 2
    return bytes(out)


def _reportlab_text(data):
    """Text of an uncompressed ReportLab PDF, without Poppler.

    The quotation embeds subsets of the Vera TrueType fonts shipped with ReportLab, so the same
    bytes are produced on every platform, but a subset numbers its glyphs in order of first use:
    'é' is written \\003, not as Latin-1. Each subset font carries a ToUnicode CMap; decode the
    shown strings through it (standard Type 1 fonts are WinAnsi, read as cp1252)."""
    raw = data.decode("latin1")
    assert "/Filter" not in raw, "compressed PDF streams need pdftotext"

    def body(number):
        return re.search(rf"\n{number} 0 obj\n(.*?)\nendobj", raw, re.S).group(1)

    cmaps = {}
    for name, number in re.findall(r"/(F[\w+]+) (\d+) 0 R", raw):
        unicode = re.search(r"/ToUnicode (\d+) 0 R", body(number))
        if unicode:
            pairs = re.findall(r"<([0-9A-Fa-f]+)> <([0-9A-Fa-f]+)>", body(unicode.group(1)).split("beginbfchar", 1)[1])
            cmaps[name] = {int(code, 16): bytes.fromhex(text).decode("utf-16-be") for code, text in pairs}
    lines, font = [], None
    for token in re.finditer(r"/(F[\w+]+) [\d.]+ Tf|\(((?:\\.|[^\\)])*)\) Tj|T\*|\bET\b", raw):
        if token.group(1):
            font = token.group(1)
        elif token.group(2) is not None:
            shown = _literal(token.group(2))
            lines.append("".join(cmaps[font].get(code, "") for code in shown) if font in cmaps else shown.decode("cp1252"))
        else:
            lines.append("\n")
    return "".join(lines)


def pdf_text(data, tmp_path):
    """Poppler when it is installed (the Linux runners); otherwise decode ReportLab's streams."""
    if shutil.which("pdftotext"):
        path = tmp_path / "quotation.pdf"
        path.write_bytes(data)
        return subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True).stdout.decode()
    return _reportlab_text(data)


def test_json_carries_every_quotation_field_with_analysis_metrics_and_explicit_sources(analyzed):
    report, profile, pieces, attachments = analyzed
    result = quotation.build(*analyzed, requester="Camille Exemple")
    assert result["requester"] == "Camille Exemple"
    assert result["workshop"] == profile["name"]
    assert result["material_grade"]["value"] == "S355J2W (déclaration provisoire)"
    assert result["material_grade"]["source"] == profile["rules"]["material"]["source"]
    assert result["finish"]["value"] == "brut" and result["finish"]["status"] == "provisional"
    assert result["thickness_mm"] == 3 and result["quantity"] == 2
    assert result["sheet_formats"]["value"] == [{"width_mm": 1250, "height_mm": 2500}]
    metrics = report["panels"][0]["metrics"]
    for panel in result["panels"]:
        assert panel["mass_kg"] == panel["total_mass_kg"] == metrics["mass_kg"]
        assert panel["cut_length_mm"] == metrics["cut_length_mm"]
        assert panel["closed_contours"] == panel["estimated_piercings"] == 2
        assert panel["estimates_status"] == "provisional"
        assert panel["verdict"] == report["panels"][panel["panel"] - 1]["verdict"]
    assert result["totals"] == {
        "mass_kg": 2 * metrics["mass_kg"],
        "cut_length_mm": 2 * metrics["cut_length_mm"],
        "closed_contours": 4,
        "estimated_piercings": 4,
    }
    assert result["verdict"] == report["verdict"]
    assert result["dxf"]["inner_layer"] == "DECOUPE_INTERIEURE"
    assert result["dxf"]["outer_layer"] == "DECOUPE_EXTERIEURE"
    assert "horaires" in result["dxf"]["direction"] and "antihoraires" in result["dxf"]["direction"]
    assert result["dxf"]["compensation"] == "compensation du trait de coupe par la FAO"
    assert "avant" in result["dxf"]["order"] and result["dxf"]["unit"] == "mm"
    assert "DXF et SVG" in result["drawings_note"]
    assert "n'est pas disponible" in result["drawings_note"]
    for item in result["attachments"]:
        assert item["sha256"] == hashlib.sha256(attachments[item["file"]]).hexdigest()
        assert item["bytes"] == len(attachments[item["file"]])
    assert not result["authorizes_export"]
    assert "provisoire" in result["estimates_note"] and "FAO" in result["estimates_note"]


def test_two_900_by_1800_panels_need_two_1250_by_2500_sheets(analyzed):
    result = quotation.build(*analyzed)
    assert all(row["panels_per_sheet"] == row["sheet_count"] == 1 for row in result["allocation"]["panels"])
    assert result["allocation"]["by_format"] == [
        {
            "sheet_format": {"width_mm": 1250, "height_mm": 2500},
            "sheet_count": 2,
            "panel_count": 2,
            "scrap_percent": 48.16,
            "status": "provisional",
        }
    ]
    assert "rectangles nominaux" in result["allocation"]["note"]
    assert "Hors espacement" in result["allocation"]["note"]


def test_quantities_multiply_all_totals_and_partial_sheet_scrap(analyzed):
    report, profile, pieces, _ = analyzed
    for piece in pieces:
        piece.update(width_mm=500, height_mm=500, quantity=3 if piece["panel"] == 1 else 2)
    profile["rules"]["sheet_formats"]["measurement"]["formats"] = [{"width_mm": 1000, "height_mm": 1000}]
    result = quotation.build(*analyzed)
    assert result["quantity"] == 5
    assert result["totals"]["mass_kg"] == pytest.approx(5 * report["panels"][0]["metrics"]["mass_kg"])
    assert result["totals"]["cut_length_mm"] == pytest.approx(5 * report["panels"][0]["metrics"]["cut_length_mm"])
    assert result["totals"]["closed_contours"] == result["totals"]["estimated_piercings"] == 10
    allocation = result["allocation"]
    assert [row["panels_per_sheet"] for row in allocation["panels"]] == [4, 4]
    assert [row["last_sheet_panels"] for row in allocation["panels"]] == [3, 2]
    # Different panel types are deliberately not mixed onto the same sheet.
    assert allocation["by_format"][0]["sheet_count"] == 2
    assert allocation["by_format"][0]["scrap_percent"] == 37.5


def test_grid_can_rotate_and_selects_the_least_sheet_area(analyzed):
    _, profile, pieces, _ = analyzed
    for piece in pieces:
        piece.update(width_mm=1800, height_mm=900)
    profile["rules"]["sheet_formats"]["measurement"]["formats"].append({"width_mm": 1500, "height_mm": 3000})
    result = quotation.build(*analyzed)
    assert all(row["orientation"] == "rotated" for row in result["allocation"]["panels"])
    assert result["allocation"]["by_format"][0]["sheet_format"] == {"width_mm": 1250, "height_mm": 2500}


def test_unfitting_sheets_are_not_reported_as_an_allocation(analyzed):
    _, _, pieces, _ = analyzed
    pieces[0].update(width_mm=4000, height_mm=4000)
    result = quotation.build(*analyzed)
    assert result["allocation"]["panels"][0]["sheet_format"] == "à préciser"
    assert result["allocation"]["by_format"][0]["panel_count"] == 1


def test_empty_profile_uses_unspecified_instead_of_invented_workshop_values(analyzed, tmp_path):
    report, _, pieces, attachments = analyzed
    result = quotation.build(report, workshop_profile.default_profile(), pieces, attachments)
    for key in ("material_grade", "finish", "sheet_formats"):
        assert result[key]["value"] == result[key]["source"] == "à préciser"
    assert result["requester"] == result["workshop"] == "à préciser"
    assert result["dxf"]["workshop_request"]["value"] == "à préciser"
    assert result["allocation"]["by_format"] == []
    assert all(p["sheet_format"] == "à préciser" for p in result["allocation"]["panels"])
    assert all(
        "provisoires" in row["status_label"] or row["status_label"] == "À faire valider"
        for row in result["verdict"]["criteria"]
    )
    output = quotation.documents(report, workshop_profile.default_profile(), pieces, attachments)
    text = " ".join(pdf_text(output[quotation.PDF_NAME], tmp_path).split())
    if shutil.which("pdftotext"):
        assert "Demandeur : à préciser" in text
        assert "Nuance : à préciser" in text
        assert "Finition : à préciser" in text


@pytest.mark.parametrize("finish,expected", [("pre_weathered", "pré-patiné"), ("other", "finition à discuter")])
def test_finish_measurement_or_declared_text_is_preserved(analyzed, finish, expected):
    analyzed[1]["rules"]["finish"].update(measurement={"finish": finish}, value="finition à discuter")
    assert quotation.build(*analyzed)["finish"]["value"] == expected


@pytest.mark.parametrize("mode", ["missing", "null", "incomplete", "unknown_source", "empty_project"])
def test_missing_or_incomplete_panel_verdict_requires_reanalysis(analyzed, mode):
    report = analyzed[0]
    if mode == "missing":
        report["panels"][1].pop("verdict")
    elif mode == "null":
        report["panels"][1]["verdict"] = None
    elif mode == "incomplete":
        report["panels"][1]["verdict"]["criteria"].pop()
    elif mode == "unknown_source":
        report["panels"][1]["verdict"]["criteria"][0]["source"] = "trusted"
    else:
        report["panels"] = []
    with pytest.raises(InputError, match="Réanalyser le projet") as caught:
        quotation.documents(*analyzed)
    assert caught.value.code == "review_context"


def test_pdf_contains_readable_content_sources_hashes_and_no_machine_identity(analyzed, tmp_path):
    report, profile, _, _ = analyzed
    report["source"] = {"name": "/home/private-operator/source.svg"}
    report["path"] = "/home/private-operator/project"
    profile["rules"]["material"]["source"] = "/home/private-operator/material.pdf"
    result = quotation.documents(*analyzed, requester="Camille Exemple")
    text = pdf_text(result[quotation.PDF_NAME], tmp_path)
    assert result[quotation.PDF_NAME].startswith(b"%PDF-")
    assert len(re.findall(rb"/Type /Page\b", result[quotation.PDF_NAME])) >= 2
    for phrase in (
        "Demande de devis Oxymax",
        "Camille Exemple",
        "S355J2W",
        "1250",
        "DECOUPE_INTERIEURE",
        "DECOUPE_EXTERIEURE",
        "SHA-256",
    ):
        assert phrase in text
    if shutil.which("pdftotext"):
        for phrase in (
            "Épaisseur",
            "Rigidité",
            "Planéité",
            "Manutention",
            "compensation du trait de coupe par la FAO",
            "valeurs provisoires par défaut",
            "amorçages",
            "DXF et SVG",
            "à préciser",
            "gamma",
        ):
            assert phrase in " ".join(text.split())
    sheet = json.loads(result[quotation.JSON_NAME])
    for item in sheet["attachments"]:
        assert item["file"] in text and item["sha256"] in text
    assert hashlib.sha256(result[quotation.JSON_NAME]).hexdigest() in text
    for forbidden in ("private-operator", "/home/", str(Path.home())):
        assert forbidden not in result[quotation.JSON_NAME].decode()
        assert forbidden not in text
        assert forbidden.encode() not in result[quotation.PDF_NAME]
    assert result == quotation.documents(*analyzed, requester="Camille Exemple")


@pytest.mark.parametrize(
    "path",
    [
        "/home/private-operator/file.pdf",
        "C:\\Users\\private-operator\\file.pdf",
        "\\\\host\\private-operator\\file.pdf",
    ],
)
def test_free_text_paths_are_not_copied_into_json_or_pdf(analyzed, tmp_path, path):
    profile = analyzed[1]
    profile["name"] = path
    profile["rules"]["material"]["value"] = "Document : " + path
    analyzed[0]["panels"][0]["verdict"]["criteria"][0]["detail"] = "Source : " + path
    result = quotation.documents(*analyzed, requester=path)
    assert "private-operator" not in result[quotation.JSON_NAME].decode()
    assert "private-operator" not in pdf_text(result[quotation.PDF_NAME], tmp_path)


def test_declared_web_sources_are_preserved_without_being_mistaken_for_local_paths(analyzed, tmp_path):
    source = "https://atelier.example/material-specification"
    analyzed[1]["rules"]["material"]["source"] = source
    output = quotation.documents(*analyzed)
    assert json.loads(output[quotation.JSON_NAME])["material_grade"]["source"] == source
    assert source in pdf_text(output[quotation.PDF_NAME], tmp_path)


@pytest.mark.parametrize("path", ["/tmp/secret.svg", "../secret.svg", "C:/secret.svg", "bad\\secret.svg"])
def test_attachment_paths_must_be_relative_and_portable(analyzed, path):
    analyzed[3][path] = b"bad"
    with pytest.raises(InputError, match="non portable"):
        quotation.build(*analyzed)


def test_selected_stock_row_reaches_the_quotation_and_pdf(analyzed,tmp_path):
    report,profile,pieces,attachments = analyzed
    row = dict(reference="Stock pilote 3",grade="S235J2W",thickness_mm=3,tolerance_mm=.15,width_mm=1250,height_mm=2500,
               process="laser_fibre",availability="quote",source="Devis fictif P3",date="2026-01-01")
    profile.update(schema_version=5,stock=[row])
    for panel in report["panels"]:
        panel["rules"].update(stock_revision=profile["revision"],stock_reference=row["reference"],stock_options=[row])
    sheet = quotation.build(report,profile,pieces,attachments)
    assert sheet["material_grade"]["value"] == "S235J2W"
    assert all(panel["reference"] == "Stock pilote 3" for panel in sheet["stock"])
    assert sheet["material_grade"]["source"] == "Devis fictif P3"
    text = pdf_text(quotation.documents(*analyzed)[quotation.PDF_NAME], tmp_path)
    assert "Stock pilote 3" in text and "sur devis" in text


def test_horizontal_stiffeners_appear_in_quotation_json_and_pdf(analyzed, tmp_path):
    report, profile, pieces, attachments = analyzed
    stiff = {"count": 2, "profile": "Tube carré 40 × 40 × 3 mm"}
    for panel in report["panels"]:
        panel["metrics"]["flatness"]["horizontal_stiffeners"] = dict(stiff)
    sheet = quotation.build(report, profile, pieces, attachments)
    assert sheet["horizontal_stiffeners"]["count"] == 2
    assert sheet["horizontal_stiffeners"]["profile"] == "Tube carré 40 × 40 × 3 mm"
    assert sheet["horizontal_stiffeners"]["status"] == "provisional"
    text = pdf_text(quotation.documents(report, profile, pieces, attachments)[quotation.PDF_NAME], tmp_path)
    assert "2 traverses horizontales" in text and "Tube carré 40" in text
