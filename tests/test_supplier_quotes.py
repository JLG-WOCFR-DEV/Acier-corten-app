"""F5: a price counts for one exact lot, an absent field is unknown, and only common ground is compared."""

import copy

import pytest
from test_format_adaptation import _project

from oxypanel import dossier_inputs, projects, sheet_lot, supplier_quotes
from oxypanel.model import InputError


def lines(**known):
    return {key: {"state": known.get(key, ("unknown", None))[0], "amount": known.get(key, ("unknown", None))[1]}
            for key in supplier_quotes.LINES}


def quote(**change):
    return {"supplier": "Atelier fictif", "reference": "ESSAI-1", "received_on": "2026-12-22", "currency": "EUR", "tax": "excluded",
            "lines": lines(), "total": 480.0, "sheets": None, "note": "Donnée fictive", **change}


def quantities(root, value):
    state = dossier_inputs.describe(root)
    dossier_inputs.save(root, state["etag"], {**state["inputs"], "quantities": {"panel_count": 1, "values": [value], "unit": "piece"}})


@pytest.fixture
def project(tmp_path):
    root = _project(tmp_path)
    quantities(root, 2)
    return root


def keep(root, value):
    return supplier_quotes.record(root, None, sheet_lot.describe(root)["sha256"], value)["quote_id"]


def test_a_quote_keeps_the_lot_the_estimate_and_its_unknowns(project):
    keep(project, quote())
    row = projects.load(project)[1]["supplier_quotes"][0]
    assert row["pieces"][0]["quantity"] == 2 and row["estimate"] == {"nominal_sheets": 2, "mixed_sheets": None}
    assert row["lines"]["material"] == {"state": "unknown", "amount": None} and row["sheets"] is None
    assert sheet_lot.describe(project)["quotes"] == {"entries": [{"id": row["id"], "current": True, "changed": []}], "comparison": None}


def test_changing_a_quantity_the_material_or_the_revision_makes_it_historical(project):
    keep(project, quote())
    quantities(project, 3)
    assert sheet_lot.describe(project)["quotes"]["entries"][0]["changed"] == ["quantités"]
    quantities(project, 2)
    assert sheet_lot.describe(project)["quotes"]["entries"][0]["current"]
    _, value = projects.load(project)
    value["mechanical"]["material"]["grade"] = "S355J2WP"
    projects.save(project, value)
    assert sheet_lot.describe(project)["quotes"]["entries"][0]["changed"] == ["matière ou procédé"]
    projects.analyze_project(project)
    assert "révision" in sheet_lot.describe(project)["quotes"]["entries"][0]["changed"]
    # Still there, with what it priced.
    assert projects.load(project)[1]["supplier_quotes"][0]["total"] == 480


def compared(*quotes):
    return supplier_quotes.compare([{**supplier_quotes.read_quote(q), "id": f"q{i}", "lot_sha256": "a"} for i, q in enumerate(quotes)])


def test_totals_compare_only_at_the_same_perimeter():
    full = lines(fixed=("included", 40), material=("included", 120), cutting=("included", None), finish=("excluded", None),
                 transport=("excluded", None))
    same = compared(quote(lines=full), quote(lines=full, total=510))
    assert same["basis"] == "total" and [a["amount"] for a in same["amounts"]] == [480, 510]
    delivered = {**full, "transport": {"state": "included", "amount": 60}}
    partial = compared(quote(lines=full), quote(lines=delivered, total=560))
    assert partial["basis"] == "lines" and partial["lines"] == ["fixed", "material"]
    assert [a["amount"] for a in partial["amounts"]] == [160, 160]
    unknown = compared(quote(), quote(total=300))
    assert unknown["basis"] is None and not unknown["amounts"] and unknown["reason"]


@pytest.mark.parametrize("change", [{"currency": "CHF"}, {"tax": "included"}])
def test_another_currency_or_tax_is_never_compared(change):
    assert compared(quote(), quote(**change))["basis"] is None
    assert compared(quote(tax="unknown"), quote(tax="unknown"))["basis"] is None


@pytest.mark.parametrize("change, match", [
    ({"total": None}, "au moins"),
    ({"total": 100.0, "lines": lines(material=("included", 120))}, "dépassent"),
    ({"lines": lines(material=("unknown", 120))}, "suppose"),
    ({"lines": {}}, "chaque poste"),
    ({"total": float("inf")}, "fini"),
    ({"total": -1}, "intervalle"),
    ({"sheets": 0}, "tôles"),
    ({"supplier": ""}, "Fournisseur"),
    ({"received_on": "2999-01-01"}, "Date du devis"),
])
def test_an_unusable_quote_is_refused(change, match):
    with pytest.raises(InputError, match=match):
        supplier_quotes.read_quote(quote(**change))


def test_a_price_needs_the_lot_it_was_read_beside(project, tmp_path):
    with pytest.raises(InputError, match="lot a changé"):
        supplier_quotes.record(project, None, "0" * 64, quote())
    (tmp_path / "other").mkdir()
    other = _project(tmp_path / "other")
    with pytest.raises(InputError, match="quantités"):
        keep(other, quote())
    assert "supplier_quotes" not in projects.load(other)[1]


def test_a_damaged_quote_is_refused(project):
    keep(project, quote())
    value = projects.load(project)[1]
    for damage in (lambda r: r.pop("tax"), lambda r: r.update(id="quote-1"), lambda r: r.update(lot_sha256="x"), lambda r: r.update(pieces=[])):
        damaged = copy.deepcopy(value)
        damage(damaged["supplier_quotes"][0])
        with pytest.raises(InputError):
            supplier_quotes.validate(damaged)
