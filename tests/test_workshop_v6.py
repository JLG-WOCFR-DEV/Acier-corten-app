"""Workshop profile schema 6: long bridges, global open area and handling become confirmable."""

from copy import deepcopy

import pytest
from shapely.geometry import box

from oxypanel import workshop_profile as workshop
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.model import InputError, Settings
from test_workshop_v4 import complete_v4

PLATE = box(0, 0, 900, 1800)
V6_MEASUREMENTS = {
    "long_bridges": {"unit": "mm", "value": 12, "length_mm": 100},
    "open_area": {"unit": "%", "value": 55},
    "handling": {"unit": "kg", "value": 30},
}


def complete_v6(status="confirmed"):
    profile = workshop.upgrade_v6(complete_v4(status))
    for key in workshop.V6_MEASURED:
        profile["rules"][key].update(
            value="Donnée fictive, ne pas fabriquer", source="Fixture <document>", date="2026-11-28",
            confirmed_by="Opérateur fictif", status=status, measurement=deepcopy(V6_MEASUREMENTS[key]),
        )
    return workshop.validate(profile)


def lines(result):
    return {line["criterion"]: line for line in result["verdict"]["criteria"]}


def test_upgrading_to_schema_6_keeps_every_rule_and_adds_empty_provisional_rubrics():
    v4 = complete_v4()
    v6 = workshop.upgrade_v6(v4)
    assert v6["schema_version"] == 6 and v6["stock"] == [] and v6["revision"] == v4["revision"]
    assert {k: v6["rules"][k] for k in v4["rules"] if k != "handling"} == {k: v for k, v in v4["rules"].items() if k != "handling"}
    # A confirmed handling rule without a mass goes back to provisional, its text kept.
    assert v6["rules"]["handling"] == {**v4["rules"]["handling"], "status": "provisional"}
    assert all(v6["rules"][k]["measurement"] is None and v6["rules"][k]["status"] == "provisional"
               for k in workshop.V6_FIELDS)
    assert workshop.upgrade_v6(v6) == v6


@pytest.mark.parametrize(
    "key, measurement",
    [
        ("long_bridges", {"unit": "cm", "value": 12, "length_mm": 100}),
        ("long_bridges", {"unit": "mm", "value": 12}),
        ("open_area", {"unit": "%", "value": 100}),
        ("open_area", {"unit": "%", "value": 0}),
        ("handling", {"unit": "lb", "value": 30}),
        ("handling", {"unit": "kg", "value": -1}),
    ],
)
def test_malformed_v6_measurements_are_refused(key, measurement):
    profile = complete_v6()
    profile["rules"][key]["measurement"] = measurement
    with pytest.raises(InputError):
        workshop.validate(profile)


def test_a_v6_rubric_cannot_be_confirmed_without_its_measurement():
    profile = complete_v6()
    profile["rules"]["open_area"]["measurement"] = None
    with pytest.raises(InputError):
        workshop.validate(profile)
    profile["rules"]["open_area"]["status"] = "provisional"
    assert workshop.describe(profile)["missing"] == ["open_area"]


def test_a_fully_confirmed_profile_gives_a_confirmed_cutting_line_without_qualifier():
    profile = complete_v6()
    result = analyze(PLATE, Settings(), analysis_rules(Settings(), workshop=profile))
    rows = lines(result)
    assert rows["cutting"]["source"] == "confirmed"
    assert rows["cutting"]["status_label"] == "Découpable"
    assert result["rules"]["long_bridges"] == {"threshold_mm": 12.0, "length_mm": 100.0,
                                               "source": "workshop_profile", "status": "confirmed"}
    assert rows["handling"]["source"] == "confirmed" and "30 kg" in rows["handling"]["detail"]
    flat = result["metrics"]["flatness"]
    assert flat["max_open_percent"] == 55 and flat["handling_limit_kg"] == 30


@pytest.mark.parametrize("key", ["long_bridges", "bridges"])
def test_one_provisional_rule_keeps_the_qualifier(key):
    profile = complete_v6()
    profile["rules"][key]["status"] = "provisional"
    rows = lines(analyze(PLATE, Settings(), analysis_rules(Settings(), workshop=profile)))
    assert rows["cutting"]["source"] == "declared"
    assert rows["cutting"]["status_label"].endswith("selon les seuils provisoires")


def test_a_declared_long_bridge_rule_never_goes_below_the_minimum_bridge():
    profile = complete_v6()
    profile["rules"]["long_bridges"]["measurement"] = {"unit": "mm", "value": 4, "length_mm": 150}
    rules = analysis_rules(Settings(), workshop=profile)
    assert rules["long_bridges"]["threshold_mm"] == rules["bridges"]["threshold_mm"]
    assert rules["long_bridges"]["length_mm"] == 150


def test_without_v6_rubrics_the_provisional_references_are_unchanged():
    rules = analysis_rules(Settings(), workshop=complete_v4())
    assert rules["long_bridges"]["source"] == "long_bridge_factor"
    assert "open_area" not in rules and "handling" not in rules
    rows = lines(analyze(PLATE, Settings(), rules))
    assert rows["handling"]["source"] == "default" and "repère provisoire de 25 kg" in rows["handling"]["detail"]


def test_a_confirmed_workshop_is_not_called_provisional_because_of_the_project_site():
    from oxypanel import verdict

    def summary(**sources):
        return verdict.summarize([
            {"criterion": key, "status": "ok", "source": sources.get(key, "confirmed")} for key in verdict.CRITERIA
        ])["label"]

    assert summary() == "Découpable"
    # Site and material are project inputs: declared at best, never confirmed by the workshop.
    assert summary(stiffness="declared") == "Découpable : seuils atelier confirmés, site et matière du projet déclarés"
    assert summary(stiffness="default") == "Découpable : seuils atelier confirmés, site et matière du projet provisoires"
    for key in verdict.WORKSHOP_CRITERIA:
        assert summary(stiffness="declared", **{key: "declared"}) == "Découpable" + verdict.QUALIFIER
