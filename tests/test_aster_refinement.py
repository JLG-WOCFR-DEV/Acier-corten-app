from dataclasses import asdict, replace
import pytest
from shapely.geometry import box
from oxypanel import projects
from oxypanel.mechanical_case import MechanicalCase, Loads, digest, write_json
from oxypanel.mechanical import physical_digest, run_case, run_study
from oxypanel.mechanical_decks import write_case_decks
from oxypanel.variant_study import _context
from oxypanel.model import InputError


def sample(**changes):
    return MechanicalCase('test','plate.wkt',100,200,3,'clamped_perimeter',Loads(.01),**changes)


def test_default_contract_is_exactly_historical():
    case=sample();historical=asdict(case)
    historical.pop('aster_postprocessing');historical['mesh'].pop('size_source_policy');historical['mesh'].pop('contour_order');historical['mesh'].pop('contour_detail')
    assert case.to_dict()==historical
    assert 'aster_postprocessing' not in _context(case,'geometry','aster','study')[0]


@pytest.mark.parametrize('value',[None,True,'FORCE','mini','sans',-1])
def test_unsupported_modes_rejected(value):
    with pytest.raises(InputError,match='Raffinement'):sample(aster_postprocessing=value)


def test_explicit_mode_roundtrips_and_changes_execution_not_physics(tmp_path):
    case=sample();forced=replace(case,aster_postprocessing='force');geometry=box(0,0,100,200)
    (tmp_path/'plate.wkt').write_text(geometry.wkt)
    write_json(tmp_path/'case.json',forced.to_dict())
    assert MechanicalCase.load(tmp_path/'case.json')[0]==forced
    assert digest(case.to_dict())!=digest(forced.to_dict())
    assert physical_digest(case,geometry)==physical_digest(forced,geometry)
    assert _context(case,'g','aster','study')[1]!=_context(forced,'g','aster','study')[1]


def test_deck_changes_only_supports_and_solver(tmp_path):
    mesh={'nodes':{'1':[0,0,0],'2':[100,0,0],'3':[100,200,0],'4':[0,200,0]},
          'triangles':[[1,2,3],[1,3,4]],'coordinates':'mechanical_y_up',
          'groups':{'exterior':[1,2,3,4],'bottom':[1,2],'cutouts':[]},
          'quality':{'passed_basic_checks':True,'geometry_area_mm2':20000}}
    for mode in ('auto','force'):write_case_decks(sample(aster_postprocessing=mode),mesh,tmp_path/mode)
    standard=(tmp_path/'auto/panel.comm').read_text();forced=(tmp_path/'force/panel.comm').read_text()
    direct=", SOLVEUR=_F(METHODE='MUMPS', POSTTRAITEMENTS='FORCE', RESI_RELA=1e-6)"
    iterative=", SOLVEUR=_F(METHODE='GCPC', PRE_COND='LDLT_DP', RENUM='METIS', RESI_RELA=1e-10, NMAX_ITER=1000)"
    assert forced.count(direct)==1 and standard.count(iterative)==1 and 'NPREC' not in standard+forced
    supports=forced.split('DDL_IMPO=(',1)[1].split(', FORCE_NODALE=',1)[0]
    assert standard.replace(f'\nfixed = AFFE_CHAR_CINE(MODELE=model, MECA_IMPO=({supports})','').replace(
        'EXCIT=(_F(CHARGE=load), _F(CHARGE=fixed))'+iterative,'EXCIT=_F(CHARGE=load)')==forced.replace(
        f'DDL_IMPO=({supports}, ','').replace(direct,'')
    for name in ('panel.mail','panel.inp','loads.json','panel.export'):
        assert (tmp_path/'auto'/name).read_bytes()==(tmp_path/'force'/name).read_bytes()


@pytest.mark.parametrize('runner',[run_case,run_study])
def test_calculix_refused_before_output_or_execution(tmp_path,runner):
    (tmp_path/'plate.wkt').write_text(box(0,0,100,200).wkt)
    write_json(tmp_path/'case.json',sample(aster_postprocessing='force').to_dict())
    with pytest.raises(InputError,match='réservé à Code_Aster'):runner(tmp_path/'case.json','calculix',tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_project_preserves_and_validates_setting(tmp_path):
    source=tmp_path/'plate.svg';source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root=tmp_path/'project';projects.new_project(root,source,{'panel_width_mm':100,'panel_height_mm':200})
    state=projects.analyze_project(root)['project'];mechanics={**state['mechanical'],'aster_postprocessing':'force'}
    projects.configure(root,state['settings'],mechanics,state['raster'])
    assert projects.build_case(root,1)['case'].aster_postprocessing=='force'

    assert projects.snapshot(root)['project']['mechanical']['aster_postprocessing']=='force'
    with pytest.raises(InputError,match='Raffinement'):
        projects.configure(root,state['settings'],{**mechanics,'aster_postprocessing':'mini'},state['raster'])
    assert projects.build_case(root,1)['case'].aster_postprocessing=='force'


@pytest.mark.parametrize('initial,changed',[('auto','force'),('force','auto')])
def test_variant_current_configuration_includes_solver_refinement(tmp_path,initial,changed):
    from oxypanel import variant_study
    from test_variant_study import prepared
    root=prepared(tmp_path)
    project=projects.snapshot(root)['project']
    mechanics={**project['mechanical'],'aster_postprocessing':initial}
    projects.configure(root,project['settings'],mechanics,project['raster'])
    response=variant_study.create_from_project(root,1,'aster','run',[1,3])
    key=response['variant_study_id']
    row=lambda snapshot:next(s for s in snapshot['variant_studies'] if s['id']==key)
    assert row(response)['configuration_matches_active']
    frozen=(root/'variant-studies'/key/'study.json').read_bytes()
    projects.configure(root,project['settings'],{**mechanics,'aster_postprocessing':changed},project['raster'])
    assert not row(projects.snapshot(root))['configuration_matches_active']
    assert (root/'variant-studies'/key/'study.json').read_bytes()==frozen
    projects.configure(root,project['settings'],mechanics,project['raster'])
    assert row(projects.snapshot(root))['configuration_matches_active']
