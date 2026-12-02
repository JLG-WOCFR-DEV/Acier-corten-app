"""Rejoue l’allègement soustractif du bambou coté et relit le SVG et le DXF."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely.geometry import LineString, box
from shapely.ops import split

from oxypanel import dxf
from oxypanel.cutting_workflow import check_svg, required_metal
from oxypanel.geometry import polygons
from oxypanel.mechanical_case import file_digest
from oxypanel.svg import read_svg, write_svg

# Sections choisies sur le tracé du bambou, en mm depuis le coin supérieur gauche.
CUTS = (
    ((132.373499901, 43.875949241), (131.747125591, 39.052867052)),
    ((143.129338312, 52.122397013), (147.287025306, 49.627784817)),
    ((110.811505225, 65.312645008), (116.212292180, 64.585615995)),
    ((64.959664461, 154.265403995), (63.808980687, 149.432532143)),
    ((97.436081955, 161.007401310), (99.422579693, 156.637106286)),
    ((80.430177867, 171.679104240), (84.932359750, 173.583873499)),
    ((289.458110122, 68.589350809), (290.748264542, 63.912541034)),
    ((303.627595691, 97.050976636), (318.305864111, 87.926647618)),
    ((247.682593177, 108.570413821), (250.387592465, 105.464673899)),
    ((234.617018154, 110.819435056), (238.340399177, 109.354498261)),
    ((204.854770145, 201.734373222), (206.939712672, 197.627668245)),
    ((190.275471364, 217.690651590), (194.501118018, 217.077251269)),
    ((290.905133383, 231.919400019), (287.573489193, 230.615713163)),
    ((317.977217518, 246.009112993), (328.461318144, 241.815472742)),
    ((236.526859993, 300.047521949), (240.231711156, 300.475004775)),
)
TOP_LEFT_OFFSHOOT = (44, 40, 67.5, 67)
AREA_TOLERANCE_MM2 = 1e-6


def analyze(svg, spec):
    check = check_svg(svg, spec)
    metrics = check["metrics"]
    return {
        "status": check["geometry_status"],
        "findings": dict(sorted(Counter(f["code"] for f in check["findings"]).items())),
        "metal_components": metrics["metal_components"],
        "open_area_percent": metrics["open_area_percent"],
        "cut_length_mm": metrics["cut_length_mm"],
        "max_density_m_per_m2": metrics["flatness"]["max_local_cut_density_m_per_m2"],
        "density_limit_m_per_m2": metrics["flatness"]["cut_density_limit_m_per_m2"],
        "density_window_mm": metrics["flatness"]["window_mm"],
    }


def replay(output):
    folder = Path(__file__).resolve().parent
    original = folder / "bambou-gabarit-impose.svg"
    spec = json.loads((folder / "brief.json").read_text())["spec"]
    width, height, tol = spec["width_mm"], spec["height_mm"], spec["tolerance_mm"]
    initial = read_svg(original, width, height, tol)
    mandatory = required_metal(spec)
    main, *islands = sorted(polygons(initial), key=lambda part: -part.area)
    if len(islands) != 6 or any(part.area > 0.2 or part.intersects(mandatory) for part in islands):
        raise ValueError("Les fragments diffèrent du tracé de référence.")

    result = main
    for start, end in CUTS:
        parts = sorted(polygons(split(result, LineString([start, end]))), key=lambda part: -part.area)
        if len(parts) != 2 or parts[1].intersects(mandatory):
            raise ValueError(f"Retrait local incompatible au point {start}.")
        result = parts[0]
    result = result.difference(box(*TOP_LEFT_OFFSHOOT))

    output.mkdir(parents=True, exist_ok=True)
    target = output / "bambou-allege-densite.svg"
    svg = write_svg(target, result, width, height)
    reread = read_svg(target, width, height, tol)
    added = reread.difference(initial).area
    missing = mandatory.difference(reread).area
    if max(added, missing) > AREA_TOLERANCE_MM2:
        raise ValueError("Une retouche ajoute du métal ou entame le gabarit.")

    after = analyze(svg, spec)
    if after["metal_components"] != 1 or after["max_density_m_per_m2"] > after["density_limit_m_per_m2"]:
        raise ValueError("Fragment détaché ou dépassement du seuil de densité.")

    with TemporaryDirectory() as scratch:
        dust_only_svg = Path(scratch) / "bambou-sans-fragments.svg"
        dust_only = analyze(write_svg(dust_only_svg, main, width, height), spec)
        dxf_path = Path(scratch) / "bambou.dxf"
        dxf.write_dxf(dxf_path, reread, height)
        dxf_check = dxf.compare(reread, dxf.read_dxf(dxf_path, height, tol), tol)
        if not dxf_check["passed"]:
            raise ValueError("Le DXF relu ne reproduit pas le tracé du SVG.")

    report = {
        "initial_sha256": file_digest(original),
        "corrected_sha256": file_digest(target),
        "initial": analyze(original.read_text(), spec),
        "dust_only": dust_only,
        "corrected": after,
        "removed_islands_mm2": [part.area for part in islands],
        "leaf_root_cuts": len(CUTS),
        "offshoot_clip_bounds_mm": TOP_LEFT_OFFSHOOT,
        "added_mm2": added,
        "removed_mm2": initial.difference(reread).area,
        "missing_nominal_metal_mm2": missing,
        "comparison_tolerance_mm2": AREA_TOLERANCE_MM2,
        "dxf_roundtrip": dxf_check,
    }
    (output / "rapport-densite.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    replay(parser.parse_args().output)
