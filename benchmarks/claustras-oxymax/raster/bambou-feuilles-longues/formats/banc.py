"""Rejouer les deux formats en poids propre avec le worker et CalculiX."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

from shapely import affinity
from oxypanel.conformance import default_spec
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.stability import study
from oxypanel.svg import read_svg, write_svg

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "cannes-pleines"
FORMATS = {"europe": (900, 1800), "usa": (914.4, 1828.8)}
MESH_LEVELS = {"grossier": (16, 8), "fin": (10, 5)}


def cutting(source, spec):
    report = check_svg(source.read_text(), spec)
    metrics = report["metrics"]
    flatness = metrics["flatness"]
    return {
        "spec": spec,
        "status": report["geometry_status"],
        "findings": dict(Counter(f["code"] for f in report["findings"])),
        "details": report["findings"],
        "metal_components": metrics["metal_components"],
        "holes": metrics["holes"],
        "open_percent": metrics["open_area_percent"],
        "mass_kg": metrics["mass_kg"],
        "cut_length_m": metrics["cut_length_mm"] / 1000,
        "local_cut_density_m_per_m2": flatness["max_local_cut_density_m_per_m2"],
        "density_limit_m_per_m2": flatness["cut_density_limit_m_per_m2"],
    }


def run_format(name, root, square, baseline):
    width, height = FORMATS[name]
    directory = root / name
    directory.mkdir()
    source = directory / "bambou.svg"
    shape = affinity.scale(square, xfact=width / 400, yfact=height / 400, origin=(0, 0))
    write_svg(source, shape, width, height)
    spec = dict(default_spec(), width_mm=width, height_mm=height, bridge_mm=3)
    result = {"source_sha256": file_digest(source), "cutting": cutting(source, spec), "linear": {}}
    print(name, "découpe", result["cutting"]["findings"], flush=True)

    factor = width / 900
    for level, (mesh, local) in MESH_LEVELS.items():
        case = dict(baseline, name=f"Bambou {name} — {level}", source=source.name,
                    source_sha256=file_digest(source), width_mm=width, height_mm=height)
        case["mesh"] = dict(case["mesh"], size_mm=mesh * factor, local_size_mm=local * factor,
                            refine_distance_mm=20 * factor)
        case_path = directory / f"cas-{level}.json"
        write_json(case_path, case)
        run = run_case(case_path, "calculix", directory / level)
        result["linear"][level] = {k: run[k] for k in
                                    ("execution_status", "numerical_status", "timings", "mesh",
                                     "dxf_roundtrip", "results", "solver_execution", "engine_sha256",
                                     "case", "reason", "failure_diagnostic") if k in run}
        print(name, level, run["execution_status"], run.get("results", {}).get("min_uz_mm"),
              run.get("reason", ""), flush=True)
        write_json(directory / "resume.json", result)
    return result


def main():
    root = Path(sys.argv[1]).resolve()
    root.mkdir(parents=True, exist_ok=False)
    baseline = json.loads((BASE / "cas-3.json").read_text())
    source = BASE / baseline["source"]
    assert file_digest(source) == baseline["source_sha256"]
    square = read_svg(source, 400, 400, 0.15)
    with ThreadPoolExecutor(max_workers=2) as executor:
        jobs = {name: executor.submit(run_format, name, root, square, baseline) for name in FORMATS}
        result = {name: job.result() for name, job in jobs.items()}
        jobs = {name: executor.submit(study, root / name / "grossier",
                                      root / name / "non-lineaire", 0.4)
                for name in FORMATS if result[name]["linear"]["grossier"]["execution_status"] == "completed"
                and result[name]["linear"]["grossier"]["numerical_status"] == "satisfactory"}
        for name, job in jobs.items():
            nonlinear = job.result()
            result[name]["nonlinear_coarse"] = nonlinear
            print(name, "non linéaire", nonlinear["numerical_status"], nonlinear.get("phases"), flush=True)
    write_json(root / "comparaison.json", {
        "square_source_sha256": file_digest(source),
        "mapping": "Étirement affine de la même silhouette carrée sur un format portrait, puis mise à l’échelle uniforme entre les formats.",
        "formats": result,
    })


if __name__ == "__main__":
    main()
