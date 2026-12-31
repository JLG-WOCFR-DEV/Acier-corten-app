"""Rejoue les dégagements de pointe et la correction d'ajour du bambou coté."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely.affinity import scale
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from oxypanel import dxf
from oxypanel.cutting_workflow import check_svg, required_metal
from oxypanel.geometry import polygons
from oxypanel.mechanical_case import file_digest
from oxypanel.svg import read_svg, write_svg

FOLDER = Path(__file__).resolve().parent
AREA_EPSILON_MM2 = 1e-6


def analyze(svg, spec):
    check = check_svg(svg.read_text(), spec)
    counts = Counter(f["code"] for f in check["findings"])
    metrics = check["metrics"]
    return {
        "sha256": file_digest(svg),
        "status": check["geometry_status"],
        "findings": dict(sorted(counts.items())),
        "measured_or_identified_necks": sum(
            f["code"] == "THIN_METAL"
            and ("measured_width_mm" in f["evidence"] or f["message"].startswith("Col de métal"))
            for f in check["findings"]
        ),
        "metal_components": metrics["metal_components"],
        "open_area_percent": metrics["open_area_percent"],
        "max_density_m_per_m2": metrics["flatness"]["max_local_cut_density_m_per_m2"],
        "density_limit_m_per_m2": metrics["flatness"]["cut_density_limit_m_per_m2"],
        "cut_length_mm": metrics["cut_length_mm"],
    }


def replay(output):
    brief = json.loads((FOLDER / "brief.json").read_text())
    spec = brief["spec"]
    width, height, tol = spec["width_mm"], spec["height_mm"], spec["tolerance_mm"]
    source = FOLDER / "bambou-raccords-corriges.svg"
    original = read_svg(source, width, height, tol)
    panel = box(0, 0, width, height)
    frame = panel.difference(panel.buffer(-spec["border_mm"], join_style="mitre"))
    foliage_and_reserves = original.difference(frame)

    # Dégagements côté vide, cotés en mm depuis le coin supérieur gauche.
    notches = unary_union([
        LineString([(83, 63), (88, 57), (90, 55)]).buffer(1.6),
        Point(280.243, 256.464).buffer(3),
        Point(322.847, 232.319).buffer(2.7),
        Point(214.695, 301.767).buffer(3),
    ])
    pieces = sorted(polygons(original.difference(notches)), key=lambda p: -p.area)
    if sum(p.area for p in pieces[1:]) > 2:
        raise ValueError("Le dégagement supprimerait un rameau du dessin de référence.")

    # Deux fenêtres arrondies laissent les bouquets visibles. Conserver uniquement
    # les ajouts assez larges pour loger un disque de 14 mm et ancrés au cadre.
    left = scale(Point(108, 186).buffer(1, quad_segs=64), 90, 106)
    right = scale(Point(310, 258).buffer(1, quad_segs=64), 103, 110)
    available = panel.difference(left.union(right)).difference(foliage_and_reserves.buffer(10))
    cores = polygons(available.buffer(-7))
    background = unary_union([c.buffer(7) for c in cores if c.intersects(frame.buffer(-3))])
    output.mkdir(parents=True, exist_ok=True)
    target = output / "bambou-ajour-corrige.svg"
    write_svg(target, pieces[0].union(background), width, height)
    final = read_svg(target, width, height, tol)
    added = final.difference(original)
    # Les tampons polygonaux sont des approximations des arcs. Vérifier 9,9 mm
    # sur le SVG relu, en tolérant uniquement les poussières d'arrondi de sérialisation.
    near_motif = added.intersection(foliage_and_reserves.buffer(9.9)).area
    missing = required_metal(spec).difference(final).area
    if max(near_motif, missing) > AREA_EPSILON_MM2:
        raise ValueError("Ajout près du motif ou perte de métal réservé.")

    before, after = analyze(source, spec), analyze(target, spec)
    findings = after["findings"]
    if (set(findings) - {"THIN_METAL"} or after["measured_or_identified_necks"]
            or findings.get("THIN_METAL", 0) > before["findings"]["THIN_METAL"]
            or after["metal_components"] != 1
            or abs(100 - after["open_area_percent"] - brief["target"]) > brief["tolerance"]):
        raise ValueError(f"Le motif ne satisfait pas la recette du banc : {after}")

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "bambou.dxf"
        dxf.write_dxf(path, final, height)
        comparison = dxf.compare(final, dxf.read_dxf(path, height, tol), tol)
        if not comparison["passed"]:
            raise ValueError("Échec de la relecture du DXF nominal.")

    return {
        "before": before, "after": after,
        "added_background_mm2": added.area, "removed_mm2": original.difference(final).area,
        "added_within_9_9_mm_of_motif_mm2": near_motif, "missing_required_metal_mm2": missing,
        "area_tolerance_mm2": AREA_EPSILON_MM2, "dxf_roundtrip": comparison,
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(json.dumps(replay(parser.parse_args().output), ensure_ascii=False, indent=2))
