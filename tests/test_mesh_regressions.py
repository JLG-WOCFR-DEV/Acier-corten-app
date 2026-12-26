from pathlib import Path
import subprocess
import sys
import pytest
from oxypanel.svg import read_svg
from oxypanel.geometry import split_panels
from oxypanel.model import Settings
from oxypanel.mechanical_case import read_json

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.campaign
@pytest.mark.mesh
@pytest.mark.parametrize('source,panels,index', [('03-botanical.svg',1,0),('08-triptych.svg',3,2)])
def test_known_acute_corner_mesh_is_refused(tmp_path,source,panels,index):
    settings=Settings(panels=panels)
    geometry=read_svg(ROOT/'examples'/source,settings.width_mm,settings.panel_height_mm)
    piece=split_panels(geometry,settings)[index]
    path = tmp_path / 'piece.wkt'
    path.write_text(piece.wkt)
    result=subprocess.run([sys.executable,'-m','oxypanel.mesh_worker',str(path),str(tmp_path/'mesh'),
                           '--height','1800','--size','40'],capture_output=True,text=True,timeout=120)
    assert result.returncode==0,result.stderr
    quality=read_json(tmp_path/'mesh'/'quality.json')
    assert quality['minimum_angle_deg']<1
    assert not quality['passed_basic_checks']
