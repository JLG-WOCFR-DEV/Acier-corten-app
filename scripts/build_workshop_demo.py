"""Build the browser workshop demo: a real privacy screen with two deliberate defects.

The motif is "Feuilles larges" at 900 × 1800 × 3 mm, with one leaf slid until
its bridge to the next leaf is 4 mm, and a 6 mm metal tongue reaching into
another leaf. The project is created and analysed by the real engine in a
temporary folder; only the snapshot and its geometry scene are published, with
no local path. No solver runs.

    .venv/bin/python scripts/build_workshop_demo.py
"""
import json
from pathlib import Path
import tempfile

from shapely.affinity import rotate, translate
from shapely.geometry import LineString, box
from shapely.ops import unary_union

from oxypanel import projects, view3d
from oxypanel.decorative_motifs import leaf
from oxypanel.svg import write_svg

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/demo-atelier-feuilles.svg"
TARGET = ROOT / "desktop/public/preview-workshop.json"
NAME = "Démonstration atelier — Feuilles, 900 × 1800 × 3 mm"
BRIDGE_MM, TONGUE_WIDTH_MM, TONGUE_LENGTH_MM = 4.0, 6.0, 80.0


def motif():
    holes = {}
    for i, x in enumerate([175, 450, 725]):
        for j, y in enumerate(range(175, 1700, 230)):
            holes[(i, j)] = leaf(x, y, 220, 100, -52 if (i + j) % 2 else 52)
    # Bridge too thin: the middle leaf of row 3 slides toward its right neighbour.
    lo, hi = 0.0, 200.0
    for _ in range(60):
        middle = (lo + hi) / 2
        if translate(holes[(1, 3)], middle, 0).distance(holes[(2, 3)]) > BRIDGE_MM:
            lo = middle
        else:
            hi = middle
    holes[(1, 3)] = translate(holes[(1, 3)], lo, 0)
    # Fragile tongue: a narrow finger of metal from the edge of leaf (0, 1) toward its axis.
    finger = LineString([(0, -60), (0, -60 + TONGUE_LENGTH_MM)]).buffer(TONGUE_WIDTH_MM / 2, cap_style="flat")
    holes[(0, 1)] = holes[(0, 1)].difference(translate(rotate(finger, -52, origin=(0, 0)), 175, 405))
    return box(0, 0, 900, 1800).difference(unary_union(list(holes.values())))


def main():
    write_svg(SOURCE, motif(), 900, 1800)
    with tempfile.TemporaryDirectory(prefix="acier-workshop-demo-") as base:
        root = Path(base) / "project"
        projects.new_project(root, SOURCE, {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3})
        root, project = projects.load(root)
        project["name"] = NAME
        projects.save(root, project)
        snapshot = projects.analyze_project(root)
        scene = view3d.project_view(root, 1)
    codes = sorted(f["code"] for f in snapshot["panels"][0]["findings"])
    if codes != ["CLOSE_CUTS", "THIN_METAL"]:
        raise RuntimeError(f"La démonstration doit montrer un pont fin et une languette, pas {codes}")
    value = {key: snapshot[key] for key in ("project", "panels", "runs", "settings_base_sha256", "settings_drafts")}
    value["path"] = "Démonstration — brise-vue Feuilles avec un pont trop fin et une languette fragile"
    for panel in value["panels"]:
        # The report lives in the temporary project; keep a relative name, never a local path.
        panel["report_path"] = Path(panel["report_path"]).name
    value["preview_3d"] = {"geometry-1": scene}
    TARGET.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False))
    print(json.dumps({"output": str(TARGET.relative_to(ROOT)), "findings": codes, "solver_executions": 0}))


if __name__ == "__main__":
    main()
