from copy import deepcopy
import pytest
from oxypanel import workshop_profile as workshop, projects, review_journal
from oxypanel.mechanical_case import read_json, write_json
from oxypanel.mechanical import manifest
from oxypanel.motif_catalog import open_motif
from oxypanel.model import InputError
from oxypanel.project_backup import backup_project, restore_project
from oxypanel.review_package import inspect_review


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    open_motif(root, "atelier-canopee")
    return root


def confirmed():
    p = workshop.default_profile()
    p["name"] = "Atelier FICTIF <essai>"
    for row in p["rules"].values():
        row.update(
            value="Donnée fictive, ne pas fabriquer",
            source="Fixture <document>",
            date="2026-09-27",
            status="confirmed",
            confirmed_by="Opérateur fictif",
        )
    return p


def test_names_rules_and_history_survive_without_changing_mechanics(project):
    before = projects.load(project)[1]
    epochs = review_journal.inspect(project)["epochs"]
    first = workshop.load(project)
    assert first["confirmed_count"] == 0 and len(first["missing"]) == 10
    saved = workshop.save(project, first["etag"], confirmed())
    assert saved == workshop.load(project) and saved["profile"]["revision"] == 1 and saved["status"] == "confirmed"
    after = projects.load(project)[1]
    assert {k: v for k, v in after.items() if k not in ("review_journal", "updated_utc")} == {
        k: v for k, v in before.items() if k not in ("review_journal", "updated_utc")
    }
    assert review_journal.inspect(project)["epochs"] == {"cutting": epochs["cutting"], "dossier": epochs["dossier"] + 1}
    assert len(list((project / "workshop-history").glob("*.json"))) == 1
    unchanged = review_journal.inspect(project)
    assert workshop.save(project, saved["etag"], saved["profile"]) == saved  # Idempotent unchanged save.
    assert review_journal.inspect(project) == unchanged
    with pytest.raises(InputError, match="changé"):
        workshop.save(project, first["etag"], confirmed())
    assert workshop.load(project) == saved


@pytest.mark.parametrize(
    "field,value",
    [("date", "2026-02-30"), ("source", ""), ("value", ""), ("confirmed_by", ""), ("status", "qualified")],
)
def test_confirmation_requires_complete_explicit_provenance(project, field, value):
    initial = workshop.load(project)
    p = confirmed()
    p["rules"]["material"][field] = value
    with pytest.raises(InputError):
        workshop.save(project, initial["etag"], p)
    assert workshop.load(project) == initial and not (project / "workshop-profile.json").exists()


def test_partial_rules_remain_provisional_and_large_payload_is_refused(project):
    initial = workshop.load(project)
    p = workshop.default_profile()
    p["rules"]["holes"]["value"] = "À préciser : dimensions selon épaisseur"
    saved = workshop.save(project, initial["etag"], p)
    assert saved["status"] == "provisional" and "holes" not in saved["missing"]
    p = confirmed()
    for row in p["rules"].values():
        row["value"] = "🛠" * 2000
    with pytest.raises(InputError, match="volumineux"):
        workshop.validate(p)


def test_future_or_broken_profile_is_not_overwritten(project):
    path = project / "workshop-profile.json"
    p = confirmed()
    p["schema_version"] = 99
    write_json(path, p)
    before = path.read_bytes()
    with pytest.raises(InputError):
        workshop.save(project, "anything", confirmed())
    assert path.read_bytes() == before
    path.write_text("{")
    with pytest.raises(InputError, match="conservé"):
        workshop.load(project)
    assert path.read_text() == "{"


def test_interrupted_write_preserves_live_profile_and_history(project, monkeypatch):
    first = workshop.load(project)
    saved = workshop.save(project, first["etag"], confirmed())
    changed = deepcopy(saved["profile"])
    changed["rules"]["holes"]["value"] = "Autre valeur fictive"
    changed["rules"]["holes"]["status"] = "provisional"

    def fail(phase):
        if phase == "intent":
            raise OSError("interruption simulée")

    with monkeypatch.context() as stopped:
        stopped.setattr(review_journal, "_checkpoint", fail)
        with pytest.raises(OSError):
            workshop.save(project, saved["etag"], changed)
    assert workshop.load(project) == saved
    assert any(read_json(p) == saved["profile"] for p in (project / "workshop-history").glob("*.json"))
    assert review_journal.inspect(project)["state"] == "pending"
    projects.resume_pending(project)
    assert workshop.load(project)["profile"]["rules"]["holes"]["value"] == "Autre valeur fictive"


def test_profile_and_history_travel_in_backup_and_export(project, tmp_path):
    saved = workshop.save(project, workshop.load(project)["etag"], confirmed())
    archive = tmp_path / "project.zip"
    backup_project(project, archive)
    restored = tmp_path / "restored"
    restore_project(archive, restored)
    assert workshop.load(restored) == saved
    assert sorted(p.read_bytes() for p in (restored / "workshop-history").glob("*")) == sorted(
        p.read_bytes() for p in (project / "workshop-history").glob("*")
    )
    projects.analyze_project(restored)
    out = tmp_path / "review"
    projects.export_review(restored, out)
    review = read_json(out / "review.json")
    assert review["schema_version"] == 2 and review["supplier_profile_confirmed"] is True
    assert review["workshop_profile_sha256"] == saved["etag"]
    assert inspect_review(out)["qualification_status"] == "not_evaluated"
    assert "&lt;essai&gt;" in (out / "index.html").read_text() and "<essai>" not in (out / "index.html").read_text()
    profile = read_json(out / "workshop-profile.json")
    profile["rules"]["holes"]["value"] = "Une autre valeur"
    write_json(out / "workshop-profile.json", profile)
    manifest(out)
    with pytest.raises(InputError, match="Qualification ou profil"):
        inspect_review(out)


def test_legacy_review_stays_readable(project, tmp_path):
    projects.analyze_project(project)
    out = tmp_path / "legacy"
    projects.export_review(project, out)
    review = read_json(out / "review.json")
    review["schema_version"] = 1
    review.pop("workshop_profile_sha256")
    write_json(out / "review.json", review)
    write_json(
        out / "workshop-profile.json",
        {"schema_version": 1, "name": "Atelier non renseigné", "status": "provisional", "rules": [], "missing": []},
    )
    manifest(out)
    assert inspect_review(out)["status"] == "verified"
