"""PRO92: one predeclared thickness diagnostic; no retry or convergence claim."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest,write_json,Resources
from oxypanel.plate_thickness_diagnostic import topology,compare,accepted_steps
from oxypanel.plate_spatial_followup import deck
from oxypanel.plate_fields import read_fields,summarize
from oxypanel.plate_surface import split_displacements,payload
from oxypanel.solid_plate_reference import load_topology,assess
from oxypanel.solver_runner import execute
from oxypanel.model import InputError

BASE=ROOT/'artifacts/pro88-spatial-followup-2026-09-27/edge-3'
PROOF=ROOT/'docs/verification/pro88-spatial-followup/verification.json'
ID='PRO92-THICKNESS-6-8-v1'
LIMITS={'cpus':2,'memory_mb':3072,'timeout_seconds':900}


def check(base,hashes):
    for name,sha in hashes.items():
        if file_digest(base/name)!=sha:raise InputError('Empreinte incompatible : '+name)


def extract(folder):
    t=load_topology(folder)
    text,blocks=split_displacements((folder/'calculix/panel.dat').read_text(),t)
    phases,fields=read_fields(text,t)
    a=assess(t,phases)
    if not a['balance_pass']:raise InputError('Bilans insuffisants')
    increments=accepted_steps((folder/'calculix/panel.sta').read_text())
    # payload additionally checks supports, complete vectors, and nodal probes.
    scene=payload(t,phases,blocks,{'files_sha256':{n:file_digest(folder/n) for n in
        ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat','calculix/panel.sta')}})
    return t,a,summarize(fields),scene,increments


def prepare(folder):
    proof=json.loads(PROOF.read_text())['raw_artifacts_sha256']
    paths=[BASE/n for n in ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat','calculix/panel.sta')]
    paths.extend([BASE.parent/'protocol.json',BASE.parent/'study.json'])
    reference={str(p.relative_to(ROOT)):proof[str(p.relative_to(ROOT))] for p in paths}
    check(ROOT,reference)
    meta=json.loads((BASE/'calculix/run.json').read_text())
    if not meta['completed_without_solver_error']:raise InputError('Référence incomplète')
    extract(BASE)
    folder.mkdir(parents=True,exist_ok=False)
    candidate=folder/'z8';candidate.mkdir()
    write_json(candidate/'topology.json',topology())
    (candidate/'panel.inp').write_text(deck(topology()))
    names=['scripts/run_thickness_diagnostic.py','docs/mechanics/PRO92_THICKNESS_PROTOCOL.md']+[
        'src/oxypanel/'+n+'.py' for n in ('plate_thickness_diagnostic','plate_spatial_followup',
        'graded_plate','plate_fields','plate_surface','plate_refinement','solid_plate_reference',
        'bending_reference','mechanical_case','solver_runner')]
    p={'schema_version':1,'id':ID,'max_runs':1,'resources':LIMITS,'image_id':meta['image_id'],
       'reference_sha256':reference,'reference_proof_sha256':file_digest(PROOF),
       'source_sha256':{n:file_digest(ROOT/n) for n in names},
       'input_sha256':{n:file_digest(candidate/n) for n in ('panel.inp','topology.json')},
       'acceptance':{'displacement_sensitivity':.01,'balance':.01},
       'scope':'single six-to-eight-layer diagnostic, fixed XY mesh; no global convergence'}
    write_json(folder/'protocol.json',p)
    return p


def run(folder,p,*,read_existing=False):
    if p['id']!=ID or p['max_runs']!=1 or p['resources']!=LIMITS:
        raise InputError('Protocole ou budget modifié')
    if (folder/'study.json').exists():raise InputError('Étude déjà conservée')
    if file_digest(PROOF)!=p['reference_proof_sha256']:raise InputError('Preuve de référence modifiée')
    check(ROOT,p['reference_sha256']);check(folder/'z8',p['input_sha256'])
    candidate=folder/'z8'
    if not read_existing:
        check(ROOT,p['source_sha256'])
        if (candidate/'calculix').exists():raise InputError('Calcul déjà tenté ; aucune relance')
    meta=json.loads((candidate/'calculix/run.json').read_text()) if read_existing else execute(candidate,'calculix',Resources(**LIMITS))
    result={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),
            'execution':meta,'read_existing':read_existing,'extraction_status':'not_evaluated',
            'global_spatial_convergence_status':'not_evaluated','qualification_status':'not_evaluated',
            'reference_edge_status':'not_converged','scope':p['scope']}
    if meta['completed_without_solver_error']:
        try:
            if (meta['image_id']!=p['image_id'] or meta['resources']!=LIMITS or
                    meta['input_sha256']!={'panel.inp':p['input_sha256']['panel.inp']}):
                raise InputError('Provenance solveur incompatible')
            t0,a0,f0,_,steps0=extract(BASE)
            t1,a1,f1,scene,steps1=extract(candidate)
            comparison=compare((t0,a0),(t1,a1))
            write_json(candidate/'surface.json',scene)
            result.update(extraction_status='complete',comparison=comparison,
                          reference={'assessment':a0,'fields':f0,'increments':steps0},
                          candidate={'assessment':a1,'fields':f1,'increments':steps1},
                          surface_nodes=len(scene['surface']['node_ids']),surface_triangles=len(scene['surface']['triangles']))
        except (ValueError,OSError,KeyError) as exc:
            result.update(extraction_status='rejected',extraction_error=str(exc))
    result['raw_artifacts_sha256']={str(path.relative_to(folder)):file_digest(path)
                                  for path in sorted(folder.rglob('*')) if path.is_file()}
    write_json(folder/'study.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--run-prepared',action='store_true')
    mode.add_argument('--read-existing',action='store_true')
    a=parser.parse_args();folder=a.out.resolve()
    if not (a.run_prepared or a.read_existing):
        prepare(folder);print('Un calcul préparé, aucun solveur lancé.');return 0
    result=run(folder,json.loads((folder/'protocol.json').read_text()),read_existing=a.read_existing)
    print(json.dumps({k:result[k] for k in ('extraction_status','global_spatial_convergence_status')},indent=2))
    return 0 if result['extraction_status']=='complete' else 1


if __name__=='__main__':raise SystemExit(main())
