"""Create a read-only 3D study example; never attach it to an editable project."""

import argparse
import json
from pathlib import Path
from oxypanel.mechanical_study import verified_json
from oxypanel.mechanical_case import file_digest, read_json
from oxypanel.view3d import result_payload


def build(folder, destination):
    folder = Path(folder).resolve()
    study = verified_json(folder, "study.json")
    if (
        study["execution_status"] != "completed"
        or study["numerical_status"] != "satisfactory"
        or len(study["runs"]) < 3
    ):
        raise ValueError("Une étude complète et vérifiée est requise pour cet exemple")
    for entry in study["runs"]:
        level = folder / entry["directory"]
        if not level.resolve().is_relative_to(folder):
            raise ValueError("Niveau hors étude")
        run = verified_json(level, "run.json")
        if run["physical_sha256"] != study["physical_sha256"] or run["execution_status"] != "completed":
            raise ValueError("Niveau incompatible ou incomplet")
    scene = result_payload(folder / study["runs"][-1]["directory"])
    scene.update(numerical_status=study["numerical_status"], study_level=len(study["runs"]))
    case = {
        k: study["case"][k]
        for k in ("name", "width_mm", "height_mm", "thickness_mm", "material", "loads", "support", "source_sha256")
    }
    value = {
        "schema_version": 1,
        "kind": "VerifiedStudyPreview",
        "read_only": True,
        "case": case,
        "scene": scene,
        "convergence": study["convergence"],
        "study_sha256": file_digest(folder / "study.json"),
        "scope": "Variante Ramures simplifiée à 0,05 mm. Étude externe conservée ; aucun rattachement au projet ouvert.",
        "qualification_status": "not_evaluated",
        "sample_count": len(read_json(folder / study["runs"][-1]["directory"] / "samples.json")),
    }
    Path(destination).write_text(json.dumps(value, ensure_ascii=False, allow_nan=False))
    return {
        "solver_runs": 0,
        "study_sha256": value["study_sha256"],
        "levels": len(study["runs"]),
        "output": str(destination),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    print(json.dumps(build(a.study, a.out)))
