"""Time fresh, reused, and modified self-weight calculations on both pilot drawings."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import monotonic

from oxypanel import projects, review_journal, worker_commands
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.view3d import project_view


def measure(source, root):
    projects.new_project(root, source, dict(panel_width_mm=400, panel_height_mm=400, thickness_mm=3))
    _, project = projects.load(root)
    mech = project["mechanical"]
    mech.update(support="simply_supported_perimeter", loads={"pressure_MPa": 0, "gravity_m_s2": [0, 0, -9.80665]})
    mech["mesh"]["size_mm"] = 8
    projects.configure(root, project["settings"], mech, project["raster"])
    projects.analyze_project(root)
    rows = {}
    for label in ("fresh", "cached", "changed_pose"):
        if label == "changed_pose":
            mech.update(support="clamped_bottom", loads={"pressure_MPa": 0, "gravity_m_s2": [0, -9.80665, 0]})
            projects.configure(root, project["settings"], mech, project["raster"])
        request = dict(
            operation="calculate",
            path=str(root),
            panel=1,
            interactive=True,
            solver="calculix",
            study=False,
            reuse=label != "fresh",
        )
        state = review_journal.inspect(root)["state_sha256"]
        start = monotonic()
        response = worker_commands.run(request, label, state, None)
        history = response["runs"][0]
        if history["execution_status"] != "completed":
            raise ValueError(history)
        ready = monotonic()
        view = project_view(root, 1, history["id"])
        dt = monotonic() - ready
        result = read_json(root / history["directory"] / "result/run.json")
        reused = bool(result.get("reused_run_sha256"))
        if reused != (label == "cached"):
            raise ValueError(f"Unexpected reuse for {label}")
        rows[label] = dict(
            action_seconds=ready - start,
            view_payload_seconds=dt,
            reused=reused,
            mesh_reused=bool(result.get("reused_mesh_sha256")),
            timings=result["timings"],
            peak_normal=view["peak_normal"],
            engine_sha256=result["engine_sha256"],
            solver_image=result["solver_execution"]["image_id"],
        )
    if rows["fresh"]["peak_normal"] != rows["cached"]["peak_normal"]:
        raise ValueError("Result changed on reuse")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repetitions", type=int, default=20)
    args = parser.parse_args()
    pilot = Path(__file__).resolve().parents[1] / "benchmarks/claustras-oxymax"
    files = sorted(pilot.glob("feuille-*.svg"))
    report = dict(
        started_utc=datetime.now(timezone.utc).isoformat(),
        platform=platform.platform(),
        solver="CalculiX",
        mesh_mm=8,
        repetitions=args.repetitions,
        svg_sha256={p.name: file_digest(p) for p in files},
        cases={p.name: [] for p in files},
    )
    if args.output.exists():
        previous = read_json(args.output)
        if any(previous[k] != report[k] for k in ("svg_sha256", "solver", "mesh_mm", "repetitions", "platform")):
            raise ValueError("La campagne existante utilise d’autres paramètres.")
        report = previous
    for index in range(args.repetitions):
        for source in files:
            if len(report["cases"][source.name]) > index:
                continue
            with TemporaryDirectory(prefix="claustra-timing-") as tmp:
                report["cases"][source.name].append(measure(source, Path(tmp) / "project"))
                write_json(args.output, report)
