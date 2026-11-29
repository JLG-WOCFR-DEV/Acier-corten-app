"""Bounded temporal diagnostics on a fixed physical mesh and selected Gauss points."""
from .solid_plate_reference import calculix_deck
from .plate_refinement import sample
from .model import InputError


def history_deck(topology,elements):
    if not elements or len(elements)>64 or sorted(set(elements))!=elements:
        raise InputError('Sélection ordonnée et unique de 1 à 64 éléments requise')
    if any(type(e) is not int or not 1<=e<=len(topology['elements']) for e in elements):
        raise InputError('Élément observé hors maillage')
    text=calculix_deck(topology)
    if text.count('0.05, 1, 0.00001, 0.05')!=2:
        raise InputError('Pas de référence inattendu')
    text=text.replace('0.05, 1, 0.00001, 0.05','0.025, 1, 0.00001, 0.025')
    group='*ELSET, ELSET=WATCH\n'+'\n'.join(', '.join(map(str,elements[i:i+12])) for i in range(0,len(elements),12))+'\n'
    text=text.replace('*STEP, INC=200\n',group+'*STEP, INC=200\n',1)
    return text.replace('*END STEP\n','*EL PRINT, ELSET=WATCH, GLOBAL=YES, FREQUENCY=1\nS, PEEQ, COORD\n*END STEP\n')


def analyze(topology,assessment,phases,fields,baseline_assessment,baseline_fields):
    times=[p['time'] for p in phases]
    if not times or max(b-a for a,b in zip([0.]+times,times))>.02500001:
        raise InputError('Historique temporel incomplet ou pas excessif')
    if [f['time'] for f in fields]!=times:
        raise InputError('Instants de champs incompatibles')
    errors={}
    for name in ('loaded_probe_z_mm','residual_probe_z_mm'):
        a,b=sample(topology,baseline_assessment,name),sample(topology,assessment,name)
        scale=max(max(map(abs,a)),max(map(abs,b)),1e-6)
        errors[name]=max(abs(x-y) for x,y in zip(a,b))/scale
    comparisons=[]
    baseline={f['time']:{(p['element'],p['point']):p for p in f['points']} for f in baseline_fields}
    for time in (1.,2.):
        current=next(f['points'] for f in fields if f['time']==time)
        old=[baseline[time][(p['element'],p['point'])] for p in current]
        if any(a['xyz_mm']!=b['xyz_mm'] for a,b in zip(old,current)):
            raise InputError('Coordonnées temporelles incompatibles')
        scale=max(max(p['peeq'] for p in old+current),1e-10)
        comparisons.append({'time':time,'max_peeq_relative_change':max(abs(a['peeq']-b['peeq']) for a,b in zip(old,current))/scale,
                            'max_stress_component_difference_over_yield':max(abs(x-y) for a,b in zip(old,current) for x,y in zip(a['stress_MPa'],b['stress_MPa']))/250})
    first_interval=None
    curve=[]
    previous=None
    peak=None
    changed=set()
    for f in fields:
        points=f['points']
        time=f['time']
        if previous:
            before=previous['points']
            if [(p['element'],p['point']) for p in points]!=[(p['element'],p['point']) for p in before]:
                raise InputError('Ordre des points changé')
            delta=[b['peeq']-a['peeq'] for a,b in zip(before,points)]
            if min(delta)<-1e-10:
                raise InputError('PEEQ décroissante pendant le cycle')
            if time>1. and max(delta)>1e-10:
                if first_interval is None:
                    first_interval=[previous['time'],time]
                changed.update((p['element'],p['point']) for p,d in zip(points,delta) if d>1e-10)
        if time==1.:
            peak=points
        increment=0. if peak is None else max(p['peeq']-q['peeq'] for p,q in zip(points,peak))
        curve.append({'time':time,'max_peeq':max(p['peeq'] for p in points),
                      'max_von_mises_MPa':max(p['von_mises_MPa'] for p in points),
                      'max_peeq_increase_since_peak':increment})
        previous=f
    passed=assessment['balance_pass'] and max(errors.values())<=.01 and all(c['max_peeq_relative_change']<=.01 for c in comparisons)
    return {'temporal_status':'sampled_temporal_criterion_met' if passed else 'insufficient',
            'displacement_relative_changes':errors,'end_field_comparisons':comparisons,
            'first_detected_unload_plastic_interval':first_interval,'unload_points_with_detected_increase':len(changed),
            'history':curve,'sampled_integration_points':len(fields[0]['points']),
            'scope':'selected integration points on the fixed mesh; no spatial or whole-plate temporal claim',
            'qualification_status':'not_evaluated'}
