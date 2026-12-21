"""Roadmap A5: replay backup and restore after five reinforcement searches."""
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box

from oxypanel import project_backup, projects, reinforcement_search as rs


def _tongue():
    opening = Polygon([(30, 30), (80, 30), (80, 200), (120, 200), (120, 30), (170, 30), (170, 270), (30, 270)])
    return box(0, 0, 200, 300).difference(opening)


def _fake_factory(original):
    tip = (100.0, 200.0)

    def factory(case, work, solver):
        def solve(geometry, mesh_mm, label):
            xs = np.arange(1.0, 200.0, mesh_mm)
            ys = np.arange(1.0, 300.0, mesh_mm)
            grid = np.array(np.meshgrid(xs, ys)).reshape(2, -1).T
            nodes = grid[shapely.contains_xy(geometry, grid[:, 0], grid[:, 1])]
            near = geometry.difference(original).intersection(Point(tip).buffer(70)).area
            scale = 0.4 / (1 + near / 300.0)
            distance = np.hypot(nodes[:, 0] - tip[0], nodes[:, 1] - tip[1])
            uz = -scale * np.exp(-((distance / 80.0) ** 2))
            return {
                "max_displacement_mm": float(np.abs(uz).max()),
                "nodes": nodes,
                "uz": uz,
                "summary": {"label": label, "mesh_mm": mesh_mm},
            }

        return solve

    return factory


def _dir_bytes(path: Path) -> int:
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def test_backup_and_restore_after_five_searches_preserves_pieces_proposals_and_reports(tmp_path):
    svg = tmp_path / "tongue.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<path fill-rule="evenodd" d="M0 0H200V300H0Z M30 30H80V200H120V30H170V270H30Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / "project"
    projects.new_project(
        root,
        svg,
        {"panel_width_mm": 200, "panel_height_mm": 300, "thickness_mm": 3, "ligament_alert_mm": 10, "hole_alert_mm": 3},
    )
    before_snap = projects.analyze_project(root)
    base_geom = _tongue()
    proposal_ids = []
    for _ in range(5):
        proposal = rs.search_project(
            root,
            1,
            max_rounds=1,
            candidates_per_round=2,
            screen_mesh_mm=15.0,
            verify_mesh_mm=10.0,
            solver_factory=_fake_factory(base_geom),
        )
        proposal_ids.append(proposal["id"])

    assert len(set(proposal_ids)) == 5
    before_bytes = _dir_bytes(root)
    archive = tmp_path / "backup.acier.zip"
    backup_info = project_backup.backup_project(root, archive)
    assert backup_info["files"] > 0

    restored_root = tmp_path / "restored"
    project_backup.restore_project(archive, restored_root)
    after_snap = projects.snapshot(restored_root)
    after_bytes = _dir_bytes(restored_root)

    # Pieces, active revision and reports match the original project.
    assert after_snap["project"]["active_revision"] == before_snap["project"]["active_revision"]
    assert len(after_snap["panels"]) == len(before_snap["panels"])
    rev_dir = next(
        r["directory"] for r in before_snap["project"]["revisions"] if r["id"] == before_snap["project"]["active_revision"]
    )
    assert (restored_root / rev_dir / "panel-01.wkt").read_text() == (root / rev_dir / "panel-01.wkt").read_text()
    assert (restored_root / rev_dir / "report.json").read_text() == (root / rev_dir / "report.json").read_text()

    # All five proposals survive backup/restore intact.
    for pid in proposal_ids:
        assert (restored_root / "proposals" / pid / "proposal.json").read_text() == (
            root / "proposals" / pid / "proposal.json"
        ).read_text()
        assert (restored_root / "proposals" / pid / "geometry.wkt").read_text() == (
            root / "proposals" / pid / "geometry.wkt"
        ).read_text()

    assert after_bytes > 0
    assert before_bytes > 0
