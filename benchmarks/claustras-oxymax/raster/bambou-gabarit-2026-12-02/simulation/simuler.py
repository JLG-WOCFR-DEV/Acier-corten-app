"""Simulation des sept zones du bambou. Les coordonnées du rapport suivent le dessin."""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Point

from oxypanel import geometry
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import Resources, file_digest, read_json
from oxypanel.mechanical_study import verified_json
from oxypanel.solver_runner import execute
from oxypanel.stability import _vectors
from oxypanel.svg import read_svg, write_svg
from oxypanel.view3d import mesh_payload

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "bambou-ajour-corrige.svg"
SIZES = (3, 2, 1.5)


def thin_regions(shape, spec, source):
    radius = spec["bridge_mm"] / 2
    opened = geometry.Openings(shape).opened(radius)
    residue = geometry._metal_residue(geometry.polygons(shape), opened, shape.is_valid)
    fragments, _ = geometry._thin_zones(residue, radius)
    findings = check_svg(source.read_text(), spec)["findings"]
    regions = []
    for finding in findings:
        if finding["code"] == "THIN_METAL":
            point = Point(finding["position_mm"])
            matches = [z for z, _ in fragments if z.representative_point().distance(point) < 1e-6]
            if len(matches) != 1:
                raise ValueError("Correspondance ambiguë entre alerte et zone.")
            regions.extend(matches)
    if len(regions) != 7:
        raise ValueError("Le motif de référence doit comporter sept zones fines.")
    return sorted(regions, key=lambda z: z.representative_point().y)


def xy_drawing(xy):
    xy = np.asarray(xy)[:, :2].copy()
    xy[:, 1] = 400 - xy[:, 1]
    return xy


def extract(folder, regions, contour):
    run = verified_json(folder, "run.json")
    result = run["results"]
    if (run["execution_status"] != "completed" or run["numerical_status"] != "satisfactory"
            or not result["balance"]["passed"] or run["case"]["source_sha256"] != file_digest(contour)):
        raise ValueError("Le calcul ne satisfait pas les contrôles du banc.")
    mesh = read_json(folder / run["artifacts"]["mesh"])
    fields = read_json(folder / run["artifacts"]["fields"])
    view = mesh_payload(mesh, fields, "calculix", run["case"]["thickness_mm"])
    tri = np.asarray(view["triangles"])
    coords = np.asarray(view["positions_mm"])
    centers = xy_drawing(coords[tri].mean(axis=1))
    stresses = np.array(view["stress"]["element_MPa"])
    tags = list(fields["displacements_mm"])
    xy = xy_drawing([fields["nodes_mm"][n] for n in tags])
    down = -np.array([fields["displacements_mm"][n][2] for n in tags])
    rows = []
    for i, zone in enumerate(regions, 1):
        nodes = np.flatnonzero(shapely.intersects_xy(zone, *xy.T))
        elements = np.flatnonzero(shapely.intersects_xy(zone, *centers.T))
        peak = nodes[down[nodes].argmax()]
        hot = elements[stresses[elements].argmax()]
        rows.append(dict(zone=i, repere_mm=list(zone.representative_point().coords[0]),
                         fleche_mm=float(down[peak]), position_fleche_mm=xy[peak].tolist(),
                         contrainte_pic_MPa=float(stresses[hot]), centre_element_pic_mm=centers[hot].tolist()))
    idx = down.argmax()
    summary = dict(maille_mm=run["case"]["mesh"]["size_mm"], triangles=len(tri),
                   fleche_globale_mm=float(down[idx]), position_globale_mm=xy[idx].tolist(),
                   contrainte_globale_MPa=float(stresses.max()),
                   centre_element_pic_global_mm=centers[stresses.argmax()].tolist(),
                   masse_kg=result["mass_kg"], poids_N=-result["applied_force_N"][2],
                   reaction_N=result["reaction_force_N"][2], equilibre=result["balance"]["passed"],
                   image_solveur=run["solver_execution"]["image_id"], manifeste_sha256=file_digest(folder/"manifest.json"),
                   zones=rows)
    return summary, (coords[:, :2], tri, -np.asarray(view["displacements_mm"])[:, 2])


def nonlinear(folder):
    dest = folder / "nonlinear"
    linear = folder / "3"
    deck = (linear / "decks/panel.inp").read_text().split("*NODE PRINT", 1)[0].replace(
        "*STEP\n*STATIC\n", "*STEP,NLGEOM,INC=100\n*STATIC\n1.,1.,0.0001,1.\n")
    deck += "*NODE PRINT,NSET=ALLN,FREQUENCY=999999\nU\n*NODE PRINT,NSET=FIXED,FREQUENCY=999999\nRF\n*END STEP\n"
    if not dest.exists():
        dest.mkdir()
        (dest / "panel.inp").write_text(deck)
        execute(dest, "calculix", Resources(cpus=3, memory_mb=5000, timeout_seconds=420), solver_threads=2)
    if (dest / "panel.inp").read_text() != deck or read_json(dest/"calculix/run.json")["execution_status"] != "completed":
        raise ValueError("Contrôle non linéaire incomplet.")
    text = (dest / "calculix/panel.dat").read_text()
    loads = read_json(linear / "decks/loads.json")
    nodes = read_json(linear / "decks/calculix-nodes.json")
    fixed = set(map(int, loads["calculix_constraints"]))
    disp = _vectors(text, "displacements", "ALLN", set(map(int, nodes)))[1.]
    reaction = _vectors(text, "forces", "FIXED", fixed)[1.]
    applied = np.array(loads["applied_force_N"])
    residual = applied + np.sum(list(reaction.values()), axis=0) - np.sum(
        [loads["calculix"].get(str(n), [0, 0, 0]) for n in fixed], axis=0)
    if np.linalg.norm(residual) > .005 * np.linalg.norm(applied):
        raise ValueError("Équilibre non linéaire insuffisant.")
    peak = min(disp, key=lambda n: disp[n][2])
    return dict(maille_mm=3, fleche_mm=-disp[peak][2], position_mm=xy_drawing([nodes[str(peak)]])[0].tolist(),
                residu_force_N=residual.tolist(), entree_sha256=file_digest(dest/"panel.inp"))


def main(work, source=SOURCE, output=HERE):
    from figure import render

    work.mkdir(parents=True, exist_ok=True)
    spec = read_json(HERE.parent / "brief.json")["spec"]
    shape = read_svg(source, 400, 400, spec["tolerance_mm"])
    contour = work / "contour-calcul.svg"
    write_svg(contour, shape.simplify(.035, preserve_topology=True), 400, 400)
    case = read_json(output / "cas-reference.json")
    model = read_svg(contour, 400, 400, spec["tolerance_mm"])
    error = shape.boundary.hausdorff_distance(model.boundary)
    if (case["source_sha256"] != file_digest(contour) or error > .0351 or not model.is_valid
            or len(model.interiors) != len(shape.interiors)):
        raise ValueError("Contour de calcul incompatible avec le tracé du banc.")
    regions = thin_regions(shape, spec, source)
    levels = []
    for h in SIZES:
        case["mesh"].update(size_mm=h, local_size_mm=h)
        case_file = work / f"cas-{h}.json"
        case_file.write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n")
        folder = work / str(h)
        if not (folder / "manifest.json").exists():
            run_case(case_file, "calculix", folder)
        row, field = extract(folder, regions, contour)
        if row["maille_mm"] != h:
            raise ValueError("Taille de maille inattendue.")
        levels.append(row)
    report = dict(svg_sha256=file_digest(source), contour_calcul_sha256=file_digest(contour),
                  ecart_contour_mm=error, difference_surface_mm2=shape.symmetric_difference(model).area,
                  maillages=levels, controle_non_lineaire=nonlinear(work))
    (output/"resultats.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    render(field, levels[-1], output/"deformee.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    main(parser.parse_args().work.resolve())
