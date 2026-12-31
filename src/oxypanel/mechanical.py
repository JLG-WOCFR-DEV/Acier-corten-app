"""Mechanical CLI workflow: immutable evidence, explicit states, no solver fallback."""
from dataclasses import replace
from datetime import datetime, timezone
import html
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import numpy as np
from shapely import normalize as normalize_geometry
from .mechanical_case import MechanicalCase, read_geometry, read_json, write_json, digest, file_digest
from .mechanical_decks import write_case_decks
from .mechanical_results import normalize
from .mechanical_study import sample_positions, sample_fields, navier_reference, check_analytical, relative_change, TOLERANCES
from .solver_runner import execute, IMAGES
from .contour_detail import simplify_contours
from .model import InputError
from .dxf import write_dxf, read_dxf, compare
from .svg import write_svg
from .failure_diagnostics import MechanicalFailure, mesh_process_failure, mesh_quality_failure, prefixed, failure_html


def _engine_identity():
    return digest({p.name:file_digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))})


_ENGINE_AT_IMPORT = _engine_identity()


def physical_digest(case, geometry):
    return digest({'geometry_wkb': normalize_geometry(geometry).wkb_hex,
                   **{k: v for k,v in case.to_dict().items() if k in
                      ('width_mm','height_mm','thickness_mm','support','loads','material','units','source_coordinates')}})


def manifest(out):
    write_json(out/'manifest.json', {'schema_version': 1, 'files': {
        str(p.relative_to(out)): file_digest(p) for p in sorted(out.rglob('*')) if p.is_file() and p != out/'manifest.json'}})


def write_report(out, data, title):
    from .mechanical_limits import limits_html
    final_results=data['runs'][-1].get('results',{}) if data.get('runs') else data.get('results',{})
    assessment=limits_html(final_results['model_assessment']) if final_results.get('model_assessment') else ''
    rows = ''
    if 'runs' in data:
        for index, run in enumerate(data['runs'],1):
            result = run.get('results', {})
            rows += f'<tr><td><a href="{html.escape(run["directory"])}/report.html">{index}</a></td><td>{run["mesh_size_mm"]:g}</td><td>{html.escape(run["execution_status"])}</td><td>{result.get("max_displacement_mm", "—")}</td></tr>'
    curve = ''
    points = [(r['mesh_size_mm'], r.get('results',{}).get('max_displacement_mm')) for r in data.get('runs',[])]
    points = [(h,u) for h,u in points if u is not None]
    if len(points) > 1:
        hmax,umax = max(x[0] for x in points),max(x[1] for x in points)
        coords = ' '.join(f'{40+500*h/hmax:.2f},{210-180*u/(umax or 1):.2f}' for h,u in points)
        curve = f'<figure><svg viewBox="0 0 600 250" role="img" aria-label="Convergence : déplacement maximal selon taille de maille"><path d="M40 20V210H560" fill="none" stroke="#526076"/><polyline points="{coords}" fill="none" stroke="#ad5838" stroke-width="3"/><text x="45" y="245">Taille de maille : 0 → {hmax:g} mm ; déplacement : 0 → {umax:.6g} mm</text></svg></figure>'
    payload = html.escape(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False))
    preview = '<img src="geometry.svg" alt="Géométrie calculée" style="max-width:320px;max-height:450px">' if (out/'geometry.svg').exists() else ''
    (out/'report.html').write_text(f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{html.escape(title)}</title>
<style>body{{font:16px system-ui;max-width:1050px;margin:40px auto;padding:0 24px;color:#233047;background:#f7f6f2}}h1{{color:#7b3e2b}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:20px}}table{{border-collapse:collapse;width:100%}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #ccd0d5}}svg{{max-width:650px}}.notice{{border-left:4px solid #ad5838;padding:16px;background:#fff}}</style>
<h1>{html.escape(title)}</h1><p class="notice">Calcul expérimental élastique linéaire. Qualification physique : non évaluée. Les appuis idéaux ne représentent pas le cadre ni les fixations réels.</p>
<p>Exécution : <strong>{html.escape(data.get('execution_status','—'))}</strong> · Vérification numérique : <strong>{html.escape(data['numerical_status'])}</strong></p>
{failure_html(data)}{assessment}{preview}{curve}{'<table><tr><th>Niveau</th><th>Maille (mm)</th><th>Exécution</th><th>Déplacement maximal (mm)</th></tr>'+rows+'</table>' if rows else ''}
<p><a href="manifest.json">Empreintes des fichiers</a></p><details open><summary>Hypothèses, résultats, contrôles et provenance</summary><pre>{payload}</pre></details></html>''')


def make_mesh(case, source, out):
    attempts = []
    # Bounded strategies, unchanged acceptance thresholds. A retry never changes the contours:
    # only the case's explicit contour_detail does, within its recorded tolerance.
    algorithms = (case.mesh.algorithm, 5 if case.mesh.algorithm == 6 else 6, case.mesh.algorithm)
    for index, algorithm in enumerate(algorithms, 1):
        refine = index == 3
        if refine and not any(a['quality']['minimum_angle_deg'] <= 1 for a in attempts):
            break
        dest = out/f'mesh-attempt-{index}'
        dest.mkdir()
        args = [sys.executable,'-m','oxypanel.mesh_worker',str(source),str(dest),'--height',str(case.height_mm),
                '--size',str(case.mesh.size_mm),'--algorithm',str(algorithm),'--max-triangles',str(case.mesh.max_triangles)]
        if refine:
            args.append('--refine-short-edges')
        if case.mesh.local_size_mm is not None:
            args += ['--local-size',str(case.mesh.local_size_mm),'--refine-distance',str(case.mesh.refine_distance_mm)]
        if case.mesh.size_source_policy != 'legacy':
            args += ['--size-source-policy',case.mesh.size_source_policy]
        if case.mesh.contour_order != 'source':
            args += ['--contour-order',case.mesh.contour_order]
        if case.mesh.contour_detail != 'exact':
            args += ['--contour-detail',case.mesh.contour_detail]
        try:
            result = subprocess.run(args,capture_output=True,text=True,timeout=case.mesh.timeout_seconds)
            (dest/'process.log').write_text(result.stdout+result.stderr)
        except subprocess.TimeoutExpired as exc:
            (dest/'process.log').write_bytes((exc.stdout or b'')+(exc.stderr or b''))
            attempts.append({'directory':dest.name,'algorithm':algorithm,'status':'timed_out'})
            write_json(out/'mesh-attempts.json',attempts)
            raise TimeoutError('Délai de maillage dépassé') from exc
        entry = {'directory':dest.name,'algorithm':algorithm,'return_code':result.returncode}
        if result.returncode:
            failure=mesh_process_failure(result.stdout+result.stderr, f'{dest.name}/process.log')
            entry.update(status='failed',failure_diagnostic=failure)
            attempts.append(entry)
            write_json(out/'mesh-attempts.json',attempts)
            # Missing library, resource limit, invalid geometry: not an algorithm issue.
            raise MechanicalFailure(failure)
        mesh = read_json(dest/'mesh.json')
        # The final quality file also includes time spent writing the large mesh.
        mesh['quality'] = read_json(dest/'quality.json')
        entry['quality']=mesh['quality']
        attempts.append(entry)
        write_json(out/'mesh-attempts.json',attempts)
        if mesh['quality']['passed_basic_checks']:
            return mesh, dest
    raise MechanicalFailure(mesh_quality_failure(attempts))


def run_case(case_path, solver, out, *, override=None, progress=None):
    if solver not in IMAGES:
        raise InputError('Solveur inconnu')
    case, source = MechanicalCase.load(case_path)
    case = override or case
    case.validate_solver(solver)
    geometry = read_geometry(case, source)
    out = Path(out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    started = time.perf_counter()
    record = {'schema_version':1,'kind':'MechanicalRun','created_utc':datetime.now(timezone.utc).isoformat(),
              'case':case.to_dict(),'solver':solver,'execution_status':'prepared','numerical_status':'not_evaluated',
              'qualification_status':'not_evaluated','physical_sha256':physical_digest(case,geometry),
              'source_sha256':file_digest(source),'timings':{},'artifacts':{},
              'versions':{'python':sys.version.split()[0], **{p:importlib.metadata.version(p) for p in ('acier-corten-app','numpy','shapely')}}}
    record['engine_sha256'] = _ENGINE_AT_IMPORT
    record['engine_files_match_loaded'] = _engine_identity() == _ENGINE_AT_IMPORT
    record['input_sha256'] = digest({'case':case.to_dict(),'source_sha256':record['source_sha256'],'solver':solver})
    from .mechanical_reuse import checked_previous, copy_verified
    cached = checked_previous(out, record) if record["engine_files_match_loaded"] else None
    if cached is not None:
        folder, files, mesh_path, prior, same = cached
        if same:
            if progress:
                progress({'stage':'reuse', 'message':'Vérification du calcul enregistré'})
            try:
                copy_verified(folder, files, out, files)
            except (OSError, ValueError):
                cached = None
            else:
                elapsed = time.perf_counter()-started
                record = {**prior, "reused_utc":record["created_utc"], "reused_run_sha256":files["run.json"],
                          "reused_from":str(folder.relative_to(folder.parents[2])), "original_timings":prior.get("original_timings",prior["timings"]),
                          "timings":{"reuse_seconds":elapsed, "total_seconds":elapsed, "solver_seconds":0}}
                write_json(out/'run.json', record)
                write_report(out, record, case.name)
                manifest(out)
                return record
    write_json(out/'run.json',record)
    try:
        saved_source = out/('source'+source.suffix.lower())
        shutil.copyfile(source,saved_source)
        write_json(out/'case.json',replace(case,source=saved_source.name,source_sha256=file_digest(saved_source)).to_dict())
        (out/'geometry.wkt').write_text(geometry.wkt)
        write_svg(out/'geometry.svg',geometry,case.width_mm,case.height_mm)
        write_dxf(out/'geometry.dxf',geometry,case.height_mm)
        record['dxf_roundtrip'] = compare(geometry,read_dxf(out/'geometry.dxf',case.height_mm),.01)
        if not record['dxf_roundtrip']['passed']:
            raise InputError('Relecture DXF non conforme')
        record['dxf_sha256']=file_digest(out/'geometry.dxf')
        record['execution_status']='running'
        write_json(out/'run.json',record)
        mark = time.perf_counter()
        if progress:
            progress({'stage':'mesh', 'message':'Maillage du panneau'})
        if cached:
            mesh_dir = out / mesh_path.parent
            names = [n for n in files if n.startswith("mesh-attempt-") or n == "mesh-attempts.json"]
            try:
                copy_verified(folder, files, out, names)
                mesh = read_json(out / mesh_path)
                mesh["quality"] = read_json(mesh_dir / "quality.json")
                record["reused_mesh_sha256"] = files[str(mesh_path)]
            except (OSError, ValueError):
                cached = None
        if not cached:
            mesh, mesh_dir = make_mesh(case, out/'geometry.wkt', out)
        record['timings']['mesh_seconds']=time.perf_counter()-mark
        record['mesh']=mesh['quality']
        record['artifacts']['mesh']=str(mesh_dir.relative_to(out)/'mesh.json')
        mark=time.perf_counter()
        load_meta=write_case_decks(case,mesh,out/'decks')
        # Independent geometry integral, including cutouts, after the single Y flip.
        # Recomputed here from the exact contours: the mesh worker's own record is not trusted.
        meshed, detail = simplify_contours(geometry, case.mesh.contour_detail)
        record['contour_detail'] = detail
        theoretical_force = np.array(case.surface_traction())*meshed.area
        centroid = [meshed.centroid.x,case.height_mm-meshed.centroid.y,0]
        theoretical_moment = np.cross(centroid,theoretical_force)
        if not np.allclose(load_meta['applied_force_N'],theoretical_force,rtol=1e-7,atol=1e-12) or not np.allclose(load_meta['applied_moment_Nmm'],theoretical_moment,rtol=1e-7,atol=1e-10):
            raise InputError('Les charges maillées ne correspondent pas à l’intégrale géométrique indépendante')
        record['theoretical_load']={'force_N':theoretical_force.tolist(),'moment_Nmm':theoretical_moment.tolist(),'origin_mm':[0,0,0],
                                    'pressure_convention':'traction uniforme sur le métal restant ; aucun coefficient automatique d’ajourage'}
        record['timings']['prepare_seconds']=time.perf_counter()-mark
        if progress:
            progress({'stage':'solver', 'message':'Exécution du solveur'})
        run=execute(out/'decks',solver,case.resources)
        record['solver_execution']=run
        record['execution_status']=run['execution_status']
        record['timings']['solver_seconds']=run['wall_seconds_including_container']
        if run['execution_status'] != 'completed':
            record['reason']=run.get('reason','Échec solveur')
            if run.get('failure_diagnostic'):
                record['failure_diagnostic']=prefixed(run['failure_diagnostic'], f'decks/{solver}')
        else:
            if progress:
                progress({'stage':'fields', 'message':'Extraction des champs de déplacement et de contrainte'})
            mark=time.perf_counter()
            summary,fields=normalize(case,mesh,out/'decks',solver)
            write_json(out/'fields.json',fields)
            samples=sample_fields(mesh,fields,sample_positions(case,geometry,meshed))
            write_json(out/'samples.json',samples)
            record['artifacts'].update(fields='fields.json',samples='samples.json')
            record['results']=summary
            record['numerical_status']=summary['numerical_status']
            reference=check_analytical(navier_reference(case,geometry),samples)
            if reference:
                record['analytical']=reference
                if reference.get('applicable') and not reference['passed']:
                    record['numerical_status']='insufficient'
            record['timings']['extraction_seconds']=time.perf_counter()-mark
    except KeyboardInterrupt:
        record.update(execution_status='cancelled',numerical_status='not_evaluated',reason='Annulé par l’utilisateur')
    except TimeoutError as exc:
        record.update(execution_status='timed_out',numerical_status='not_evaluated',reason=str(exc))
    except (InputError,OSError,ValueError,KeyError,IndexError) as exc:
        # A successful solver with invalid extraction is not a successful mechanical run.
        record.update(execution_status='failed',numerical_status='insufficient',reason=str(exc))
        if isinstance(exc, MechanicalFailure):
            record['failure_diagnostic']=exc.diagnostic
    finally:
        record['timings']['total_seconds']=time.perf_counter()-started
        write_json(out/'run.json',record)
        write_report(out,record,case.name)
        manifest(out)
    return record


def run_study(case_path, solver, out, *, emit=None, progress=None):
    case,source=MechanicalCase.load(case_path)
    case.validate_solver(solver)
    geometry=read_geometry(case,source)
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    study={'schema_version':1,'kind':'MechanicalStudy','solver':solver,'physical_sha256':physical_digest(case,geometry),
           'case':case.to_dict(),'execution_status':'running','numerical_status':'not_evaluated','qualification_status':'not_evaluated',
           'tolerances':TOLERANCES,'runs':[],'convergence':[],'protocol':'max displacement and common-position field; three levels, at most four; fixed thresholds'}
    previous=None
    try:
        for level in range(case.mesh.max_levels):
            if progress or emit:
                level_event = {'stage':'study-level','level':level+1,'levels_authorized':case.mesh.max_levels,'message':f'niveau {level+1}'}
                if emit:
                    emit(level_event)
                if progress:
                    progress(level_event)
            size=case.mesh.size_mm/2**level
            current=replace(case,mesh=replace(case.mesh,size_mm=size,local_size_mm=case.mesh.local_size_mm/2**level if case.mesh.local_size_mm else None))
            directory=f'level-{level+1}'
            write_json(out/'study.json',study)
            run=run_case(case_path,solver,out/directory,override=current, **({"progress": progress} if progress else {}))
            entry={k:run[k] for k in ('execution_status','numerical_status','input_sha256')}
            entry.update(directory=directory,mesh_size_mm=size)
            for key in ("reused_run_sha256", "reused_mesh_sha256"):
                if key in run:
                    entry[key] = run[key]
            if 'results' in run:
                entry['results']=run['results']
            study['runs'].append(entry)
            if run['execution_status'] != 'completed':
                if run.get('failure_diagnostic'):
                    study['failure_diagnostic']=prefixed(run['failure_diagnostic'],directory)
                study['execution_status']=run['execution_status']
                study['reason']=run.get('reason','Calcul interrompu')
                break
            samples=read_json(out/directory/'samples.json')
            if previous:
                old,old_samples=previous
                a=np.array([x['u_mm'] for x in samples])
                b=np.array([x['u_mm'] for x in old_samples])
                scale=max(np.linalg.norm(a,axis=1).max(),np.linalg.norm(b,axis=1).max())
                field_change=float(np.linalg.norm(a-b,axis=1).max()/scale) if scale else 0.
                change=relative_change(run['results']['max_displacement_mm'],old['results']['max_displacement_mm'])
                study['convergence'].append({'levels':[level,level+1],'characteristic_relative_change':change,'field_relative_change':field_change,
                                             'passed':max(change,field_change)<=.01})
            previous=run,samples
            if level+1>=case.mesh.levels and study['convergence'][-1]['passed'] and run['numerical_status']=='satisfactory':
                study['numerical_status']='satisfactory'
                study['execution_status']='completed'
                break
        else:
            study['execution_status']='completed'
            study['numerical_status']='not_converged'
        if study['execution_status']!='completed':
            study['numerical_status']='insufficient'
    except KeyboardInterrupt:
        study.update(execution_status='cancelled',numerical_status='insufficient',reason='Annulé par l’utilisateur')
    finally:
        if study['execution_status']=='running':
            study.update(execution_status='failed',numerical_status='insufficient')
        write_json(out/'study.json',study)
        write_report(out,study,case.name+' — convergence')
        manifest(out)
    return study
