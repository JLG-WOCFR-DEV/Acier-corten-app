import re
import pytest
from shapely.geometry import box
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import MechanicalCase, Loads, write_json, read_json
from oxypanel.mechanical_results import normalize
from oxypanel.solver_runner import execute


@pytest.mark.docker
@pytest.mark.parametrize('solver', ['aster','calculix'])
def test_actual_beam_then_singular_model(tmp_path,solver):
    source=tmp_path/'beam.wkt';source.write_text(box(0,0,30,300).wkt)
    case=MechanicalCase('test','beam.wkt',30,300,3,'clamped_bottom',Loads(1e-5))
    path=tmp_path/'case.json';write_json(path,case.to_dict())
    progress = []
    run=run_case(path,solver,tmp_path/'good',progress=progress.append)
    assert [event['stage'] for event in progress] == ['mesh', 'solver', 'fields']
    assert run['execution_status']=='completed'
    assert run['numerical_status']=='satisfactory'
    assert run['qualification_status']=='not_evaluated'
    assert run['results']['max_displacement_mm']==pytest.approx(.0211,rel=.01)
    assert run['results']['balance']['passed']
    # Deliberate deck corruption, outside the supported case generator: no supports.
    bad=tmp_path/'singular';bad.mkdir()
    for p in (tmp_path/'good'/'decks').iterdir():
        if p.is_file():(bad/p.name).write_bytes(p.read_bytes())
    if solver=='aster':
        p=bad/'panel.comm';text=re.sub(r'\nfixed = AFFE_CHAR_CINE\(.*?\nres = ', '\nres = ',p.read_text(),flags=re.S)
        free=text.replace(', _F(CHARGE=fixed)','');assert 'fixed' not in free and free!=text
        p.write_text(free)
    else:
        p=bad/'panel.inp';p.write_text(re.sub(r'\*BOUNDARY\n.*?\*STEP','*STEP',p.read_text(),flags=re.S))
    failed=execute(bad,solver)
    if failed['execution_status']=='completed':
        # Some solver builds finish a singular model with unusable fields.
        try:
            summary,_=normalize(case,read_json(tmp_path/'good'/run['artifacts']['mesh']),bad,solver)
        except (ValueError,KeyError):
            return
        assert summary['numerical_status']!='satisfactory'
    else:
        assert failed['execution_status']=='failed'
