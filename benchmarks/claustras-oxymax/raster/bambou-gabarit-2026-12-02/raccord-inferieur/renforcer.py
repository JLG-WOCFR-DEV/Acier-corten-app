"""Ajoute deux congés au nouveau fond de l'encoche du cadre inférieur."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from collections import Counter
from oxypanel import dxf
from shapely.geometry import box
from oxypanel.svg import read_svg, write_svg
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical_case import file_digest


def reinforce(here, source, svg, patch, limits, expected=None):
    spec = json.loads((here.parent / "brief.json").read_text())["spec"]
    g = read_svg(source, 400, 400, .15)
    joined = g if patch is None else g.union(patch)
    rounded = joined.buffer(4.5, quad_segs=24).buffer(-4.5, quad_segs=24)
    final = joined.union(rounded.intersection(limits))
    write_svg(svg, final, 400, 400)
    actual = read_svg(svg, 400, 400, .15)
    added = actual.difference(g)
    if added.difference(limits).area > 1e-6 or g.difference(actual).area > 1e-6:
        raise ValueError("Changement hors raccord.")
    report = check_svg(svg.read_text(), spec)
    counts = Counter(f["code"] for f in report["findings"])
    target = {"THIN_METAL": 7} if expected is None else expected
    if counts != target:
        raise ValueError(f"Contrôle laser inattendu : {counts}")
    with TemporaryDirectory() as work:
        path = Path(work) / "nominal.dxf"
        dxf.write_dxf(path, actual, 400)
        check = dxf.compare(actual, dxf.read_dxf(path, 400, .15), .15)
        if not check["passed"]:
            raise ValueError("Échec de la relecture du DXF nominal.")
    summary = dict(svg_sha256=file_digest(svg), ajout_mm2=added.area, constats=counts,
                   retrait_mm2=g.difference(actual).area, dxf=check)
    (here/"controle-decoupe.json").write_text(json.dumps(summary, indent=2)+"\n")

if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    reinforce(here, here.parent / "bambou-ajour-corrige.svg", here / "bambou-renforce.svg",
              box(46, 365, 69, 381), box(45, 358, 71, 381))
