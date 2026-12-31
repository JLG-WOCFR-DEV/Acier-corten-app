import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import time
from shapely.geometry import box
from . import __version__
from .model import IMAGE_SUFFIXES, Settings, InputError
from .svg import read_svg, write_svg
from .dxf import read_dxf, write_dxf
from .dxf_check import inspect, refusal
from .geometry import split_panels, analyze, analysis_rules, polygons
from .raster import vectorize
from .report import write_html
from .verdict import combine as combine_verdicts


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def panel_rules(rules, report, index):
    """Rules of one panel: the corners of a straightened photograph weigh on each panel differently."""
    if "corner_placement" not in report:
        return rules
    return {**rules, "corner_placement": report["corner_placement"][index-1]}


def process(source, out, settings, mesh=False, mesh_size=40, threshold=128, invert=False,
            *, import_origin=None, source_root=None, input_version=None, import_framing=None, raster_options=None,
            site=None, replay_corners=True):
    """`site` : bloc « Site et pose » des indicateurs de tenue hors projet ; un projet (`source_root`) lit le sien.
    `replay_corners` : mesurer ce que la contrainte doit au placement des coins d'une photo redressée."""
    from .raster_cleanup import validate as validate_raster, clean
    raster_options = validate_raster(raster_options if raster_options is not None else {'threshold':threshold,'invert':invert})
    if raster_options['threshold'] != threshold or raster_options['invert'] != invert:
        raise InputError('Réglages image incohérents', code='schema')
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
    if suffix in IMAGE_SUFFIXES:
        from .source_import import metadata, uniform_mapping
        dimensions = metadata(source)
        if dimensions['status'] == 'known' and import_framing is None:
            uniform_mapping([0,0,dimensions['width'],dimensions['height']],settings.width_mm,settings.panel_height_mm)
        traced = out/"traced.svg"
        report["raster"] = vectorize(source,traced,threshold,not invert,repair=True,
                                     reading=raster_options.get("reading","light"))
        if import_framing is not None:
            from .import_framing import read_framed
            geometry, framed = read_framed(traced, dimensions, settings, import_framing)
            scale = framed['physical_mapping']['mm_per_unit']
        else:
            geometry = read_svg(traced,settings.width_mm,settings.panel_height_mm,settings.tolerance_mm)
            scale = settings.width_mm/report["raster"]["width_px"]
        report["raster"]["mm_per_pixel_y"] = scale
        report["raster"]["mm_per_pixel"] = scale
        if (input_version or {}).get("straightening"):
            # Straightening enlarges the far side: the detail is that of the photograph there.
            report["raster"]["photo_mm_per_pixel"] = scale/input_version["straightening"]["density"]
        from .image_reading import assess
        from .raster import normalized_image
        with normalized_image(source) as picture:
            doubt = assess(picture, raster_options,
                           framed["framing"]["visible_input_box"] if import_framing is not None else None)
        if doubt:
            report["raster"]["reading_doubt"] = doubt
        geometry, report['raster_cleanup'] = clean(geometry, raster_options, settings)
        report['raster_cleanup']['source_sha256'] = report['source']['sha256']
    elif suffix == ".svg" and import_framing is not None:
        from .source_import import metadata
        from .import_framing import mapping as framing_mapping, transform as framing_transform
        dimensions = metadata(source)
        framed = framing_mapping(dimensions, settings, import_framing)
        _, _, sw, sh = dimensions['viewport']
        scale = framed['physical_mapping']['mm_per_unit']
        geometry, report['svg_read'] = read_svg(source, sw, sh, settings.tolerance_mm/scale, return_report=True)
        geometry = framing_transform(geometry, framed, settings)
    elif suffix == ".svg":
        geometry, report['svg_read'] = read_svg(source,settings.width_mm,settings.panel_height_mm,
                                              settings.tolerance_mm,return_report=True)
    elif suffix == ".dxf":
        geometry = read_dxf(source,settings.panel_height_mm,settings.tolerance_mm)
        if not box(0,0,settings.width_mm,settings.panel_height_mm).buffer(settings.tolerance_mm).covers(geometry):
            raise InputError("Le DXF dépasse le format de panneau déclaré.")
    else:
        raise InputError("Formats acceptés : SVG, DXF, PNG, JPEG, WebP.")
    from .source_import import record_contract
    report['source_import'] = record_contract(source, out, settings, raster_options, geometry,
        origin=import_origin, source_root=source_root, input_version=input_version, vectorization=report.get('raster'),
        framing=import_framing, cleanup=report.get('raster_cleanup'))
    if report['source_import']['input']['sha256'] != report['source']['sha256']:
        raise InputError('Source modifiée pendant l’import : recommencer avec un fichier stable.')
    previews = []
    pieces = split_panels(geometry,settings)
    report["composition"] = {"source_metal_area_mm2":geometry.area,
        "metal_removed_in_gaps_mm2":max(0,geometry.area-sum(p.area for p in pieces)),
        "note":"Les intervalles entre panneaux sont des zones supprimées de l'image maîtresse."}
    rules = None
    if source_root is not None:
        from .cutting_workflow import project_rules
        rules = project_rules(source_root, settings)
    elif site is not None:
        rules = analysis_rules(settings, site=site)
    if "raster" in report:
        rules = {**(rules or analysis_rules(settings)), "source_mm_per_pixel":
                 report["raster"].get("photo_mm_per_pixel", report["raster"]["mm_per_pixel"])}
        if "reading_doubt" in report["raster"]:
            rules["image_reading"] = report["raster"]["reading_doubt"]
    if replay_corners and source_root is not None and import_framing is not None and "raster" in report:
        from .straighten import corner_spread
        spread = corner_spread(source_root, input_version, settings, import_framing, raster_options, rules)
        if spread:
            report["corner_placement"] = spread
    for i,g in enumerate(pieces,1):
        panel = analyze(g,settings,panel_rules(rules,report,i))
        panel["index"] = i
        base = out/f"panel-{i:02d}"
        preview = write_svg(base.with_suffix(".svg"),g,settings.panel_width_mm,settings.panel_height_mm)
        previews.append(preview)
        base.with_suffix(".wkt").write_text(g.wkt)
        if panel["geometry_status"] != "rejected":
            dxf = base.with_suffix(".dxf")
            # Workshop DXF: true arcs, checked by the reread; a file that does not reread exactly
            # is written again with finer arcs, then with plain vertices, which decide.
            for arcs in (settings.tolerance_mm/4, settings.tolerance_mm/8, None):
                write_dxf(dxf,g,settings.panel_height_mm,arc_tolerance_mm=arcs)
                panel["dxf_roundtrip"], panel["dxf_arcs"] = inspect(dxf, g, settings.panel_height_mm, settings.tolerance_mm,
                                                                    return_arcs=True)
                if panel["dxf_roundtrip"]["passed"]:
                    break
            if not panel["dxf_roundtrip"]["passed"]:
                raise InputError(refusal(f"Panneau {i}", panel["dxf_roundtrip"]), code="dxf_check")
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
    report["verdict"] = combine_verdicts([panel["verdict"] for panel in report["panels"]])
    report["elapsed_seconds"] = time.perf_counter()-started
    report["artifacts"] = {str(p.relative_to(out)):sha(p) for p in sorted(out.rglob("*")) if p.is_file()}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
    write_html(out/"report.html",report,previews)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Acier-corten-app : contrôle expérimental, sans certification ni accord atelier.")
    sub = parser.add_subparsers(dest="command",required=True)
    p = sub.add_parser("analyze")
    p.add_argument("source")
    p.add_argument("--out",required=True)
    p.add_argument("--width",type=float,default=900)
    p.add_argument("--height",type=float,default=1800)
    p.add_argument("--panels",type=int,default=1)
    p.add_argument("--gap",type=float,default=30)
    p.add_argument("--thickness",type=float,default=3)
    p.add_argument("--tolerance",type=float,default=.15)
    p.add_argument("--ligament-alert",type=float,default=8)
    p.add_argument("--hole-alert",type=float,default=3)
    p.add_argument("--threshold",type=int,default=128)
    p.add_argument("--invert",action="store_true")
    p.add_argument("--reading",choices=("light","red_green","red_blue"))
    p.add_argument('--dust-area-mm2', type=float)
    p.add_argument('--smoothing-mm', type=float)
    p.add_argument('--simplify-mm', type=float)
    p.add_argument("--mesh",action="store_true")
    p.add_argument("--mesh-size",type=float,default=40)
    deck = sub.add_parser("solver-decks")
    deck.add_argument("mesh")
    deck.add_argument("--out",required=True)
    deck.add_argument("--thickness",type=float,default=3)
    deck.add_argument("--pressure",type=float,default=.0000001)
    solid = sub.add_parser('step-export', help='Solide STEP du panneau appliqué, pour un assemblage 3D')
    solid.add_argument('--project', required=True)
    solid.add_argument('--panel', type=int, default=1)
    solid.add_argument('--out', required=True, help='Nouveau fichier .step, hors du projet')
    sub.add_parser('doctor')
    review = sub.add_parser('review-inspect')
    review.add_argument('--package', required=True)
    comparison = sub.add_parser('comparison-inspect')
    comparison.add_argument('--package', required=True)
    backup = sub.add_parser('project-backup')
    backup.add_argument('--project', required=True)
    backup.add_argument('--out', required=True)
    restored = sub.add_parser('project-restore')
    restored.add_argument('--archive', required=True)
    restored.add_argument('--out', required=True)
    inspected = sub.add_parser('project-backup-inspect')
    inspected.add_argument('--archive', required=True)
    versions = sub.add_parser('installation-list')
    versions.add_argument('--prefix', required=True)
    recovered = sub.add_parser('installation-recover')
    recovered.add_argument('--prefix', required=True)
    activated = sub.add_parser('installation-activate')
    activated.add_argument('--prefix', required=True)
    activated.add_argument('--release', help='Identifiant à activer ; précédente version si omis')
    for name in ('mechanical-run', 'mechanical-study'):
        mechanical = sub.add_parser(name)
        mechanical.add_argument('--case', required=True)
        mechanical.add_argument('--solver', choices=('aster','calculix'), required=True)
        mechanical.add_argument('--out', required=True)
    advanced = sub.add_parser("mechanical-stability", help="Modes de flambement et cycle élastique de poids propre")
    advanced.add_argument("--run", required=True, help="Calcul linéaire vérifié ou étude de convergence statique")
    advanced.add_argument("--out", required=True)
    advanced.add_argument("--imperfection-mm", required=True, type=float)
    advanced.add_argument("--shape", choices=("global_quadratic_bow","mode_1"), default="global_quadratic_bow")
    advanced.add_argument("--modes-only", action="store_true")
    comparison = sub.add_parser('mechanical-compare')
    comparison.add_argument('--study-a', required=True)
    comparison.add_argument('--study-b', required=True)
    comparison.add_argument('--out', required=True)
    variant = sub.add_parser('variant-study-create')
    variant.add_argument('--project', required=True)
    variant.add_argument('--panel', type=int, required=True)
    variant.add_argument('--solver', choices=('aster', 'calculix'), required=True)
    variant.add_argument('--mode', choices=('run', 'study'), required=True)
    variant.add_argument('--thicknesses', required=True, help='Valeurs en mm séparées par des virgules, de 2 à 8')
    for name in ('variant-study-launch', 'variant-study-resume'):
        action = sub.add_parser(name)
        action.add_argument('--project', required=True)
        action.add_argument('--study', required=True)
    exported = sub.add_parser('variant-study-export')
    exported.add_argument('--project', required=True)
    exported.add_argument('--study', required=True)
    exported.add_argument('--out', required=True)
    packet = sub.add_parser('mechanical-pack')
    packet.add_argument('--case', required=True)
    packet.add_argument('--out', required=True)
    remote = sub.add_parser('remote-submit')
    remote.add_argument('--case', required=True)
    remote.add_argument('--connection', required=True)
    remote.add_argument('--solver', choices=('aster','calculix'), required=True)
    remote.add_argument('--out', required=True)
    for name in ('remote-status','remote-fetch'):
        remote = sub.add_parser(name)
        remote.add_argument('folder')
    args = parser.parse_args(argv)
    try:
        if args.command == 'doctor':
            from .doctor import diagnose
            result = diagnose()
        elif args.command == 'step-export':
            from . import projects
            from .panel_export import export_step
            result = export_step(args.project, args.panel, args.out, projects.load(args.project)[1]['active_revision'])
        elif args.command == 'review-inspect':
            from .review_package import inspect_review
            result = inspect_review(args.package)
        elif args.command == 'comparison-inspect':
            from .project_comparison_package import inspect_package
            result = inspect_package(args.package)
        elif args.command == 'project-backup':
            from .project_backup import backup_project
            result = backup_project(args.project,args.out)
        elif args.command == 'project-restore':
            from .project_backup import restore_project
            result = restore_project(args.archive,args.out)
        elif args.command == 'project-backup-inspect':
            from .project_backup import inspect_backup
            result = inspect_backup(args.archive)
        elif args.command in ('installation-list','installation-activate','installation-recover'):
            from .releases import listing, activate, recover
            if args.command=='installation-list':
                result=listing(args.prefix)
            elif args.command=='installation-recover':
                result=recover(args.prefix)
            else:
                result=activate(args.prefix,args.release)
        elif args.command == 'mechanical-pack':
            from .transport import pack_case
            result = pack_case(args.case,args.out)
        elif args.command == 'remote-submit':
            from .transport import remote_submit
            result = remote_submit(args.case,args.connection,args.solver,args.out)
        elif args.command in ('remote-status','remote-fetch'):
            from .transport import remote_status
            result = remote_status(args.folder,fetch=args.command=='remote-fetch')
        elif args.command in ('mechanical-run', 'mechanical-study'):
            from .mechanical import run_case, run_study
            result = (run_case if args.command == 'mechanical-run' else run_study)(args.case,args.solver,args.out)
        elif args.command == "mechanical-stability":
            from .stability import study
            result = study(args.run,args.out,args.imperfection_mm,args.shape,args.modes_only)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            if args.modes_only:
                return 0 if result["buckling_status"] == "completed" else 3
            if "levels" in result:
                return 0 if result["convergence"] == result["stress_convergence"] == "converged" else 4
            return 0 if result["buckling_status"] in ("completed","not_applicable") and result["numerical_status"]=="force_balance_checked" else 4
        elif args.command == 'mechanical-compare':
            from .mechanical_study import compare_studies
            result = compare_studies(args.study_a,args.study_b,args.out)
        elif args.command == 'variant-study-create':
            from .variant_study import create_from_project
            try:
                thicknesses = [float(item) for item in args.thicknesses.split(',')]
            except ValueError as exc:
                raise InputError('Liste d’épaisseurs illisible') from exc
            result = create_from_project(args.project, args.panel, args.solver, args.mode, thicknesses)
        elif args.command == 'variant-study-launch':
            from .variant_study import launch_from_project
            result = launch_from_project(args.project, args.study)
        elif args.command == 'variant-study-resume':
            from .variant_study import resume_from_project
            result = resume_from_project(args.project, args.study)
        elif args.command == 'variant-study-export':
            from .variant_study import export_from_project
            result = export_from_project(args.project, args.study, args.out)
        elif args.command == "solver-decks":
            from .solvers import write_decks
            if args.thickness <= 0 or args.pressure <= 0:
                raise InputError("Épaisseur et pression strictement positives requises.")
            result = write_decks(args.mesh,args.out,args.thickness,args.pressure)
        else:
            settings = Settings(panel_width_mm=args.width,panel_height_mm=args.height,panels=args.panels,
                gap_mm=args.gap,thickness_mm=args.thickness,tolerance_mm=args.tolerance,
                ligament_alert_mm=args.ligament_alert,hole_alert_mm=args.hole_alert)
            raster = {'threshold':args.threshold, 'invert':args.invert}
            for key in ('reading', 'dust_area_mm2', 'smoothing_mm', 'simplify_mm'):
                if getattr(args, key) is not None:
                    raster[key] = getattr(args, key)
            result = process(args.source,args.out,settings,args.mesh,args.mesh_size,args.threshold,args.invert,
                             raster_options=raster)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if result.get('execution_status') in ('failed','cancelled','timed_out','interrupted','partial','connection_interrupted_or_submission_unknown'):
            return 3
        focus = getattr(args, 'study', None)
        launched = next((item for item in result.get('variant_studies', []) if item.get('id') == focus), None) if focus else None
        if launched and args.command in ('variant-study-launch', 'variant-study-resume') and not launched.get('batch_complete'):
            return 3
        if result.get('numerical_status') in ('insufficient','not_converged'):
            return 4
        return 0
    except (InputError,ValueError,OSError) as exc:
        print(json.dumps({"status":"rejected","reason":str(exc)},ensure_ascii=False),file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
