from dataclasses import asdict, replace
import json
import pytest
from shapely.geometry import box
from oxypanel.mechanical_case import MechanicalCase, MeshSettings, Loads, digest, write_json
from oxypanel.mechanical import make_mesh, physical_digest
from oxypanel.variant_study import _context
from oxypanel.model import InputError


def sample(mesh=None):
    return MechanicalCase('policy','plate.wkt',100,200,3,'clamped_perimeter',Loads(.01),mesh=mesh or MeshSettings(size_mm=20,local_size_mm=5))


def test_legacy_serialization_and_variant_context_remain_identical():
    c=sample();legacy=asdict(c);legacy['mesh'].pop('size_source_policy');legacy['mesh'].pop('contour_order');legacy['mesh'].pop('contour_detail');legacy.pop('aster_postprocessing')
    assert c.to_dict()==legacy
    assert _context(c,'geometry','aster','study')[0]['mesh']==legacy['mesh']
    assert 'size_source_policy' not in MeshSettings().to_dict()
    assert replace(c.mesh,size_source_policy='legacy').to_dict()==c.mesh.to_dict()


def test_explicit_policy_changes_input_and_variant_identity_but_not_physics(tmp_path):
    c=sample();new=replace(c,mesh=replace(c.mesh,size_source_policy='background_field'))
    assert new.to_dict()['mesh']['size_source_policy']=='background_field'
    assert digest(c.to_dict())!=digest(new.to_dict())
    assert _context(c,'geometry','aster','study')[1]!=_context(new,'geometry','aster','study')[1]
    geometry=box(0,0,100,200)
    assert physical_digest(c,geometry)==physical_digest(new,geometry)
    (tmp_path/'plate.wkt').write_text(geometry.wkt)
    write_json(tmp_path/'case.json',new.to_dict())
    assert MechanicalCase.load(tmp_path/'case.json')[0]==new
    assert replace(new.mesh,size_mm=10,local_size_mm=2.5).size_source_policy=='background_field'


@pytest.mark.parametrize('kwargs',[{'size_source_policy':'automatic'}, {'size_source_policy':None}, {'size_source_policy':True}, {'size_source_policy':'background_field'}])
def test_invalid_or_missing_field_rejected(kwargs):
    with pytest.raises(InputError):MeshSettings(**kwargs)


@pytest.mark.mesh
def test_real_process_records_options_and_keeps_holes_and_supports(tmp_path):
    geometry=box(0,0,100,200).difference(box(35,70,65,130))
    source=tmp_path/'plate.wkt';source.write_text(geometry.wkt)
    counts=[]
    for policy in ('legacy','background_field'):
        out=tmp_path/policy;out.mkdir()
        c=sample(MeshSettings(size_mm=20,local_size_mm=5,size_source_policy=policy))
        mesh,_=make_mesh(c,source,out)
        q=mesh['quality'];counts.append(q['triangles'])
        assert q['passed_basic_checks'] and q['relative_area_error']<1e-7
        assert q['size_source_policy']==policy
        assert mesh['groups']['bottom'] and mesh['groups']['exterior'] and mesh['groups']['cutouts']
        assert not set(mesh['groups']['exterior']).intersection(mesh['groups']['cutouts'])
        if policy=='background_field':assert all(value==0 for value in q['size_source_options'].values())
        else:assert q['size_source_options']['Mesh.MeshSizeExtendFromBoundary']==1
    assert counts[1]<counts[0]  # Geometric cost only, not a mechanical accuracy claim.


@pytest.mark.mesh
def test_short_edge_retry_keeps_exact_boundary_and_recovers_element_angles(tmp_path):
    from shapely import Polygon

    # A sub-pixel segment on an otherwise straight cut must remain in the mesh.
    plate = box(0, 0, 100, 200)
    cut = Polygon([(25, 50), (50, 50), (50.001, 50), (75, 50), (75, 75), (25, 75)])
    source = tmp_path / 'panel.wkt'
    source.write_text(plate.difference(cut).wkt)
    out = tmp_path / 'mesh'
    out.mkdir()
    case = sample(MeshSettings(size_mm=8, local_size_mm=8, size_source_policy='background_field'))
    mesh, _ = make_mesh(case, source, out)
    quality = mesh['quality']
    assert quality['short_edge_refinement'] and quality['passed_basic_checks']
    assert quality['minimum_angle_deg'] > 1 and quality['relative_area_error'] < 1e-7
    cut_nodes = [mesh['nodes'][str(node)][:2] for node in mesh['groups']['cutouts']]
    assert [50, 150] in cut_nodes and [50.001, 150] in cut_nodes
