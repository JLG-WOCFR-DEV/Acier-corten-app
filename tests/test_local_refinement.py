from collections import Counter

import pytest
from shapely.geometry import LineString, box

from oxypanel.local_refinement import refine_disk
from oxypanel.model import InputError


def perforated_grid():
    geometry = box(0, 0, 4, 4).difference(box(1, 1, 2, 2))
    nodes = {str(1 + 5 * y + x): [x, y, 0] for x in range(5) for y in range(5)}
    cells = []
    for y in range(4):
        for x in range(4):
            if (x, y) == (1, 1):
                continue
            a = 1 + 5 * y + x
            cells.extend([[a, a + 1, a + 6], [a, a + 6, a + 5]])
    return geometry, dict(
        nodes=nodes,
        triangles=cells,
        coordinates="mechanical_y_up",
        groups=dict(
            bottom=[1, 2, 3, 4, 5],
            exterior=[int(k) for k, (x, y, _) in nodes.items() if x in (0, 4) or y in (0, 4)],
            cutouts=[7, 8, 12, 13],
        ),
    )


def test_nested_refinement_preserves_holes_supports_and_remote_elements():
    geometry, mesh = perforated_grid()
    remote = mesh["triangles"][-1]
    for _ in range(2):
        fine = refine_disk(mesh, geometry, (1, 1), 1.1, 1000)
        assert remote in fine["triangles"] and len(fine["nodes"]) > len(mesh["nodes"])
        assert all(fine["nodes"][tag] == pos for tag, pos in mesh["nodes"].items())
        groups = {name: set(tags) for name, tags in fine["groups"].items()}
        assert len(groups["bottom"]) > len(mesh["groups"]["bottom"])
        assert len(groups["cutouts"]) > len(mesh["groups"]["cutouts"])
        perimeter = Counter(
            tuple(sorted((a, b))) for cell in fine["triangles"] for a, b in zip(cell, cell[1:] + cell[:1], strict=True)
        )
        for (a, b), count in perimeter.items():
            edge = LineString([fine["nodes"][str(a)][:2], fine["nodes"][str(b)][:2]])
            if count == 1:
                assert geometry.boundary.covers(edge)
                group = "exterior" if geometry.exterior.covers(edge) else "cutouts"
                assert {a, b} <= groups[group]
                if edge.bounds[3] == 0:
                    assert {a, b} <= groups["bottom"]
            else:
                assert count == 2 and not geometry.boundary.covers(edge)
        assert fine["quality"]["mesh_area_mm2"] == pytest.approx(geometry.area)
        mesh = fine


def test_targeting_empty_space_and_exceeding_the_mesh_budget_are_refused():
    geometry, mesh = perforated_grid()
    with pytest.raises(InputError, match="aucun élément"):
        refine_disk(mesh, geometry, (1.5, 1.5), 0.1, 1000)
    with pytest.raises(InputError, match="Limite de triangles"):
        refine_disk(mesh, geometry, (1, 1), 1, 30)
