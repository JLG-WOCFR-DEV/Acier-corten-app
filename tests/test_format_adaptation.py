"""Roadmap E3: another format, with the frame, the holes and the reserved metal kept at their size."""

import json
from math import cos, pi, sin

import pytest
from shapely import affinity, wkt
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel import projects
from oxypanel.desktop_worker import dispatch
from oxypanel.format_adaptation import check_contours, fixing_holes, prepare
from oxypanel.model import InputError
from oxypanel.project_creation import _inventory
from oxypanel.svg import write_svg

US = {"width_mm": 914.4, "height_mm": 1828.8}
HOLES = [(20, 20), (880, 20), (20, 1780), (880, 1780), (20, 900), (880, 900)]


def _circle(x, y, radius, points=96):
    from shapely.geometry import Polygon

    return Polygon([(x + radius * cos(2 * pi * i / points), y + radius * sin(2 * pi * i / points)) for i in range(points)])


def _plate(holes=HOLES, frame=60):
    """Slots in a 60 mm frame, with 12 mm fixing holes."""
    slots = [box(x, y, x + 60, y + 200) for x in range(frame, 841 - 60, 120) for y in range(frame, 1741 - 200, 246)]
    slots += [box(780, y, 840, y + 200) for y in range(frame, 1741 - 200, 246)]
    metal = box(0, 0, 900, 1800).difference(unary_union(slots)).difference(box(400, 1700, 460, 1740))
    return metal.difference(unary_union([_circle(x, y, 6) for x, y in holes]))


def _project(tmp_path, geometry=None, panels=1, gap=40):
    geometry = geometry or _plate()
    width = panels * 900 + (panels - 1) * gap
    source = tmp_path / "ecran.svg"
    write_svg(source, unary_union([affinity.translate(geometry, i * (900 + gap)) for i in range(panels)]), width, 1800)
    root = tmp_path / "projet"
    projects.new_project(root, source, {"panel_width_mm": 900, "panel_height_mm": 1800, "panels": panels, "gap_mm": gap})
    projects.analyze_project(root)
    return root


def _preview(root, **change):
    return dispatch({"operation": "preview_format", "path": str(root), "adaptation": {**US, "mode": "redistribute", **change}})


def _locks(answer, **change):
    keys = ("panel", "kind", "rect_mm", "x", "y", "position_mm")
    return [{**{key: row[key] for key in keys}, **change} for row in answer["locks"]]


@pytest.mark.parametrize("mode", ["redistribute", "crop"])
def test_the_imperial_format_keeps_the_functional_dimensions(tmp_path, mode):
    root = _project(tmp_path)
    before = _inventory(root)
    answer = _preview(root, mode=mode)
    assert answer["applicable"] and answer["before_mm"] == [900, 1800] and answer["after_mm"] == [914.4, 1828.8]
    holes = [row for row in answer["locks"] if row["kind"] == "hole"]
    assert len(holes) == 6
    for row in holes:
        assert row["new_rect_mm"][2:] == row["rect_mm"][2:]
        side = row["x"]
        assert row["edges_after_mm"][side] == pytest.approx(row["edges_before_mm"][side])
        # Every fixing is measured again, and none came closer to an opening.
        assert row["clearance_after_mm"] >= row["clearance_before_mm"] - 1e-6
    # The two middle holes stay in the middle of the height.
    assert sorted(row["edges_after_mm"]["top"] for row in holes)[2:4] == pytest.approx([908.4, 908.4])
    drawing = answer["panels"][0]["drawing"]
    assert drawing["frame_after_mm"] == pytest.approx(drawing["frame_before_mm"], abs=1e-6)
    assert set(drawing["frame_before_mm"].values()) == {60}
    after = answer["panels"][0]["after"]
    assert after["geometry_status"] != "rejected"
    assert _inventory(root) == before


def test_redistribution_keeps_each_opening_and_crop_never_thins_the_metal(tmp_path):
    root = _project(tmp_path)
    spread = prepare(root, {**US, "mode": "redistribute"})
    sizes = lambda g, w, h: sorted(round(p.area, 3) for p in (lambda d: d.geoms)(box(0, 0, w, h).difference(g)))  # noqa: E731
    assert sizes(spread["after"][0], 914.4, 1828.8) == sizes(spread["before"][0], 900, 1800)
    smaller = prepare(root, {"width_mm": 800, "height_mm": 1500, "mode": "crop"})
    drawing = smaller["panels"][0]["drawing"]
    assert drawing["scale"] == 1 and drawing["cut_openings"] > 0
    larger = prepare(root, {**US, "mode": "crop"})["panels"][0]["drawing"]
    assert larger["scale"] == pytest.approx(max(794.4 / 780, 1708.8 / 1680))


def test_a_fixed_zone_moves_whole_and_must_be_placed_when_it_leaves_the_format(tmp_path):
    root = _project(tmp_path)
    zone = {"panel": 1, "kind": "zone", "rect_mm": [300, 1500, 200, 250], "x": "center", "y": "bottom", "position_mm": None}
    locks = [*_locks(_preview(root)), zone]
    ready = prepare(root, {**US, "mode": "redistribute", "locks": locks})
    content = ready["before"][0].intersection(box(300, 1500, 500, 1750))
    moved = ready["after"][0].intersection(box(307.2, 1528.8, 507.2, 1778.8))
    assert affinity.translate(content, 7.2, 28.8).symmetric_difference(moved).area < 1e-6

    # Tied to the left of a much narrower panel, the zone no longer fits.
    narrow = {"width_mm": 450, "height_mm": 1800, "mode": "crop", "locks": [*locks[:-1], {**zone, "x": "left"}]}
    refused = _preview(root, **narrow)
    assert not refused["applicable"] and refused["panels"][0]["after"] is None and refused["panels"][0]["after_svg"] is None
    assert [row["problem"] for row in refused["locks"] if row["kind"] == "zone"] == ["outside"]
    version = projects.load(root)[1]["updated_utc"]
    copy = {"operation": "duplicate_project", "path": str(root), "expected_updated_utc": version, "adaptation": narrow}
    with pytest.raises(InputError, match="repositionnez"):
        dispatch(copy)
    placed = {**narrow, "locks": [*locks[:-1], {**zone, "position_mm": [125, 1500]}]}
    assert _preview(root, **placed)["applicable"]


def test_two_fixed_elements_never_cover_each_other(tmp_path):
    root = _project(tmp_path)
    locks = _locks(_preview(root))
    locks[1]["position_mm"] = locks[0]["rect_mm"][:2]
    answer = _preview(root, locks=locks)
    assert not answer["applicable"] and "overlap" in [row["problem"] for row in answer["locks"]]


def test_the_copy_holds_the_adapted_drawing_and_leaves_the_original_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = _project(tmp_path, panels=2)
    before = _inventory(root)
    adaptation = {**US, "mode": "redistribute"}
    expected = prepare(root, adaptation)
    version = projects.load(root)[1]["updated_utc"]
    copy = dispatch({"operation": "duplicate_project", "path": str(root), "expected_updated_utc": version,
                     "name": "Écran 36 × 72", "adaptation": adaptation})
    assert _inventory(root) == before
    project = copy["project"]
    assert (project["name"], project["dirty"]) == ("Écran 36 × 72", False)
    assert (project["settings"]["panel_width_mm"], project["settings"]["gap_mm"]) == (914.4, 40)
    assert project["variant_origin"]["name"] == projects.load(root)[1]["name"]
    assert project["format_adaptation"]["before_mm"] == [900, 1800]
    # The drawing read back from the copy is the one shown before the choice.
    _, folder, _ = projects.active(*projects.load(copy["path"]))
    for index, shown in enumerate(expected["after"], 1):
        read = wkt.loads((folder / f"panel-{index:02d}.wkt").read_text())
        assert read.symmetric_difference(shown).area < 1


def test_reserved_metal_of_the_brief_follows_its_edge(tmp_path):
    root = _project(tmp_path, geometry=box(0, 0, 900, 1800).difference(box(200, 200, 700, 1500)))
    spec = {"width_mm": 900, "height_mm": 1800, "thickness_mm": 3, "process": "laser", "material": "Corten",
            "supplier": "Atelier", "border_mm": 30, "bridge_mm": 8, "hole_mm": 3, "tolerance_mm": 0.15,
            "protected_zones": [[100, 1550, 700, 200]]}
    (root / "cutting-brief.json").write_text(json.dumps(
        {"schema_version": 1, "kind": "CuttingBrief", "prompt": "Écran", "spec": spec, "source_sha256": "0" * 64}))
    projects.analyze_project(root)
    answer = _preview(root)
    reserve = next(row for row in answer["locks"] if row["kind"] == "reserve")
    assert reserve["new_rect_mm"] == pytest.approx([107.2, 1578.8, 700, 200])
    with pytest.raises(InputError, match="réserve"):
        _preview(root, locks=[row for row in _locks(answer) if row["kind"] != "reserve"])
    ready = prepare(root, {**US, "mode": "redistribute"})
    assert ready["brief"]["spec"]["protected_zones"] == [reserve["new_rect_mm"]]
    assert ready["after"][0].covers(box(107.3, 1578.9, 807.1, 1778.7))


def test_a_drawing_of_round_holes_has_no_fixing_of_its_own():
    field = [Point(x, y).buffer(8) for x in range(50, 851, 50) for y in range(50, 1751, 50)]
    assert fixing_holes(field) == []
    # Nor has a gradient, whose dots shrink around larger ones.
    large = [Point(x, 900).buffer(25) for x in range(200, 701, 100)]
    assert fixing_holes([*field, *large]) == []


@pytest.mark.parametrize("bad", [
    {"width_mm": 900, "height_mm": 1800}, {"width_mm": 10}, {"mode": "stretch"}, {"other": 1},
    {"locks": [{"panel": 3, "kind": "zone", "rect_mm": [0, 0, 10, 10], "x": "left", "y": "top", "position_mm": None}]},
    {"locks": [{"panel": 1, "kind": "zone", "rect_mm": [890, 0, 20, 10], "x": "left", "y": "top", "position_mm": None}]},
])
def test_unreadable_requests_are_refused(tmp_path, bad):
    with pytest.raises(InputError):
        _preview(_project(tmp_path), **bad)


def test_a_format_the_drawing_does_not_fit_says_what_to_do(tmp_path):
    tall = box(0, 0, 900, 1800).difference(unary_union([box(x, 60, x + 60, 1740) for x in range(60, 781, 120)]))
    root = _project(tmp_path, tall)
    with pytest.raises(InputError) as refused:
        _preview(root, width_mm=900, height_mm=1700)
    assert refused.value.code == "format_opening_too_large"
    assert _preview(root, width_mm=900, height_mm=1700, mode="crop")["panels"]
    with pytest.raises(InputError) as refused:
        _preview(root, width_mm=100, height_mm=1700, mode="crop")
    assert refused.value.code == "format_no_room"
    with pytest.raises(InputError) as refused:
        check_contours(box(0, 0, 100, 100).difference(unary_union([box(20, 20, 50, 50), box(50, 50, 80, 80)])))
    assert refused.value.code == "format_contact"


def _opened_figures(root, adaptation):
    """The verdict and the findings of the copy, as the application shows them once it is open."""
    version = projects.load(root)[1]["updated_utc"]
    copy = dispatch({"operation": "duplicate_project", "path": str(root), "expected_updated_utc": version,
                     "name": "Copie", "adaptation": adaptation})
    return [(panel["verdict"]["status"], panel["verdict"]["label"], sorted(f["code"] for f in panel["findings"]))
            for panel in copy["panels"]]


def _shown_figures(root, adaptation):
    return [(row["after"]["verdict"]["status"], row["after"]["verdict"]["label"],
             sorted(f["code"] for f in row["after"]["findings"])) for row in _preview_of(root, adaptation)["panels"]]


def _preview_of(root, adaptation):
    return dispatch({"operation": "preview_format", "path": str(root), "adaptation": adaptation})


@pytest.mark.parametrize("adaptation", [
    {**US, "mode": "redistribute"},
    {"width_mm": 1400, "height_mm": 1800, "mode": "redistribute"},
    {"series": {"layout": "panorama", "panels": 2, "source_panel": 1, "post_width_mm": 60, "play_mm": 5,
                "reading": "left_to_right", "anchor": "center"}},
])
def test_the_preview_gives_the_verdict_the_copy_opens_with(tmp_path, monkeypatch, adaptation):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = _project(tmp_path)
    assert _shown_figures(root, adaptation) == _opened_figures(root, adaptation)


def test_a_wider_plate_that_bends_in_the_wind_is_told_before_the_copy(tmp_path):
    """The cut alone stays possible: only the overall verdict knows about the wind."""
    [row] = _preview_of(_project(tmp_path), {"width_mm": 1400, "height_mm": 1800, "mode": "redistribute"})["panels"]
    assert row["before"]["verdict"]["status"] != "blocked" and row["after"]["geometry_status"] != "rejected"
    assert row["after"]["verdict"]["status"] == "blocked"
    assert "WIND_YIELD" in [f["code"] for f in row["after"]["findings"] if f["blocking"]]
