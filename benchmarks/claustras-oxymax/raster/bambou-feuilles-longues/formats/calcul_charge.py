"""Compare the nonlinear loaded state without running a release cycle."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
import math
from pathlib import Path
import sys

from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import file_digest, read_json, write_json, Resources
from oxypanel.solver_runner import execute
from oxypanel.stability import _vectors

root = Path(sys.argv[1]).resolve()


def loaded(name):
    folder = root / name
    case = read_json(folder / "cas-grossier.json")
    factor = case["width_mm"] / 900
    case["mesh"].update(size_mm=32 * factor, local_size_mm=16 * factor)
    case_path = folder / "cas-maille-large.json"
    write_json(case_path, case)
    linear_folder = folder / "maille-large"
    run = run_case(case_path, "calculix", linear_folder)
    if run["execution_status"] != "completed" or run["numerical_status"] != "satisfactory":
        print(name,run.get("reason"),flush=True)
        return

    solver_deck = (linear_folder / "decks/panel.inp").read_text()
    model, static = solver_deck.split("*STEP\n*STATIC\n")
    forces = static.split("*NODE PRINT", 1)[0]
    header, rest = model.split("*NODE,NSET=ALLN\n")
    nodes, elements = rest.split("*ELEMENT", 1)
    w, h = case["width_mm"], case["height_mm"]
    coordinates = []
    for row in nodes.splitlines():
        tag, x, y, z = row.split(",")
        bow = math.sin(math.pi * float(x) / w) * math.sin(math.pi * float(y) / h)
        coordinates.append(f"{tag},{x},{y},{float(z) + 0.4 * bow:.14g}")
    model = header + "*NODE,NSET=ALLN\n" + "\n".join(coordinates) + "\n*ELEMENT" + elements
    directory = folder / "non-lineaire-charge"
    directory.mkdir()
    output = "*NODE PRINT,NSET=ALLN,FREQUENCY=999999\nU\n*NODE PRINT,NSET=FIXED,FREQUENCY=999999\nRF\n*END STEP\n"
    deck = directory / "panel.inp"
    deck.write_text(model + "*STEP,NLGEOM,INC=200\n*STATIC\n0.1,1.,0.00001,0.2\n" + forces + output)
    result = execute(directory, "calculix", Resources(cpus=4, memory_mb=5000, timeout_seconds=600),
                     solver_threads=2)
    summary = {
        "execution_status": result["execution_status"], "solver_image_id": result.get("image_id"),
        "input_sha256": file_digest(deck), "reason": result.get("reason"), "mesh": run["mesh"],
        "imperfection_mm": 0.4, "numerical_status": "indeterminate",
    }
    if result["execution_status"] == "completed":
        text = (directory / "calculix/panel.dat").read_text()
        loads = read_json(linear_folder / "decks/loads.json")
        nodes = {int(k): v for k, v in read_json(linear_folder / "decks/calculix-nodes.json").items()}
        constraints = {int(k) for k in loads["calculix_constraints"]}
        before = run["results"]["applied_force_N"]
        displacements = _vectors(text, "displacements", "ALLN", set(nodes))
        reactions = _vectors(text, "forces", "FIXED", constraints)
        if set(displacements) == {1.0} and set(reactions) == {1.0}:
            peak = max(displacements[1.0], key=lambda node: abs(displacements[1.0][node][2]))
            residual = [sum(r[i] for r in reactions[1.0].values())
                        + before[i] - sum(loads["calculix"].get(str(n), [0, 0, 0])[i] for n in constraints)
                        for i in range(3)]
            summary["phases"] = {"loaded": {
                "force_residual_N": residual,
                "peak_normal_mm": displacements[1.0][peak][2],
                "peak_normal_position_mm": nodes[peak],
            }}
            if math.hypot(*residual) <= math.hypot(*before) * 0.005:
                summary["numerical_status"] = "force_balance_checked"
    write_json(directory / "resume.json", summary)
    print(name,summary["numerical_status"],summary.get("phases"),flush=True)


with ThreadPoolExecutor(max_workers=2) as executor:
    list(executor.map(loaded, ("europe", "usa")))
