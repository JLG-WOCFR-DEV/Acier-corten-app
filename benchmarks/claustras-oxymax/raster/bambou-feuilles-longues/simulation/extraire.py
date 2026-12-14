"""Extrait les flèches et contraintes des trois dossiers de calcul CalculiX (3, 2, 1.5)."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract(folder, finest):
    run = read_json(folder / "run.json")
    case = read_json(folder / "case.json")
    result = run["results"]
    assert run["execution_status"] == "completed" and run["numerical_status"] == "satisfactory"
    assert result["balance"]["passed"]
    assert case["source_sha256"] == digest(HERE.parent / "bambou.svg") == digest(folder / "source.svg")
    mesh_file = folder / run["artifacts"]["mesh"]
    mesh = read_json(mesh_file)
    ids = list(map(int, mesh["nodes"]))
    lookup = {n: i for i, n in enumerate(ids)}
    xy = np.array([mesh["nodes"][str(n)][:2] for n in ids])
    tri = np.array([[lookup[n] for n in cell] for cell in mesh["triangles"]], dtype=np.int32)
    node_coordinates = read_json(folder / "decks/calculix-nodes.json")
    dat = folder / "decks/calculix/panel.dat"
    uz = {}
    with dat.open() as stream:
        for line in stream:
            if "displacements (vx,vy,vz)" in line:
                break
        for line in stream:
            if line.strip().startswith("forces"):
                break
            if line.strip():
                node, _, _, z = line.split()
                uz[int(node)] = float(z)
        for line in stream:
            if "stresses (elem" in line:
                break
        stress = np.loadtxt(stream, usecols=range(8))
    assert len(uz) == len(node_coordinates)
    assert len(stress) == len(tri)*9
    assert np.all(stress[:, 0].reshape(-1, 9) == np.arange(1, len(tri)+1)[:, None])
    sx, sy, sz, xy_s, xz_s, yz_s = stress[:, 2:8].T
    vm = np.sqrt(((sx-sy)**2+(sy-sz)**2+(sz-sx)**2)/2 + 3*(xy_s**2+xz_s**2+yz_s**2))
    vmax = vm.reshape(-1, 9).max(axis=1)
    points = xy[tri]
    centre = points.mean(axis=1)
    centre[:, 1] = case["height_mm"] - centre[:, 1]
    a, b = points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]
    area = np.abs(a[:, 0]*b[:, 1] - a[:, 1]*b[:, 0])/2
    # Fixed 20 mm squares in drawing coordinates, with a minimum of 30 mm² of metal.
    tile = (centre // 20).astype(int)
    cell = tile[:, 0] + 20*tile[:, 1]
    weights = np.bincount(cell, weights=area, minlength=400)
    sums = np.bincount(cell, weights=area*vmax, minlength=400)
    means = np.divide(sums, weights, out=np.zeros_like(sums), where=weights >= 30)
    k = int(means.argmax())
    peak = min(uz, key=uz.get)
    px, py = node_coordinates[str(peak)][:2]
    assert uz[peak] == result["min_uz_mm"]
    out = dict(maille_mm=case["mesh"]["size_mm"], triangles=len(tri), fleche_mm=-uz[peak],
               pic_xy_dessin_mm=[px, case["height_mm"]-py],
               maximum_contrainte_MPa=float(vmax.max()), position_element_max_xy_mm=centre[vmax.argmax()].tolist(),
               zone_20mm_origine_xy_mm=[20*(k % 20),20*(k // 20)],
               contrainte_moyenne_zone_MPa=float(means[k]), masse_kg=result["mass_kg"],
               poids_N=-result["applied_force_N"][2], reaction_verticale_N=result["reaction_force_N"][2],
               equilibre=result["balance"]["passed"], solveur=run["solver_execution"]["image_id"],
               svg_sha256=case["source_sha256"], dat_sha256=digest(dat), maillage_sha256=digest(mesh_file))
    if finest:
        np.savez_compressed(HERE / "champ.npz", xy_mm=xy, triangles=tri, uz_mm=[uz[n] for n in ids],
                            von_mises_MPa=vmax)
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    rows = [extract(root / h, h == "1.5") for h in ("3", "2", "1.5")]
    report = {"maillages": rows, "variation_fleche_deux_derniers_pct": 100*abs(rows[1]["fleche_mm"]/rows[2]["fleche_mm"]-1),
              "repere": "Origine en haut à gauche du dessin. Gravité normale à la plaque, appuis simples sur les quatre côtés.",
              "zone_contrainte": "Moyenne pondérée par la surface des maxima de von Mises aux points de Gauss de chaque triangle. Carrés de 20 mm avec au moins 30 mm² de métal."}
    (HERE / "resultats.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
