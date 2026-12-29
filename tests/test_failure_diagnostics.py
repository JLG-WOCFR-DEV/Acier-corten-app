import io
import subprocess
import tarfile
from pathlib import Path
import pytest
from oxypanel.failure_diagnostics import mesh_process_failure, mesh_quality_failure, solver_failure, failure_html, prefixed
from oxypanel.mechanical_case import MechanicalCase, Loads, write_json
from oxypanel.mechanical import run_case, run_study
from oxypanel.solver_runner import execute

# Minimal excerpts retained from the actual PRO-6.2 campaign; no full solver dump.
GMSH='ValueError: Limite de ressources : 217556 triangles > 200000\n'
ASTER=''' ║ <EXCEPTION> <FACTOR_57>
 ║ Erreur calculée   : 1.38593e-06
 ║ Erreur acceptable : 1e-06   (RESI_RELA)
--- DIAGNOSTIC JOB : <S>_ERROR
'''


def test_recorded_failures_are_classified_without_changing_acceptance():
    d=mesh_process_failure(GMSH,'mesh-attempt-1/process.log')
    assert d['code']=='mesh_resource_limit' and d['values']['triangles']==217556
    assert mesh_process_failure('unknown crash','process.log')['code']=='mesh_process_failed'
    q=mesh_quality_failure([{'directory':f'mesh-attempt-{i}','algorithm':a,'quality':{'minimum_angle_deg':angle}}
                            for i,a,angle in [(1,6,.136259295),(2,5,.145233539)]])
    assert q['code']=='mesh_quality_refused' and '0.136259°' in q['message']
    s=solver_failure('aster',ASTER,1,['aster-displacements.txt'])
    assert s['code']=='solver_precision_refused' and s['values']['calculated_error']==1.38593e-6
    assert 'Ne relâchez pas' in s['action']


@pytest.mark.parametrize('log',[ASTER.replace('<EXCEPTION> <FACTOR_57>','warning'),ASTER.replace('1.38593e-06','NaN'),ASTER.replace('1.38593e-06','1e999'),ASTER.replace('1.38593e-06','1e-8')])
def test_incomplete_or_inconsistent_evidence_stays_unknown(log):
    assert solver_failure('aster',log,1,[])['code']=='solver_output_refused'


def test_failure_propagates_to_study_and_local_report_links(tmp_path,monkeypatch):
    (tmp_path/'plate.wkt').write_text('POLYGON ((0 0,100 0,100 100,0 100,0 0))')
    case=MechanicalCase('test','plate.wkt',100,100,3,'clamped_perimeter',Loads(.01))
    write_json(tmp_path/'case.json',case.to_dict())
    monkeypatch.setattr('oxypanel.mechanical.subprocess.run',lambda args,**kw:subprocess.CompletedProcess(args,1,'',GMSH))
    out=tmp_path/'study';study=run_study(tmp_path/'case.json','aster',out)
    assert study['execution_status']=='failed' and study['numerical_status']=='insufficient'
    diagnostic=study['failure_diagnostic']
    assert diagnostic['evidence']==['level-1/mesh-attempt-1/process.log']
    assert (out/diagnostic['evidence'][0]).is_file()
    assert 'href="level-1/mesh-attempt-1/process.log"' in (out/'report.html').read_text()
    assert not (out/'level-2').exists()


def test_runner_retains_precision_cause_and_cleans_up(tmp_path,monkeypatch):
    for name in ['panel.comm','panel.mail','panel.export']:(tmp_path/name).write_text('')
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode='w') as archive:
        for name,value in {'aster.log':ASTER,'process-exit.txt':'1'}.items():
            b=value.encode();info=tarfile.TarInfo(name);info.size=len(b);archive.addfile(info,io.BytesIO(b))
    calls=[]
    def fake(args,**kw):
        calls.append(args)
        if args[1]=='run':return subprocess.CompletedProcess(args,0,stream.getvalue(),b'')
        return subprocess.CompletedProcess(args,0,'amd64' if args[1]=='info' else '', '')
    monkeypatch.setattr('oxypanel.solver_runner.subprocess.run',fake)
    result=execute(tmp_path,'aster')
    assert result['execution_status']=='failed' and not result['completed_without_solver_error']
    assert result['failure_diagnostic']['code']=='solver_precision_refused'
    assert any(args[1:3]==['rm','-f'] for args in calls)


def test_html_escapes_diagnostics_and_rejects_external_or_traversal_links():
    d={'message':'<script>bad()</script>','action':'<img src=x>','evidence':['javascript:bad','../outside','/absolute','https://remote','level-1/process.log']}
    h=failure_html({'failure_diagnostic':d})
    assert '<script>' not in h and '<img' not in h
    assert h.count('<a href=')==1 and 'href="level-1/process.log"' in h
    assert prefixed({'evidence':['aster.log']},'decks/aster')['evidence']==['decks/aster/aster.log']


# Excerpt from the real ELIM_LAGR diagnostic on the installed Aster image.
MISSING_SUPERLU = """<EXCEPTION> <FERMETUR_4>
Cette fonctionnalité nécessite que la bibliothèque "PETSc" ait été construite
avec le support du solveur "SuperLU".
"""


def test_missing_optional_solver_dependency_is_not_physical_instability():
    result=solver_failure('aster',MISSING_SUPERLU,1,['aster-displacements.txt'])
    assert result['code']=='solver_feature_unavailable'
    assert result['values']=={'solver_code':'FERMETUR_4','dependency':'PETSc/SuperLU'}
    assert result['evidence']==['aster.log']
    assert 'automatiquement' in result['action']


@pytest.mark.parametrize('log',[MISSING_SUPERLU.replace('<EXCEPTION>','warning'),
                                MISSING_SUPERLU.replace('SuperLU','other'),
                                'PETSc supports SuperLU'])
def test_dependency_names_without_specific_exception_are_not_classified(log):
    assert solver_failure('aster',log,1,[])['code']=='solver_output_refused'
    assert solver_failure('calculix',MISSING_SUPERLU,1,[])['code']=='solver_output_refused'


# Excerpt from the real ramures refusal of 2026-12-29; the log prints the frame twice.
FRAME = """ ╔================================================================================================╗
 ║ <EXCEPTION> <FACTOR_11>                                                                        ║
 ║                                                                                                ║
 ║ Problème : la matrice est singulière ou presque singulière :                                   ║
 ║   Lors de la factorisation de la matrice, on a rencontré un problème                           ║
 ║   (pivot nul ou presque nul) à la ligne 3357 qui correspond au degré de liberté donné          ║
 ║ ci-dessus.                                                                                     ║
"""
SINGULAR = ('Degré de liberté physique associé au noeud 552 et à la composante DZ.\n\n\n' + FRAME
            + 'libaster.AsterError:\n' + FRAME + '--- DIAGNOSTIC JOB : <S>_ERROR\n')


def test_singular_matrix_is_named_with_its_node_and_never_suggests_relaxing():
    result=solver_failure('aster',SINGULAR,1,['aster-displacements.txt'])
    assert result['code']=='solver_matrix_singular'
    assert result['message'].endswith('pivot quasi nul au nœud 552 (DZ).')
    assert result['values']=={'solver_code':'FACTOR_11','node':552,'component':'DZ'}
    assert 'Ne relâchez pas NPREC' in result['action'] and 'appuis' in result['action']


def test_singular_matrix_without_its_node_stays_named():
    result=solver_failure('aster',FRAME,1,[])
    assert result['code']=='solver_matrix_singular' and result['values']=={'solver_code':'FACTOR_11'}
    assert result['message'].endswith('pivot quasi nul.')


def test_other_messages_are_not_a_singular_matrix():
    assert solver_failure('aster',SINGULAR.replace('<EXCEPTION>','warning'),1,[])['code']=='solver_output_refused'
    assert solver_failure('aster',SINGULAR.replace('FACTOR_11','FACTOR_12'),1,[])['code']=='solver_output_refused'
    assert solver_failure('calculix',SINGULAR,1,[])['code']=='solver_output_refused'
    assert solver_failure('aster',SINGULAR,137,[])['code']=='solver_killed'


# Excerpt from the real refusal of an unsupported panel, 2026-12-29.
NOT_CONVERGED = """ ║ <EXCEPTION> <ALGELINE4_6>
 ║ Solveur GCPC :
 ║  La résolution du système linéaire a échoué car le critère de convergence n'a pu être
 ║ satisfait avec le nombre d'itérations autorisées.
 ║    norme du résidu relatif après 1001 itérations :  3626098.226565
"""


def test_iterative_solver_without_convergence_is_named():
    result=solver_failure('aster',NOT_CONVERGED,1,['aster-displacements.txt'])
    assert result['code']=='solver_not_converged' and 'après 1001 itérations' in result['message']
    assert result['values']=={'solver_code':'ALGELINE4_6','iterations':1001}
    assert 'ne relâchez pas RESI_RELA' in result['action']
    assert solver_failure('aster',NOT_CONVERGED.replace('<EXCEPTION>','warning'),1,[])['code']=='solver_output_refused'
