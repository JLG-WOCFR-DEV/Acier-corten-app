"""Compare plate meshes at predeclared physical nodes, never by node number."""
import math
from .model import InputError

POINTS = sorted({(v/2,0.,0.) for v in range(-20,21,5)} |
                {(0.,v/2,0.) for v in range(-20,21,5)})


def sample(topology, assessment, field):
    probes=topology['probes']
    values=assessment[field]
    if len(probes)!=len(values) or len(set(probes))!=len(probes):
        raise InputError('Sondes de plaque incomplètes ou dupliquées')
    by_position={}
    for n,value in zip(probes,values):
        xyz=topology['nodes'][n]
        if len(xyz)!=3 or not all(type(v) in (int,float) and math.isfinite(v) for v in xyz):
            raise InputError('Coordonnée de sonde invalide')
        if type(value) not in (int,float) or not math.isfinite(value):
            raise InputError('Déplacement de sonde non fini')
        key=tuple(round(v,9) for v in xyz)
        if key in by_position:
            raise InputError('Position de sonde dupliquée')
        by_position[key]=value
    if not set(POINTS)<=set(by_position):
        raise InputError('Position physique commune absente')
    return [by_position[p] for p in POINTS]


def compare_levels(levels):
    """Each level is (topology, assessment); load histories must be compatible upstream."""
    if len(levels)!=3:
        raise InputError('Trois niveaux de plaque requis')
    records=[]
    for t,a in levels:
        records.append({'mesh':t['mesh'],'center_loaded_z_mm':a['center_loaded_z_mm'],
                        'center_residual_z_mm':a['center_residual_z_mm'],
                        'loaded':sample(t,a,'loaded_probe_z_mm'),
                        'residual':sample(t,a,'residual_probe_z_mm'),
                        'balance_pass':a['balance_pass']})
    variations=[]
    for index,(coarse,fine) in enumerate(zip(records,records[1:]),1):
        differences={}
        for field in ('loaded','residual'):
            a,b=coarse[field],fine[field]
            scale=max(max(map(abs,a)),max(map(abs,b)),1e-6)
            differences[field]=max(abs(x-y) for x,y in zip(a,b))/scale
        variations.append({'from_level':index,'to_level':index+1,'relative_field_change':differences})
    fine=records[-2:]
    elastic=levels[-1][0]['pressure_MPa']==.2
    behavior=all(r['center_loaded_z_mm']<0 and (
        abs(r['center_residual_z_mm'])<=1e-6 if elastic else r['center_residual_z_mm'] < -1e-5) for r in fine)
    passed=(max(variations[-1]['relative_field_change'].values())<=.01 and behavior and
            all(r['balance_pass'] for r in records))
    return {'common_positions_mm':POINTS,'levels':records,'variations':variations,
            'expected_fine_behavior_pass':behavior,'tolerance':.01,
            'convergence_status':'displacement_criterion_met' if passed else 'not_converged',
            'qualification_status':'not_evaluated'}
