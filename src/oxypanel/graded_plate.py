"""Structured grading diagnostics, preserving the physical plate and pressure."""
import math
from .solid_plate_reference import mesh_and_load
from .plate_refinement import sample
from .model import InputError

XY=(-10.,-9.5,-8.5,-7.5,-5.,-2.5,0.,2.5,5.,7.5,8.5,9.5,10.)
Z=(-.5,-.46,-.35,0.,.35,.46,.5)


def validate_axis(axis,cells,half):
    if len(axis)!=cells+1 or any(type(v) not in (float,int) or not math.isfinite(v) for v in axis):
        raise InputError('Axe gradué incomplet ou non fini')
    if axis[0]!=-half or axis[-1]!=half or any(b<=a for a,b in zip(axis,axis[1:])):
        raise InputError('Axe gradué non croissant ou dimension modifiée')
    if any(abs(a+b)>1e-12 for a,b in zip(axis,reversed(axis))):
        raise InputError('Axe gradué non symétrique')
    return [value for a,b in zip(axis,axis[1:]) for value in (a,(a+b)/2)]+[axis[-1]]


def graded_topology(profile):
    if profile not in ('uniform','xy','z','xyz'):
        raise InputError('Profil de maillage inconnu')
    t=mesh_and_load((12,12,6),4.)
    if profile=='uniform':
        return t
    x=XY if profile in ('xy','xyz') else tuple(20*(i/12-.5) for i in range(13))
    z=Z if profile in ('z','xyz') else tuple(i/6-.5 for i in range(7))
    return mapped_topology(x,z,profile)


def mapped_topology(x,z,profile,*,element_limit=1024):
    nx,nz=len(x)-1,len(z)-1
    axes=[validate_axis(x,nx,10),validate_axis(x,nx,10),validate_axis(z,nz,.5)]
    t=mesh_and_load((nx,nx,nz),4.,element_limit=element_limit)
    for n,(xx,yy,zz) in t['nodes'].items():
        indices=(round((xx/20+.5)*2*nx),round((yy/20+.5)*2*nx),round((zz+.5)*2*nz))
        t['nodes'][n]=tuple(axis[i] for axis,i in zip(axes,indices))
    forces={}
    edge_min=math.inf
    edge_max=aspect=0.
    for conn in t['elements']:
        low=t['nodes'][conn[0]]
        high=t['nodes'][conn[6]]
        size=[b-a for a,b in zip(low,high)]
        edge_min=min(edge_min,*size)
        edge_max=max(edge_max,*size)
        aspect=max(aspect,max(size)/min(size))
        if high[2]==.5:
            area=size[0]*size[1]
            for index in (4,5,6,7,12,13,14,15):
                weight=-area/12 if index<8 else area/3
                n=conn[index]
                forces[n]=forces.get(n,0.)-t['pressure_MPa']*weight
    t['force_z_N']=forces
    t['grading']={'profile':profile,'vertex_axes_mm':[list(x),list(x),list(z)],
                  'minimum_cell_edge_mm':edge_min,'maximum_cell_edge_mm':edge_max,'maximum_cell_aspect_ratio':aspect}
    return t


def edge_refined_topology(level):
    if type(level) is not int or level not in (0,1,2):
        raise InputError('Niveau de bord borné à 0, 1 ou 2')
    x=list(XY)
    for _ in range(level):
        midpoint=(x[0]+x[1])/2
        x=sorted([*x,midpoint,-midpoint])
    return mapped_topology(x,tuple(i/6-.5 for i in range(7)),f'edge-{level}',element_limit=1536)


def compare_reference(reference,topology,assessment,*,scope='non-nested distribution diagnostic at constant element count'):
    t0,a0=reference
    changes={}
    for field in ('loaded_probe_z_mm','residual_probe_z_mm'):
        a,b=sample(t0,a0,field),sample(topology,assessment,field)
        scale=max(max(map(abs,a)),max(map(abs,b)),1e-6)
        changes[field]=max(abs(x-y) for x,y in zip(a,b))/scale
    return {'relative_common_field_change':changes,'convergence_status':'not_evaluated',
            'qualification_status':'not_evaluated','scope':scope}
