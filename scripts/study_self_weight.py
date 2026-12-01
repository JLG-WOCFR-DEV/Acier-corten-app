"""Study local buckling modes and elastic load/unload on verified native self-weight meshes."""

import argparse
import json

from oxypanel.stability import study

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", help="Dossier de calcul ou d’étude statique vérifiée")
    parser.add_argument("destination", help="Nouveau dossier pour les résultats et les formes modales FRD")
    parser.add_argument("--imperfection-mm", type=float, required=True, help="Amplitude signée du défaut initial en mm")
    parser.add_argument("--shape", choices=("global_quadratic_bow", "mode_1"), default="global_quadratic_bow")
    parser.add_argument("--modes-only", action="store_true")
    args = parser.parse_args()
    result = study(args.run, args.destination, args.imperfection_mm, args.shape, args.modes_only)
    print(json.dumps(result, indent=2))
    if args.modes_only:
        raise SystemExit(0 if result["buckling_status"] == "completed" else 1)
    if "levels" in result:
        raise SystemExit(0 if result["convergence"] == result["stress_convergence"] == "converged" else 1)
    raise SystemExit(
        0
        if result["buckling_status"] in ("completed", "not_applicable")
        and result["unload_status"] == "completed"
        and result["numerical_status"] == "force_balance_checked"
        else 1
    )
