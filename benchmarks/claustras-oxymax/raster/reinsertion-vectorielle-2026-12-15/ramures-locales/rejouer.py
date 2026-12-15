"""Reproduce the separate 02-ramures local design. Run from repository root with PYTHONPATH=src:scripts."""

import argparse
import json
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon

from benchmark_ai_reinsertion import CAMPAIGN, CASE_TEMPLATE, OUTSIDE_LIMIT_PERCENT, mask_zone
from oxypanel import conformance, dxf
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.svg import read_svg, write_svg

SOURCE = CAMPAIGN / "chatgpt-02/ramures.svg"
MASK = CAMPAIGN / "reprises/02-ramures/masque.png"
LIMIT = read_json(CAMPAIGN / "resultats.json")["limites_comparatives_mm"]["ramures"]
# Centre lines (SVG mm), half-width and local closing radius. Keep operation order.
JOINTS = (
    ([(239, 132), (245, 118), (247, 99)], 7, 5),
    ([(311, 52), (315, 62)], 6, 4),
    ([(282, 222), (306, 230)], 8, 9),
    ([(255, 255), (272, 264), (292, 263), (314, 256)], 7, 6),
    ([(274, 185), (286, 195), (299, 198)], 6, 5),
)


def prepare(out):
    spec = conformance.default_spec()
    if file_digest(SOURCE) != "c734bc55a5310c87438eeccc0d0c0c983b2b11d39b4853b03ee69e59f48593d2":
        raise ValueError("Le tracé source des ramures a changé.")
    original = read_svg(SOURCE, 400, 400, spec["tolerance_mm"])
    zone = mask_zone(MASK, 400, 400)
    shape = original
    for points, radius, fillet in JOINTS:
        link = LineString(points).buffer(radius, quad_segs=8)
        base = shape.union(link)
        rounded = base.buffer(fillet, 8).buffer(-fillet, 8).intersection(link.buffer(fillet * 2))
        shape = base.union(rounded.simplify(0.05))
    # Fill just the small triangular opening against the left rail.
    (slot,) = [Polygon(r) for r in original.interiors if Polygon(r).contains(Point(23, 71))]
    shape = shape.union(slot).simplify(1e-6)
    svg = out / "ramures.svg"
    write_svg(svg, shape, 400, 400)
    final = read_svg(svg, 400, 400, spec["tolerance_mm"])
    delta = final.symmetric_difference(original)
    outside = 100 * delta.difference(zone).area / 160000
    check = check_svg(svg.read_text(), spec)
    path = out / "ramures.dxf"
    dxf.write_dxf(path, final, 400)
    comparison = dxf.compare(final, dxf.read_dxf(path, 400), spec["tolerance_mm"])
    if (
        check["findings"]
        or outside > OUTSIDE_LIMIT_PERCENT
        or not comparison["passed"]
        or original.difference(final).area > 1e-6
    ):
        raise ValueError("Variante hors des critères du banc.")
    return {
        "spec": spec,
        "source_sha256": file_digest(SOURCE),
        "masque_sha256": file_digest(MASK),
        "svg_sha256": file_digest(svg),
        "dxf_sha256": file_digest(path),
        "relecture_dxf": comparison,
        "ajout_mm2": final.difference(original).area,
        "retrait_mm2": original.difference(final).area,
        "hors_masque_pct": outside,
        "limite_hors_masque_pct": OUTSIDE_LIMIT_PERCENT,
        "ajour_pct": check["metrics"]["open_area_percent"],
        "constats": check["findings"],
        "densite_max_m_par_m2": check["metrics"]["flatness"]["max_local_cut_density_m_per_m2"],
        "limite_comparative_mm": LIMIT,
        "calculs": [],
    }


def measure(svg, directory, size):
    directory.mkdir()
    source = directory / "source.wkt"
    source.write_text(read_svg(svg, 400, 400, 0.15).wkt)
    case = read_json(CASE_TEMPLATE)
    case.update(name=f"ramures-locales-{size}", source="source.wkt", source_sha256=file_digest(source))
    case["mesh"].update(size_mm=size, local_size_mm=size)
    write_json(directory / "case.json", case)
    run_case(directory / "case.json", "calculix", directory / "run")
    return collect(svg, directory, size)


def collect(svg, directory, size):
    run = directory / "run"
    record = read_json(run / "run.json")
    case = read_json(directory / "case.json")
    expected = read_json(CASE_TEMPLATE)
    expected.update(name=case["name"], source="source.wkt", source_sha256=file_digest(directory / "source.wkt"))
    expected["mesh"].update(size_mm=size, local_size_mm=size)
    if case != expected or (directory / "source.wkt").read_text() != read_svg(svg, 400, 400, 0.15).wkt:
        raise ValueError("Cas ou géométrie du calcul incompatible.")
    if record["execution_status"] != "completed" or record["numerical_status"] != "satisfactory":
        raise ValueError("Calcul indéterminé.")
    results = record["results"]
    if not results["balance"]["passed"] or results["max_displacement_mm"] > LIMIT:
        raise ValueError("Critère de comparaison mécanique non atteint.")
    fields = json.loads((run / "fields.json").read_text())
    node = max(fields["displacements_mm"], key=lambda k: abs(fields["displacements_mm"][k][2]))
    x, y, _ = fields["nodes_mm"][node]
    return {
        "maille_mm": size,
        "calculix": results["solver_version"],
        "masse_kg": results["mass_kg"],
        "deplacement_max_mm": results["max_displacement_mm"],
        "pic_normal_xy_svg_mm": [x, 400 - y],
        "uz_mm": fields["displacements_mm"][node][2],
        "equilibre": results["balance"],
        "run_sha256": file_digest(run / "run.json"),
        "manifest_sha256": file_digest(run / "manifest.json"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    target = parser.parse_args().destination
    target.mkdir(parents=True)
    report = prepare(target)
    for mesh in (3, 2):
        report["calculs"].append(measure(target / "ramures.svg", target / f"maille-{mesh}", mesh))
    write_json(target / "resultats.json", report)
