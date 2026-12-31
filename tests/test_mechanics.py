from dataclasses import replace
import subprocess
import numpy as np
import pytest
from shapely.geometry import box, Point
from oxypanel.model import InputError
from oxypanel.mechanical_case import (MechanicalCase, Loads, Material, MeshSettings, Resources,
                                     read_geometry, read_json, write_json, file_digest)
from oxypanel.mechanical_decks import quadratic_mesh, constraint_rows, nodal_tractions
from oxypanel.mechanical_results import balance, aster_table, calculix_external_forces
from oxypanel.mechanical_study import navier_reference, sample_fields, verified_json
from oxypanel.mechanical import physical_digest, manifest
from oxypanel.units import metres_to_mm, pascals_to_MPa, mass_kg
from oxypanel.solver_runner import execute


def case(**kwargs):
    return MechanicalCase(**({'name':'test','source':'plate.wkt','width_mm':100,'height_mm':200,
                              'thickness_mm':2,'support':'clamped_perimeter','loads':Loads(.01)} | kwargs))


@pytest.mark.parametrize('kwargs', [dict(thickness_mm=0),dict(width_mm=True),dict(height_mm=float('nan')),
                                   dict(support='missing'),dict(units='SI'),dict(schema_version=2),dict(loads={}),
                                   dict(source_coordinates='mechanical_y_up'),dict(source_sha256='wrong')])
def test_invalid_contract(kwargs):
    with pytest.raises(InputError):case(**kwargs)


@pytest.mark.parametrize('factory,kwargs', [(Loads,{'pressure_MPa':0}), (Loads,{'gravity_m_s2':[1,2]}),
    (Loads,{'pressure_MPa':float('inf')}), (Material,{'poisson':.5}), (Material,{'qualification':'certified'}),
    (MeshSettings,{'levels':2}), (MeshSettings,{'max_levels':5}), (MeshSettings,{'algorithm':True}),
    (Resources,{'memory_mb':0}), (Resources,{'timeout_seconds':float('nan')})])
def test_invalid_settings(factory,kwargs):
    with pytest.raises(InputError):factory(**kwargs)


def test_json_strict_and_source_fingerprint(tmp_path):
    source=tmp_path/'plate.wkt';source.write_text(box(0,0,100,200).wkt)
    c=case(source_sha256=file_digest(source));path=tmp_path/'case.json';write_json(path,c.to_dict())
    loaded,_=MechanicalCase.load(path);assert loaded==c
    source.write_text(box(0,0,100,199).wkt)
    with pytest.raises(InputError,match='empreinte'):MechanicalCase.load(path)
    path.write_text('{"name":"a","name":"b"}')
    with pytest.raises(InputError,match='dupliquée'):read_json(path)
    data=c.to_dict();data['unsupported']=True;write_json(path,data)
    with pytest.raises(InputError):MechanicalCase.load(path)


def test_units_and_oriented_gravity():
    assert metres_to_mm(.7)==700
    assert pascals_to_MPa(1000)==.001
    assert mass_kg(1e6,3,7850)==pytest.approx(23.55)
    c=case(loads=Loads(0,[0,-9.81,0]),thickness_mm=3)
    assert c.surface_traction()==pytest.approx([0,-.0002310255,0])
    assert case(loads=Loads(-.01)).surface_traction()==[0,0,-.01]


def test_broken_support_and_island_rejected(tmp_path):
    source=tmp_path/'plate.wkt'
    for geom in (box(0,0,100,190),box(0,0,100,200).difference(box(45,190,55,201)),box(0,0,100,200).difference(box(45,0,55,200))):
        source.write_text(geom.wkt)
        with pytest.raises(InputError):read_geometry(case(),source)
    source.write_text(box(0,0,100,200).difference(Point(50,100).buffer(10)).wkt)
    assert len(read_geometry(case(),source).interiors)==1


def test_hash_changes_physics_not_mesh():
    c=case();g=box(0,0,100,200);base=physical_digest(c,g)
    assert base==physical_digest(replace(c,mesh=MeshSettings(size_mm=4)),g)
    for updated in (replace(c,thickness_mm=3),replace(c,loads=Loads(-.01)),replace(c,material=Material(E_MPa=200000)),replace(c,support='clamped_bottom')):
        assert base!=physical_digest(updated,g)
    assert base!=physical_digest(c,g.difference(Point(50,100).buffer(10)))


def test_equivalent_loads_and_boundary_midpoints():
    nodes={1:[0,0,0],2:[100,0,0],3:[100,200,0],4:[0,200,0]};triangles=[[1,2,3],[1,3,4]]
    qnodes,qtri,mid=quadratic_mesh(nodes,triangles)
    linear=nodal_tractions(nodes,triangles,[0,0,.01]);quad=nodal_tractions(qnodes,qtri,[0,0,.01],True)
    for source,forces in ((nodes,linear),(qnodes,quad)):
        assert np.sum(list(forces.values()),axis=0)==pytest.approx([0,0,200])
        assert np.sum([np.cross(source[int(n)],f) for n,f in forces.items()],axis=0)==pytest.approx([20000,-10000,0])
    constraints=constraint_rows(case(),qnodes,{'exterior':[1,2,3,4]},mid,{(1,2),(2,3),(3,4),(1,4)})
    assert mid[(1,3)] not in constraints  # Both endpoints are on the boundary; the diagonal is not.
    assert len(constraints)==8


def test_balance_uses_nonzero_scale_for_zero_moment():
    result=balance([0,0,10],[0,0,0],[0,0,-10],[0,0,.001],10,100)
    assert result['passed']
    assert result['relative_moment_error']==pytest.approx(.000001)
    assert not balance([0,0,10],[0,0,0],[0,0,-9],[0,0,0],10,100)['passed']
    with pytest.raises(InputError):balance([0,0,0],[0,0,0],[0,0,0],[0,0,0],0,100)


def test_aster_truncated_nonfinite_duplicate(tmp_path):
    path=tmp_path/'table.txt'
    path.write_text('INTITULE NOEUD DX DY DZ\nu 1 0 0 1\n')
    assert aster_table(path,('DX','DY','DZ'),[1])=={1:[0.,0.,1.]}
    with pytest.raises(InputError):aster_table(path,('DX','DY','DZ'),[1,2])
    for tail in ('u 1 0 0 nan\n','u 1 0 0\n','u 1 0 0 1\nu 1 0 0 1\n'):
        path.write_text('INTITULE NOEUD DX DY DZ\n'+tail)
        with pytest.raises(InputError):aster_table(path,('DX','DY','DZ'),[1])


def test_frd_keeps_couple_and_requires_end(tmp_path):
    path=tmp_path/'panel.frd'
    def line(n,v):return ' -1'+f'{n:10d}'+''.join(f'{x:12.5E}' for x in v)+'\n'
    text='    2C\n'+line(1,[0,0,-1])+line(2,[0,0,1])+' -3\n -4  FORC\n'+line(1,[10,0,0])+line(2,[-10,0,0])+' -3\n'
    path.write_text(text)
    with pytest.raises(InputError):calculix_external_forces(path)
    path.write_text(text+' 9999\n')
    force,moment=calculix_external_forces(path)
    assert force==pytest.approx([0,0,0]);assert moment==pytest.approx([0,-20,0])


def test_navier_square_coefficient_and_sign():
    c=case(width_mm=100,height_mm=100,support='simply_supported_perimeter')
    g=box(0,0,100,100);ref=navier_reference(c,g)
    D=c.material.E_MPa*c.thickness_mm**3/(12*(1-c.material.poisson**2))
    assert ref['uz_mm']*D/(c.loads.pressure_MPa*100**4)==pytest.approx(.00406235,rel=1e-5)
    assert ref['series_converged']
    assert navier_reference(replace(c,loads=Loads(-.01)),g)['uz_mm']==pytest.approx(-ref['uz_mm'])
    assert navier_reference(replace(c,thickness_mm=10),g)['applicable'] is False


def test_interpolation_linear_displacement():
    mesh={'triangles':[[1,2,3]]};fields={'nodes_mm':{1:[0,0,0],2:[10,0,0],3:[0,10,0]},
                                      'displacements_mm':{1:[0,0,0],2:[0,0,10],3:[0,0,20]}}
    assert sample_fields(mesh,fields,[[2,3]])[0]['u_mm']==pytest.approx([0,0,8])
    with pytest.raises(InputError):sample_fields(mesh,fields,[[10,10]])


def test_manifest_detects_modified_result(tmp_path):
    write_json(tmp_path/'run.json',{'schema_version':1});manifest(tmp_path)
    assert verified_json(tmp_path,'run.json')['schema_version']==1
    write_json(tmp_path/'run.json',{'schema_version':2})
    with pytest.raises(InputError):verified_json(tmp_path,'run.json')


def test_failed_attempt_cannot_reuse_old_results(tmp_path):
    (tmp_path/'calculix').mkdir();(tmp_path/'calculix'/'panel.dat').write_text('old success')
    with pytest.raises(FileExistsError):execute(tmp_path,'calculix')
    assert (tmp_path/'calculix'/'panel.dat').read_text()=='old success'


def test_timeout_cleanup_retains_reason(tmp_path,monkeypatch):
    (tmp_path/'panel.inp').write_text('input');calls=[]
    def fake(args,**kwargs):
        calls.append(args)
        if args[1]=='run':raise subprocess.TimeoutExpired(args,1,stderr=b'timeout')
        return subprocess.CompletedProcess(args,0,stdout=b'',stderr=b'')
    monkeypatch.setattr(subprocess,'run',fake)
    result=execute(tmp_path,'calculix',Resources(timeout_seconds=1))
    assert result['execution_status']=='timed_out'
    assert result['numerical_status']=='not_evaluated'
    assert any(args[1:3]==['rm','-f'] for args in calls)
    assert read_json(tmp_path/'calculix'/'run.json')['reason']


def test_calculix_expansion_assigns_close_nodes_by_topology(tmp_path):
    from oxypanel.mechanical_results import expanded_shell_nodes
    from oxypanel.model import InputError
    path = tmp_path / 'panel.12d'
    cell = (' ELEMENT 1 with label "S6      " and with nodes:\n 1 2 3 4 5 6\n'
            '  is expanded into a "C3D15 L " element with topology:\n'
            ' 11 12 13 14 15 16 17 18 19 20\n 21 22 23 24 25\n')
    path.write_text(cell + ' a MEAN ROTATION MPC was generated in node 3\n'
                    '                 about the axis (0.0, 1.0, 0.0)\n')
    owners = expanded_shell_nodes(path)
    assert [owners[i] for i in range(11, 26)] == [1,2,3,1,2,3,4,5,6,4,5,6,1,2,3]
    path.write_text(cell + cell.replace(' 1 2 3 4 5 6', ' 2 1 3 4 5 6'))
    with pytest.raises(InputError):
        expanded_shell_nodes(path)
