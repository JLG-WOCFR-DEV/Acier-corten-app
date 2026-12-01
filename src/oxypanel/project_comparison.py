"""Read-only comparison of explicitly selected, verified historical project runs."""
import math
from . import projects
from .verdict import CODES
from .mechanical_case import digest, file_digest, MechanicalCase, Material, Loads, MeshSettings, Resources, strict
from .model import InputError
from .view3d import STANDARD_GRAVITY, project_view

CUT_FINDINGS = CODES['cutting'] | CODES['flatness'] | {'LASER_TABLE_EXCEEDED'}
METRICS = ('mass_kg', 'max_displacement_mm', 'min_uz_mm', 'max_uz_mm', 'max_von_mises_MPa')
CONTEXT = {'source_sha256':'Géométrie calculée', 'width_mm':'Largeur', 'height_mm':'Hauteur',
           'material':'Matériau', 'support':'Appuis', 'loads':'Charges', 'units':'Unités',
           'source_coordinates':'Repère'}


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InputError('Valeur de résultat absente ou non finie')
    return value


def normalized_case(value):
    case = dict(value)
    if any(case.get(key) is None for key in CONTEXT):
        raise InputError('Contexte physique incomplet ; comparaison refusée')
    for key, kind in (('material', Material), ('loads', Loads), ('mesh', MeshSettings), ('resources', Resources)):
        if key in case:
            case[key] = strict(kind, case[key])
    return strict(MechanicalCase, case).to_dict()


def result_metrics(results):
    metrics = {key:_number(results.get(key)) for key in METRICS}
    if any(metrics[key] < 0 for key in ('mass_kg','max_displacement_mm','max_von_mises_MPa')):
        raise InputError('Masse, amplitude ou contrainte négative')
    metrics['weight_N'] = metrics['mass_kg']*STANDARD_GRAVITY
    return metrics


def _record(root, project, record):
    row = {'id': record.get('id'), 'panel': record.get('panel'), 'revision':record.get('revision'),
           'solver':record.get('solver'), 'study':record.get('study'), 'created_utc':record.get('created_utc'),
           'usable':False, 'reason':None, 'metrics':None, 'signature':None}
    try:
        data, results = projects.bound_result(root, project, record)
        row.update(execution_status=data.get('execution_status'), numerical_status=data.get('numerical_status'),
                   qualification_status=data.get('qualification_status', 'not_evaluated'))
        if record.get('execution_status') != 'completed' or data.get('execution_status') != 'completed':
            raise InputError('Calcul non terminé ; aucune valeur comparative')
        case = normalized_case(data['case'])
        metrics = result_metrics(results)
        thickness = _number(case.get('thickness_mm'))
        if thickness <= 0:
            raise InputError('Épaisseur invalide')
        config = digest({'settings':project['settings'], 'mechanical':project['mechanical']})
        current = not project['dirty'] and record['revision'] == project['active_revision'] and record.get('configuration_sha256') == config
        folder = projects.local_file(root, record['directory'])
        signature = digest({'record':record, 'data':data, 'project_updated':project.get('updated_utc'), 'current':current,
                            'manifest_sha256':file_digest(folder/'result'/'manifest.json'),
                            'input_sha256':file_digest(folder/'input-case.json')})
        row.update(usable=True, case=case, metrics=metrics, thickness_mm=thickness,
                   stress_method=results.get('stress_method'), current=current, signature=signature)
    except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
        row.update(usable=False, metrics=None, signature=None, reason=str(exc))
    return row


def _project(path):
    if not isinstance(path, str) or not path:
        raise InputError('Chemin de projet requis')
    return projects.load(path)


def _geometry(root, project):
    if project['dirty'] or not project['active_revision']:
        return {'panels': [], 'reason': 'Analysez la version actuelle pour comparer les découpes.'}
    try:
        revision, folder, report = projects.active(root, project)
        panels = []
        for panel in report['panels']:
            name = f"panel-{panel['index']:02d}.svg"
            if name not in report['artifacts']:
                raise InputError('Aperçu de découpe non vérifié')
            metrics = panel['metrics']
            panels.append({'panel': panel['index'], 'svg': (folder / name).read_text(),
                           'mass_kg': metrics['mass_kg'], 'occlusion_percent': 100 - metrics['open_area_percent'],
                           'codes': [f['code'] for f in panel['findings'] if f['code'] in CUT_FINDINGS]})
        return {'panels': panels, 'revision': revision['id']}
    except (InputError, OSError, ValueError, KeyError) as exc:
        return {'panels': [], 'reason': str(exc)}


def choices(paths):
    if not isinstance(paths, list) or len(paths) != 2:
        raise InputError('Deux projets requis')
    loaded = [_project(path) for path in paths]
    if loaded[0][0] == loaded[1][0]:
        raise InputError('Deux projets distincts requis')
    return {'schema_version':1, 'kind':'ProjectResultChoices', 'projects':[
        {'path':str(root), 'name':project['name'], 'geometry':_geometry(root, project), 'runs':[
            _record(root, project, row) for row in reversed(project['history'])]}
        for root, project in loaded]}


def _selected(selection):
    if not isinstance(selection, dict) or set(selection) != {'path','run_id','signature'}:
        raise InputError('Sélection de calcul incomplète')
    if not isinstance(selection['run_id'], str) or not isinstance(selection['signature'], str):
        raise InputError('Calcul et empreinte requis')
    root, project = _project(selection['path'])
    matches = [r for r in project['history'] if r.get('id') == selection['run_id']]
    if len(matches) != 1:
        raise InputError('Calcul absent ou ambigu')
    row = _record(root, project, matches[0])
    if not row['usable']:
        raise InputError(row['reason'])
    if row['signature'] != selection['signature']:
        raise InputError('Projet ou résultat modifié : actualisez les calculs avant de comparer', code='comparison_conflict')
    return root, {'path':str(root), 'name':project['name'], **row}


def context_differences(a, b):
    differences = [label+' différents' for key,label in CONTEXT.items() if a['case'][key] != b['case'][key]]
    if a['solver'] != b['solver']:
        differences.append('Solveurs différents : utiliser le protocole de comparaison inter-solveurs')
    if a['study'] != b['study']:
        differences.append('Calcul isolé et étude de convergence : modes différents')
    if not a['stress_method'] or a['stress_method'] != b['stress_method']:
        differences.append('Méthodes de contraintes absentes ou différentes')
    return differences


def compare(left, right, with_views=True):
    if type(with_views) is not bool:
        raise InputError('Option de vues booléenne requise')
    root_a, a = _selected(left)
    root_b, b = _selected(right)
    if root_a == root_b:
        raise InputError('Deux projets distincts requis')
    differences = context_differences(a, b)
    compatible = not differences
    # Different cutouts or supports still permit comparing absolute peaks at the same load.
    # Shared fields and the other mechanical deltas keep the stricter compatibility rule.
    design_keys = CONTEXT.keys() - {'source_sha256', 'support'}
    peak_delta = None
    if (compatible or (a['solver'] == b['solver'] and a['study'] == b['study']
                       and all(a['case'][key] == b['case'][key] for key in design_keys)
                       and all(row['numerical_status'] == 'satisfactory' for row in (a, b)))):
        peaks = [max(abs(row['metrics'][key]) for key in ('min_uz_mm', 'max_uz_mm')) for row in (a, b)]
        peak_delta = peaks[1] - peaks[0]
    view_reasons = list(differences)
    views = None
    if with_views and not view_reasons:
        try:
            views = [project_view(root, row['panel'], row['id']) for root,row in ((root_a,a),(root_b,b))]
        except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
            views = None
            view_reasons.append('Vues indisponibles : '+str(exc))
    # Recheck after loading fields: a changed selection invalidates the entire comparison.
    _selected(left)
    _selected(right)
    return {'schema_version':1, 'kind':'ProjectResultComparison', 'results':[a,b],
            'compatible':compatible, 'differences':differences, 'normal_peak_delta_mm':peak_delta,
            'delta_b_minus_a':{key:b['metrics'][key]-a['metrics'][key] for key in a['metrics']} if compatible else None,
            'views':views, 'view_reasons':view_reasons,
            'shared_stress_max_MPa':max(view['stress']['max_MPa'] for view in views) if views else None,
            'qualification_status':'not_evaluated',
            'policy':'Résultats historiques sélectionnés explicitement. Épaisseur variable autorisée ; autres différences physiques signalées. Écarts scalaires descriptifs, sans verdict de convergence ni validation de résistance.'}
