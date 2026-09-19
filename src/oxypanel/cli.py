import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from shapely.geometry import box
from . import __version__
from .model import Settings, InputError
from .svg import read_svg, write_svg
from .dxf import read_dxf, write_dxf, compare
from .geometry import split_panels, analyze, polygons
from .raster import vectorize
from .report import write_html


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def process(source, out, settings, mesh=False, mesh_size=40, threshold=128, invert=False):
    source,out = Path(source).resolve(),Path(out).resolve()
    if not source.is_file():
        raise InputError(f"Source introuvable : {source}")
    # Never silently overwrite a previous report or production-like artifact.
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise InputError("Le dossier de sortie doit être vide : utiliser un nouveau dossier pour préserver la traçabilité.")
    started = time.perf_counter()
    report = {"schema_version":1,"worker_version":__version__,"created_utc":datetime.now(timezone.utc).isoformat(),
        "source":{"name":source.name,"sha256":sha(source)},"settings":asdict(settings),
        "supplier_profile_confirmed":False,"mechanical_status":"not_evaluated","panels":[],
        "versions":{p:importlib.metadata.version(p) for p in ("shapely","ezdxf","vtracer","svgpathtools")}}
    suffix = source.suffix.lower()
    if suffix in (".png",".jpg",".jpeg"):
        traced = out/"traced.svg"
        report["raster"] = vectorize(source,traced,threshold,not invert)
        report["raster"]["mm_per_pixel_y"] = settings.panel_height_mm/report["raster"]["height_px"]
        geometry = read_svg(traced,settings.width_mm,settings.panel_height_mm,settings.tolerance_mm)
    elif suffix == ".svg":
        geometry = read_svg(source,settings.width_mm,settings.panel_height_mm,settings.tolerance_mm)
    elif suffix == ".dxf":
        geometry = read_dxf(source,settings.panel_height_mm,settings.tolerance_mm)
        if not box(0,0,settings.width_mm,settings.panel_height_mm).buffer(settings.tolerance_mm).covers(geometry):
            raise InputError("Le DXF dépasse le format de panneau déclaré.")
    else:
        raise InputError("Formats acceptés : SVG, DXF, PNG, JPEG.")
    previews = []
    pieces = split_panels(geometry,settings)
    report["composition"] = {"source_metal_area_mm2":geometry.area,
        "metal_removed_in_gaps_mm2":max(0,geometry.area-sum(p.area for p in pieces)),
        "note":"Les intervalles entre panneaux sont des zones supprimées de l'image maîtresse."}
    for i,g in enumerate(pieces,1):
        panel = analyze(g,settings); panel["index"] = i
        base = out/f"panel-{i:02d}"
        preview = write_svg(base.with_suffix(".svg"),g,settings.panel_width_mm,settings.panel_height_mm)
        previews.append(preview)
        base.with_suffix(".wkt").write_text(g.wkt)
        if panel["geometry_status"] != "rejected":
            dxf = base.with_suffix(".dxf")
            write_dxf(dxf,g,settings.panel_height_mm)
            reread = read_dxf(dxf,settings.panel_height_mm,settings.tolerance_mm)
            panel["dxf_roundtrip"] = compare(g,reread,settings.tolerance_mm)
            if not panel["dxf_roundtrip"]["passed"]:
                raise InputError("Échec de la comparaison DXF : export non validé.")
            panel["dxf_file"] = dxf.name
            panel["dxf_sha256"] = sha(dxf)
            panel["export_purpose"] = "review_only_not_approved_for_manufacturing"
        if mesh and len(polygons(g)) == 1 and g.is_valid:
            mesh_dir = out/f"mesh-{i:02d}"
            try:
                completed = subprocess.run([sys.executable,"-m","oxypanel.mesh_worker",str(base.with_suffix('.wkt')),
                    str(mesh_dir),"--size",str(mesh_size),"--height",str(settings.panel_height_mm)],
                    capture_output=True,text=True,timeout=120)
                mesh_dir.mkdir(exist_ok=True)
                (mesh_dir/"process.log").write_text(completed.stdout+completed.stderr)
                if completed.returncode != 0:
                    panel["mesh"] = {"status":"failed","returncode":completed.returncode}
                else:
                    panel["mesh"] = json.loads((mesh_dir/"quality.json").read_text())
            except subprocess.TimeoutExpired:
                panel["mesh"] = {"status":"timeout","limit_seconds":120}
        report["panels"].append(panel)
    report["elapsed_seconds"] = time.perf_counter()-started
    report["artifacts"] = {str(p.relative_to(out)):sha(p) for p in sorted(out.rglob("*")) if p.is_file()}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
    write_html(out/"report.html",report,previews)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Acier-corten-app : contrôle expérimental, sans certification ni accord atelier.")
    sub = parser.add_subparsers(dest="command",required=True)
    p = sub.add_parser("analyze")
    p.add_argument("source"); p.add_argument("--out",required=True)
    p.add_argument("--width",type=float,default=900); p.add_argument("--height",type=float,default=1800)
    p.add_argument("--panels",type=int,default=1); p.add_argument("--gap",type=float,default=30)
    p.add_argument("--thickness",type=float,default=3); p.add_argument("--tolerance",type=float,default=.15)
    p.add_argument("--ligament-alert",type=float,default=8); p.add_argument("--hole-alert",type=float,default=3)
    p.add_argument("--threshold",type=int,default=128); p.add_argument("--invert",action="store_true")
    p.add_argument("--mesh",action="store_true"); p.add_argument("--mesh-size",type=float,default=40)
    deck = sub.add_parser("solver-decks")
    deck.add_argument("mesh"); deck.add_argument("--out",required=True)
    deck.add_argument("--thickness",type=float,default=3); deck.add_argument("--pressure",type=float,default=.0000001)
    args = parser.parse_args(argv)
    try:
        if args.command == "solver-decks":
            from .solvers import write_decks
            if args.thickness <= 0 or args.pressure <= 0:
                raise InputError("Épaisseur et pression strictement positives requises.")
            result = write_decks(args.mesh,args.out,args.thickness,args.pressure)
        else:
            settings = Settings(panel_width_mm=args.width,panel_height_mm=args.height,panels=args.panels,
                gap_mm=args.gap,thickness_mm=args.thickness,tolerance_mm=args.tolerance,
                ligament_alert_mm=args.ligament_alert,hole_alert_mm=args.hole_alert)
            result = process(args.source,args.out,settings,args.mesh,args.mesh_size,args.threshold,args.invert)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    except (InputError,ValueError,OSError) as exc:
        print(json.dumps({"status":"rejected","reason":str(exc)},ensure_ascii=False),file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
