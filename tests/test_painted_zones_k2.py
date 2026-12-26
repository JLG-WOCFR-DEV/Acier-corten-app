"""Roadmap K2: painted polygon zones under the single `check_preserved` rule.

Acceptance criteria:
- A painted polygon and its equivalent rectangle(s) produce the exact same refusals and acceptances.
- A concave painted contour frees adjacent repair regions that a bounding rectangle would block.
- Persisted proposals with painted zones survive re-reading from disk with identical refusals.
- Legacy rectangle projects remain 100% readable and valid.
- Malformed, self-intersecting, collinear, out-of-bounds or oversized polygons fail closed.
"""

import json
import pytest
from shapely.geometry import Polygon, box

from oxypanel import corrections, desktop_worker, projects, recipe
from oxypanel.model import InputError


def _panel_project(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200">'
        '<path fill-rule="evenodd" d="M0 0H100V200H0Z M40 50H60V150H40Z"/>'
        "</svg>"
    )
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    return root


def _rect_as_polygon(rect):
    x, y, w, h = rect
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def test_painted_polygon_matches_equivalent_rectangle_refusals(tmp_path):
    root = _panel_project(tmp_path)
    rect = [45, 95, 10, 10]
    poly = _rect_as_polygon(rect)
    far_rect = [5, 5, 10, 10]
    far_poly = _rect_as_polygon(far_rect)

    bridge_params = {"start": [35, 100], "end": [65, 100], "width_mm": 8}
    for zones in ([rect], [poly]):
        with pytest.raises(InputError, match="zone de dessin protégée"):
            corrections.propose(root, 1, "bridge", bridge_params, preserved_zones=zones)
        with pytest.raises(InputError, match="zone de dessin protégée"):
            corrections.propose(root, 1, "remove_hole", {"center": [50, 100]}, preserved_zones=zones)

    thicken_rect = [35, 95, 10, 10]
    thicken_poly = _rect_as_polygon(thicken_rect)
    for zones in ([thicken_rect], [thicken_poly]):
        with pytest.raises(InputError, match="zone de dessin protégée"):
            corrections.propose(
                root,
                1,
                "thicken",
                {"center": [40, 100], "radius_mm": 15, "amount_mm": 2},
                preserved_zones=zones,
            )

    # Outer-edge touch allowed identically for rect and polygon.
    edge_rect = [45, 104, 10, 16]
    edge_poly = _rect_as_polygon(edge_rect)
    p_rect = corrections.preview(root, 1, "bridge", bridge_params, preserved_zones=[edge_rect])
    p_poly = corrections.preview(root, 1, "bridge", bridge_params, preserved_zones=[edge_poly])
    assert p_rect["preserved_zones"] == [edge_rect]
    assert p_poly["preserved_zones"] == [edge_poly]
    assert p_rect["difference_area_mm2"] == pytest.approx(p_poly["difference_area_mm2"])

    # Far zone allowed identically for rect and polygon.
    ok_rect = corrections.preview(root, 1, "bridge", bridge_params, preserved_zones=[far_rect])
    ok_poly = corrections.preview(root, 1, "bridge", bridge_params, preserved_zones=[far_poly])
    assert ok_rect["added_metal_mm2"] == pytest.approx(ok_poly["added_metal_mm2"])


def test_concave_painted_l_zone_matches_two_rectangles_and_frees_notch(tmp_path):
    """Core K2 benefit: a painted L-contour protects the same region as 2 rectangles,
    freeing the inner notch that a single bounding rectangle would have blocked."""
    root = _panel_project(tmp_path)
    # L-shape covering x in [30, 60], y in [70, 82] U x in [30, 42], y in [82, 120].
    l_rects = [[30, 70, 30, 12], [30, 82, 12, 38]]
    l_poly = [[30, 70], [60, 70], [60, 82], [42, 82], [42, 120], [30, 120]]
    bbox_rect = [30, 70, 30, 50]

    # Bridge across the top bar of the L (y = 76): refused by L-polygon, 2-rects AND bounding box.
    top_bridge = {"start": [35, 76], "end": [65, 76], "width_mm": 6}
    for zones in (l_rects, [l_poly], [bbox_rect]):
        with pytest.raises(InputError, match="zone de dessin protégée"):
            corrections.preview(root, 1, "bridge", top_bridge, preserved_zones=zones)

    # Bridge inside the notch (x in [45, 65], y = 100) only touches metal at x = 60, outside L-shape!
    notch_thicken = {"center": [60, 100], "radius_mm": 12, "amount_mm": 2}
    # Bounding box [30, 70, 30, 50] bites into x in [48..60] at y=100 -> refuses!
    with pytest.raises(InputError, match="zone de dessin protégée"):
        corrections.preview(root, 1, "thicken", notch_thicken, preserved_zones=[bbox_rect])
    # Both L-polygon and its 2 equivalent rectangles allow the repair cleanly!
    res_rects = corrections.preview(root, 1, "thicken", notch_thicken, preserved_zones=l_rects)
    res_poly = corrections.preview(root, 1, "thicken", notch_thicken, preserved_zones=[l_poly])
    assert res_poly["preserved_zones"] == [l_poly]
    assert res_poly["added_metal_mm2"] == pytest.approx(res_rects["added_metal_mm2"])


def test_painted_zone_persists_in_proposal_and_enforces_apply_undo_recipe(tmp_path):
    root = _panel_project(tmp_path)
    far_poly = [[5, 5], [20, 5], [15, 20], [5, 18]]
    blocking_poly = [[44, 94], [56, 94], [56, 106], [44, 106]]
    bridge_params = {"start": [35, 100], "end": [65, 100], "width_mm": 8}

    # Propose with a far painted zone -> persisted verbatim in proposal.json.
    prop = corrections.propose(root, 1, "bridge", bridge_params, preserved_zones=[far_poly])
    proposal_file = root / "proposals" / prop["id"] / "proposal.json"
    reread = json.loads(proposal_file.read_text())
    assert reread["preserved_zones"] == [far_poly]

    # Re-reading project + applying with a blocking painted zone -> refused.
    with pytest.raises(InputError, match="zone de dessin protégée"):
        corrections.apply(root, prop["id"], preserved_zones=[blocking_poly])

    # Applying with the persisted far painted zone -> succeeds.
    applied = corrections.apply(root, prop["id"], preserved_zones=reread["preserved_zones"])
    assert applied["panels"][0]["metrics"]["holes"] == 2

    # Undo / redo guarded by painted zone identically to rectangle.
    with pytest.raises(InputError, match="zone protégée"):
        corrections.history(root, -1, panel=1, preserved_zones=[blocking_poly])
    undone = corrections.history(root, -1, panel=1, preserved_zones=[far_poly])
    assert undone["panels"][0]["metrics"]["holes"] == 1

    # Recipe apply via worker dispatch guarded by painted zone.
    recipe.adopt(root)
    recipe.add_step(root, "bridge", 1, bridge_params)
    with pytest.raises(InputError, match="zone de dessin protégée"):
        desktop_worker.dispatch(
            {"operation": "apply_recipe", "path": str(root), "panel": 1, "preserved_zones": [blocking_poly]}
        )
    ok_recipe = desktop_worker.dispatch(
        {"operation": "apply_recipe", "path": str(root), "panel": 1, "preserved_zones": [far_poly]}
    )
    assert ok_recipe["panels"][0]["metrics"]["holes"] == 2


def test_painted_zone_conflict_with_brief_reserve_and_legacy_rect_coexistence(tmp_path):
    root = _panel_project(tmp_path)
    (root / "cutting-brief.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "kind": "CuttingBrief",
                "prompt": "Panneau test avec réserve rectangulaire héritée",
                "spec": {
                    "width_mm": 100,
                    "height_mm": 200,
                    "thickness_mm": 3,
                    "bridge_mm": 3,
                    "hole_mm": 3,
                    "border_mm": 10,
                    "tolerance_mm": 0.5,
                    "process": "laser",
                    "material": "corten",
                    "supplier": "oxymax",
                    "protected_zones": [[40, 50, 20, 20]],
                },
            }
        )
    )
    bridge_params = {"start": [35, 100], "end": [65, 100], "width_mm": 8}
    # Painted triangle overlapping the void inside the brief's reserved rectangle -> refused.
    conflicting_tri = [[42, 52], [58, 52], [50, 68]]
    with pytest.raises(InputError, match="Conflit entre"):
        corrections.preview(root, 1, "bridge", bridge_params, preserved_zones=[conflicting_tri])

    # Mixed legacy rectangle + painted polygon away from conflict and bridge -> succeeds.
    mixed = [[5, 5, 10, 10], [[5, 25], [20, 25], [12, 38]]]
    ok = corrections.preview(root, 1, "bridge", bridge_params, preserved_zones=mixed)
    assert ok["preserved_zones"] == mixed


def test_painted_zone_fail_closed_validation(tmp_path):
    root = _panel_project(tmp_path)
    params = {"start": [35, 100], "end": [65, 100], "width_mm": 8}
    # < 3 vertices
    with pytest.raises(InputError, match="entre 3 et 64"):
        corrections.preview(root, 1, "bridge", params, preserved_zones=[[[5, 5], [10, 5]]])
    # > 64 vertices
    many = [[10 + 4 * (i % 2), 10 + i * 0.5] for i in range(65)]
    with pytest.raises(InputError, match="entre 3 et 64"):
        corrections.preview(root, 1, "bridge", params, preserved_zones=[many])
    # Self-intersecting bowtie polygon
    bowtie = [[5, 5], [20, 20], [20, 5], [5, 20]]
    assert not Polygon(bowtie).is_valid
    with pytest.raises(InputError, match="invalide, croisé"):
        corrections.preview(root, 1, "bridge", params, preserved_zones=[bowtie])
    # Collinear zero-area polygon
    collinear = [[5, 5], [10, 5], [20, 5]]
    with pytest.raises(InputError, match="surface nulle"):
        corrections.preview(root, 1, "bridge", params, preserved_zones=[collinear])
    # Out-of-bounds vertex
    oob = [[5, 5], [120, 5], [10, 15]]
    with pytest.raises(InputError):
        corrections.preview(root, 1, "bridge", params, preserved_zones=[oob])
    # Boolean coordinate rejected
    with pytest.raises(InputError):
        corrections.preview(root, 1, "bridge", params, preserved_zones=[[[True, 5], [10, 5], [10, 15]]])
    # > 16 mixed zones
    seventeen = [[[2, i * 2], [10, i * 2], [6, i * 2 + 1.5]] for i in range(17)]
    with pytest.raises(InputError, match="16"):
        corrections.preview(root, 1, "bridge", params, preserved_zones=seventeen)


def test_check_preserved_direct_polygon_catches_submicron_slit():
    before = box(0, 0, 100, 100)
    poly = Polygon([[40, 40], [60, 40], [60, 60], [40, 60]])
    slit = box(50, 45, 50 + 1e-8, 50)
    with pytest.raises(InputError, match="zone de dessin protégée"):
        corrections.check_preserved(before, before.difference(slit), poly, "bridge")
