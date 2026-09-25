"""Frozen, bounded campaign for the original decorative catalogue. No implicit reruns."""
import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import shutil

from oxypanel.mechanical import run_study
from oxypanel.mechanical_case import MechanicalCase, MeshSettings, Resources, Loads, digest, file_digest, write_json, read_json
from oxypanel.mechanical_study import verified_json, TOLERANCES
from oxypanel.model import InputError

ROOT=Path(__file__).resolve().parents[1]
CASES=[('solid','Plaque pleine témoin','01-solid.svg'),('frondes','Frondes jumelles','atelier-frondes.svg'),
       ('fentes','Fentes décalées','atelier-fentes.svg'),('ramures','Ramures — ponts et ramifications','atelier-ramures.svg')]


def prepare(folder):
    folder=Path(folder).resolve();folder.mkdir(parents=True,exist_ok=False)
    (folder/'inputs').mkdir();jobs=[]
    for identifier,title,source_name in CASES:
        source=folder/'inputs'/source_name;shutil.copyfile(ROOT/'examples'/source_name,source)
        case=MechanicalCase(name=title,source=source_name,source_sha256=file_digest(source),width_mm=900,height_mm=1800,thickness_mm=3,
            support='clamped_perimeter',loads=Loads(pressure_MPa=1e-5,application='single_static'),mesh=MeshSettings(size_mm=80,local_size_mm=20,refine_distance_mm=20,levels=3,max_levels=4,max_triangles=200000),
            resources=Resources(cpus=2,memory_mb=3072,timeout_seconds=360),
            provenance='PRO-6.2 ; motifs originaux du catalogue ; pression expérimentale explicite, aucun vent réglementaire ni qualification métier')
        write_json(folder/'inputs'/f'{identifier}.json',case.to_dict())
        jobs.append({'id':identifier,'title':title,'case':f'inputs/{identifier}.json','solver':'aster','output':f'{identifier}/aster'})
    protocol={'schema_version':1,'kind':'AtelierVerificationProtocol','created_utc':datetime.now(timezone.utc).isoformat(),
              'jobs':jobs,'tolerances':TOLERANCES,'maximum_solver_runs':16,'execution':'sequential; three levels and one optional fourth; no automatic rerun',
              'mesh_mm':[80,40,20,10],'local_mesh_mm':[20,10,5,2.5],
              'scope':'Four geometries, one thickness, ideal perimeter support, linear elasticity; not a product qualification.',
              'stress_policy':'Stress maxima are recorded, not declared converged by displacement convergence.',
              'field_policy':'Existing fixed 13×13 physical sample grid plus global displacement maximum; may undersample narrow branches.',
              'comparison':'No cross-solver agreement inferred from this Aster-only batch.',
              'failure_policy':'Keep every refusal, timeout, failure and non-convergence. Do not relax thresholds or change geometry.'}
    write_json(folder/'protocol.json',protocol)
    files=[folder/'protocol.json',*sorted((folder/'inputs').iterdir())]
    write_json(folder/'preparation.json',{'schema_version':1,'files':{str(p.relative_to(folder)):file_digest(p) for p in files},
                                      'script_sha256':file_digest(Path(__file__))})
    return protocol


def checked_protocol(folder):
    frozen=read_json(folder/'preparation.json')
    for name,expected in frozen['files'].items():
        path=folder/name
        if not path.resolve().is_relative_to(folder.resolve()) or file_digest(path)!=expected:
            raise InputError('Protocole ou entrée modifiés : '+name)
    protocol=read_json(folder/'protocol.json')
    if protocol['tolerances']!=TOLERANCES:raise InputError('Les tolérances du moteur diffèrent du protocole figé')
    return protocol


def engine_digest():
    return digest({p.name:file_digest(p) for p in sorted((ROOT/'src/oxypanel').glob('*.py'))})


def summarize(folder):
    protocol=checked_protocol(folder);rows=[]
    for job in protocol['jobs']:
        out=folder/job['output'];row={'id':job['id'],'title':job['title'],'solver':job['solver'],'report':job['output']+'/report.html'}
        if not (out/'study.json').exists():
            row.update(execution_status='not_started',numerical_status='not_evaluated')
        else:
            try:
                data=verified_json(out,'study.json')
                case,_=MechanicalCase.load(folder/job['case'])
                if data['case']!=json.loads(json.dumps(case.to_dict())) or data['solver']!=job['solver']:raise InputError('Résultat incompatible avec le protocole')
                row.update(execution_status=data['execution_status'],numerical_status=data['numerical_status'],reason=data.get('reason'),
                           levels=len(data['runs']),convergence=data['convergence'],qualification_status='not_evaluated',runs=[])
                for item in data['runs']:
                    level=verified_json(out/item['directory'],'run.json');results=level.get('results',{})
                    row['runs'].append({'directory':item['directory'],'mesh_size_mm':item['mesh_size_mm'],
                        'execution_status':level['execution_status'],'numerical_status':level['numerical_status'],
                        'reason':level.get('reason'),'mass_kg':results.get('mass_kg'),'max_displacement_mm':results.get('max_displacement_mm'),
                        'max_von_mises_MPa':results.get('max_von_mises_MPa'),'balance':results.get('balance'),
                        'model_assessment':results.get('model_assessment'),'mesh':level.get('mesh'),'timings':level.get('timings')})
            except (InputError,OSError,KeyError,ValueError) as exc:row.update(execution_status='proof_refused',numerical_status='insufficient',reason=str(exc))
        rows.append(row)
    result={'schema_version':1,'summarizer_sha256':file_digest(Path(__file__)),'protocol_sha256':file_digest(folder/'protocol.json'),'rows':rows,
            'qualification_status':'not_evaluated','new_solver_runs_policy':f'at most {protocol["maximum_solver_runs"]}, fixed protocol','cross_solver_comparison':'not_performed'}
    write_json(folder/'summary.json',result)
    cells=[]
    for row in rows:
        last=(row.get('runs') or [{}])[-1]
        value=lambda key:html.escape(str(last.get(key) if last.get(key) is not None else '—'))
        cells.append(f'<tr><td><a href="{html.escape(row["report"])}">{html.escape(row["title"])}</a></td><td>{row["execution_status"]}</td><td>{row["numerical_status"]}</td><td>{row.get("levels",0)}</td><td>{value("mass_kg")}</td><td>{value("max_displacement_mm")}</td><td>{value("max_von_mises_MPa")}</td><td>{html.escape(row.get("reason") or "")}</td></tr>')
    (folder/'index.html').write_text('''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Vérification du catalogue atelier</title><style>body{font:15px system-ui;max-width:1200px;margin:36px auto;padding:0 24px;color:#343a39}table{border-collapse:collapse;width:100%}td,th{padding:12px;border-bottom:1px solid #ddd;text-align:left}a{color:#87472c}.note{background:#fff2dd;padding:16px}pre{white-space:pre-wrap}</style><h1>Catalogue atelier — vérification mécanique</h1><p>900 × 1 800 × 3 mm · acier expérimental · pourtour encastré idéal · pression +10 Pa · poids propre non appliqué.</p><p class="note">Calcul linéaire expérimental. La convergence porte sur les déplacements et l’équilibre, pas sur les maxima de contraintes ni sur la qualification d’un panneau réel. Aucune comparaison entre solveurs dans ce lot.</p><p><a href="protocol.json">Protocole figé</a> · <a href="summary.json">Preuves et courbes numériques</a></p><table><tr><th>Motif</th><th>Exécution</th><th>Vérification</th><th>Niveaux</th><th>Masse kg</th><th>U max mm</th><th>σVM MPa</th><th>Cause</th></tr>'''+''.join(cells)+'</table></html>')
    return result


def run(folder):
    folder=Path(folder).resolve();protocol=checked_protocol(folder)
    if protocol.get('engine_sha256') and protocol['engine_sha256']!=engine_digest():
        raise InputError('Le moteur diffère du protocole figé ; préparer une nouvelle campagne explicite')
    for job in protocol['jobs']:
        out=folder/job['output']
        if out.exists():
            # Existing output is evidence, including a failure; never overwrite or rerun it.
            print(json.dumps({'job':job['id'],'status':'preserved_existing_output'}),flush=True);continue
        print(json.dumps({'job':job['id'],'status':'starting'}),flush=True)
        try:run_study(folder/job['case'],job['solver'],out,emit=lambda data:print(json.dumps({'job':job['id'],**data}),flush=True))
        except (InputError,OSError,ValueError) as exc:
            write_json(folder/f'{job["id"]}-launcher-error.json',{'message':str(exc)})
            print(json.dumps({'job':job['id'],'status':'launcher_error','message':str(exc)}),flush=True)
        summarize(folder)
    return summarize(folder)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','run','summarize']);parser.add_argument('--out',required=True)
    args=parser.parse_args();folder=Path(args.out).resolve()
    result=prepare(folder) if args.action=='prepare' else run(folder) if args.action=='run' else summarize(folder)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
