"""Extract observed deflection/reactions, without assigning engineering approval."""
import argparse
import json
from pathlib import Path


def summarize(root):
    root = Path(root)
    rows = []
    previous = None
    for size in (15, 7.5, 3.75):
        folder = root / f"beam-{size:g}" / "solver"
        meta = json.loads((folder / "benchmark.json").read_text())
        run = json.loads((folder / "calculix/run.json").read_text())
        if not run["completed_without_solver_error"]:
            raise ValueError("Solver did not complete successfully.")
        displacements, reactions = [], []
        section = None
        for line in (folder / "calculix/panel.dat").read_text().splitlines():
            if "displacements (" in line:
                section = displacements
            elif "forces (" in line:
                section = reactions
            else:
                parts = line.split()
                if section is not None and len(parts) == 4 and parts[0].isdigit():
                    section.append(float(parts[3]))
        if not displacements or not reactions:
            raise ValueError("Missing solver result table.")
        uz = max(map(abs, displacements))
        reference = 1.5 * meta["pressure_MPa"] * 300**4 / (meta["E_MPa"] * meta["thickness_mm"]**3)
        rows.append({"mesh_size_mm":size, "max_abs_Uz_mm":uz, "sum_Rz_N":sum(reactions),
                     "beam_approximation_mm":reference,
                     "difference_to_beam_percent":100 * abs(uz-reference)/reference,
                     "force_balance_error_percent":100 * abs(abs(sum(reactions))-meta["expected_force_magnitude_N"])/meta["expected_force_magnitude_N"],
                     "change_from_previous_mesh_percent":None if previous is None else 100*abs(uz-previous)/uz,
                     "status":"observed_only_not_engineering_validation"})
        previous = uz
    (root / "calculix-summary.json").write_text(json.dumps(rows, indent=2))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    summarize(parser.parse_args().folder)
