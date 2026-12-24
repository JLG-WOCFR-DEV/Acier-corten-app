"""F5: sheets consumed by a whole lot, against the historical grid and an independent check."""

import copy
import math
import random

import pytest
from test_format_adaptation import _project
from test_supplier_questions import PLACEMENT, complete_v7

from oxypanel import coupon_record, dossier_inputs, projects, sheet_lot, workshop_profile
from oxypanel.model import InputError

SHEET = {"width_mm": 1250.0, "height_mm": 2500.0}
RULE = {"gap_mm": 10.0, "edge_mm": 15.0, "rotations": "quarter_turns"}


def piece(name, width, height, quantity=1):
    return {"id": name, "width_mm": float(width), "height_mm": float(height), "quantity": quantity}


PANEL, COUPON = piece("P1", 900, 1800), piece("K1", 200, 300)


def place(pieces, sheets=(SHEET,), **rule):
    return sheet_lot.mixed_grid(pieces, list(sheets), {**RULE, **rule})


def test_a_panel_and_its_coupon_share_one_sheet_where_the_grid_counts_two():
    grid, mixed = sheet_lot.historical([PANEL, COUPON], [SHEET]), place([PANEL, COUPON], gap_mm=50.0)
    assert grid["sheets"] == 2 and mixed["sheets"] == 1 and mixed["complete"]
    assert mixed["closest_mm"] >= 50 and mixed["outside_percent"] == pytest.approx(46.24)
    assert mixed["gross_area_mm2"] == grid["gross_area_mm2"] / 2


@pytest.mark.parametrize("pieces, sheets", [
    ([PANEL], 1),
    ([piece("P1", 600, 1200, 4), piece("P2", 600, 1200, 4)], 2),
    ([piece("P1", 900, 1800, 3), COUPON], 3),
])
def test_single_pair_and_series_with_coupon(pieces, sheets):
    result = place(pieces)
    assert result["complete"] and result["sheets"] == sheets
    assert len(result["placed"]) == sum(p["quantity"] for p in pieces)


def test_a_forbidden_turn_leaves_the_piece_missing_and_out_of_any_total():
    lying = piece("P1", 1800, 900)
    assert place([lying])["complete"]
    refused = place([lying], rotations="half_turn")
    assert refused["missing"] == [{"id": "P1", "copy": 1}] and not refused["complete"]
    assert refused["gross_area_mm2"] is None and refused["outside_percent"] is None


def test_a_sheet_too_small_keeps_what_fits_and_lists_the_rest():
    result = place([PANEL, piece("P2", 1300, 2600), COUPON])
    assert result["missing"] == [{"id": "P2", "copy": 1}] and result["gross_area_mm2"] is None


def test_an_edge_short_of_a_tenth_of_a_millimetre_is_not_rounded_away():
    exact = piece("P1", 1220, 2470)
    assert place([exact])["complete"]
    assert not place([piece("P1", 1220.1, 2470)], rotations="half_turn")["complete"]
    pair = [piece("P1", 605, 2470, 2)]
    assert place(pair)["sheets"] == 1 and place(pair, gap_mm=10.1)["sheets"] == 2


def test_the_smallest_gross_area_wins_among_the_declared_formats():
    small = {"width_mm": 1000.0, "height_mm": 2000.0}
    assert place([PANEL], (small, SHEET))["sheet"] == small
    assert place([PANEL, COUPON], (small, SHEET))["sheet"] == SHEET


def test_random_lots_pass_the_independent_check_and_never_lose_to_one_type_at_a_time():
    source = random.Random(5)
    for _ in range(60):
        pieces = [piece(f"P{i}", source.randint(100, 900), source.randint(100, 1200), source.randint(1, 5))
                  for i in range(1, source.randint(2, 5))]
        result = place(pieces)
        assert result["complete"] and sheet_lot.check(pieces, SHEET, RULE, result)[0] == []
        alone = 0
        for p in pieces:
            rows = [math.floor((1250 - 30 + 10) / (w + 10)) * math.floor((2500 - 30 + 10) / (h + 10))
                    for w, h in ((p["width_mm"], p["height_mm"]), (p["height_mm"], p["width_mm"]))]
            alone += math.ceil(p["quantity"] / max(rows))
        assert result["sheets"] <= alone


def test_the_check_names_every_injected_fault():
    pieces = [piece("P1", 600, 1200, 2), COUPON]
    good = place(pieces)

    def faults(damage):
        value = copy.deepcopy(good)
        damage(value)
        return " ".join(sheet_lot.check(pieces, SHEET, {**RULE, "rotations": "none"}, value)[0])

    assert sheet_lot.check(pieces, SHEET, RULE, good)[0] == []
    assert "écart insuffisant" in faults(lambda v: v["placed"][1].update(x_mm=v["placed"][0]["x_mm"] + 5, y_mm=v["placed"][0]["y_mm"]))
    assert "ni placé ni annoncé" in faults(lambda v: v["placed"].pop())
    assert "deux fois" in faults(lambda v: v["placed"].append(v["placed"][0]))
    assert "rotation" in faults(lambda v: v["placed"][0].update(width_mm=1200.0, height_mm=600.0, turned=True))
    assert "rive" in faults(lambda v: v["placed"][0].update(x_mm=2.0))
    assert "tôles" in faults(lambda v: v.update(sheets=9))


# --- What the workshop declared, or not -------------------------------------------------------------------------


def profile(placement=None, **measured):
    value = complete_v7()
    if placement is None:
        value["rules"]["placement"].update(measurement=None)
    else:
        value["rules"]["placement"].update(measurement={**PLACEMENT, **placement})
    for key, amount in measured.items():
        value["rules"][key]["measurement"] = None if amount is None else {"unit": "mm", "value": amount}
    return value


def test_without_the_distances_there_is_no_mixed_figure_only_the_missing_list():
    assert sheet_lot.placement_rule(profile()) == (None, ["Marges, espacement et rotations de l’atelier"], None)
    rule, unknown, _ = sheet_lot.placement_rule(profile({"spacing_covers_cut": False}, kerf=None, lead_in=None))
    assert rule is None and unknown == ["Largeur du trait de coupe", "Dégagement d’amorçage"]


def test_edges_already_deducted_and_spacing_between_cuts_are_told_apart():
    plain, _, origin = sheet_lot.placement_rule(profile({}))
    assert (plain["edge_mm"], plain["gap_mm"]) == (15, 10) and origin["status"] == "confirmed"
    deducted, _, _ = sheet_lot.placement_rule(profile({"edges_deducted": True}))
    assert deducted["edge_mm"] == 0
    bare, _, _ = sheet_lot.placement_rule(profile({"spacing_covers_cut": False}, kerf=0.2, lead_in=4))
    assert bare["gap_mm"] == pytest.approx(10 + 2 * 4.2) and bare["edge_mm"] == pytest.approx(19.2)


@pytest.fixture
def project(tmp_path):
    return _project(tmp_path)


def revision(root):
    return projects.load(root)[1]["active_revision"]


def test_the_project_lot_keeps_its_unknowns_and_writes_nothing(project):
    before = (project / "project.json").read_bytes()
    value = sheet_lot.describe(project)
    assert value["mixed"] is None and value["rule"] is None and value["nominal"]["sheets"] == 1
    assert value["stock"]["status"] == "assumed"
    assert [line.split(" ")[0] for line in value["unknown"]] == ["Quantités", "Marges,", "Format"]
    assert (project / "project.json").read_bytes() == before


def test_a_coupon_joins_the_lot_only_on_the_same_sheet(project, tmp_path):
    written = coupon_record.export(project, str(tmp_path / "c.zip"), {"series": ["bridges"], "step": "wide"}, revision(project))
    alone = sheet_lot.describe(project)
    together = sheet_lot.describe(project, written["coupon_id"])
    assert [p["id"] for p in together["pieces"]] == ["P1", "K1", "K2"] and together["sha256"] != alone["sha256"]
    assert together["totals"] == alone["totals"]
    _, value = projects.load(project)
    value["coupons"][0]["scope"]["thickness_mm"] = 5
    projects.save(project, value)
    with pytest.raises(InputError, match="épaisseur"):
        sheet_lot.describe(project, written["coupon_id"])


def test_a_declared_workshop_gives_the_mixed_placement(project):
    current = workshop_profile.load(project)
    workshop_profile.save(project, current["etag"], profile({}))
    projects.analyze_project(project)
    value = sheet_lot.describe(project)
    assert value["mixed"]["complete"] and value["rule"]["edge_mm"] == 15
    assert value["stock"]["status"] in ("to_confirm", "confirmed")
    assert "Marges, espacement et rotations de l’atelier" not in value["unknown"]


def test_quantity_changes_the_identity_of_the_lot(project):
    first = sheet_lot.describe(project)["sha256"]
    state = dossier_inputs.describe(project)
    dossier_inputs.save(project, state["etag"], {**state["inputs"], "quantities": {"panel_count": 1, "values": [3], "unit": "piece"}})
    value = sheet_lot.describe(project)
    assert value["sha256"] != first and value["quantities_known"] and value["pieces"][0]["quantity"] == 3
    assert value["totals"]["mass_kg"] == pytest.approx(3 * value["pieces"][0]["mass_kg"])
