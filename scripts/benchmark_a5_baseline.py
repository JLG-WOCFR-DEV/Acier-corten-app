#!/usr/bin/env python3
"""Reproducible A5 baseline (§14): import -> first finding -> repair proposal, and 5-search backup/restore."""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box

from oxypanel import finding_repair, project_backup, projects, reinforcement_search as rs


def _dir_bytes(path: Path) -> int:
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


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


def measure() -> dict:
    with tempfile.TemporaryDirectory(prefix="acier-a5-") as tmp:
        base = Path(tmp)

        # 1. Import -> analyze (first finding) -> repair_finding proposal.
        svg_neck = base / "neck.svg"
        svg_neck.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="200mm" viewBox="0 0 200 200">'
            '<path fill-rule="evenodd" d="M0 0H200V200H0Z '
            'M30 40H90V98H110V40H170V160H110V102H90V160H30Z"/></svg>',
            encoding="utf8",
        )
        p1 = base / "repair-bench"
        t0 = time.perf_counter()
        projects.new_project(p1, svg_neck, {"panel_width_mm": 200, "panel_height_mm": 200, "thickness_mm": 3})
        t_import = time.perf_counter()
        snap = projects.analyze_project(p1)
        t_analyze = time.perf_counter()
        findings = snap["panels"][0]["findings"]
        target_finding = next((f for f in findings if f["code"] in ("CUTOUT_NECK", "THIN_LIGAMENT")), findings[0])
        proposal = finding_repair.repair_project(
            p1, 1, target_finding["code"], position_mm=target_finding.get("position_mm")
        )
        t_repair = time.perf_counter()

        # 2. Five reinforcement searches (synthetic solver double) -> backup -> restore.
        svg_tongue = base / "tongue.svg"
        svg_tongue.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
            '<path fill-rule="evenodd" d="M0 0H200V300H0Z M30 30H80V200H120V30H170V270H30Z"/></svg>',
            encoding="utf8",
        )
        opening = Polygon([(30, 30), (80, 30), (80, 200), (120, 200), (120, 30), (170, 30), (170, 270), (30, 270)])
        base_geom = box(0, 0, 200, 300).difference(opening)
        p2 = base / "search-bench"
        projects.new_project(
            p2,
            svg_tongue,
            {"panel_width_mm": 200, "panel_height_mm": 300, "thickness_mm": 3, "ligament_alert_mm": 10, "hole_alert_mm": 3},
        )
        s_before = projects.analyze_project(p2)
        t_s0 = time.perf_counter()
        pids = [
            rs.search_project(
                p2,
                1,
                max_rounds=1,
                candidates_per_round=2,
                screen_mesh_mm=15.0,
                verify_mesh_mm=10.0,
                solver_factory=_fake_factory(base_geom),
            )["id"]
            for _ in range(5)
        ]
        t_s1 = time.perf_counter()
        bytes_before = _dir_bytes(p2)
        archive = base / "bench.acier.zip"
        binfo = project_backup.backup_project(p2, archive)
        restored = base / "restored"
        project_backup.restore_project(archive, restored)
        t_s2 = time.perf_counter()
        s_after = projects.snapshot(restored)
        bytes_after = _dir_bytes(restored)

        return {
            "schema_version": 1,
            "revision": _git_head(),
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "import_analyze_repair": {
                "scenario": "synthetic_200x200_neck",
                "import_ms": round((t_import - t0) * 1000, 1),
                "analyze_ms": round((t_analyze - t_import) * 1000, 1),
                "repair_ms": round((t_repair - t_analyze) * 1000, 1),
                "total_ms": round((t_repair - t0) * 1000, 1),
                "finding_code": target_finding["code"],
                "lifted": proposal["finding_repair"]["lifted"],
                "chosen": proposal["finding_repair"]["chosen"],
            },
            "five_searches_backup_restore": {
                "scenario": "synthetic_200x300_tongue_solver_double",
                "solver_real": False,
                "searches": len(pids),
                "search_total_ms": round((t_s1 - t_s0) * 1000, 1),
                "backup_restore_ms": round((t_s2 - t_s1) * 1000, 1),
                "project_bytes_before": bytes_before,
                "archive_bytes": archive.stat().st_size,
                "project_bytes_after": bytes_after,
                "backup_files": binfo["files"],
                "revision_preserved": s_after["project"]["active_revision"] == s_before["project"]["active_revision"],
                "proposals_preserved": all((restored / "proposals" / pid / "proposal.json").is_file() for pid in pids),
            },
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Write JSON report to this path.")
    args = parser.parse_args()
    result = measure()
    encoded = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf8")
    else:
        print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
