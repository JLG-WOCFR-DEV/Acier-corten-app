"""PRO111: one combined edge/interior refinement at fixed eight Z layers."""
import argparse
import csv
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from analyze_common_nodal_fields import read_reference,compare,coordinates
from run_thickness_diagnostic import extract,check
from oxypanel.graded_plate import mapped_topology
from oxypanel.plate_thickness_diagnostic import topology as reference_topology
from oxypanel.plate_spatial_followup import deck
from oxypanel.plate_surface import split_displacements
from oxypanel.mechanical_case import file_digest,write_json,Resources
from oxypanel.solver_runner import execute
from oxypanel.model import InputError

ID='PRO111-COMBINED-v1'
LIMITS={'cpus':4,'memory_mb':6144,'timeout_seconds':1800}
PROTOCOL=ROOT/'docs/mechanics/PRO111_COMBINED_PROTOCOL.md'


def topology():
    old=reference_topology()
    x,_,z=old['grading']['vertex_axes_mm']
    extra=[(a+b)/2 for a,b in zip(x,x[1:]) if -7.5<=a<b<=7.5]
    edge=(x[0]+x[1])/2
    return mapped_topology(sorted([*x,*extra,edge,-edge]),z,'edge-4-interior-half-z8',element_limit=5408)


def prepare(folder):
    (old,_),evidence=read_reference('z8')
    new=topology()
    # Reference correspondence is physical, independent of node numbering/JSON keys.
    expected=reference_topology()
    if old['grading']!=expected['grading'] or old['mesh']!=expected['mesh']:
        raise InputError('Maillage de référence différent du protocole')
    folder.mkdir(parents=True,exist_ok=False)
    candidate=folder/'interior';candidate.mkdir()
    write_json(candidate/'topology.json',new);(candidate/'panel.inp').write_text(deck(new))
    sources=['scripts/run_combined_diagnostic.py','scripts/analyze_common_nodal_fields.py',
             'scripts/run_thickness_diagnostic.py','docs/mechanics/PRO111_COMBINED_PROTOCOL.md']
    sources += ['src/oxypanel/'+name+'.py' for name in ('graded_plate','plate_spatial_followup',
        'plate_thickness_diagnostic','plate_surface','plate_fields','plate_refinement',
        'solid_plate_reference','bending_reference','mechanical_case','solver_runner')]
    p={'schema_version':1,'id':ID,'max_runs':1,'resources':LIMITS,
       'reference':evidence,'protocol_sha256':file_digest(PROTOCOL),
       'source_sha256':{n:file_digest(ROOT/n) for n in sources},
       'input_sha256':{n:file_digest(candidate/n) for n in ('panel.inp','topology.json')},
       'scope':'combined edge-3 to edge-4 and full central XY subdivision; fixed Z8; no global acceptance'}
    write_json(folder/'protocol.json',p)
    return p


def run(folder,p,*,read_existing=False):
    if p['id']!=ID or p['max_runs']!=1 or p['resources']!=LIMITS:
        raise InputError('Protocole ou budget modifié')
    if (folder/'study.json').exists():raise InputError('Étude déjà conservée')
    if file_digest(PROTOCOL)!=p['protocol_sha256']:raise InputError('Protocole modifié')
    reference,evidence=read_reference('z8')
    if evidence!=p['reference']:raise InputError('Référence modifiée')
    candidate=folder/'interior';check(candidate,p['input_sha256'])
    if not read_existing:
        check(ROOT,p['source_sha256'])
        if (candidate/'calculix').exists():raise InputError('Calcul déjà tenté ; aucune relance')
    meta=json.loads((candidate/'calculix/run.json').read_text()) if read_existing else execute(candidate,'calculix',Resources(**LIMITS))
    result={'schema_version':1,'kind':'CombinedMeshDiagnostic','protocol_sha256':file_digest(folder/'protocol.json'),
        'execution':meta,'read_existing':read_existing,'extraction_status':'not_evaluated',
        'global_spatial_convergence_status':'not_evaluated','qualification_status':'not_evaluated',
        'reference_edge_status':'not_converged','scope':p['scope']}
    if meta['completed_without_solver_error']:
        try:
            if (meta['image_id']!=evidence['image_id'] or meta['resources']!=LIMITS or
                meta['input_sha256']!={'panel.inp':p['input_sha256']['panel.inp']}):
                raise InputError('Provenance solveur incompatible')
            t,a,f,scene,steps=extract(candidate)
            _,blocks=split_displacements((candidate/'calculix/panel.dat').read_text(),t)
            comparison,rows=compare(reference,(t,blocks))
            with (folder/'common-nodes.csv').open('w',newline='') as stream:
                writer=csv.writer(stream);writer.writerow(['phase','x_mm','y_mm','z_mm','a_ux_mm','a_uy_mm','a_uz_mm','b_ux_mm','b_uy_mm','b_uz_mm','delta_ux_mm','delta_uy_mm','delta_uz_mm','norm_delta_mm','region']);writer.writerows(rows)
            write_json(candidate/'surface.json',scene)
            result.update(extraction_status='complete',comparison=comparison,
                displacement_sensitivity='within_1_percent' if max(r['all_common']['relative_vector_delta'] for r in comparison['phases'])<=.01 else 'above_1_percent',
                candidate={'assessment':a,'fields':f,'increments':steps},
                surface_nodes=len(scene['surface']['node_ids']),surface_triangles=len(scene['surface']['triangles']))
        except (ValueError,OSError,KeyError) as exc:
            result.update(extraction_status='rejected',extraction_error=str(exc))
    result['raw_artifacts_sha256']={str(path.relative_to(folder)):file_digest(path) for path in sorted(folder.rglob('*')) if path.is_file()}
    write_json(folder/'study.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group();mode.add_argument('--run-prepared',action='store_true');mode.add_argument('--read-existing',action='store_true')
    args=parser.parse_args();folder=args.out.resolve()
    if not(args.run_prepared or args.read_existing):
        prepare(folder);print('Un calcul préparé, aucun solveur lancé.');return 0
    result=run(folder,json.loads((folder/'protocol.json').read_text()),read_existing=args.read_existing)
    print(json.dumps({k:result[k] for k in ('extraction_status','global_spatial_convergence_status')},indent=2))
    return 0 if result['extraction_status']=='complete' else 1


if __name__=='__main__':raise SystemExit(main())
