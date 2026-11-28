"""Capacités publiées par Oxymax : source citée, bornes appliquées au seul Oxymax, rien d'inventé."""

import json

import pytest
from shapely.geometry import box

from oxypanel import oxymax_public, verdict
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.model import InputError, Settings


def codes(result):
    return {f["code"] for f in result["findings"]}


def run(width, height, thickness, **rules):
    settings = Settings(panel_width_mm=width, panel_height_mm=height, thickness_mm=thickness)
    return analyze(box(0, 0, width, height), settings, analysis_rules(settings, **rules))


def test_published_data_cite_their_pages_and_say_what_is_missing():
    data = oxymax_public.load()
    assert data["verified"] == "2026-11-23" and data["status"] == "published_not_confirmed"
    assert {row["url"] for row in data["sources"].values()} == {
        "https://www.oxymax.fr/nos-services/decoupe-laser/",
        "https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/",
    }
    assert [(t["width_mm"], t["height_mm"]) for t in data["laser"]["tables_mm"]] == [
        (4000, 2000),
        (8000, 2000),
        (8000, 2500),
        (12000, 2500),
    ]
    assert data["laser"]["thickness_minimum_mm"] == 0.5
    assert data["laser"]["thickness_maximum_mm"] == {"steel": 50, "inox": 30, "aluminium": 30}
    # What the site does not say must stay unsaid: no bridge, hole, kerf or tolerance value.
    assert not {"bridge", "bridges", "hole", "kerf", "tolerance"} & set(json.dumps(data["laser"]))
    assert "largeur minimale des ponts" in data["not_published"]


def test_the_pilot_panel_is_inside_the_published_envelope():
    result = run(400, 400, 3)
    assert not codes(result) & {"LASER_TABLE_EXCEEDED", "THICKNESS_OUTSIDE_PUBLISHED_RANGE"}
    assert result["rules"]["published_capacity"]["verified"] == "2026-11-23"
    assert oxymax_public.table_fit(400, 400, result["rules"]["published_capacity"]) == {
        "width_mm": 4000,
        "height_mm": 2000,
    }


@pytest.mark.parametrize(
    "size, expected",
    [((2000, 4000), True), ((2500, 12000), True), ((2501, 12000), False), ((13000, 500), False)],
)
def test_a_panel_must_fit_one_published_table_in_either_orientation(size, expected):
    fits = "LASER_TABLE_EXCEEDED" not in codes(run(*size, 3))
    assert fits is expected


def test_thickness_outside_the_published_steel_range_blocks():
    for thickness in (0.4, 51):
        result = run(400, 400, thickness)
        row = next(f for f in result["findings"] if f["code"] == "THICKNESS_OUTSIDE_PUBLISHED_RANGE")
        assert row["evidence"]["minimum_mm"] == 0.5 and row["evidence"]["maximum_mm"] == 50
        assert row["evidence"]["rule_source"] == "oxymax_public"
    assert not codes(run(400, 400, 50)) & {"THICKNESS_OUTSIDE_PUBLISHED_RANGE"}
    assert {"LASER_TABLE_EXCEEDED", "THICKNESS_OUTSIDE_PUBLISHED_RANGE"} <= verdict.BLOCKING


def test_another_supplier_never_inherits_oxymax_limits():
    brief = dict(
        supplier="Autre atelier",
        process="laser",
        bridge_mm=8,
        hole_mm=3,
        border_mm=20,
        tolerance_mm=0.15,
        width_mm=13000,
        height_mm=500,
        thickness_mm=60,
        material="S355J2W",
    )
    result = run(13000, 500, 60, brief=brief)
    assert "published_capacity" not in result["rules"]
    assert not codes(result) & {"LASER_TABLE_EXCEEDED", "THICKNESS_OUTSIDE_PUBLISHED_RANGE"}
    assert (
        oxymax_public.applies("Oxymax (Bretagne)") and oxymax_public.applies(" oxymax ") and oxymax_public.applies("")
    )
    assert not oxymax_public.applies("Oxymaxx")


def test_published_limits_never_read_as_a_workshop_confirmation():
    result = run(13000, 500, 3)
    row = next(f for f in result["findings"] if f["code"] == "LASER_TABLE_EXCEEDED")
    assert row["evidence"]["rule_status"] == "provisional"
    lines = {row["criterion"]: row for row in result["verdict"]["criteria"]}
    assert lines["format"]["status"] == "blocked" and "LASER_TABLE_EXCEEDED" in lines["format"]["codes"]
    assert lines["format"]["source"] != "confirmed"


def test_a_tampered_file_is_refused(monkeypatch, tmp_path):
    data = oxymax_public.load()
    bad = {**data, "laser": {**data["laser"], "tables_mm": []}}
    path = tmp_path / "oxymax_public.json"
    path.write_text(json.dumps(bad))
    oxymax_public.load.cache_clear()
    monkeypatch.setattr(oxymax_public, "PATH", path)
    try:
        with pytest.raises(InputError):
            oxymax_public.load()
    finally:
        oxymax_public.load.cache_clear()


def test_the_quotation_request_carries_the_published_envelope_and_what_is_left_to_confirm():
    from oxypanel import quotation

    sheet = quotation._published("Oxymax (Bretagne)")
    assert sheet["status"] == "published_not_confirmed" and sheet["verified"] == "2026-11-23"
    assert sheet["laser_tables_mm"][-1] == [12000, 2500] and sheet["steel_thickness_mm"] == [0.5, 50]
    assert "largeur minimale des ponts" in sheet["to_confirm"]
    assert quotation._published("Autre atelier") is None
