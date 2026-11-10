"""Cuttable and recommended thresholds (bilan du 01/11/2026, § 4.2): the verdict follows the
recommended threshold; a finding between the two asks for a review and says so, one below the
cuttable threshold makes the cutting line « Non découpable »."""

from copy import deepcopy

import pytest
from shapely.geometry import box

from oxypanel import verdict, workshop_profile as workshop
from oxypanel.geometry import CUTTABLE_FACTORS, CUTTABLE_MINIMUM_MM, analysis_rules, analyze
from oxypanel.model import InputError, Settings
from test_workshop_numeric import numeric
from test_workshop_profile import confirmed, project as prepared_project
from test_workshop_v4 import complete_v4

PLATE = box(0, 0, 900, 1800)
DEMO = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
V5_MEASUREMENTS = {
    "cuttable_bridges": {"unit": "mm", "value": 1.5},
    "cuttable_holes": {"unit": "mm", "value": 1.5},
    "cuttable_borders": {"unit": "mm", "value": 1.5},
    "cuttable_factors": {"bridges": 0.5, "holes": 0.5, "borders": 0.5},
    "long_bridges": {"unit": "mm", "length": 100, "factor": 1.5},
}


@pytest.fixture
def project(tmp_path):
    return prepared_project.__wrapped__(tmp_path)


def complete_v5(status="confirmed"):
    profile = complete_v4(status)
    for key in workshop.V5_FIELDS:
        profile["rules"][key].update(
            value="Donnée fictive, ne pas fabriquer",
            source="Fixture <document>",
            date="2026-11-01",
            confirmed_by="Opérateur fictif",
            status=status,
            measurement=deepcopy(V5_MEASUREMENTS[key]),
        )
    return profile


def lines(result):
    return {line["criterion"]: line for line in result["criteria"]}


def two_holes(gap):
    """Two 100 mm square holes side by side, `gap` mm apart."""
    return PLATE.difference(box(100, 100, 200, 200)).difference(box(200 + gap, 100, 300 + gap, 200))


def gaps(analysis):
    return [f for f in analysis["findings"] if f["code"] == "CLOSE_CUTS"]


def test_default_cuttable_thresholds_are_provisional_and_below_the_recommended_ones():
    rules = analysis_rules(DEMO)
    # Unknown process: the strictest table (plasma), for both thresholds.
    assert rules["process"] == "to_confirm"
    for key in ("bridges", "holes", "borders"):
        rule, cut = rules[key], rules[key]["cuttable"]
        assert cut["threshold_mm"] == pytest.approx(CUTTABLE_FACTORS["plasma"][key] * 3)
        assert (cut["source"], cut["status"], cut["capped"]) == ("cuttable_factor", "provisional", False)
        assert cut["threshold_mm"] < rule["threshold_mm"]
    # The recommended thresholds do not move: 8 mm bridges, 12 mm long bridges.
    assert rules["bridges"]["threshold_mm"] == 8 and rules["long_bridges"]["threshold_mm"] == 12
    assert rules["long_bridges"]["cuttable"]["threshold_mm"] == pytest.approx(4.5)
    assert rules["long_bridges"]["cuttable"]["status"] == "provisional"


def test_a_thin_laser_sheet_falls_back_on_the_absolute_cuttable_floor():
    thin = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=0.5)
    rules = analysis_rules(thin, brief={"process": "laser", "bridge_mm": None, "hole_mm": None})
    cut = rules["bridges"]["cuttable"]
    assert (cut["threshold_mm"], cut["governing_term"], cut["source"]) == (CUTTABLE_MINIMUM_MM, "absolute", "default")


def test_the_cutting_line_names_both_thresholds_with_their_confirmation():
    row = lines(analyze(PLATE, DEMO)["verdict"])["cutting"]
    assert row["detail"].startswith("Ponts : coupable dès 3 mm, recommandé 8 mm pour la tenue (provisoire) ;")
    assert "ouvertures : coupable dès 2,25 mm, recommandé 4,5 mm (provisoire)" in row["detail"]
    assert "ponts de plus de 100 mm : coupable dès 4,5 mm, recommandé 12 mm (provisoire)" in row["detail"]
    assert row["status"] == "ok" and row["status_label"] == "Découpable" + verdict.QUALIFIER


@pytest.mark.parametrize(("gap", "band", "status"), [(5, "below_recommended", "review"), (2, "below_cuttable", "blocked")])
def test_a_gap_is_placed_between_or_below_the_two_thresholds(gap, band, status):
    analysis = analyze(two_holes(gap), DEMO)
    [finding] = gaps(analysis)
    evidence = finding["evidence"]
    assert evidence["threshold_band"] == band
    assert (evidence["cuttable_mm"], evidence["threshold_mm"]) == (3, 8)
    assert evidence["threshold_text"] in finding["message"]
    assert "coupable dès 3 mm, recommandé 8 mm pour la tenue (provisoire)." in evidence["threshold_text"]
    if band == "below_recommended":
        assert evidence["threshold_text"].startswith("Coupable, sous le recommandé : ")
    else:
        assert evidence["threshold_text"].startswith("Sous le seuil coupable")
    row = lines(analysis["verdict"])["cutting"]
    assert row["status"] == status
    assert row["status_label"] == ("Coupable, sous le recommandé : à faire valider" if status == "review"
                                   else "Non découpable" + verdict.QUALIFIER)
    assert row.get("threshold_band") == ("below_recommended" if status == "review" else None)
    # Below the cuttable threshold stays a warning: the geometry is not rejected, its DXF still exports.
    assert finding["severity"] == "warning" and analysis["geometry_status"] == "review_required"


def test_a_gap_above_the_recommended_threshold_has_no_finding():
    analysis = analyze(two_holes(9), DEMO)
    assert gaps(analysis) == []
    assert lines(analysis["verdict"])["cutting"]["status"] == "ok"


def test_a_confirmed_profile_classifies_with_its_own_thresholds():
    rules = analysis_rules(DEMO, workshop=complete_v5())
    assert rules["process"] == "laser_fibre"
    assert (rules["bridges"]["cuttable"]["threshold_mm"], rules["bridges"]["cuttable"]["status"]) == (1.5, "confirmed")
    assert rules["long_bridges"]["source"] == "workshop_profile"
    analysis = analyze(two_holes(2), DEMO, rules)
    [finding] = gaps(analysis)
    # 2 mm: below the 8 mm recommended by the workshop, above its 1,5 mm cuttable minimum.
    assert finding["evidence"]["threshold_band"] == "below_recommended"
    assert finding["evidence"]["threshold_text"] == (
        "Coupable, sous le recommandé : coupable dès 1,5 mm, recommandé 8 mm pour la tenue "
        "(profil atelier confirmé)."
    )
    row = lines(analysis["verdict"])["cutting"]
    assert (row["status"], row["source"]) == ("review", "confirmed")
    assert lines(analyze(two_holes(1), DEMO, rules)["verdict"])["cutting"]["status"] == "blocked"


def test_a_migrated_v4_profile_keeps_its_recommended_thresholds_and_provisional_cuttable_ones():
    rules = analysis_rules(DEMO, workshop=complete_v4())
    assert (rules["bridges"]["threshold_mm"], rules["bridges"]["status"]) == (8, "confirmed")
    cut = rules["bridges"]["cuttable"]
    # Laser declared by the profile: the laser cuttable table, still provisional.
    assert (cut["threshold_mm"], cut["source"], cut["status"]) == (1.5, "cuttable_factor", "provisional")
    row = lines(analyze(PLATE, DEMO, rules)["verdict"])["cutting"]
    # Each threshold cites its own confirmation; the line keeps the weakest (B1).
    assert "Ponts : coupable dès 1,5 mm (provisoire), recommandé 8 mm pour la tenue (profil atelier confirmé)" in row["detail"]
    assert row["source"] == "default"


def test_the_line_keeps_the_weakest_rule_cuttable_thresholds_included():
    profile = complete_v5()
    rules = analysis_rules(DEMO, workshop=profile)
    assert lines(analyze(PLATE, DEMO, rules)["verdict"])["cutting"]["source"] == "confirmed"
    # One cuttable rubric left provisional: the line, and the gap that cites it, are no longer confirmed.
    profile["rules"]["cuttable_bridges"]["status"] = "provisional"
    rules = analysis_rules(DEMO, workshop=profile)
    assert rules["bridges"]["status"] == "confirmed" and rules["bridges"]["cuttable"]["status"] == "provisional"
    analysis = analyze(two_holes(2), DEMO, rules)
    row = lines(analysis["verdict"])["cutting"]
    assert row["source"] == "declared"
    assert ("Ponts : coupable dès 1,5 mm (déclaré, non confirmé), recommandé 8 mm pour la tenue "
            "(profil atelier confirmé)") in row["detail"]
    assert gaps(analysis)[0]["evidence"]["threshold_text"] == (
        "Coupable, sous le recommandé : coupable dès 1,5 mm (déclaré, non confirmé), recommandé 8 mm pour la tenue "
        "(profil atelier confirmé).")


def test_a_declared_cuttable_above_the_recommended_threshold_is_capped():
    profile = complete_v5()
    profile["rules"]["cuttable_holes"]["measurement"] = {"unit": "mm", "value": 20}
    rules = analysis_rules(DEMO, workshop=profile)
    cut = rules["holes"]["cuttable"]
    assert cut["capped"] and cut["threshold_mm"] == rules["holes"]["threshold_mm"]


def test_rules_saved_before_the_cuttable_thresholds_keep_the_former_detail():
    rules = analysis_rules(DEMO)
    for key in ("bridges", "holes", "borders", "long_bridges"):
        del rules[key]["cuttable"]
    analysis = analyze(two_holes(2), DEMO, rules)
    [finding] = gaps(analysis)
    assert "threshold_band" not in finding["evidence"] and "cuttable_mm" not in finding["evidence"]
    row = lines(analysis["verdict"])["cutting"]
    assert row["detail"].startswith("Ponts ≥ 8 mm") and row["status"] == "review"


def test_a_complete_v5_profile_is_confirmed(project):
    saved = workshop.save(project, workshop.load(project)["etag"], complete_v5())
    assert saved["profile"]["schema_version"] == 5
    assert saved["status"] == "confirmed" and saved["confirmed_count"] == 21 and saved["missing"] == []
    assert workshop.load(project) == saved


def test_older_profiles_migrate_to_schema_5_without_loss():
    v3 = numeric(confirmed())
    upgraded = workshop.upgrade(v3)
    assert upgraded["schema_version"] == 5
    assert {k: upgraded["rules"][k] for k in workshop.FIELDS} == workshop.validate(v3)["rules"]
    assert all(upgraded["rules"][k]["status"] == "provisional" and upgraded["rules"][k]["measurement"] is None
               for k in workshop.V5_FIELDS)
    # A complete v4 profile: every v4 rule and confirmation kept.
    v4 = complete_v4()
    v4["schema_version"] = 4
    for key in workshop.V5_FIELDS:
        del v4["rules"][key]
    assert workshop.validate(v4)["schema_version"] == 4
    migrated = workshop.upgrade(v4)
    assert {k: migrated["rules"][k] for k in v4["rules"]} == workshop.validate(v4)["rules"]
    assert workshop.upgrade(migrated) == migrated


@pytest.mark.parametrize(("key", "value"), [
    ("cuttable_bridges", {"unit": "cm", "value": 1}),
    ("cuttable_holes", {"unit": "mm", "value": 0}),
    ("cuttable_factors", {"bridges": 0.5, "holes": 0.5}),
    ("long_bridges", {"unit": "mm", "length": 100}),
    ("long_bridges", {"unit": "mm", "length": 100, "factor": 11}),
])
def test_invalid_v5_measurements_are_refused(key, value):
    profile = complete_v5("provisional")
    profile["rules"][key]["measurement"] = value
    with pytest.raises(InputError):
        workshop.validate(profile)


@pytest.mark.parametrize("key", sorted(workshop.V5_FIELDS))
def test_a_v5_rule_needs_its_measurement_before_confirmation(key):
    profile = complete_v5()
    profile["rules"][key]["measurement"] = None
    with pytest.raises(InputError, match="chiffrée"):
        workshop.validate(profile)


def test_a_provisional_v5_profile_never_reads_as_confirmed():
    rules = analysis_rules(DEMO, workshop=complete_v5("provisional"))
    analysis = analyze(two_holes(2), DEMO, rules)
    [finding] = gaps(analysis)
    assert finding["evidence"]["threshold_text"] == (
        "Coupable, sous le recommandé : coupable dès 1,5 mm, recommandé 8 mm pour la tenue (déclaré, non confirmé).")
    row = lines(analysis["verdict"])["cutting"]
    assert (row["status"], row["source"]) == ("review", "declared")
    assert "confirmé)" not in row["detail"].replace("non confirmé)", "")


def test_reports_and_the_workshop_dossier_keep_a_cuttable_gap_apart_from_a_refused_one():
    from oxypanel import quotation
    from oxypanel.report import verdict_html

    between = analyze(two_holes(5), DEMO)["verdict"]
    below = analyze(two_holes(2), DEMO)["verdict"]
    clean = analyze(PLATE, DEMO)["verdict"]
    combined = lines(verdict.combine([between, clean]))["cutting"]
    assert (combined["status_label"], combined["threshold_band"]) == (
        "Coupable, sous le recommandé : à faire valider", "below_recommended")
    assert lines(verdict.combine([between, below]))["cutting"]["status_label"] == "Non découpable" + verdict.QUALIFIER
    assert "Coupable, sous le recommandé : à faire valider" in verdict_html(between)
    assert "coupable dès 3 mm, recommandé 8 mm pour la tenue (provisoire)" in verdict_html(between)
    # The dossier re-derives each label from status, source and band: the band survives, a forged one does not.
    assert lines(quotation._qualified(between))["cutting"]["status_label"] == (
        "Coupable, sous le recommandé : à faire valider")
    forged = deepcopy(below)
    lines(forged)["cutting"]["threshold_band"] = "below_recommended"
    row = lines(quotation._qualified(forged))["cutting"]
    assert row["status_label"] == "Non découpable" + verdict.QUALIFIER and "threshold_band" not in row
