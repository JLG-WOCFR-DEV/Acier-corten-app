from dataclasses import replace
import pytest
from oxypanel.mechanical_case import Material,Loads,MechanicalCase,digest
from oxypanel.mechanical_limits import assess_limits,limits_from_result
from oxypanel.model import InputError


def steel(**kwargs):
    return Material(yield_strength_MPa=235,yield_strength_source='Donnée synthétique de test, non qualifiée',
                    yield_thickness_min_mm=1,yield_thickness_max_mm=3,**kwargs)


def assessment(stress=100,w=.1,t=3,material=None,loads=None):
    return assess_limits(material or steel(),loads or Loads(.1),t,stress,w)


@pytest.mark.parametrize('stress,status',[(234.999,'below_supplied_limit'),(235,'limit_reached'),(236,'limit_reached')])
def test_yield_boundary_and_no_invented_permanent_set(stress,status):
    a=assessment(stress=stress)
    assert a['yield']['status']==status
    assert a['yield']['ratio']==pytest.approx(stress/235)
    assert a['permanent_set']['residual_displacement_mm'] is None
    assert a['qualification_status']=='not_evaluated'
    assert a['fatigue']['life_cycles'] is None
    assert a['status']==('beyond_elastic_model' if stress>=235 else 'no_limit_detected')


def test_bending_ratio_is_not_a_plasticity_or_buckling_verdict():
    a=assessment(stress=1,w=.601,t=3)
    assert a['geometric']['status']=='review_required'
    assert a['yield']['status']=='below_supplied_limit'
    assert a['buckling']['status']=='not_assessed'
    assert not a['geometric']['normative']
    assert assessment(w=.6)['geometric']['status']=='no_alert'


def test_thickness_change_disables_inapplicable_yield_data():
    material=replace(steel(),yield_thickness_min_mm=2)
    a=assessment(material=material,t=1,stress=1000,w=.01)
    assert a['yield']['status']=='thickness_outside_source'
    assert a['yield']['ratio'] is None and a['status']=='missing_data'
    assert assessment(material=material,t=2)['yield']['ratio'] is not None


def test_unknown_material_never_gets_an_assumed_yield_strength():
    a=assessment(material=Material(name='Corten selon le nom seulement'))
    assert a['status']=='missing_data' and a['yield']['strength_MPa'] is None
    assert a['yield']['ratio'] is None


@pytest.mark.parametrize('cycles',[None,1,1000000])
def test_repetitions_require_fatigue_assessment_even_below_yield(cycles):
    a=assessment(stress=1,loads=Loads(.1,application='repeated',cycles=cycles))
    assert a['status']=='review_required'
    assert a['fatigue']['status']=='requires_assessment'
    assert a['fatigue']['cycles']==cycles and a['fatigue']['life_cycles'] is None
    assert a['yield']['status']=='below_supplied_limit'


@pytest.mark.parametrize('kwargs',[{'yield_strength_MPa':235},
    {'yield_strength_source':'fiche seule'}, {'yield_strength_MPa':-1},
    {'yield_strength_MPa':True},{'yield_strength_MPa':float('nan')},
    {'yield_strength_MPa':235,'yield_strength_source':'x','yield_thickness_min_mm':3,'yield_thickness_max_mm':1}])
def test_invalid_material_metadata(kwargs):
    with pytest.raises(InputError):
        Material(**kwargs)


@pytest.mark.parametrize('kwargs',[{'application':'fatigue_safe'},{'cycles':5},
    {'application':'repeated','cycles':True},{'application':'repeated','cycles':0},
    {'application':'repeated','cycles':1.5},{'application':'repeated','cycles':float('inf')}])
def test_invalid_load_history(kwargs):
    with pytest.raises(InputError):
        Loads(.1, **kwargs)


def test_metadata_changes_fingerprints_and_historical_cases_do_not_inherit_current_material():
    c=MechanicalCase('test','plate.wkt',100,100,3,'clamped_perimeter',Loads(.1))
    assert digest(c.to_dict())!=digest(replace(c,material=steel()).to_dict())
    assert digest(c.to_dict())!=digest(replace(c,loads=Loads(.1,application='repeated')).to_dict())
    old_case = c.to_dict()
    old_case['material'] = {k: v for k, v in old_case['material'].items() if not k.startswith('yield_')}
    old_case['loads']={'pressure_MPa':.1,'gravity_m_s2':[0,0,0]}
    results={'max_von_mises_MPa':300,'min_uz_mm':-.1,'max_uz_mm':0}
    a=limits_from_result(old_case,results)
    assert a['yield']['status']=='missing_data' and a['geometric']['max_normal_mm']==.1


def test_html_prominently_reports_exceeded_limit_without_modifying_numerical_status(tmp_path):
    from oxypanel.mechanical import write_report
    a=assessment(stress=300)
    data={'execution_status':'completed','numerical_status':'satisfactory','results':{'model_assessment':a}}
    write_report(tmp_path,data,'Exemple')
    html=(tmp_path/'report.html').read_text()
    assert 'Limite élastique atteinte' in html and 'pli permanent non calculé' in html
    assert data['numerical_status']=='satisfactory'


def test_gravity_traction_unchanged_by_cycle_metadata():
    a=MechanicalCase('a','a.wkt',100,100,3,'clamped_perimeter',Loads(.01,gravity_m_s2=[0,-9.81,0]))
    b=replace(a,loads=replace(a.loads,application='repeated',cycles=100000))
    assert a.surface_traction()==b.surface_traction()
