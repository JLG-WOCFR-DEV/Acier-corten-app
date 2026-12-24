"""Roadmap E4: a drawing over two or three panels, with real posts and play, cut piece by piece."""

import pytest
from shapely import affinity, wkt
from shapely.geometry import LineString, box
from shapely.ops import unary_union
from test_format_adaptation import _project

from oxypanel import projects
from oxypanel.desktop_worker import dispatch
from oxypanel.format_adaptation import assembled, prepare
from oxypanel.model import InputError
from oxypanel.project_creation import _inventory


def _series(**change):
    return {"series": {"layout": "repeat", "panels": 3, "source_panel": 1, "post_width_mm": 60, "play_mm": 5,
                       "reading": "left_to_right", "anchor": "center", **change}}


def _diagonal():
    """A plate crossed by one oblique slot: its two ends sit at different heights."""
    slot = LineString([(100, 1500), (800, 400)]).buffer(30, cap_style="flat")
    return box(0, 0, 900, 1800).difference(slot)


@pytest.mark.parametrize("panels", [2, 3])
@pytest.mark.parametrize("post", [0, 60])
@pytest.mark.parametrize("layout", ["repeat", "mirror", "panorama"])
def test_every_piece_stands_alone_and_the_interval_counts_the_play(tmp_path, panels, post, layout):
    ready = prepare(_project(tmp_path), _series(layout=layout, panels=panels, post_width_mm=post))
    assert ready["target"].gap_mm == (70 if post else 5)
    assert ready["series"]["assembly_width_mm"] == panels * 900 + (panels - 1) * ready["target"].gap_mm
    assert [row["mark"] for row in ready["series"]["pieces"]] == ["P1", "P2", "P3"][:panels]
    for piece, row in zip(ready["after"], ready["panels"]):
        assert piece.geom_type == "Polygon"
        assert row["after"]["geometry_status"] != "rejected"
        # The margin is whole again on each piece, and its fixing holes are where they were.
        frame = box(0, 0, 900, 1800).difference(box(59.9, 59.9, 840.1, 1740.1))
        assert frame.intersection(ready["before"][0]).symmetric_difference(frame.intersection(piece)).area < 1e-6


def test_repeated_pieces_are_one_piece_to_cut_and_mirrored_ones_two(tmp_path):
    root = _project(tmp_path, _diagonal())
    same = lambda **change: [row["same_as"] for row in prepare(root, _series(**change))["series"]["pieces"]]  # noqa: E731
    assert same() == [None, "P1", "P1"]
    assert same(layout="mirror") == [None, None, "P1"]
    mirrored = prepare(root, _series(layout="mirror", panels=2))["after"]
    source = prepare(root, _series(panels=2))["before"][0]
    assert affinity.scale(mirrored[1], -1, 1, origin=(450, 900)).symmetric_difference(source).area < 1e-3
    # Read from the right, the unturned drawing is on the right.
    other = prepare(root, _series(layout="mirror", panels=2, reading="right_to_left"))["after"]
    assert other[1].symmetric_difference(source).area < 1e-3


@pytest.mark.parametrize("post", [0, 60, 200])
def test_a_panorama_goes_on_behind_the_post(tmp_path, post):
    """The oblique slot leaves a piece and enters the next where a ruler laid over the post would put it."""
    ready = prepare(_project(tmp_path, _diagonal()), _series(layout="panorama", panels=2, post_width_mm=post))
    whole = box(0, 0, ready["target"].width_mm, 1800).difference(assembled(ready))
    step = 900 + ready["target"].gap_mm

    def middle(x):
        cut = whole.intersection(LineString([(x, 0), (x, 1800)]))
        return (cut.bounds[1] + cut.bounds[3]) / 2

    slope = -1100 / 700
    frame = ready["panels"][0]["drawing"]["frame_before_mm"]
    out, back = 900 - frame["right"] - 1, step + frame["left"] + 1
    assert middle(back) - middle(out) == pytest.approx(slope * (back - out), abs=1)


@pytest.mark.parametrize("anchor", ["top", "center", "bottom"])
def test_metal_that_crossed_the_post_holds_to_the_margin_of_each_piece(tmp_path, anchor):
    # A tongue tied to the right of a wide opening: the post cuts it, the restored margins hold both ends.
    drawing = box(0, 0, 900, 1800).difference(box(100, 600, 800, 1200)).union(box(300, 850, 810, 950))
    ready = prepare(_project(tmp_path, drawing), _series(layout="panorama", panels=2, anchor=anchor))
    assert [piece.geom_type for piece in ready["after"]] == ["Polygon", "Polygon"]
    if anchor == "center":
        # The tongue reaches the inner margin of both pieces.
        assert ready["after"][0].covers(box(700, 890, 801, 910)) and ready["after"][1].covers(box(99, 890, 200, 910))


def test_the_mounted_preview_matches_the_files_read_back(tmp_path, monkeypatch):
    from oxypanel.dxf import read_dxf

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = _project(tmp_path, _diagonal())
    before = _inventory(root)
    adaptation = _series(layout="panorama")
    shown = prepare(root, adaptation)
    version = projects.load(root)[1]["updated_utc"]
    copy = dispatch({"operation": "duplicate_project", "path": str(root), "expected_updated_utc": version,
                     "name": "Panorama", "adaptation": adaptation})
    assert _inventory(root) == before
    settings = copy["project"]["settings"]
    assert (settings["panels"], settings["gap_mm"]) == (3, 70)
    assert copy["project"]["format_adaptation"]["series"]["post_width_mm"] == 60
    _, folder, _ = projects.active(*projects.load(copy["path"]))
    read = unary_union([affinity.translate(read_dxf(folder / f"panel-{i:02d}.dxf", 1800), (i - 1) * 970) for i in (1, 2, 3)])
    assert read.symmetric_difference(assembled(shown)).area < 3
    assert wkt.loads((folder / "panel-02.wkt").read_text()).geom_type == "Polygon"


def test_the_preview_shows_the_assembly(tmp_path):
    answer = dispatch({"operation": "preview_format", "path": str(_project(tmp_path)), "adaptation": _series(panels=2)})
    assert answer["applicable"] and len(answer["panels"]) == 2 and 'viewBox="0 0 1870' in answer["assembly_svg"]


@pytest.mark.parametrize("bad", [{"panels": 4}, {"panels": 1}, {"layout": "spiral"}, {"source_panel": 2},
                                 {"play_mm": -1}, {"post_width_mm": 900}, {"other": 1}])
def test_unreadable_series_are_refused(tmp_path, bad):
    with pytest.raises(InputError):
        prepare(_project(tmp_path), _series(**bad))


def test_a_solid_plate_has_nothing_to_lay_out(tmp_path):
    with pytest.raises(InputError, match="pas de dessin"):
        prepare(_project(tmp_path, box(0, 0, 900, 1800)), _series())
