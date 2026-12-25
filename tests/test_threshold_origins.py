"""J3: every threshold in force names its source, and a workshop's confirmed rule can be taken back."""

from copy import deepcopy

import pytest

from oxypanel import projects, workshop_profile
from oxypanel import threshold_origins as origins
from oxypanel.mechanical_case import write_json
from oxypanel.model import InputError, Settings

PLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="400mm" height="400mm" viewBox="0 0 400 400"><path '
    'fill-rule="evenodd" d="M0 0H400V400H0Z M50 50H195V350H50Z M205 50H350V350H205Z"/></svg>'
)


def declare_grade(root):
    config = projects.load(root)[1]
    material = {**config["mechanical"]["material"], "grade": "S355J2W"}
    projects.configure(
        root, config["settings"], {**config["mechanical"], "material": material}, config["raster"], config.get("site")
    )


def make(tmp_path, **settings):
    source = tmp_path / "plate.svg"
    source.write_text(PLATE)
    root = tmp_path / "project"
    size = {"panel_width_mm": 400, "panel_height_mm": 400, "panels": 1, "gap_mm": 0}
    projects.new_project(root, source, {**size, **settings})
    declare_grade(root)
    projects.analyze_project(root)
    return root


@pytest.fixture
def project(tmp_path):
    return make(tmp_path)


def rule(value, **over):
    return {
        "value": "Donnée fictive",
        "source": "Fiche fictive n° 1",
        "date": "2026-12-01",
        "confirmed_by": "Opérateur fictif",
        "status": "confirmed",
        "measurement": value,
        **over,
    }


def save(root, name="Oxymax", schema=7, **rules):
    described = workshop_profile.load(root)
    profile = described["profile"]
    profile = (workshop_profile.upgrade_v7 if schema == 7 else workshop_profile.upgrade)(profile)
    profile["name"] = name
    for key, value in rules.items():
        profile["rules"][key].update(value)
    return workshop_profile.save(root, described["etag"], profile)


FIBRE = rule({"process": "laser_fibre"})


def mm(value, **over):
    return rule({"unit": "mm", "value": value}, **over)


def by_key(report):
    return {row["key"]: row for row in report["rows"]}


def bridge(root):
    return projects.snapshot(root)["panels"][0]["rules"]["bridges"]


def test_a_new_project_names_a_source_for_each_threshold_and_confirms_none(project):
    report = origins.describe(project)
    rows = by_key(report)
    assert len(rows) == len(report["rows"]), "one line per threshold"
    assert all(row["origin_text"] and row["value"] for row in rows.values())
    assert not any(row["confirmed"] for row in rows.values())
    assert rows["bridges"]["origin"] == "default" and rows["bridges"]["value"] == "au moins 8 mm"
    # 1.5 × 3 mm governs: the factor is named, and the process that would settle it.
    assert rows["holes"]["origin_text"] == "Facteur d’épaisseur de l’application"
    assert rows["holes"]["value"] == "au moins 4,5 mm" and "procédé à confirmer" in rows["holes"]["note"]
    assert rows["yield"]["origin"] == "material" and "à confirmer avec Oxymax" in rows["yield"]["reference"]
    assert rows["published_table"]["origin"] == "published" and rows["published_table"]["date"]
    assert report["to_analyse"] is False and report["replaced"] == [] and report["undo"] is None


def test_the_values_shown_are_those_the_analysis_used(project):
    save(project, process=FIBRE, bridges=mm(12), open_area=rule({"unit": "%", "value": 65}))
    projects.analyze_project(project)
    panel, rows = projects.snapshot(project)["panels"][0], by_key(origins.describe(project))
    assert rows["bridges"]["value"] == f"au moins {panel['rules']['bridges']['threshold_mm']:g} mm"
    flat = panel["metrics"]["flatness"]
    assert rows["cut_density"]["value"] == f"au plus {flat['cut_density_limit_m_per_m2']:g} m/m²"
    assert rows["open_area"]["value"] == f"au plus {flat['max_open_percent']:g} %"
    assert rows["handling"]["value"] == f"au plus {flat['handling_limit_kg']:g} kg"
    assert rows["yield"]["value"] == f"{flat['yield_MPa']:g} MPa"
    assert rows["deflection_ratio"]["value"] == f"portée / {flat['deflection_ratio']:g}"


def test_a_value_set_in_the_project_is_not_called_the_application_s_own(tmp_path):
    rows = by_key(origins.describe(make(tmp_path, ligament_alert_mm=10)))
    assert rows["bridges"]["origin"] == rows["borders"]["origin"] == "settings"
    assert Settings.hole_alert_mm == 3 and rows["holes"]["origin"] == "default"


def test_a_workshop_rule_brings_its_source_its_date_and_its_confirmation(project):
    save(project, process=FIBRE, bridges=mm(12), borders=mm(15, status="provisional"))
    report = origins.describe(project)
    rows = by_key(report)
    assert report["to_analyse"] is True
    assert (rows["bridges"]["origin"], rows["bridges"]["confirmed"]) == ("workshop", True)
    assert (rows["bridges"]["reference"], rows["bridges"]["date"]) == ("Fiche fictive n° 1", "2026-12-01")
    assert (rows["borders"]["origin"], rows["borders"]["confirmed"]) == ("workshop", False)


def test_a_workshop_value_below_the_thickness_factor_is_said_to_be_set_aside(project):
    save(project, process=rule({"process": "plasma"}), bridges=mm(4))
    row = by_key(origins.describe(project))["bridges"]
    assert row["value"] == "au moins 6 mm" and row["origin"] == "default" and not row["confirmed"]
    assert "L’atelier déclare 4 mm" in row["note"] and "plasma" in row["note"]


def test_taking_the_workshop_rule_back_restores_it_whole_and_undoing_brings_the_other_value_again(project):
    save(project, process=FIBRE, bridges=mm(12))
    original = workshop_profile.load(project)["profile"]["rules"]["bridges"]
    save(project, bridges=mm(9, status="provisional", source="Essai"))
    projects.analyze_project(project)
    assert bridge(project)["threshold_mm"] == 9

    report = origins.describe(project)
    (offer,) = report["replaced"]
    assert (offer["key"], offer["current"], offer["confirmed"], offer["note"]) == ("bridges", "9 mm", "12 mm", "")
    assert by_key(report)["bridges"]["reference"] == "Essai"
    snapshot = origins.restore(project, report["etag"], "bridges", offer["history"])
    assert snapshot["project"]["dirty"] is True, "the analysis is to be made again"
    assert workshop_profile.load(project)["profile"]["rules"]["bridges"] == original
    projects.analyze_project(project)
    assert (bridge(project)["threshold_mm"], bridge(project)["status"]) == (12, "confirmed")

    report = origins.describe(project)
    assert report["replaced"] == [] and report["undo"]["previous"] == "9 mm" and not report["to_analyse"]
    origins.restore(project, report["etag"], "bridges", report["undo"]["history"])
    projects.analyze_project(project)
    assert (bridge(project)["threshold_mm"], bridge(project)["status"]) == (9, "provisional")
    # And back again: nothing was lost on the way.
    report = origins.describe(project)
    assert report["undo"] is None and report["replaced"][0]["confirmed"] == "12 mm"


def test_a_value_typed_over_a_confirmed_one_does_not_borrow_its_source(project):
    save(project, process=FIBRE, bridges=mm(12))
    save(project, bridges=mm(9, status="provisional"))
    row = by_key(origins.describe(project))["bridges"]
    assert (row["value"], row["reference"], row["date"]) == ("au moins 9 mm", "", "")
    assert "sans nouvelle source" in row["note"]


def test_a_confirmation_for_another_sheet_keeps_its_own_scope(project):
    save(project, process=FIBRE, bridges=mm(12))
    config = projects.load(project)[1]
    projects.configure(
        project, {**config["settings"], "thickness_mm": 5}, config["mechanical"], config["raster"], config.get("site")
    )
    save(project, bridges=mm(9, status="provisional"))
    report = origins.describe(project)
    offer = next(item for item in report["replaced"] if item["key"] == "bridges")
    assert "autre tôle" in offer["note"]
    origins.restore(project, report["etag"], "bridges", offer["history"])
    row = workshop_profile.load(project)["profile"]["rules"]["bridges"]
    assert row["domain"]["thickness_mm"] == 3, "never widened to this project's sheet"
    shown = by_key(origins.describe(project))["bridges"]
    assert shown["confirmed"] is False and "autre tôle" in shown["note"]


def test_a_confirmation_a_project_without_a_grade_cannot_use_says_why(tmp_path):
    root = make(tmp_path)
    config = projects.load(root)[1]
    material = {k: v for k, v in config["mechanical"]["material"].items() if k != "grade"}
    projects.configure(
        root, config["settings"], {**config["mechanical"], "material": material}, config["raster"], config.get("site")
    )
    save(root, process=FIBRE, bridges=mm(12))
    row = by_key(origins.describe(root))["bridges"]
    assert row["origin"] == "workshop" and not row["confirmed"] and "il manque au projet la nuance" in row["note"]


def test_another_workshop_s_confirmation_is_not_offered(project):
    save(project, name="Oxymax", process=FIBRE, bridges=mm(12))
    save(project, name="Autre atelier")
    report = origins.describe(project)
    assert report["replaced"] == [] and not by_key(report)["bridges"]["confirmed"]


def test_an_older_profile_is_analysed_again_too(project):
    save(project, schema=4, process=FIBRE, bridges=mm(12))
    save(project, schema=4, bridges=mm(9, status="provisional"))
    projects.analyze_project(project)
    report = origins.describe(project)
    assert origins.restore(project, report["etag"], "bridges", report["replaced"][0]["history"])["project"]["dirty"]


def test_only_what_is_offered_can_be_taken_back(project):
    save(project, process=FIBRE, bridges=mm(12))
    save(project, bridges=mm(9, status="provisional"))
    report = origins.describe(project)
    before = workshop_profile.load(project)
    history = report["replaced"][0]["history"]
    for expected, key, state in (
        ("0" * 64, "bridges", history),
        (report["etag"], "holes", history),
        (report["etag"], "bridges", "../project"),
        (report["etag"], "bridges", "0-" + "0" * 64),
    ):
        with pytest.raises(InputError) as refused:
            origins.restore(project, expected, key, state)
        assert refused.value.code == "workshop_conflict"
    assert workshop_profile.load(project) == before


def test_a_changed_history_file_is_told_and_never_used(project):
    save(project, process=FIBRE, bridges=mm(12))
    save(project, bridges=mm(9, status="provisional"))
    offer = origins.describe(project)["replaced"][0]
    path = project / "workshop-history" / (offer["history"] + ".json")
    forged = deepcopy(workshop_profile.read_json(path))
    forged["rules"]["bridges"]["measurement"]["value"] = 1
    write_json(path, forged)
    report = origins.describe(project)
    assert report["replaced"] == [] and report["unread_history"] == 1
