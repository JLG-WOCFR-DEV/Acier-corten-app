"""Explicitly regenerate DXF entity counts with --update (no writes by default).

Geometry comes from the shipped SVG catalogue; generated DXFs stay temporary.
The export tolerance is the existing provisional Settings tolerance.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile

import ezdxf

from oxypanel.dxf import dxf_arcs, read_dxf, write_dxf
from oxypanel.geometry import split_panels
from oxypanel.motif_catalog import read_catalog, SOURCES
from oxypanel.model import Settings
from oxypanel.raster import vectorize
from oxypanel.svg import read_svg

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests/corpus/dxf/entities.json"


def cases():
    return [*read_catalog()["entries"], {
        "id": "demo-atelier-feuilles", "source": "demo-atelier-feuilles.svg",
        "panelWidthMm": 900, "panelHeightMm": 1800, "panels": 1,
    }]


def settings_for(entry):
    ref = entry.get("reference") or {}
    return Settings(panel_width_mm=entry["panelWidthMm"], panel_height_mm=entry["panelHeightMm"],
                    panels=entry["panels"], gap_mm=ref.get("gapMm", 30),
                    thickness_mm=ref.get("thicknessMm", 3), density_kg_m3=ref.get("densityKgM3", 7850))


def panels_for(entry):
    settings = settings_for(entry)
    path = ROOT / "examples" / entry["source"] if entry["id"] == "demo-atelier-feuilles" else SOURCES / entry["source"]
    if path.suffix.lower() in (".png", ".jpg", ".jpeg"):
        with tempfile.TemporaryDirectory() as directory:
            traced = Path(directory) / "traced.svg"
            vectorize(path, traced)
            geometry = read_svg(traced, settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
    elif path.suffix.lower() == ".dxf":
        geometry = read_dxf(path, settings.panel_height_mm, settings.tolerance_mm)
    else:
        geometry = read_svg(path, settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
    return settings, split_panels(geometry, settings)


def export_panel(path, geometry, settings):
    write_dxf(path, geometry, settings.panel_height_mm, arc_tolerance_mm=settings.tolerance_mm / 4)
    counts = Counter(entity.dxftype() for entity in ezdxf.readfile(path).modelspace())
    return {"CIRCLE": counts["CIRCLE"], "LWPOLYLINE": counts["LWPOLYLINE"],
            "arc_segments": dxf_arcs(path)["arc_segments"]}


def snapshot():
    entries = {}
    with tempfile.TemporaryDirectory() as directory:
        for entry in cases():
            settings, panels = panels_for(entry)
            counts = []
            for index, panel in enumerate(panels, 1):
                count = export_panel(Path(directory) / "panel.dxf", panel, settings)
                counts.append(count)
            entries[entry["id"]] = counts
    return {"schema_version": 1, "purpose": "provisional_review_only", "entries": entries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="Explicitly replace the versioned entity counts")
    args = parser.parse_args()
    if not args.update:
        parser.error("--update is required to regenerate the corpus")
    value = snapshot()
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    print(f"Updated {len(value['entries'])} cases in {SNAPSHOT.relative_to(ROOT)}")
