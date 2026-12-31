"""Roadmap E5: metal is added only in the band through which the target is seen."""

import pytest
from shapely import wkt
from shapely.geometry import box
from test_format_adaptation import _plate, _project
from test_privacy_record import SEATED, _at_most, _need

from oxypanel import projects, verdict
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError
from oxypanel.privacy_variants import KINDS

# The seated terrace, as the application offers it, seen through a 900 × 1800 mm plate.
TERRACE = {**SEATED, "target_width_mm": 600, "limit": _at_most(20)}


def _panels(root):
    root, project = projects.load(root)
    _, folder, report = projects.active(root, project)
    return [wkt.loads((folder / f"panel-{p['index']:02d}.wkt").read_text()) for p in report["panels"]]


def _verdict(snapshot):
    return verdict.combine([panel["verdict"] for panel in snapshot["panels"]])


def _measured(tmp_path, *situations, panels=1, post=0, geometry=None):
    root = _project(tmp_path, geometry, panels=panels)
    recorded = dispatch({"operation": "measure_privacy", "path": str(root), "need": _need(*situations, post=post)})
    return root, recorded["measurement"]


def _propose(root, **request):
    return dispatch({"operation": "propose_privacy_variants", "path": str(root), **request})


def _apply(root, answer, kind, **request):
    return dispatch({"operation": "apply_privacy_variant", "path": str(root), "kind": kind,
                     "expected_revision": answer["base_revision"], **request})


def test_the_three_ways_hold_the_seated_terrace_and_say_what_they_cost(tmp_path):
    root, measured = _measured(tmp_path, TERRACE)
    assert measured["verdict"] == "missed"
    before = (root / "project.json").read_bytes()
    answer = _propose(root)
    assert (root / "project.json").read_bytes() == before
    assert answer["wanted"] == ["Voisin debout"] and answer["limiting"] is None
    assert {v["kind"] for v in answer["variants"]} | {v["kind"] for v in answer["refused"]} == set(KINDS)
    # The eye at 1650 mm sees the seated height, 450 to 1200 mm at 2 m behind, through 930 to 1380 mm of the plate.
    x, y, width, height = answer["bands_mm"][0]
    assert (y, y + height) == pytest.approx((1800 - 1380 - 5, 1800 - 930 + 5))
    assert (x, x + width) == pytest.approx((450 - 180 - 5, 450 + 180 + 5))
    assert len(answer["variants"]) == 3
    for variant in answer["variants"]:
        row = variant["situations"][0]
        assert row["verdict"] == "met" and row["after_percent"] <= 20 < row["before_percent"]
        assert variant["mass_delta_kg"] > 0 and variant["added_metal_mm2"] > 0 and variant["openings_changed"] > 0
        # 3 mm of steel over the added area, whatever the way.
        assert variant["mass_delta_kg"] == pytest.approx(variant["added_metal_mm2"] * 3 * 7.85e-6, rel=0.02)
    assert next(v for v in answer["variants"] if v["kind"] == "close")["cut_length_delta_mm"] < 0


@pytest.mark.parametrize("kind", KINDS)
def test_only_the_band_changes_and_the_need_is_measured_again(tmp_path, kind):
    root, _ = _measured(tmp_path, TERRACE)
    answer = _propose(root)
    offered = {v["kind"]: v for v in answer["variants"]}
    old = _panels(root)[0]
    snapshot = _apply(root, answer, kind)
    new = _panels(root)[0]
    x, y, width, height = answer["bands_mm"][0]
    # Openings reach beyond the band by at most their own height; the rest of the drawing is the same metal.
    around = box(0, y - 200, 900, y + height + 200)
    assert old.symmetric_difference(new).difference(around).area < 1e-3
    assert old.difference(new).area < 1e-3
    recorded = snapshot["privacy_measurement"]
    assert recorded["current"] and recorded["verdict"] == "met"
    assert 100 * recorded["visible_fraction"] == pytest.approx(offered[kind]["situations"][0]["after_percent"], abs=0.01)
    # One step of history, like any correction.
    dispatch({"operation": "undo", "path": str(root)})
    assert _panels(root)[0].symmetric_difference(old).area < 1e-3


def test_fixing_holes_and_protected_zones_stay_open(tmp_path):
    root, _ = _measured(tmp_path, TERRACE)
    old = _panels(root)[0]
    zone = [300, 430, 60, 180]
    answer = _propose(root, panel=1, preserved_zones=[zone])
    assert answer["variants"]
    kind = answer["variants"][0]["kind"]
    _apply(root, answer, kind, panel=1, preserved_zones=[zone])
    new, kept = _panels(root)[0], box(300, 430, 360, 610)
    assert old.symmetric_difference(new).intersection(kept).area < 1e-3
    for x in (20, 880):
        assert not new.contains(box(x - 1, 899, x + 1, 901))


def test_what_a_way_cannot_do_is_said(tmp_path):
    root, _ = _measured(tmp_path, {**TERRACE, "limit": _at_most(12)})
    answer = _propose(root)
    assert [v["kind"] for v in answer["variants"]] == ["bars"] and answer["limiting"] is None
    assert all("ceux qui en débordent" in row["reason"] for row in answer["refused"])
    # Slots narrowed down to nothing are closed slots: that way is offered once, under its own name.
    dispatch({"operation": "measure_privacy", "path": str(root), "need": _need({**TERRACE, "limit": _at_most(18)})})
    answer = _propose(root)
    assert [v["kind"] for v in answer["variants"]] == ["bars", "close"]
    assert "jusqu’à les fermer" in answer["refused"][0]["reason"]


def test_a_target_seen_through_the_joint_names_the_limit_and_offers_nothing(tmp_path):
    small = {**TERRACE, "target_width_mm": 500, "limit": _at_most(10)}
    root, measured = _measured(tmp_path, small, panels=2)
    assert measured["verdict"] == "missed"
    answer = _propose(root)
    limiting = answer["limiting"]
    assert answer["variants"] == [] and answer["refused"] == []
    assert limiting["name"] == "Voisin debout" and limiting["limit_percent"] == 10
    assert limiting["through_gap_percent"] > 10 and limiting["through_cutout_percent"] < 1
    # A post over the joint gives the drawing its say again.
    dispatch({"operation": "measure_privacy", "path": str(root), "need": _need(small, post=40)})
    again = _propose(root)
    assert again["limiting"] is None and again["variants"]


def test_every_panel_of_the_passage_is_changed_and_the_whole_walk_holds(tmp_path):
    walking = {**TERRACE, "name": "Passage", "observer_distance_mm": 2000, "walk_mm": 1600}
    root, _ = _measured(tmp_path, walking, panels=2, post=40)
    answer = _propose(root)
    assert len(answer["bands_mm"]) == 2 and answer["variants"]
    old = _panels(root)
    recorded = _apply(root, answer, answer["variants"][0]["kind"])["privacy_measurement"]
    assert recorded["verdict"] == "met"
    assert all(a.symmetric_difference(b).area > 100 for a, b in zip(old, _panels(root)))


def test_a_view_to_keep_open_is_reported_when_the_metal_closes_it(tmp_path):
    view = {**TERRACE, "name": "Vue du jardin", "limit": _at_most(30, sense="at_least")}
    root, measured = _measured(tmp_path, TERRACE, view)
    assert [row["verdict"] for row in measured["situations"]] == ["missed", "met"]
    for variant in _propose(root)["variants"]:
        assert any("« Vue du jardin »" in row["message"] and row["blocking"] for row in variant["conflicts"])


def test_a_rule_broken_by_the_added_metal_is_blocking_and_true_once_applied(tmp_path):
    """More metal takes more wind: on this 3 mm plate between two posts, the provisional bending rule gives way."""
    root, _ = _measured(tmp_path, {**TERRACE, "target_width_mm": 1200}, panels=2, post=40)
    assert _verdict(projects.snapshot(root))["status"] != "blocked"
    answer = _propose(root)
    blocked = {v["kind"]: any(row["blocking"] for row in v["conflicts"]) for v in answer["variants"]}
    assert blocked["bars"] and list(blocked.values()) == sorted(blocked.values())
    told = next(v for v in answer["variants"] if v["kind"] == "bars")["verdict"]
    applied = _verdict(_apply(root, answer, "bars"))
    assert told["status"] == "blocked" and told == {key: applied[key] for key in told}


def test_it_refuses_without_a_current_missed_need_or_on_another_drawing(tmp_path):
    root = _project(tmp_path)
    with pytest.raises(InputError, match="Mesurez d’abord"):
        _propose(root)
    dispatch({"operation": "measure_privacy", "path": str(root), "need": _need({**TERRACE, "limit": _at_most(100)})})
    with pytest.raises(InputError, match="rien à densifier"):
        _propose(root)
    dispatch({"operation": "measure_privacy", "path": str(root), "need": _need(TERRACE)})
    answer = _propose(root)
    with pytest.raises(InputError, match="inconnue"):
        _apply(root, answer, "shade")
    with pytest.raises(InputError, match="a changé"):
        _apply(root, {"base_revision": "autre"}, "close")
    with pytest.raises(InputError, match="Panneau inconnu"):
        _propose(root, panel=2)
    assert _plate().symmetric_difference(_panels(root)[0]).area < 1
