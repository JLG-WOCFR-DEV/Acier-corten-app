"""Indicative price: measured quantities, declared rates only, migration and quote content."""

from copy import deepcopy
from dataclasses import asdict
import json
import math

import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel import quotation, verdict, workshop_profile as workshop
from oxypanel.decorative_motifs import build as motif
from oxypanel.geometry import analyze
from oxypanel.model import InputError, Settings
from test_quotation_sheet import pdf_text
from test_workshop_profile import confirmed
from test_workshop_v4 import complete_v4

RATES = {
    "currency": "EUR",
    "taxes": "HT",
    "setup_fee": 40,
    "rates": [{"thickness_mm": 3, "material_basis": "kg", "material_price": 2, "cut_per_m": 1.5, "piercing": 0.25}],
}


def report_of(shape, panels=1):
    settings = Settings(panels=panels)
    analysis = analyze(shape, settings)
    report = {
        "settings": asdict(settings),
        "panels": [{"index": i, **deepcopy(analysis)} for i in range(1, panels + 1)],
    }
    report["verdict"] = verdict.combine([p["verdict"] for p in report["panels"]])
    return report


def pieces_of(report, quantity=1):
    return [
        {"panel": p["index"], "width_mm": 900, "height_mm": 1800, "thickness_mm": 3, "quantity": quantity}
        for p in report["panels"]
    ]


def profile_with(pricing=None):
    profile = complete_v4("provisional")
    profile["rules"]["pricing"]["measurement"] = deepcopy(pricing)
    return profile


def test_a_plain_rectangle_cuts_its_perimeter_once():
    report = report_of(box(0, 0, 900, 1800))
    metrics = report["panels"][0]["metrics"]
    assert metrics["cut_length_mm"] == pytest.approx(5400)
    assert metrics["closed_cut_contours"] == 1
    measures = quotation.estimate(report, profile_with(RATES), pieces_of(report, 3))["measures"]
    assert measures["cut_length_m"] == pytest.approx(16.2)
    assert measures["minimum_piercings"] == measures["closed_contours"] == 3
    assert measures["density_kg_m3"] == pytest.approx(7850)


def test_round_holes_add_their_polygon_perimeters_and_one_piercing_each():
    holes = [Point(x, y).buffer(50) for x in (300, 600) for y in (400, 900, 1400)]
    report = report_of(box(0, 0, 900, 1800).difference(unary_union(holes)))
    metrics = report["panels"][0]["metrics"]
    polygon = 64 * 2 * 50 * math.sin(math.pi / 64)  # buffer() draws a 64-gon.
    assert metrics["cut_length_mm"] == pytest.approx(5400 + 6 * polygon)
    assert 6 * polygon == pytest.approx(6 * 2 * math.pi * 50, rel=1e-3)
    assert metrics["closed_cut_contours"] == 7


def test_the_catalog_lattice_keeps_its_frozen_cut_length():
    report = report_of(motif("treillis"))
    metrics = report["panels"][0]["metrics"]
    # 28 diamonds 150 × 190 mm in a 900 × 1 800 mm plate: frozen on 1 November 2026.
    assert metrics["cut_length_mm"] == pytest.approx(5400 + 28 * 4 * math.hypot(75, 95))
    assert round(metrics["cut_length_mm"], 2) == 18956.16
    assert metrics["closed_cut_contours"] == 29


@pytest.fixture
def rectangle():
    report = report_of(box(0, 0, 900, 1800).difference(box(100, 100, 200, 200)), panels=2)
    return report, pieces_of(report, 2)


def test_without_any_rate_the_estimate_stays_to_be_specified_and_lists_every_rate(rectangle):
    report, pieces = rectangle
    result = quotation.estimate(report, profile_with(None), pieces)
    assert result["status"] == "unpriced" and result["total"] is None and result["is_offer"] is False
    assert all(line["status"] == "missing" and line["low"] is None for line in result["lines"])
    assert result["missing"] == [
        "Devise et base HT ou TTC des tarifs",
        "Prix matière (€/kg ou €/m²) à 3 mm",
        "Prix au mètre de coupe à 3 mm",
        "Prix par amorçage à 3 mm",
        "Forfait de préparation",
    ]
    assert result["currency"] is None and result["rates_status"] == "provisional"


def test_declared_rates_price_every_line_with_a_material_range(rectangle):
    report, pieces = rectangle
    result = quotation.estimate(report, profile_with(RATES), pieces)
    metrics = report["panels"][0]["metrics"]
    lines = {line["key"]: line for line in result["lines"]}
    nominal_kg = 4 * 0.9 * 1.8 * 0.003 * 7850
    sheet_kg = 4 * 1.25 * 2.5 * 0.003 * 7850  # One 1 250 × 2 500 sheet per panel.
    assert lines["material"]["quantity"] == pytest.approx(nominal_kg)
    assert lines["material"]["high_quantity"] == pytest.approx(sheet_kg)
    assert (lines["material"]["low"], lines["material"]["high"]) == (round(2 * nominal_kg, 2), round(2 * sheet_kg, 2))
    cut = 4 * metrics["cut_length_mm"] / 1000
    assert lines["cut"]["low"] == lines["cut"]["high"] == round(1.5 * cut, 2)
    assert lines["piercing"]["quantity"] == 8 and lines["piercing"]["low"] == 2
    assert lines["setup"]["low"] == lines["setup"]["high"] == 40
    low = round(2 * nominal_kg, 2) + round(1.5 * cut, 2) + 2 + 40
    high = round(2 * sheet_kg, 2) + round(1.5 * cut, 2) + 2 + 40
    assert result["total"]["low"] == pytest.approx(low) and result["total"]["high"] == pytest.approx(high)
    assert result["total"]["per_panel_low"] == pytest.approx(round(low / 4, 2))
    assert result["status"] == "estimated" and result["missing"] == []
    assert result["measures"]["sheet_count"] == 4 and result["measures"]["sheet_area_m2"] == pytest.approx(12.5)


def test_partial_rates_price_what_is_declared_and_name_the_rest(rectangle):
    report, pieces = rectangle
    partial = {
        **RATES,
        "setup_fee": None,
        "rates": [{**RATES["rates"][0], "material_basis": None, "material_price": None, "piercing": None}],
    }
    result = quotation.estimate(report, profile_with(partial), pieces)
    assert result["status"] == "partial" and result["total"] is None
    assert [line["status"] for line in result["lines"]] == ["missing", "priced", "missing", "missing"]
    assert result["missing"] == [
        "Prix matière (€/kg ou €/m²) à 3 mm",
        "Prix par amorçage à 3 mm",
        "Forfait de préparation",
    ]


def test_no_compatible_sheet_leaves_the_material_high_bound_to_be_specified(rectangle):
    report, pieces = rectangle
    profile = profile_with({**RATES, "rates": [{**RATES["rates"][0], "material_basis": "m2", "material_price": 30}]})
    profile["rules"]["sheet_formats"]["measurement"] = None
    result = quotation.estimate(report, profile, pieces)
    material = result["lines"][0]
    assert material["status"] == "partial" and material["high"] is None and material["unit"] == "m²"
    assert material["low"] == round(30 * 4 * 0.9 * 1.8, 2)
    assert result["status"] == "partial" and result["total"] is None
    assert result["missing"] == ["Format de tôle compatible déclaré (haut de fourchette matière)"]


def test_quantities_scale_measured_lines_but_not_the_setup_fee(rectangle):
    report, _ = rectangle
    one, three = (quotation.estimate(report, profile_with(RATES), pieces_of(report, q)) for q in (1, 3))
    for key in ("material", "cut", "piercing"):
        a, b = (next(line for line in r["lines"] if line["key"] == key) for r in (one, three))
        assert b["quantity"] == pytest.approx(3 * a["quantity"])
    assert one["lines"][3]["low"] == three["lines"][3]["low"] == 40
    assert three["measures"]["quantity"] == 6


def test_other_declared_thicknesses_are_compared_with_the_same_geometry(rectangle):
    report, pieces = rectangle
    four = {**RATES["rates"][0], "thickness_mm": 4, "cut_per_m": 2}
    result = quotation.estimate(report, profile_with({**RATES, "rates": [*RATES["rates"], four]}), pieces)
    (other,) = result["comparisons"]
    assert other["thickness_mm"] == 4 and other["status"] == "estimated"
    assert other["lines"][0]["quantity"] == pytest.approx(result["lines"][0]["quantity"] * 4 / 3)
    assert other["lines"][1]["quantity"] == result["lines"][1]["quantity"]
    assert other["total"]["low"] > result["total"]["low"]
    assert "recontrôlées" in result["comparison_note"]


def test_existing_profiles_migrate_to_schema_5_without_loss():
    for old in (confirmed(), complete_v4()):
        if old["schema_version"] == 5:
            old = {**deepcopy(old), "schema_version": 4}
            del old["rules"]["pricing"]
        upgraded = workshop.upgrade(old)
        assert upgraded["schema_version"] == 5 and upgraded["revision"] == old["revision"]
        assert upgraded["rules"]["pricing"] == {
            "value": "",
            "source": "",
            "date": "",
            "status": "provisional",
            "confirmed_by": "",
            "measurement": None,
        }
        for key, row in old["rules"].items():
            kept = {k: v for k, v in upgraded["rules"][key].items() if k in row and k != "status"}
            assert kept == {k: v for k, v in row.items() if k != "status"}
    assert workshop.upgrade(upgraded) == upgraded
    assert (
        workshop.describe(upgraded)["status"] == "provisional" and "pricing" in workshop.describe(upgraded)["missing"]
    )


def test_a_migrated_v4_profile_estimates_without_rates(rectangle):
    report, pieces = rectangle
    old = complete_v4()
    old["schema_version"] = 4
    del old["rules"]["pricing"]
    assert quotation.estimate(report, old, pieces)["status"] == "unpriced"


@pytest.mark.parametrize(
    "change",
    [
        {"currency": "USD"},
        {"taxes": "TVA"},
        {"setup_fee": -1},
        {"setup_fee": float("inf")},
        {"setup_fee": None, "rates": []},
        {"rates": [{**RATES["rates"][0], "material_basis": None}]},
        {"rates": [{**RATES["rates"][0], "material_basis": "t"}]},
        {"rates": [{**RATES["rates"][0], "cut_per_m": "1,5"}]},
        {"rates": [{**RATES["rates"][0], "extra": 1}]},
        {"rates": [RATES["rates"][0], RATES["rates"][0]]},
        {
            "rates": [
                {"thickness_mm": 3, "material_basis": None, "material_price": None, "cut_per_m": None, "piercing": None}
            ]
        },
        {"rates": [{**RATES["rates"][0], "thickness_mm": 0}]},
    ],
)
def test_incoherent_rates_are_refused(change):
    with pytest.raises(InputError):
        workshop.validate(profile_with({**RATES, **change}))


def test_a_rate_cannot_be_confirmed_without_its_figures():
    profile = complete_v4()
    profile["rules"]["pricing"]["measurement"] = None
    with pytest.raises(InputError, match="valeur chiffrée"):
        workshop.validate(profile)
    zero = profile_with({**RATES, "setup_fee": 0})
    assert workshop.validate(zero)["rules"]["pricing"]["measurement"]["setup_fee"] == 0


def money(value):
    return format(value, ",.2f").replace(",", " ").replace(".", ",") + " €"


def test_quote_json_and_pdf_carry_the_estimate_as_an_assumption_never_an_offer(rectangle, tmp_path):
    report, pieces = rectangle
    attachments = {"frozen/geometry/panel-01.dxf": b"fixture"}
    files = quotation.documents(report, profile_with(RATES), pieces, attachments)
    sheet = json.loads(files[quotation.JSON_NAME])
    estimate = sheet["price_estimate"]
    assert estimate["is_offer"] is False and estimate["status"] == "estimated"
    assert "hors FAO" in estimate["notice"] and "hors imbrication réelle" in estimate["notice"]
    assert estimate["rates_source"] == "Fixture <document>"
    text = " ".join(pdf_text(files[quotation.PDF_NAME], tmp_path).split())
    assert "Estimation indicative - pas une offre" in text
    assert "Ce n’est pas une offre" in text and "à confirmer par l’atelier" in text
    assert "Origine : tarifs à confirmer ; devise EUR, HT." in text
    total = estimate["total"]
    assert f"Total indicatif : {money(total['low'])} à {money(total['high'])} HT" in text
    assert "amorçages minimum" in text


def test_quote_pdf_without_rates_lists_what_to_ask_the_workshop(rectangle, tmp_path):
    report, pieces = rectangle
    files = quotation.documents(report, profile_with(None), pieces, {})
    text = " ".join(pdf_text(files[quotation.PDF_NAME], tmp_path).split())
    assert "Total indicatif : à préciser." in text
    assert "Tarifs à demander à l'atelier : Devise et base HT ou TTC des tarifs ; Prix matière" in text
    assert json.loads(files[quotation.JSON_NAME])["price_estimate"]["status"] == "unpriced"


def test_the_project_snapshot_shows_the_estimate_for_the_saved_quantities(tmp_path):
    from oxypanel import dossier_inputs, projects
    from oxypanel.motif_catalog import open_motif

    root = tmp_path / "project"
    open_motif(root, "atelier-treillis")
    assert "price_estimate" not in projects.snapshot(root)  # Nothing analyzed yet.
    projects.analyze_project(root)
    assert projects.snapshot(root)["price_estimate"]["status"] == "no_quantities"
    inputs = dossier_inputs.describe(root)
    value = deepcopy(inputs["inputs"])
    value["quantities"] = {"unit": "piece", "panel_count": 1, "values": [4]}
    dossier_inputs.save(root, inputs["etag"], value)
    shown = projects.snapshot(root)["price_estimate"]
    assert shown["status"] == "unpriced" and shown["measures"]["quantity"] == 4
    assert shown["measures"]["minimum_piercings"] == 4 * 29
    current = workshop.load(root)
    profile = workshop.upgrade(current["profile"])
    profile["rules"]["pricing"]["measurement"] = deepcopy(RATES)
    workshop.save(root, current["etag"], profile)
    shown = projects.snapshot(root)["price_estimate"]
    assert shown["status"] == "partial" and shown["lines"][1]["status"] == "priced"
    assert shown["measures"]["cut_length_m"] == pytest.approx(4 * 18.95616, abs=1e-4)
