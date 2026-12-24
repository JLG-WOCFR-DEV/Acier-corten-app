"""Checklist states on two real panels; fixture declarations remain provisional."""

from copy import deepcopy

import pytest

from oxypanel import cutting_review, dossier_checklist, dossier_choices, dossier_inputs, projects, review_people, workshop_profile
from oxypanel.mechanical_case import digest, file_digest
from oxypanel.model import InputError


@pytest.fixture
def root(tmp_path):
    source = tmp_path / "two-panels.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 410 310"><path d="M0 0H410V310H0Z"/></svg>')
    root = tmp_path / "project"
    projects.new_project(root, source, {"panels": 2, "panel_width_mm": 200, "panel_height_mm": 310, "gap_mm": 10})
    projects.analyze_project(root)
    return root


@pytest.mark.parametrize("reviewed", [False, True], ids=["unreviewed", "accepted"])
@pytest.mark.parametrize("quantities", [False, True], ids=["missing-quantities", "quantities"])
@pytest.mark.parametrize("profile_mode", ["empty", "declared", "sourced"])
def test_two_panel_checklist_states_actions_and_bindings(root, reviewed, quantities, profile_mode):
    if quantities:
        current = dossier_inputs.describe(root)
        value = deepcopy(current["inputs"])
        value["quantities"] = {"panel_count": 2, "values": [2, 5], "unit": "piece"}
        dossier_inputs.save(root, current["etag"], value)
    if profile_mode != "empty":
        current = workshop_profile.load(root)
        current["profile"]["name"] = "Provisional fixture workshop"
        current["profile"]["rules"]["material"]["value"] = "Provisional fixture steel S355J2W"
        if profile_mode == "sourced":
            current["profile"]["rules"]["material"].update(source="Synthetic fixture", date="2026-10-22")
        workshop_profile.save(root, current["etag"], current["profile"])
    choice = dossier_choices.describe(projects.load(root)[1])
    dossier_choices.save(root, choice["etag"], choice["choices"])
    if reviewed:
        people = review_people.describe(projects.load(root)[1])
        review_people.update(root, people["etag"], {"action": "create", "name": "Fixture reviewer"})
        current = cutting_review.describe(root)
        expected = (current["context"]["context_sha256"], current["epoch"], current["journal_id"])
        for item in current["items"]:
            cutting_review.examine(root, *expected, item["id"], True)
        cutting_review.accept(root, *expected)
    before = {str(p.relative_to(root)): file_digest(p) for p in root.rglob("*") if p.is_file()}
    result, project = dossier_checklist.build(root)
    rows = {row["id"]: row for row in result["items"]}
    assert (rows["cutting"]["state"], rows["cutting"]["blocking"], rows["cutting"]["action"]) == (
        "complete" if reviewed else "missing", not reviewed, "cutting"
    )
    for index, quantity in enumerate([2, 5], 1):
        row = rows[f"piece:{index}"]
        assert (row["state"], row["blocking"], row["action"], row["panel"]) == (
            "complete" if quantities else "missing", not quantities, None if quantities else "quantities", index
        )
        if quantities:
            assert f"{quantity} pièce(s)" in row["message"]
    assert (rows["material"]["state"], rows["material"]["blocking"], rows["material"]["action"]) == (
        {"empty": "missing", "declared": "warning", "sourced": "complete"}[profile_mode], profile_mode == "empty", "material"
    )
    assert rows["workshop"]["state"] == ("missing" if profile_mode == "empty" else "warning")
    assert result["ready"] == (reviewed and quantities and profile_mode != "empty")
    assert not result["authorizes_export"] and result["qualification_status"] == "not_evaluated"
    context = result["context"]
    assert context["context_sha256"] == digest({k: v for k, v in context.items() if k != "context_sha256"})
    assert context["bindings"]["checklist_sha256"] == digest(result["items"])
    assert [p["quantity"] for p in context["bindings"]["pieces"]] == ([2, 5] if quantities else [None, None])
    assert project == projects.load(root)[1]
    assert before == {str(p.relative_to(root)): file_digest(p) for p in root.rglob("*") if p.is_file()}


def test_invalid_geometry_takes_precedence_over_missing_quantities(root, monkeypatch):
    original = dossier_checklist.review_context._cutting

    def invalid_panel(path):
        cutting, path, project, report = original(path)
        cutting = deepcopy(cutting)
        cutting["reasons"].append("panel:2:rejected")
        cutting["geometry_eligible"] = False
        return cutting, path, project, report

    monkeypatch.setattr(dossier_checklist.review_context, "_cutting", invalid_panel)
    result, _ = dossier_checklist.build(root)
    rows = {row["id"]: row for row in result["items"]}
    assert rows["piece:1"]["action"] == "quantities"
    assert (rows["piece:2"]["state"], rows["piece:2"]["action"], rows["piece:2"]["blocking"]) == (
        "invalid", "cutting", True
    )
    assert not result["ready"]


def test_changed_project_between_reads_refuses_checklist(root):
    expected = projects.load(root)[1]
    changed = deepcopy(expected)
    changed["name"] = "Changed after the first read"
    projects.save(root, changed)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError) as error:
        dossier_checklist.build(root, expected_project=expected)
    assert error.value.code == "review_context_conflict"
    assert (root / "project.json").read_bytes() == before
