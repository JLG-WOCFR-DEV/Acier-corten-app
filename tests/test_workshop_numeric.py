"""Typed supplier declarations, explicitly distinct from physical qualification."""

from copy import deepcopy
import math
import pytest
from oxypanel import workshop_profile as workshop, projects, review_journal
from oxypanel.model import InputError
from oxypanel.project_backup import backup_project, restore_project
from oxypanel.mechanical_case import read_json
from test_workshop_profile import project as prepared_project, confirmed


@pytest.fixture
def project(tmp_path):
    return prepared_project.__wrapped__(tmp_path)


def numeric(profile=None):
    profile = deepcopy(profile or workshop.default_profile())
    profile["schema_version"] = 3
    for key, row in profile["rules"].items():
        row["measurement"] = (
            (
                {"unit": "mm", "minimum": 2, "maximum": 6}
                if key == "thicknesses"
                else {"unit": "mm", "value": 0.15 if key == "tolerance" else 8}
            )
            if key in workshop.NUMERIC_FIELDS
            else None
        )
    return profile


def test_numeric_profile_saves_with_sources_and_preserves_old_history(project, tmp_path):
    previous = workshop.save(project, workshop.load(project)["etag"], confirmed())
    epochs = review_journal.inspect(project)["epochs"]
    profile = numeric(previous["profile"])
    saved = workshop.save(project, previous["etag"], profile)
    assert saved["status"] == "confirmed" and saved["confirmed_count"] == 10
    assert saved["profile"]["rules"]["bridges"]["measurement"] == {"unit": "mm", "value": 8}
    assert saved["profile"]["rules"]["bridges"]["source"] == "Fixture <document>"
    assert any(read_json(p) == previous["profile"] for p in (project / "workshop-history").glob("*.json"))
    assert review_journal.inspect(project)["epochs"] == {"cutting": epochs["cutting"], "dossier": epochs["dossier"] + 1}
    archive = backup_project(project, str(tmp_path / "numeric.zip"))
    restored = restore_project(archive["archive"], str(tmp_path / "restored"))
    assert workshop.load(restored["directory"]) == saved
    assert not review_journal.inspect(restored["directory"])["authorizes_export"]
    assert projects.load(project)[1]["mechanical"] == projects.load(restored["directory"])[1]["mechanical"]


def test_incomplete_numeric_profile_remains_unconfirmed(project):
    current = workshop.load(project)
    profile = numeric()
    for key in workshop.NUMERIC_FIELDS:
        profile["rules"][key]["measurement"] = None
    saved = workshop.save(project, current["etag"], profile)
    assert saved["status"] == "provisional" and saved["confirmed_count"] == 0
    assert set(saved["missing"]) == set(workshop.FIELDS)


@pytest.mark.parametrize(
    "change",
    [
        "unit",
        "boolean",
        "zero",
        "negative",
        "nan",
        "inf",
        "range",
        "missing",
        "foreign",
        "confirmed_missing",
        "source",
        "future",
    ],
)
def test_invalid_numeric_profile_never_replaces_file(project, change):
    current = workshop.load(project)
    profile = numeric(confirmed())
    m = profile["rules"]["holes"]["measurement"]
    if change == "unit":
        m["unit"] = "cm"
    if change == "boolean":
        m["value"] = True
    if change == "zero":
        m["value"] = 0
    if change == "negative":
        m["value"] = -1
    if change == "nan":
        m["value"] = math.nan
    if change == "inf":
        m["value"] = math.inf
    if change == "range":
        profile["rules"]["thicknesses"]["measurement"]["minimum"] = 7
    if change == "missing":
        del profile["rules"]["holes"]["measurement"]
    if change == "foreign":
        profile["rules"]["material"]["measurement"] = {"unit": "mm", "value": 8}
    if change == "confirmed_missing":
        profile["rules"]["holes"]["measurement"] = None
    if change == "source":
        profile["rules"]["holes"]["source"] = ""
    if change == "future":
        profile["schema_version"] = 4
    before = (project / "project.json").read_bytes()
    with pytest.raises(InputError):
        workshop.save(project, current["etag"], profile)
    assert (project / "project.json").read_bytes() == before
    assert workshop.load(project) == current
