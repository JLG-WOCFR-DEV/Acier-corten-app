"""Roadmap F1: every cutting value has a unit, a scope, a status, a dated source and a person."""

from copy import deepcopy
from datetime import date

import pytest
from test_format_adaptation import _project
from test_supplier_response import declared, reply
from test_frozen_pieces import root as root  # noqa: F401
from test_workshop_v6 import complete_v6

from oxypanel import projects, workshop_profile as workshop
from oxypanel.desktop_worker import dispatch
from oxypanel.geometry import analysis_rules, sheet_fit
from oxypanel.model import InputError, Settings

GRADE = "S355J2WP"
PLACEMENT = {"unit": "mm", "edge_mm": 15, "spacing_mm": 10, "edges_deducted": False, "spacing_covers_cut": True,
             "rotations": "half_turn", "face": "fixed"}
V7_MEASUREMENTS = {
    "slots": {"unit": "mm", "value": 3},
    "kerf": {"unit": "mm", "value": 0.2},
    "warp": {"unit": "mm/m", "value": 3},
    "placement": PLACEMENT,
}


def complete_v7(status="confirmed"):
    profile = workshop.upgrade_v7(complete_v6(status))
    for key, measured in V7_MEASUREMENTS.items():
        profile["rules"][key].update(value="Donnée fictive, ne pas fabriquer", source="Fixture", date="2026-12-24",
                                     confirmed_by="Opérateur fictif", status=status, measurement=deepcopy(measured))
    return profile


def _graded(tmp_path, **settings):
    made = _project(tmp_path)
    _, project = projects.load(made)
    project["mechanical"]["material"]["grade"] = GRADE
    project["settings"].update(settings)
    projects.save(made, project)
    return made


def _save(folder, profile):
    current = workshop.load(folder)
    return workshop.save(folder, current["etag"], {**profile, "revision": current["profile"]["revision"]})["profile"]


def _sheet(folder):
    return dispatch({"operation": "supplier_questions", "path": str(folder)})


def _rows(sheet):
    return {row["key"]: row for group in sheet["groups"] for row in group["rows"]}


def test_without_any_answer_nothing_is_called_confirmed_and_every_value_has_its_origin(tmp_path):
    folder = _graded(tmp_path)
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    sheet = _sheet(folder)
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before
    rows = _rows(sheet)
    assert sheet["counts"]["confirmed"] == sheet["counts"]["reconfirm"] == 0
    assert sheet["authorizes_order"] is False and "ne vaut pas commande" in sheet["text"]
    for row in rows.values():
        for value in row["values"]:
            assert value["text"] and value["scope"] and value["source"] and value["date"] and not value["confirmed_by"]
    # A machine table is published; the sheet it takes is still an assumption.
    assert [v["status"] for v in rows["sheet_formats"]["values"]] == ["assumed", "published"]
    published = rows["sheet_formats"]["values"][1]
    assert published["date"] == "2026-11-23" and published["source"].startswith("https://www.oxymax.fr/")
    # What nobody assumed stays a question, not a zero.
    for key in ("slots", "kerf", "warp", "tolerance", "placement.spacing", "placement.rotations", "placement.face"):
        assert rows[key]["status"] == "missing" and rows[key]["values"] == []


def test_a_confirmation_holds_for_the_sheet_it_was_given_for(tmp_path):
    folder = _graded(tmp_path, thickness_mm=2.0)
    saved = _save(folder, complete_v7())
    scope = saved["rules"]["bridges"]["domain"]
    assert scope == {"grade": GRADE, "thickness_mm": 2.0, "process": saved["rules"]["process"]["measurement"]["process"]}
    sheet = _sheet(folder)
    assert sheet["counts"]["confirmed"] == len(_rows(sheet))
    assert "Toutes les règles demandées sont confirmées" in sheet["text"]
    assert _rows(sheet)["placement.rotations"]["values"][0]["text"] == "demi-tour seulement"

    _, project = projects.load(folder)
    project["settings"]["thickness_mm"] = 3.0
    projects.save(folder, project)
    rows = _rows(_sheet(folder))
    bridge = rows["bridges"]["values"][0]
    assert bridge["status"] == "reconfirm" and bridge["confirmed_by"] == "Opérateur fictif"
    assert "2 mm" in bridge["scope"] and "3 mm" in bridge["reason"]
    # The DXF convention does not depend on the thickness.
    assert rows["dxf"]["status"] == rows["material"]["status"] == "confirmed"


def test_the_analysis_keeps_the_value_but_no_longer_calls_it_confirmed(tmp_path):
    from oxypanel.mechanical_case import Material

    profile = complete_v7()
    profile["rules"] = {k: {**r, "domain": {"grade": GRADE, "thickness_mm": 2.0, "process": "laser_fibre"}}
                        for k, r in profile["rules"].items()}
    profile["rules"]["process"]["measurement"] = {"process": "laser_fibre"}
    material = Material(grade=GRADE)
    at_two = analysis_rules(Settings(thickness_mm=2.0), workshop=workshop.validate(profile), material=material)
    at_three = analysis_rules(Settings(thickness_mm=3.0), workshop=workshop.validate(profile), material=material)
    assert at_two["bridges"]["absolute_status"] == "confirmed" and at_two["scope"]["thickness_mm"] == 2.0
    assert at_three["bridges"]["absolute_status"] == "provisional"
    assert at_three["bridges"]["absolute_mm"] == at_two["bridges"]["absolute_mm"]
    other = analysis_rules(Settings(thickness_mm=2.0), workshop=profile, material=Material(grade="S355J0WP"))
    assert other["bridges"]["absolute_status"] == "provisional"


def test_the_recorded_scope_never_comes_from_the_entry(tmp_path):
    folder = _graded(tmp_path, thickness_mm=2.0)
    profile = complete_v7()
    profile["rules"]["bridges"]["domain"] = {"grade": GRADE, "thickness_mm": 8.0, "process": "laser_fibre"}
    saved = _save(folder, profile)
    assert saved["rules"]["bridges"]["domain"]["thickness_mm"] == 2.0
    # Untouched confirmations keep their scope when the project and another rule change.
    _, project = projects.load(folder)
    project["settings"]["thickness_mm"] = 3.0
    projects.save(folder, project)
    saved["rules"]["holes"]["value"] = "Redonnée pour 3 mm"
    again = _save(folder, saved)
    assert again["rules"]["holes"]["domain"]["thickness_mm"] == 3.0
    assert again["rules"]["bridges"]["domain"]["thickness_mm"] == 2.0
    again["rules"]["bridges"]["status"] = "provisional"
    assert _save(folder, again)["rules"]["bridges"]["domain"] is None


def test_an_older_confirmation_has_no_known_scope(tmp_path):
    folder = _graded(tmp_path)
    _save(folder, complete_v6())
    assert _rows(_sheet(folder))["bridges"]["status"] == "reconfirm"
    upgraded = _save(folder, workshop.upgrade_v7(workshop.load(folder)["profile"]))
    assert upgraded["schema_version"] == 7 and upgraded["rules"]["bridges"]["status"] == "confirmed"
    assert upgraded["rules"]["bridges"]["domain"] is None
    row = _rows(_sheet(folder))["bridges"]
    assert row["status"] == "reconfirm" and "n’a pas été enregistrée" in row["values"][0]["reason"]


def test_another_workshop_gets_no_oxymax_capacity(tmp_path):
    folder = _graded(tmp_path)
    profile = workshop.upgrade_v7(workshop.default_profile())
    _save(folder, {**profile, "name": "Atelier du Port"})
    sheet = _sheet(folder)
    assert sheet["supplier"] == "Atelier du Port" and sheet["counts"]["published"] == 0
    assert "Oxymax" not in str(sheet)


def test_an_available_sheet_is_confirmed_for_the_drawing_it_was_given_for(tmp_path):
    folder = _graded(tmp_path, thickness_mm=2.0)
    entry = {"reference": "T-1", "grade": GRADE, "thickness_mm": 2.0, "tolerance_mm": 0.1, "width_mm": 1250,
             "height_mm": 2500, "process": "laser_fibre", "availability": "quote", "source": "Appel", "date": "2026-12-01"}
    profile = workshop.upgrade_v7(workshop.default_profile())
    profile = {**profile, "name": "Oxymax", "stock": [entry]}
    profile["rules"]["process"]["measurement"] = {"process": "laser_fibre"}
    _save(folder, profile)
    value = _rows(_sheet(folder))["sheet_formats"]["values"][0]
    assert value["status"] == "assumed" and "T-1 : 1250 × 2500 mm, 2 mm ± 0,1 mm, sur devis" == value["text"]


@pytest.mark.parametrize("key, measured", [
    ("slots", {"unit": "cm", "value": 1}),
    ("kerf", {"unit": "mm", "value": 0}),
    ("warp", {"unit": "mm", "value": 3}),
    ("placement", {**PLACEMENT, "rotations": "toutes"}),
    ("placement", {**PLACEMENT, "edges_deducted": 1}),
    ("placement", {**PLACEMENT, "edge_mm": -1}),
    ("placement", {**PLACEMENT, "spacing_mm": False}),
])
def test_malformed_measurements_are_refused(key, measured):
    profile = complete_v7()
    profile["rules"][key]["measurement"] = measured
    with pytest.raises(InputError):
        workshop.validate(profile)


def test_declared_margins_and_rotations_govern_the_sheet_check():
    profile = workshop.upgrade_v7(complete_v6("provisional"))
    profile["rules"]["sheet_formats"]["measurement"] = {"unit": "mm", "formats": [{"width_mm": 2000, "height_mm": 1000}]}

    def fits(width, height, **placement):
        profile["rules"]["placement"]["measurement"] = {**PLACEMENT, **placement}
        return sheet_fit(width, height, analysis_rules(Settings(), workshop=workshop.validate(profile))["sheet_formats"])

    assert fits(900, 1800) is None  # half turns only: the piece cannot lie across the sheet
    assert fits(900, 1800, rotations="quarter_turns")["orientation"] == "rotated"
    assert fits(2000, 1000) is None
    assert fits(2000, 1000, edges_deducted=True) is not None  # usable size already given
    assert fits(2000, 1000, edge_mm=0) is not None


def test_a_reply_confirms_its_rules_for_the_dossier_that_was_sent(root, tmp_path):
    declaration = declared(root, tmp_path)
    rules = {"kerf": {"value": "Trait de 0,2 mm", "measurement": {"unit": "mm", "value": 0.2}}}
    snapshot = dispatch(reply(root, declaration, confirmed_rules=rules))
    sent = projects.load(root)[1]["settings"]["thickness_mm"]
    # The project moves on to another thickness before the rule is copied.
    _, project = projects.load(root)
    project["settings"]["thickness_mm"] = sent + 1
    projects.save(root, project)
    dispatch({"operation": "apply_supplier_rules", "path": str(root), "confirmed_by": "Jérôme",
              "response_id": snapshot["supplier_responses"]["entries"][0]["id"],
              "expected_profile_sha256": workshop.load(root)["etag"]})
    rule = workshop.load(root)["profile"]["rules"]["kerf"]
    assert rule["status"] == "confirmed" and rule["domain"]["thickness_mm"] == sent
    assert rule["date"] == date.today().isoformat()
    assert _rows(_sheet(root))["kerf"]["status"] == "reconfirm"
