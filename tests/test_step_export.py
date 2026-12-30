"""STEP export: the solid read back from the written file is the plate of the checked DXF."""
from pathlib import Path
import json
import subprocess

import pytest
from shapely.geometry import MultiPolygon, Point, box

from oxypanel import panel_export, projects
from oxypanel.cli import main
from oxypanel.desktop_worker import dispatch
from oxypanel.dxf import compare, dxf_arcs, write_dxf
from oxypanel.model import InputError, Settings

# An L-shaped cut in the upper left and a round one in the lower right: no symmetry hides a mirrored plate.
SOURCE = ('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
          '<path fill-rule="evenodd" d="M0 0H200V300H0Z M20 20H90V50H50V120H20Z '
          'M170 230A30 30 0 1 1 110 230A30 30 0 1 1 170 230Z"/></svg>')


@pytest.fixture
def project(tmp_path):
    source = tmp_path/'motif.svg'
    source.write_text(SOURCE)
    root = tmp_path/'project'
    dispatch(dict(operation='new_project', path=str(root), source=str(source),
                  settings=dict(panel_width_mm=200, panel_height_mm=300, thickness_mm=4)))
    return dispatch(dict(operation='analyze', path=str(root)))


def export(snapshot, target, **changes):
    return dispatch(dict(operation='export_panel_step', path=snapshot['path'], panel=1, destination=str(target),
                         expected_revision=snapshot['project']['active_revision']) | changes)


@pytest.mark.mesh
def test_project_exports_one_solid_that_follows_its_dxf(project, tmp_path):
    target = tmp_path/'panneau.step'
    result = export(project, target)
    assert result['step_roundtrip']['passed'] and result['step_roundtrip']['topology_after'] == (1, 2)
    assert project['panels'][0]['dxf_arcs']['circles'] == 1
    solid = result['solid']
    assert (solid['solids'], solid['loose_shapes']) == (1, 0)
    # Back, front, then one face per line, arc or circle of the workshop file.
    assert solid['faces'] == 2+sum(project['panels'][0]['dxf_arcs'].values())
    assert solid['thickness_mm'] == pytest.approx(4, abs=1e-3)
    assert result['purpose'] == 'assembly_reference_not_for_cutting'
    text = target.read_text()
    assert 'SI_UNIT(.MILLI.,.METRE.)' in text and "'Panneau-01'" in text and 'utiliser le DXF' in text
    assert str(tmp_path) not in text
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ['motif.svg', 'panneau.step']


@pytest.mark.mesh
def test_command_line_exports_the_applied_panel(project, tmp_path, capsys):
    target = tmp_path/'cli.step'
    assert main(['step-export', '--project', project['path'], '--out', str(target)]) == 0
    assert json.loads(capsys.readouterr().out)['file'] == str(target.resolve())
    assert target.is_file()


@pytest.mark.mesh
@pytest.mark.parametrize('geometry', [
    MultiPolygon([box(0, 0, 80, 300).difference(Point(30, 40).buffer(12)), box(100, 0, 200, 300).difference(box(120, 200, 150, 280))]),
    box(0, 0, 200, 300).difference(Point(150, 60).buffer(20, quad_segs=32).union(box(130, 60, 170, 120))),
], ids=['two regions', 'arc joined to lines'])
@pytest.mark.parametrize('arcs', [.0375, None])
def test_section_read_back_matches_the_geometry(tmp_path, geometry, arcs):
    settings = Settings(panel_width_mm=200, panel_height_mm=300)
    write_dxf(tmp_path/'panel.dxf', geometry, 300, arc_tolerance_mm=arcs)
    section, measures = panel_export._write_step(tmp_path/'panel.dxf', tmp_path/'panel.step', settings, 1)
    assert compare(geometry, section, settings.tolerance_mm)['passed']
    assert panel_export._solid_matches(measures, geometry, settings)
    assert measures['faces'] == 2*measures['solids']+sum(dxf_arcs(tmp_path/'panel.dxf').values())
    assert (measures['faces'] < 20) == bool(arcs)


def test_step_refusals_leave_every_file_alone(project, tmp_path, monkeypatch):
    monkeypatch.setattr(panel_export, '_write_step', lambda *_: pytest.fail('refused before any solid is built'))
    kept = tmp_path/'kept.step'
    kept.write_text('Keep me')
    for target, changes in [(kept, {}), (tmp_path/'wrong.dxf', {}), (Path(project['path'])/'inside.step', {}),
                            (tmp_path/'new.step', {'expected_revision': 'obsolete'}), (tmp_path/'new.step', {'panel': 2})]:
        with pytest.raises(InputError):
            export(project, target, **changes)
    assert kept.read_text() == 'Keep me' and not (tmp_path/'new.step').exists()
    assert not (Path(project['path'])/'inside.step').exists()


@pytest.mark.parametrize('stderr, message', [
    ('ImportError: Gmsh indisponible. Installer', 'Gmsh n’est pas installé'), ('ValueError: Extrusion incomplète', 'Extrusion incomplète')])
def test_a_failed_builder_names_its_cause_and_publishes_nothing(project, tmp_path, monkeypatch, stderr, message):
    monkeypatch.setattr(panel_export.subprocess, 'run', lambda args, **_: subprocess.CompletedProcess(args, 1, '', stderr))
    with pytest.raises(InputError, match=message):
        export(project, tmp_path/'panel.step')
    assert not list(tmp_path.glob('*.step')) and not list(tmp_path.glob('.acier-*'))


@pytest.mark.parametrize('defect', ['mirrored', 'solids', 'loose_shapes', 'thickness_mm', 'volume_mm3'])
def test_a_solid_that_differs_from_the_panel_is_not_published(project, tmp_path, monkeypatch, defect):
    from shapely import affinity, wkt
    _, folder, _ = projects.active(*projects.load(project['path']))
    geometry = wkt.loads((folder/'panel-01.wkt').read_text())
    measures = dict(solids=1, back_faces=1, loose_shapes=0, thickness_mm=4., section_area_mm2=geometry.area,
                    volume_mm3=geometry.area*4)
    section = geometry
    if defect == 'mirrored':
        section = affinity.scale(geometry, yfact=-1, origin=(0, 150))
    else:
        measures[defect] += 1

    def built(source, target, settings, panel):
        target.write_text('solid')
        return section, measures
    monkeypatch.setattr(panel_export, '_write_step', built)
    with pytest.raises(InputError, match='export interrompu'):
        export(project, tmp_path/'panel.step')
    assert not list(tmp_path.glob('*.step'))
