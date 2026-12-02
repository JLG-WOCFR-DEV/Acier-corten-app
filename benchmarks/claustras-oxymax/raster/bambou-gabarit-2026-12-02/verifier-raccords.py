"""Contrôle avant/après des raccords du bambou, sur le SVG puis le DXF."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from oxypanel import dxf
from oxypanel.cutting_workflow import check_svg, required_metal
from oxypanel.mechanical_case import file_digest
from oxypanel.svg import read_svg

AREA_EPSILON_MM2 = 1e-6


def analyze(svg, spec):
    check = check_svg(svg.read_text(), spec)
    counts = Counter(f["code"] for f in check["findings"])
    metrics = check["metrics"]
    necks = [
        {"position_mm": f["position_mm"], "width_mm": f["evidence"].get("measured_width_mm")}
        for f in check["findings"]
        if f["code"] == "THIN_METAL"
        and (f["message"].startswith("Col de métal") or "measured_width_mm" in f["evidence"])
    ]
    return {
        "sha256": file_digest(svg),
        "status": check["geometry_status"],
        "findings": dict(sorted(counts.items())),
        "close_cut_findings": counts["CLOSE_CUTS"] + counts["CLOSE_CUTS_MORE"],
        "thin_necks": necks,
        "thin_tip_or_cantilever_findings": counts["THIN_METAL"] - len(necks),
        "metal_components": metrics["metal_components"],
        "open_area_percent": metrics["open_area_percent"],
        "cut_length_mm": metrics["cut_length_mm"],
        "max_density_m_per_m2": metrics["flatness"]["max_local_cut_density_m_per_m2"],
        "density_limit_m_per_m2": metrics["flatness"]["cut_density_limit_m_per_m2"],
    }


def verify(candidate):
    folder = Path(__file__).resolve().parent
    original = folder / "bambou-allege-densite.svg"
    spec = json.loads((folder / "brief.json").read_text())["spec"]
    width, height, tol = spec["width_mm"], spec["height_mm"], spec["tolerance_mm"]
    initial = read_svg(original, width, height, tol)
    final = read_svg(candidate, width, height, tol)
    added = final.difference(initial).area
    missing = required_metal(spec).difference(final).area
    if max(added, missing) >= AREA_EPSILON_MM2:
        raise ValueError("Le SVG épaissit le motif ou entame le cadre ou les réserves.")
    before, after = analyze(original, spec), analyze(candidate, spec)
    if after["close_cut_findings"] or after["thin_necks"] or after["findings"].get("CUTOUT_NECK"):
        raise ValueError("Le SVG présente encore un col étroit ou des découpes rapprochées.")
    if after["metal_components"] != 1 or after["max_density_m_per_m2"] > after["density_limit_m_per_m2"]:
        raise ValueError("Métal détaché ou dépassement du seuil de densité.")

    with TemporaryDirectory() as work:
        path = Path(work) / "bambou.dxf"
        dxf.write_dxf(path, final, height)
        comparison = dxf.compare(final, dxf.read_dxf(path, height, tol), tol)
        if not comparison["passed"]:
            raise ValueError("Le DXF relu ne reproduit pas le tracé du SVG.")

    return {
        "before": before,
        "after": after,
        "added_mm2": added,
        "removed_mm2": initial.difference(final).area,
        "missing_nominal_metal_mm2": missing,
        "area_tolerance_mm2": AREA_EPSILON_MM2,
        "dxf_roundtrip": comparison,
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.svg), ensure_ascii=False, indent=2))
