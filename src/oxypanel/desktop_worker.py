"""One structured request on stdin; JSON line events on stdout. No HTTP server."""
import json
import os
import sys
import traceback
from . import projects
from .doctor import diagnose
from .model import InputError


def emit(event, data):
    print(json.dumps({'event':event,'data':data},ensure_ascii=False,allow_nan=False),flush=True)


def dispatch(request):
    if not isinstance(request, dict):
        raise InputError('Requête JSON objet requise', code='schema')
    operation=request.get('operation')
    if not isinstance(operation, str) or not operation:
        raise InputError('Opération texte requise', code='schema')
    emit('progress',{'stage':operation,'message':'Traitement : '+str(operation)})
    if operation=='doctor':return diagnose()
    if operation=='new_project':return projects.new_project(request['path'],request['source'],request.get('settings'))
    if operation=='new_project_from_trial':
        from .privacy_trials import open_trial
        return open_trial(request['path'], request['trial'])
    if operation=='open_project':return projects.snapshot(request['path'])
    if operation=='recover_project':return projects.recover_project(request['path'])
    if operation=='resume_pending_project':return projects.resume_pending(request['path'])
    if operation=='view_3d':
        from .view3d import project_view
        return project_view(request['path'],request['panel'],request.get('run_id'))
    if operation=='configure':return projects.configure(request['path'],request['settings'],request['mechanical'],request['raster'])
    if operation=='analyze':return projects.analyze_project(request['path'])
    if operation=='calculate':
        if 'study' in request and type(request.get('study')) is not bool:
            raise InputError('study : booléen requis', code='schema')
        return projects.calculate_project(request['path'],request['panel'],request['solver'],request.get('study',True),lambda data:emit('progress',data))
    if operation=='export_review':return projects.export_review(request['path'],request['destination'])
    if operation in ('create_variant_study','launch_variant_study','resume_variant_study','export_variant_study','variant_comparison','variant_view'):
        from . import variant_study
        path=request['path']
        if operation=='create_variant_study':
            return variant_study.create_from_project(path,request['panel'],request['solver'],request['mode'],request.get('thicknesses'))
        if operation=='launch_variant_study':
            return variant_study.launch_from_project(path,request['study'],lambda data:emit('progress',data))
        if operation=='resume_variant_study':
            return variant_study.resume_from_project(path,request['study'],lambda data:emit('progress',data))
        if operation=='export_variant_study':
            return variant_study.export_from_project(path,request['study'],request['destination'],request.get('contents','light'),request.get('capture'))
        if operation=='variant_view':
            return variant_study.variant_view(path,request['study'],request['index'])
        return variant_study.comparison_from_project(path,request['study'],request['index_a'],request['index_b'],request.get('with_views',True))
    if operation in ('propose_correction','preview_correction','apply_correction','undo','redo'):
        from . import corrections
        if operation=='propose_correction':return corrections.propose(request['path'],request['panel'],request['correction'],request['parameters'])
        if operation=='preview_correction':return corrections.preview(request['path'],request['panel'],request['correction'],request['parameters'])
        if operation=='apply_correction':return corrections.apply(request['path'],request['proposal'])
        return corrections.history(request['path'],-1 if operation=='undo' else 1)
    if operation in ('adopt_recipe','add_recipe_step','update_recipe_step','duplicate_recipe_step','preview_recipe_step','designate_output','undo_recipe','apply_recipe'):
        from . import recipe
        path=request['path']
        if operation=='adopt_recipe':return recipe.adopt(path)
        if operation=='add_recipe_step':return recipe.add_step(path,request['correction'],request['panel'],request['parameters'],request.get('after'))
        if operation=='update_recipe_step':return recipe.update_step(path,request['step'],request.get('parameters'),request.get('enabled'))
        if operation=='duplicate_recipe_step':return recipe.duplicate_step(path,request['step'])
        if operation=='preview_recipe_step':return recipe.select_preview(path,request['step'])
        if operation=='designate_output':return recipe.designate_output(path,request['step'])
        if operation=='undo_recipe':return recipe.undo(path,request['direction'])
        return recipe.apply_output(path)
    raise InputError('Commande worker inconnue', code='schema')


def main():
    try:
        line=sys.stdin.readline(2*1024*1024)
        request=json.loads(line)
        if not isinstance(request,dict):raise ValueError('Requête JSON objet requise')
        result=dispatch(request);emit('result',result);return 0
    except KeyboardInterrupt:
        print('Worker error: Opération annulée', file=sys.stderr, flush=True)
        emit('error',{'message':'Opération annulée'});return 130
    except (ValueError,OSError,KeyError,TypeError,StopIteration) as exc:
        print(f'Worker error: {exc}', file=sys.stderr, flush=True)
        if os.environ.get('ACIER_CORTEN_DEBUG') not in (None, '', '0', 'false'):
            traceback.print_exc(file=sys.stderr)
        payload={'message':str(exc)}
        code=getattr(exc,'code',None)
        if code:payload['code']=code
        emit('error',payload);return 2


if __name__=='__main__':raise SystemExit(main())
