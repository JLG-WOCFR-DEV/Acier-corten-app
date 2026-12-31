"""Oxymax's reply holds for the one transmission it answers; its rules reach the profile only on request."""

from copy import deepcopy
from datetime import date, timedelta
import json

import pytest

from oxypanel import dossier_inputs, projects, supplier_response as responses, workshop_profile
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError
from oxypanel.worker_commands import run
from test_frozen_pieces import root as root  # noqa: F401
from test_workshop_delivery import downloaded, payload

TODAY = date.today().isoformat()
BRIDGES = {"value": "Ponts de 6 mm minimum en 3 mm", "measurement": {"unit": "mm", "value": 6}}


def declared(root, tmp_path):
    snapshot = dispatch(payload(root, downloaded(root, tmp_path)))
    return snapshot["workshop_delivery"]["entries"][0]["declaration"]


def reply(root, declaration, **change):
    request = {
        "operation": "record_supplier_response",
        "path": str(root),
        "transmission_id": declaration["id"],
        "expected_archive_sha256": declaration["archive_sha256"],
        "response_date": TODAY,
        "reference": "OXY-2026-118",
        "quantity": 6,
        "decision": "accepted",
        "reservations": "",
        "confirmed_rules": {"bridges": BRIDGES},
    }
    return {**request, **change}


def sheet_row(snapshot):
    return next(q for q in snapshot["decision_sheet"]["questions"] if q["id"] == "supplier_acceptance")


def test_accepted_reply_is_bound_to_the_transmission_and_read_by_the_sheet(root, tmp_path):
    declaration = declared(root, tmp_path)
    context = projects.snapshot(root)["journal_context_sha256"]
    profile_before = workshop_profile.load(root)
    result = run(reply(root, declaration), "owned-supplier-reply", context, dispatch)
    entry = result["supplier_responses"]["entries"][0]
    assert entry["current"] and entry["transmission_id"] == declaration["id"]
    assert entry["archive_sha256"] == declaration["archive_sha256"] and entry["revision"]
    assert entry["rules_pending"] == ["bridges"] and entry["rules_applied"] == []
    row = sheet_row(result)
    assert row["status"] == "ready" and row["next_action"] == "apply_rules"
    assert any("OXY-2026-118" in line and "6 pièce(s)" in line for line in row["evidence"])
    assert any("à reporter au profil atelier" in line for line in row["evidence"])
    # Recording the reply never touches the workshop profile.
    assert workshop_profile.load(root) == profile_before


@pytest.mark.parametrize(
    ("decision", "status", "action"),
    [("accepted_with_reservations", "review", "lift_reservations"), ("refused", "blocked", "cutting")],
)
def test_reservations_and_refusal_keep_their_reason(root, tmp_path, decision, status, action):
    declaration = declared(root, tmp_path)
    result = dispatch(reply(root, declaration, decision=decision, reservations="Ponts trop fins en partie basse."))
    row = sheet_row(result)
    assert row["status"] == status and row["next_action"] == action
    assert "Ponts trop fins en partie basse." in row["missing_proof"]


def test_reply_does_not_carry_over_to_a_new_dossier(root, tmp_path):
    declaration = declared(root, tmp_path)
    dispatch(reply(root, declaration))
    current = dossier_inputs.describe(root)
    values = deepcopy(current["inputs"])
    values["quantities"]["values"][0] = 7
    dossier_inputs.save(root, current["etag"], values)
    after = projects.snapshot(root)
    assert not after["supplier_responses"]["entries"][0]["current"]
    row = sheet_row(after)
    assert row["status"] != "ready"
    assert any("dossier antérieur" in line for line in row["evidence"])
    # The dossier changed without a new drawing: the sheet asks for a new transmission, not a drawing change.
    assert row["next_action"] == "transmit" and "dessin, le profil atelier ou les choix" in row["summary"]


def test_a_transmission_awaiting_its_reply_asks_to_record_it_in_plain_words(root, tmp_path):
    declared(root, tmp_path)
    row = sheet_row(projects.snapshot(root))
    assert row["next_action"] == "record_reply"
    # Review statuses are shown in French, never as raw codes.
    review = [line for line in row["evidence"] if line.startswith("Revue dossier")]
    assert review and all(code not in review[0] for code in ("accepted", "blocked", "missing"))


def test_rules_reach_the_profile_only_through_explicit_validation(root, tmp_path):
    declaration = declared(root, tmp_path)
    snapshot = dispatch(reply(root, declaration))
    response_id = snapshot["supplier_responses"]["entries"][0]["id"]
    etag = workshop_profile.load(root)["etag"]
    with pytest.raises(InputError):
        dispatch({"operation": "apply_supplier_rules", "path": str(root), "response_id": response_id,
                  "expected_profile_sha256": etag, "confirmed_by": "  "})
    result = dispatch({"operation": "apply_supplier_rules", "path": str(root), "response_id": response_id,
                       "expected_profile_sha256": etag, "confirmed_by": "Jérôme"})
    rule = result["profile"]["rules"]["bridges"]
    assert rule["status"] == "confirmed" and rule["confirmed_by"] == "Jérôme" and rule["date"] == TODAY
    assert rule["measurement"] == {"unit": "mm", "value": 6} and response_id in rule["source"]
    assert result["profile"]["name"]
    entry = result["project_snapshot"]["supplier_responses"]["entries"][0]
    assert entry["rules_applied"] == ["bridges"] and entry["rules_pending"] == []
    # New rules change the verdict: the project needs a new analysis, and the reply stays with the dossier sent.
    assert result["project_snapshot"]["project"]["dirty"] and not entry["current"]
    assert sheet_row(result["project_snapshot"])["status"] != "ready"
    # The old etag no longer matches: a second copy is refused rather than silently repeated.
    with pytest.raises(InputError):
        responses.apply_rules(root, response_id, etag, "Jérôme")


@pytest.mark.parametrize(
    "change",
    [
        {"response_date": (date.today() + timedelta(days=1)).isoformat()},
        {"response_date": "2020-01-01"},
        {"response_date": "16/12/2026"},
        {"decision": "refused", "reservations": ""},
        {"decision": "maybe"},
        {"quantity": 0},
        {"quantity": 2.5},
        {"reference": " "},
        {"confirmed_rules": {"unknown": BRIDGES}},
        {"confirmed_rules": {"bridges": {"value": "6 mm", "measurement": None}}},
        {"expected_archive_sha256": "0" * 64},
        {"extra": True},
    ],
)
def test_invalid_reply_is_refused_and_project_kept(root, tmp_path, change):
    declaration = declared(root, tmp_path)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dispatch(reply(root, declaration, **change))
    assert (root / "project.json").read_bytes() == before


def test_tampered_reply_is_refused_on_load(root, tmp_path):
    declaration = declared(root, tmp_path)
    dispatch(reply(root, declaration))
    path = root / "project.json"
    project = json.loads(path.read_text())
    project["supplier_responses"][0]["revision"] = "rev-other"
    path.write_text(json.dumps(project))
    with pytest.raises(InputError):
        projects.load(root)
