"""PRO103: one Aster solve on the already verified PRO102 canonical mesh."""
import argparse
import json
from pathlib import Path
import shutil
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import numpy as np
from oxypanel.mechanical_case import MechanicalCase,Resources,file_digest,read_geometry,write_json
from oxypanel.mechanical import physical_digest
from oxypanel.mechanical_decks import write_case_decks
from oxypanel.mechanical_results import normalize
from oxypanel.solver_runner import execute,IMAGES
from oxypanel.model import InputError
BASE=ROOT/'artifacts/pro102-ramures-order-2026-09-27'
ORIGINAL=ROOT/'artifacts/pro62-ramures-force-2026-09-25/ramures-variant/aster/level-3'
DOCUMENT=ROOT/'docs/mechanics/PRO103_RAMURES_CANONICAL_SOLVE.md'
LIMITS={'cpus':2,'memory_mb':3072,'timeout_seconds':360}
ID='PRO103-CANONICAL-v1'


def check(root,hashes):
    for name,sha in hashes.items():
        if file_digest(root/name)!=sha:raise InputError('Fichier modifié : '+name)


def prepare(out):
    diagnostic=json.loads((BASE/'diagnostic.json').read_text())
    if not diagnostic['pair_complete'] or not diagnostic['same_physical_mesh']:raise InputError('Diagnostic PRO102 incomplet')
    check(BASE,diagnostic['raw_sha256'])
    p=json.loads((BASE/'prepared.json').read_text())
    for hashes in p['references'].values():check(ROOT,hashes)
    mesh=json.loads((BASE/'historical/mesh.json').read_text())
    if not mesh['quality']['passed_basic_checks'] or len(mesh['triangles'])!=16200:raise InputError('Maillage inattendu')
    meta=json.loads((ORIGINAL/'decks/aster/run.json').read_text())
    if meta['image']!=IMAGES['aster']:raise InputError('Image historique différente')
    out.mkdir(parents=True,exist_ok=False)
    shutil.copy2(BASE/'historical.wkt',out/'geometry.wkt');shutil.copy2(BASE/'historical/mesh.json',out/'mesh.json')
    case_data={**p['case'],'name':'PRO103 — Ramures canonique, diagnostic isolé',
        'source':'geometry.wkt','source_sha256':file_digest(out/'geometry.wkt'),
        'resources':LIMITS,'provenance':'PRO103 ; ordre des contours normalisé sans changement du métal ; aucune attribution au projet historique'}
    write_json(out/'case.json',case_data)
    case,source=MechanicalCase.load(out/'case.json');case.validate_solver('aster');geometry=read_geometry(case,source)
    old,old_source=MechanicalCase.load(ORIGINAL/'case.json')
    if physical_digest(case,geometry)!=physical_digest(old,read_geometry(old,old_source)):raise InputError('Cas physique modifié')
    loads=write_case_decks(case,mesh,out/'decks')
    force=np.array(case.surface_traction())*geometry.area
    moment=np.cross([geometry.centroid.x,case.height_mm-geometry.centroid.y,0],force)
    if not np.allclose(loads['applied_force_N'],force,rtol=1e-7,atol=1e-12) or not np.allclose(loads['applied_moment_Nmm'],moment,rtol=1e-7,atol=1e-10):raise InputError('Intégrale des charges incompatible')
    command=(out/'decks/panel.comm').read_text()
    if "SOLVEUR=_F(METHODE='MUMPS', POSTTRAITEMENTS='FORCE', RESI_RELA=1e-6)" not in command:raise InputError('Réglage solveur incorrect')
    inputs={str(f.relative_to(out)):file_digest(f) for f in out.rglob('*') if f.is_file()}
    sources=[Path(__file__),DOCUMENT,*sorted((ROOT/'src/oxypanel').glob('*.py'))]
    protocol={'id':ID,'max_runs':1,'resources':LIMITS,'image_id':meta['image_id'],
        'physical_sha256':physical_digest(case,geometry),'theoretical_force_N':force.tolist(),'theoretical_moment_Nmm':moment.tolist(),
        'input_sha256':inputs,'source_sha256':{str(f.relative_to(ROOT)):file_digest(f) for f in sources},
        'reference_sha256':{str((BASE/'diagnostic.json').relative_to(ROOT)):file_digest(BASE/'diagnostic.json'),str((ORIGINAL/'decks/aster/run.json').relative_to(ROOT)):file_digest(ORIGINAL/'decks/aster/run.json')}}
    write_json(out/'protocol.json',protocol);return protocol


def run(out,*,read_existing=False):
    p=json.loads((out/'protocol.json').read_text())
    if p['id']!=ID or p['max_runs']!=1 or p['resources']!=LIMITS:raise InputError('Budget incompatible')
    if (out/'diagnostic.json').exists():raise InputError('Diagnostic déjà conservé')
    check(ROOT,p['reference_sha256']);check(out,p['input_sha256'])
    if not read_existing:
        check(ROOT,p['source_sha256'])
        if (out/'decks/aster').exists():raise InputError('Calcul déjà tenté ; aucune relance')
    case,_=MechanicalCase.load(out/'case.json');mesh=json.loads((out/'mesh.json').read_text())
    meta=json.loads((out/'decks/aster/run.json').read_text()) if read_existing else execute(out/'decks','aster',Resources(**LIMITS))
    result={'id':ID,'execution':meta,'extraction_status':'not_evaluated','convergence_status':'not_evaluated','qualification_status':'not_evaluated','protocol_sha256':file_digest(out/'protocol.json')}
    if meta['completed_without_solver_error']:
        try:
            if meta['image_id']!=p['image_id'] or meta['resources']!=LIMITS or meta['input_sha256']!={k:p['input_sha256']['decks/'+k] for k in ('panel.comm','panel.mail','panel.export')}:raise InputError('Provenance incompatible')
            summary,fields=normalize(case,mesh,out/'decks','aster')
            write_json(out/'fields.json',fields);result.update(extraction_status='complete',results=summary)
        except (ValueError,OSError,KeyError,IndexError) as exc:result.update(extraction_status='rejected',error=str(exc))
    result['raw_sha256']={str(f.relative_to(out)):file_digest(f) for f in out.rglob('*') if f.is_file()}
    write_json(out/'diagnostic.json',result);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group();mode.add_argument('--run-prepared',action='store_true');mode.add_argument('--read-existing',action='store_true')
    args=parser.parse_args();out=args.out.resolve()
    if not(args.run_prepared or args.read_existing):prepare(out);print('Préparé, aucun solveur exécuté.');return
    result=run(out,read_existing=args.read_existing);print(json.dumps({k:result[k] for k in ('extraction_status','convergence_status','qualification_status')},indent=2))


if __name__=='__main__':main()
