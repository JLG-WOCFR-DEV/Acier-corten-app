"""Generate and verify the original decorative collection; explicit install only."""

import argparse
from hashlib import sha256
import importlib.metadata
import json
from pathlib import Path
import shutil
import time
from oxypanel.decorative_motifs import SPECS, GAP, build, panel_format
from oxypanel.model import Settings
from oxypanel.svg import write_svg, read_svg
from oxypanel.cli import process
from oxypanel.motif_catalog import validate_catalog
from oxypanel.site_conditions import default_site

ROOT = Path(__file__).resolve().parents[1]


def generate(out, install=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    entries = []
    evidence = []
    for identifier, title, family, summary, count in SPECS:
        started = time.perf_counter()
        size = panel_format(identifier)
        width, height = size["width"], size["height"]
        settings = Settings(panels=count, panel_width_mm=width, panel_height_mm=height, thickness_mm=size["thickness"])
        mounting = planted_site = None
        if size["embedment"]:
            mounting = {"supports": "ground_stakes", "embedmentMm": size["embedment"]}
            planted_site = {**default_site(), "supports": "ground_stakes", "embedment_mm": size["embedment"]}
        source = out / f"atelier-{identifier}.svg"
        shape = build(identifier)
        write_svg(source, shape, settings.width_mm, height)
        shipped = ROOT / "src/oxypanel/data/motifs/sources" / source.name
        # Another machine may order the holes or round the last decimals differently: the same
        # drawing keeps its shipped bytes, hence its version and the results keyed to its hash.
        if shipped.exists() and read_svg(shipped, settings.width_mm, height).normalize().equals_exact(
            shape.normalize(), 1e-6
        ):
            shutil.copyfile(shipped, source)
        reimported = read_svg(source, settings.width_mm, height)
        delta = shape.symmetric_difference(reimported).area
        if delta > max(0.01, shape.area * 1e-8):
            raise RuntimeError(f"Silhouette différente à la relecture : {identifier} ({delta} mm²)")
        report = process(source, out / identifier, settings, site=planted_site)
        panels = report["panels"]
        checksum = sha256(source.read_bytes()).hexdigest()
        # Au-delà de 50 % d'ajour, l'alerte OPEN_AREA est attendue : elle demande un essai, pas un nouveau dessin.
        passed = all(
            p["geometry_status"] != "rejected"
            and {f["code"] for f in p["findings"]} <= {"OPEN_AREA"}
            and p.get("dxf_roundtrip", {}).get("passed")
            and p["metrics"]["metal_components"] == 1
            for p in panels
        )
        checked = all(p["geometry_status"] == "checked_in_supported_scope" for p in panels)
        area = sum(p["metrics"]["metal_area_mm2"] for p in panels)
        reference = {
            "sourceSha256": checksum,
            "panelWidthMm": width,
            "panelHeightMm": height,
            "panels": count,
            "gapMm": GAP,
            "thicknessMm": size["thickness"],
            "densityKgM3": 7850,
            "metalAreaMm2": area,
            "massKg": sum(p["metrics"]["mass_kg"] for p in panels),
            "openAreaPercent": 100 * (1 - area / (width * height * count)),
            "geometryStatus": "checked_in_supported_scope" if passed and checked else "review_required",
            "dxfRoundtrip": all(p.get("dxf_roundtrip", {}).get("passed", False) for p in panels),
        }
        entries.append(
            {
                "id": "atelier-" + identifier,
                "version": 1,
                "title": title,
                "summary": summary,
                "category": "decorative",
                "collection": "atelier",
                "family": family,
                "source": source.name,
                "thumbnail": source.name,
                "sourceSha256": checksum,
                "thumbnailSha256": checksum,
                "polarity": "filled_is_metal",
                "provenance": {
                    "kind": "original_deterministic_design",
                    "reference": "src/oxypanel/decorative_motifs.py:" + identifier,
                },
                "expectedGeometry": reference["geometryStatus"],
                "panels": count,
                "panelWidthMm": width,
                "panelHeightMm": height,
                "reference": reference,
                **({"mounting": mounting} if mounting else {}),
            }
        )
        record = {
            "id": "atelier-" + identifier,
            "passed": passed,
            "svgSymmetricDifferenceMm2": delta,
            "seconds": round(time.perf_counter() - started, 3),
            "panels": [
                {
                    "index": p["index"],
                    "status": p["geometry_status"],
                    "metrics": p["metrics"],
                    "findings": p["findings"],
                    "dxfRoundtrip": p.get("dxf_roundtrip"),
                    "dxfSha256": p.get("dxf_sha256"),
                }
                for p in panels
            ],
        }
        evidence.append(record)
        print(
            json.dumps(
                {
                    "id": identifier,
                    "passed": passed,
                    "openPercent": round(reference["openAreaPercent"], 1),
                    "findings": [[f["code"] for f in p["findings"]] for p in panels],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    result = {
        "kind": "DecorativeCorpusVerification",
        "schemaVersion": 1,
        "generator": "oxypanel.decorative_motifs",
        "versions": {p: importlib.metadata.version(p) for p in ("shapely", "ezdxf", "svgpathtools")},
        "passed": all(r["passed"] for r in evidence),
        "entries": evidence,
    }
    (out / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    (out / "entries.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
    if install:
        if not result["passed"]:
            raise RuntimeError("Le corpus comporte des cas à revoir ; installation refusée")
        path = ROOT / "src/oxypanel/data/motifs/catalog.json"
        catalog = json.loads(path.read_text())
        previous = {x["id"]: x for x in catalog["entries"]}
        for row in entries:
            old = previous.get(row["id"])
            if old:
                row["version"] = old["version"] + (old["sourceSha256"] != row["sourceSha256"])
        catalog["entries"] = entries + [x for x in catalog["entries"] if x.get("collection") != "atelier"]
        validate_catalog(catalog)
        for row in entries:
            for destination in (ROOT / "examples", path.parent / "sources"):
                shutil.copyfile(out / row["source"], destination / row["source"])
        path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = generate(args.out, args.install)
    raise SystemExit(0 if result["passed"] else 1)
