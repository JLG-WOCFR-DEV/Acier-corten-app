from pathlib import Path
import ezdxf
import pytest
from shapely import wkt

from oxypanel import projects, corrections, cutting_workflow, drafts, panel_export
from oxypanel.desktop_worker import dispatch
from oxypanel.dxf import read_dxf, compare
from oxypanel.model import InputError


SPEC = dict(width_mm=200, height_mm=300, thickness_mm=3, bridge_mm=8, hole_mm=3,
            border_mm=20, tolerance_mm=.15, process='laser', material='Corten à confirmer', supplier='Oxymax (Bretagne)')


def source(extra=''):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
            '<rect width="200" height="300" fill="black"/>'
            '<rect x="20" y="20" width="160" height="260" fill="white"/>'
            '<rect x="70" y="80" width="30" height="40" fill="black"/>'+extra+'</svg>')


def detached(tmp_path):
    return cutting_workflow.create_svg_draft(source(), SPEC, 'Arbre avec îlot', root=tmp_path/'library', repair_disconnected=True)


def export(snapshot, target):
    return dispatch(dict(operation='export_panel_dxf', path=snapshot['path'], panel=1,
                         destination=str(target), expected_revision=snapshot['project']['active_revision']))


def test_svg_to_bridge_to_dxf_roundtrip_and_undo_redo(tmp_path, monkeypatch):
    monkeypatch.setattr(drafts, 'library_root', lambda: tmp_path/'library')
    before = dispatch(dict(operation='create_generated_svg_draft', svg=source(), spec=SPEC,
                           prompt='Arbre avec îlot', repair_disconnected=True))
    root = Path(before['path'])
    original = before['project']['source']['sha256']
    island = next(f for f in before['panels'][0]['findings'] if f['code']=='DISCONNECTED_METAL')
    assert before['panels'][0]['geometry_status'] == 'rejected'
    with pytest.raises(InputError, match='DXF indisponible'):
        export(before, tmp_path/'unrepaired.dxf')
    proposal = dispatch(dict(operation='suggest_bridge', path=str(root), panel=1,
                             center=island['position_mm'], expected_revision=before['project']['active_revision']))
    assert proposal['before']['metrics']['metal_components'] == 2
    assert proposal['after']['metrics']['metal_components'] == 1
    assert proposal['parameters']['width_mm'] == 8
    assert proposal['removed_metal_mm2'] == 0
    assert proposal['added_metal_mm2'] == pytest.approx(50*8)
    assert projects.snapshot(root)['project']['source']['sha256'] == original
    with pytest.raises(InputError, match='DXF indisponible'):
        export(before, tmp_path/'preview-only.dxf')
    applied = corrections.apply(root, proposal['id'])
    target = tmp_path/'repaired.dxf'
    result = export(applied, target)
    assert result['dxf_roundtrip']['passed']
    assert result['manufacturing_status'] == 'not_evaluated_supplier_profile_unconfirmed'
    assert result['revision'] == applied['project']['active_revision']
    doc = ezdxf.readfile(target)
    assert doc.units == 4
    found = list(doc.modelspace())
    assert all(e.dxftype()=='CIRCLE' or (e.dxftype()=='LWPOLYLINE' and e.closed) for e in found)
    assert {e.dxf.layer for e in found[:-1]} <= {'DECOUPE_INTERIEURE'} and found[-1].dxf.layer == 'DECOUPE_EXTERIEURE'
    _, folder, _ = projects.active(root, applied['project'])
    geom = wkt.loads((folder/'panel-01.wkt').read_text())
    assert compare(geom, read_dxf(target, 300), .15)['passed']
    assert (root/'sources/original.svg').read_text() == source()
    assert not any(f['code']=='BORDER_INTERRUPTED' for f in applied['panels'][0]['findings'])
    undone = corrections.history(root, -1)
    assert undone['project']['source']['sha256'] == original
    with pytest.raises(InputError, match='DXF indisponible'):
        export(undone, tmp_path/'undone.dxf')
    redone = corrections.history(root, 1)
    assert export(redone, tmp_path/'redone.dxf')['dxf_roundtrip']['passed']


def test_multiple_islands_are_repaired_one_proposal_at_a_time(tmp_path):
    value = cutting_workflow.create_svg_draft(source('<rect x="120" y="180" width="20" height="30" fill="black"/>'), SPEC,
                                             'Deux îlots', root=tmp_path/'library', repair_disconnected=True)
    root = value['path']
    assert value['panels'][0]['metrics']['metal_components'] == 3
    for expected in (2, 1):
        proposal = corrections.suggest_bridge(root, 1)
        assert proposal['after']['metrics']['metal_components'] == expected
        value = corrections.apply(root, proposal['id'])
    assert export(value, tmp_path/'both.dxf')['dxf_roundtrip']['passed']
    with pytest.raises(InputError, match='Aucun îlot'):
        corrections.suggest_bridge(root, 1)


def test_bridge_uses_the_reported_island_even_when_pieces_have_equal_areas(tmp_path):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
           '<rect x="100" y="100" width="20" height="20" fill="black"/>'
           '<rect x="40" y="100" width="20" height="20" fill="black"/></svg>')
    value = cutting_workflow.create_svg_draft(svg, SPEC, 'Pièces égales', root=tmp_path/'library', repair_disconnected=True)
    island = next(f for f in value['panels'][0]['findings'] if f['code']=='DISCONNECTED_METAL')
    proposal = corrections.suggest_bridge(value['path'], 1, center=island['position_mm'])
    assert proposal['after']['metrics']['metal_components'] == 1


def test_suggested_bridge_has_full_width_anchors_instead_of_a_narrow_corner_join(tmp_path):
    value = detached(tmp_path)
    proposal = corrections.suggest_bridge(value['path'], 1, width_mm=10)
    assert proposal['added_metal_mm2'] == pytest.approx(500)
    assert not any(f['code']=='EROSION_DISCONNECTION' for f in proposal['after']['findings'])
    assert proposal['parameters']['start'][1] >= 85


def test_piece_too_narrow_for_full_width_anchors_needs_manual_review(tmp_path):
    value = cutting_workflow.create_svg_draft(source().replace('width="30" height="40"', 'width="4" height="40"'),
                                             SPEC, 'Îlot étroit', root=tmp_path/'library', repair_disconnected=True)
    with pytest.raises(InputError, match='trop étroite'):
        corrections.suggest_bridge(value['path'], 1)
    assert not (Path(value['path'])/'proposals').exists()


@pytest.mark.parametrize('parameters', [dict(center=[10,10]), dict(center=[150,250]),
    dict(center=[-1,10]), dict(width_mm=0), dict(width_mm=True), dict(width_mm=51),
    dict(expected_revision='obsolete')])
def test_bad_bridge_request_never_creates_a_proposal(tmp_path, parameters):
    before = detached(tmp_path)
    with pytest.raises(InputError):
        corrections.suggest_bridge(before['path'], 1, **parameters)
    assert not (Path(before['path'])/'proposals').exists()


@pytest.mark.parametrize('value', [1, 'true', None])
def test_repair_flag_is_explicit_boolean(tmp_path, value):
    with pytest.raises(InputError, match='booléen'):
        cutting_workflow.create_svg_draft(source(), SPEC, 'Brief', root=tmp_path/'absent', repair_disconnected=value)
    assert not (tmp_path/'absent').exists()


def test_empty_svg_cannot_bypass_rejection_with_repair_flag(tmp_path):
    with pytest.raises(InputError):
        cutting_workflow.create_svg_draft(source().replace('fill="black"', 'fill="white"'), SPEC,
                                         'Vide', root=tmp_path/'absent', repair_disconnected=True)
    assert not (tmp_path/'absent').exists()


def connected(tmp_path):
    return cutting_workflow.create_svg_draft(Path('examples/laser-tree-brief.svg').read_text(), SPEC, 'Arbre', root=tmp_path/'library')


def test_export_refuses_existing_file_project_paths_and_stale_revision(tmp_path):
    value = connected(tmp_path)
    existing = tmp_path/'exists.dxf'
    existing.write_bytes(b'Keep my file')
    for destination in (existing, Path(value['path'])/'new.dxf', tmp_path/'wrong.svg', tmp_path/'missing'/'x.dxf'):
        with pytest.raises(InputError):
            export(value, destination)
    assert existing.read_bytes() == b'Keep my file'
    assert not (Path(value['path'])/'new.dxf').exists()
    stale = dict(value, project={**value['project'], 'active_revision':'obsolete'})
    with pytest.raises(InputError, match='révision a changé'):
        export(stale, tmp_path/'stale.dxf')


def test_export_checks_integrity_and_removes_incomplete_temporary_files(tmp_path, monkeypatch):
    value = connected(tmp_path)
    monkeypatch.setattr(panel_export, 'compare', lambda *args: {'passed':False})
    with pytest.raises(InputError, match='ne correspond pas'):
        export(value, tmp_path/'bad.dxf')
    assert not (tmp_path/'bad.dxf').exists()
    assert not list(tmp_path.glob('.acier-dxf-*'))
    _, folder, _ = projects.active(Path(value['path']), value['project'])
    (folder/'panel-01.dxf').write_text('tampered')
    with pytest.raises(InputError, match='Artefact géométrique modifié'):
        export(value, tmp_path/'tampered.dxf')


def test_export_does_not_overwrite_a_file_created_during_publication(tmp_path, monkeypatch):
    value = connected(tmp_path)
    link = panel_export.os.link
    def raced_link(temporary, target):
        target.write_bytes(b'Created concurrently')
        link(temporary, target)
    monkeypatch.setattr(panel_export.os, 'link', raced_link)
    with pytest.raises(InputError, match='Aucun fichier existant remplacé'):
        export(value, tmp_path/'race.dxf')
    assert (tmp_path/'race.dxf').read_bytes() == b'Created concurrently'
    assert not list(tmp_path.glob('.acier-dxf-*'))
