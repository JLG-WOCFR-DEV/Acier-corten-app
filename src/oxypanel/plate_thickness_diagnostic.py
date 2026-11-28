"""One thickness-only sensitivity check; two meshes never establish convergence."""
from .graded_plate import mapped_topology, compare_reference
from .plate_spatial_followup import topology as reference_topology
from .model import InputError


def topology():
    reference=reference_topology(3)
    x,_,_=reference['grading']['vertex_axes_mm']
    return mapped_topology(x,[i/8-.5 for i in range(9)],'edge-3-z8',element_limit=2592)


def compare(reference, candidate):
    first,a=reference
    second,b=candidate
    x0,y0,z0=first['grading']['vertex_axes_mm']
    x1,y1,z1=second['grading']['vertex_axes_mm']
    if x0!=x1 or y0!=y1 or z0!=[i/6-.5 for i in range(7)] or z1!=[i/8-.5 for i in range(9)]:
        raise InputError('Seul le passage de six à huit couches uniformes est comparable')
    if first['pressure_MPa']!=second['pressure_MPa'] or first['pressure_MPa']!=4.:
        raise InputError('Pression différente du protocole')
    if not a['balance_pass'] or not b['balance_pass']:
        raise InputError('Bilans insuffisants pour comparer les épaisseurs de maille')
    result=compare_reference(reference,second,b,scope='six versus eight uniform Z layers; fixed XY mesh and time step; two-level sensitivity only')
    result['diagnostic_threshold']=.01
    result['displacement_sensitivity']='within_1_percent' if max(result['relative_common_field_change'].values())<=.01 else 'above_1_percent'
    result['global_spatial_convergence_status']='not_evaluated'
    return result


def accepted_steps(text):
    entries=[]
    for line in text.splitlines():
        words=line.split()
        if len(words)==7 and all(word.isdigit() for word in words[:4]):
            entries.append((int(words[0]),float(words[4]),float(words[6])))
    times=[e[1] for e in entries]
    if (not entries or abs(times[-1]-2)>1e-7 or {e[0] for e in entries}!={1,2}
            or not any(abs(t-1)<1e-7 for t in times)
            or any(not 0<b-a<=.0250001 for a,b in zip([0.]+times,times))
            or any(not 0<e[2]<=.0250001 for e in entries)):
        raise InputError('Historique des incréments incomplet ou pas excessif')
    return {'count':len(entries),'max_actual_step':max(e[2] for e in entries)}
