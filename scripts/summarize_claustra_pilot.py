"""Archive verified pilot displacements, modal comparisons and elastic cycles."""

import argparse
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.mechanical_study import sample_fields
from oxypanel.stability import _modal_field, _vectors


def read_study(folder):
    report = read_json(folder / "study.json")
    for name, expected in report["artifacts_sha256"].items():
        if file_digest(folder / name) != expected:
            raise ValueError(f"Artefact de l'étude modifié : {name}")
    return {"study_sha256": file_digest(folder / "study.json"), **report}


def mode_sample(root, piece):
    run = root / f"feuille-{piece}-upright"
    study_dir = root / f"modes-{piece}"
    report = read_study(study_dir)
    mesh = read_json(run / read_json(run / "run.json")["artifacts"]["mesh"])
    if report["source_run_sha256"] != file_digest(run / "run.json"):
        raise ValueError("Mauvaise référence de calcul pour les modes.")
    data, _ = _modal_field(study_dir / "flambement", report["factors"])
    ids = list(map(int, mesh["nodes"]))
    xy = np.array([mesh["nodes"][str(i)][:2] for i in ids])
    z = np.array([data[i] for i in ids])
    # Tributary areas on the coarse mesh prevent preferential weighting of the refined neck.
    index = {tag: k for k, tag in enumerate(ids)}
    t = np.array([[index[tag] for tag in tri] for tri in mesh["triangles"]])
    a, b = xy[t[:, 1]] - xy[t[:, 0]], xy[t[:, 2]] - xy[t[:, 0]]
    areas = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
    weights = np.bincount(t.ravel(), weights=np.repeat(areas / 3, 3), minlength=len(ids))
    return report, xy, z, weights


def archive(levels, cycles):
    refinement = {"created_utc": datetime.now(timezone.utc).isoformat(), "levels": [], "first_modes": {}}
    for root in levels:
        data = read_json(root / "summary.json")
        data.setdefault("working_tree", "not_recorded_by_runner")
        for row in data["results"]:
            run = root / f"{Path(row['piece']).stem}-{row['pose']}"
            if row["manifest_sha256"] != file_digest(run / "manifest.json") or row["run_sha256"] != file_digest(
                run / "run.json"
            ):
                raise ValueError("Manifeste de calcul modifié.")
            record = read_json(run / "run.json")
            row.update(engine_sha256=record["engine_sha256"], solver_image=record["solver_execution"]["image_id"])
        refinement["levels"].append(data)
    for name in ("fin", "renforce"):
        a, xy, u, w = mode_sample(levels[0], name)
        b, fine_xy, fine_u, _ = mode_sample(levels[1], name)
        distances, indices = cKDTree(fine_xy).query(xy)
        v = fine_u[indices]
        mac = np.dot(w * u, v) ** 2 / (np.dot(w * u, u) * np.dot(w * v, v))
        refinement["first_modes"][name] = {
            "modal_assurance_criterion": float(mac),
            "matching": "nearest fine node at each coarse node, tributary area weights, normal component",
            "max_pair_distance_mm": float(distances.max()),
            "levels": [a, b],
        }
    checks = {}
    for name in (
        "v2-fin",
        "v2-renforce",
        "v2-reference",
        "mode-fin-0.4",
        "mode-fin--0.4",
        "mode-renforce-0.4",
        "mode-renforce--0.4",
        "horizontal-fin",
        "horizontal-renforce",
    ):
        folder = cycles / name
        report = read_study(folder)
        if "reference" not in name:
            piece = "renforce" if "renforce" in name else "fin"
            source = cycles / f"feuille-{piece}-{'couchee' if 'horizontal' in name else 'dressee'}"
            run = read_json(source / "run.json")
            mesh_file = source / run["artifacts"]["mesh"]
            if (
                file_digest(mesh_file) != report["source_mesh_sha256"]
                or file_digest(source / "run.json") != report["source_run_sha256"]
            ):
                raise ValueError("Maillage du cycle incompatible.")
            mesh = read_json(mesh_file)
            nodes = read_json(folder / "flambement/calculix-nodes.json")
            vectors = _vectors(
                (folder / "decharge/calculix/panel.dat").read_text(), "displacements", "ALLN", set(map(int, nodes))
            )
            for stamp, label in [(1.0, "loaded"), (2.0, "unloaded")]:
                if stamp in vectors:
                    report["phases"][label]["pilot_points"] = sample_fields(
                        mesh,
                        {"nodes_mm": nodes, "displacements_mm": vectors[stamp]},
                        [[35, 200], [150, 200], [260, 200], [10, 200], [390, 200], [200, 10], [200, 390]],
                    )
        checks[name] = report
    return refinement, checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("coarse", "fine", "cycles", "destination"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    refinement, checks = archive([args.coarse, args.fine], args.cycles)
    write_json(args.destination / "raffinement.json", refinement)
    write_json(args.destination / "stabilite.json", checks)
