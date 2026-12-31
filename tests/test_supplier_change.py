"""F6: a reply and its rules speak for the workshop, the pieces and the sheet they were given for."""

from copy import deepcopy

import pytest
from test_frozen_pieces import root as root  # noqa: F401
from test_supplier_questions import complete_v7
from test_supplier_response import declared, reply, sheet_row

from oxypanel import projects, workshop_profile
from oxypanel.desktop_worker import dispatch
from oxypanel.geometry import analysis_rules
from oxypanel.model import InputError, Settings
from oxypanel.workshop_profile import scoped


def apply(root, snapshot, person="Jérôme"):
    return dispatch({"operation": "apply_supplier_rules", "path": str(root),
                     "response_id": snapshot["supplier_responses"]["entries"][-1]["id"],
                     "expected_profile_sha256": workshop_profile.load(root)["etag"], "confirmed_by": person})


def rename(root, name, **rules):
    current = workshop_profile.load(root)
    profile = deepcopy(current["profile"])
    profile["name"] = name
    for key, change in rules.items():
        profile["rules"][key].update(change)
    return workshop_profile.save(root, current["etag"], profile)["profile"]


def test_another_workshop_does_not_inherit_what_the_first_confirmed(root, tmp_path):
    apply(root, dispatch(reply(root, declared(root, tmp_path))))
    held = workshop_profile.load(root)["profile"]
    assert held["rules"]["bridges"]["status"] == "confirmed"
    moved = rename(root, "Atelier voisin")
    # The figure stays as a starting point; the confirmation does not, whatever the caller sent.
    assert moved["rules"]["bridges"]["measurement"] == held["rules"]["bridges"]["measurement"]
    assert all(row["status"] == "provisional" for row in moved["rules"].values())
    assert moved["rules"]["bridges"]["domain"] is None
    rules = analysis_rules(Settings(), workshop=scoped(moved, {"grade": None, "thickness_mm": 3, "process": "laser_fibre"}))
    assert rules["bridges"]["status"] == "provisional"


def test_a_rule_the_new_workshop_states_itself_stays_confirmed(root, tmp_path):
    apply(root, dispatch(reply(root, declared(root, tmp_path))))
    moved = rename(root, "Atelier voisin", bridges={"source": "Courriel de l’atelier voisin", "date": "2026-12-23"})
    assert moved["rules"]["bridges"]["status"] == "confirmed"


def test_naming_an_unnamed_profile_or_writing_oxymax_otherwise_reopens_nothing(root):
    current = workshop_profile.load(root)
    profile = {**complete_v7(), "name": "Oxymax", "revision": current["profile"]["revision"]}
    workshop_profile.save(root, current["etag"], profile)
    held = rename(root, "OXYMAX  (Bretagne)")
    assert held["rules"]["bridges"]["status"] == "confirmed"
    assert not workshop_profile.changes_supplier({**profile, "name": ""}, profile)


def test_a_reply_never_reaches_the_profile_of_another_workshop(root, tmp_path):
    snapshot = dispatch(reply(root, declared(root, tmp_path)))
    rename(root, "Atelier voisin")
    before = workshop_profile.load(root)
    with pytest.raises(InputError, match="Atelier voisin"):
        apply(root, snapshot)
    assert workshop_profile.load(root) == before


@pytest.mark.parametrize("decision, reservations", [
    ("accepted", ""), ("accepted_with_reservations", "Reprendre les pointes."), ("refused", "Ponts trop fins."),
])
def test_after_a_new_analysis_the_reply_stays_with_the_pieces_it_answered(root, tmp_path, decision, reservations):
    snapshot = dispatch(reply(root, declared(root, tmp_path), decision=decision, reservations=reservations))
    assert snapshot["supplier_responses"]["entries"][0]["current"]
    answered = snapshot["supplier_responses"]["entries"][0]["revision"]
    applied = apply(root, snapshot)
    assert applied["profile"]["rules"]["bridges"]["domain"]["grade"] is None
    projects.analyze_project(root)
    after = projects.snapshot(root)
    entry = after["supplier_responses"]["entries"][0]
    assert entry["revision"] == answered != after["project"]["active_revision"] and not entry["current"]
    row = sheet_row(after)
    # Neither the agreement nor the refusal is carried to the new drawing; both stay readable.
    assert row["status"] in ("review", "missing") and answered in " ".join(row["evidence"])
    used = after["panels"][0]["rules"]["bridges"]
    # The figure is used, with its reference; sent without a declared grade, it confirms no particular sheet.
    assert used["threshold_mm"] == 6 and entry["id"] in used["rule_reference"] and used["status"] == "provisional"


def test_the_sheet_names_the_workshop_that_replied(root, tmp_path):
    snapshot = dispatch(reply(root, declared(root, tmp_path)))
    row = sheet_row(snapshot)
    assert snapshot["supplier_responses"]["entries"][0]["supplier"] == "Atelier de recette"
    assert "Réponse Atelier de recette réf." in apply(root, snapshot)["profile"]["rules"]["bridges"]["source"]
    assert row["question"] == "Qu'a accepté Atelier de recette ?" and "Oxymax" not in row["summary"]
