"""Explain failed attempts from recorded evidence, without changing acceptance rules."""
import html
import math
import re
from .model import InputError


class MechanicalFailure(InputError):
    def __init__(self, diagnostic):
        super().__init__(diagnostic['message'])
        self.diagnostic = diagnostic


def diagnostic(code, message, action, evidence, **values):
    return {'schema_version': 1, 'code': code, 'message': message,
            'action': action, 'evidence': evidence, 'values': values}


def restraint_failure(kind):
    if kind == 'pieces':
        return diagnostic('panel_in_pieces', 'Le maillage est en plusieurs morceaux : une partie du panneau n’est pas tenue.',
                          'Reliez les morceaux de métal ou retirez-les du dessin avant de relancer.', [])
    return diagnostic('supports_insufficient', 'Les appuis laissent le panneau bouger d’un bloc.',
                      'Corrigez les appuis avant de relancer. Aucun solveur n’a été lancé.', [])


def mesh_process_failure(log, evidence):
    match = re.search(r'^ValueError: Limite de ressources : (\d+) triangles > (\d+)\s*$', log, re.MULTILINE)
    if match and int(match[1]) > int(match[2]) > 0:
        actual, limit = map(int, match.groups())
        return diagnostic('mesh_resource_limit', f'Maillage trop volumineux : {actual} triangles pour une limite de {limit}.',
                          'Examinez le raffinement local avant une nouvelle tentative ; les ressources ne sont pas augmentées automatiquement.',
                          [evidence], triangles=actual, maximum_triangles=limit)
    return diagnostic('mesh_process_failed', 'Le processus Gmsh a échoué ; la cause précise reste dans le journal.',
                      'Consultez le journal du maillage avant de modifier le dessin ou de relancer.', [evidence])


def mesh_quality_failure(attempts):
    evidence = [f"{a['directory']}/quality.json" for a in attempts]
    evidence += [f"{a['directory']}/defects.html" for a in attempts if a.get('quality', {}).get('triangle_defects')]
    angles = [a.get('quality', {}).get('minimum_angle_deg') for a in attempts]
    finite = all(isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(a) for a in angles)
    detail = (' Angles minimaux : ' + ', '.join(f'{a:.6g}°' for a in angles) + ' ; seuil strictement supérieur à 1°.'
              if finite and any(a <= 1 for a in angles) else '')
    return diagnostic('mesh_quality_refused', f'Maillage refusé après {len(attempts)} stratégies.' + detail,
                      'Localisez les éléments refusés et examinez les contours. Toute correction du dessin doit créer une variante ; conservez les seuils de qualité.',
                      evidence, minimum_angles_deg=angles if finite else [], strategies=[a['algorithm'] for a in attempts])


def solver_failure(solver, log, code, missing):
    evidence = [f'{solver}.log']
    if code == 137:
        return diagnostic('solver_killed', 'Processus tué (137) : limite mémoire possible, cause non confirmée.',
                          'Consultez le journal et les ressources configurées avant une nouvelle tentative.', evidence)
    if solver == 'aster' and re.search(r'<EXCEPTION>\s*<FERMETUR_4>[\s\S]{0,600}PETSc[\s\S]{0,300}SuperLU', log):
        return diagnostic('solver_feature_unavailable', 'La méthode demandée nécessite PETSc avec SuperLU, indisponible dans cette image Code_Aster.',
                          'Choisissez explicitement une méthode disponible ou une image compatible. Aucun appui ni seuil de précision n’est modifié automatiquement.',
                          evidence, solver_code='FERMETUR_4', dependency='PETSc/SuperLU')
    # Only a recognized Aster exception is enough to label a precision refusal.
    number = r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?)'
    if solver == 'aster' and '<EXCEPTION> <FACTOR_57>' in log:
        actual = re.search(r'Erreur calculée\s*:\s*' + number, log)
        limit = re.search(r'Erreur acceptable\s*:\s*' + number, log)
        if actual and limit:
            a, b = (float(m[1].replace('D', 'E').replace('d', 'e')) for m in (actual, limit))
            if math.isfinite(a) and math.isfinite(b) and a > b > 0:
                return diagnostic('solver_precision_refused', f'Code_Aster FACTOR_57 : erreur du système linéaire {a:g}, limite {b:g}.',
                                  'Examinez le maillage et le conditionnement du cas réduit. Ne relâchez pas RESI_RELA pour accepter ce résultat.',
                                  evidence, solver_code='FACTOR_57', calculated_error=a, accepted_error=b)
    if solver == 'aster' and re.search(r'<EXCEPTION>\s*<FACTOR_11>[\s\S]{0,600}matrice est singulière', log):
        # The degree of freedom is printed just before the exception, outside its frame.
        found = re.search(r'Degré de liberté physique associé au noeud (\d+) et à la composante (\w+)\.[^\w<]*'
                          r'<EXCEPTION>\s*<FACTOR_11>', log)
        where = f' au nœud {found[1]} ({found[2]})' if found else ''
        values = {'node': int(found[1]), 'component': found[2]} if found else {}
        return diagnostic('solver_matrix_singular', f'Code_Aster FACTOR_11 : matrice singulière ou presque singulière, pivot quasi nul{where}.',
                          'Vérifiez d’abord que les appuis bloquent le panneau. S’ils sont corrects, comparez avec un autre maillage ou avec CalculiX. '
                          'Ne relâchez pas NPREC pour accepter ce résultat. Ce refus ne démontre pas une instabilité physique.',
                          evidence, solver_code='FACTOR_11', **values)
    if solver == 'aster' and re.search(r'<EXCEPTION>\s*<ALGELINE4_6>', log):
        found = re.search(r'norme du résidu relatif après (\d+) itérations\s*:\s*' + number, log)
        detail = f' après {found[1]} itérations' if found else ''
        values = {'iterations': int(found[1])} if found else {}
        return diagnostic('solver_not_converged', f'Code_Aster ALGELINE4_6 : la résolution itérative n’a pas convergé{detail}.',
                          'Vérifiez les appuis et le maillage, puis comparez avec CalculiX. '
                          'N’augmentez pas le nombre d’itérations et ne relâchez pas RESI_RELA pour accepter ce résultat.',
                          evidence, solver_code='ALGELINE4_6', **values)
    return diagnostic('solver_output_refused', 'Diagnostic solveur non favorable ou tables de sortie absentes.',
                      'Consultez le journal et les fichiers attendus. Ce refus ne démontre pas une instabilité physique.',
                      evidence, process_return_code=code, missing_files=list(missing))


def prefixed(value, directory):
    return {**value, 'evidence': [f'{directory}/{path}' for path in value['evidence']]}


def failure_html(data):
    value = data.get('failure_diagnostic')
    if not isinstance(value, dict):
        reason = data.get('reason')
        return f'<p class="notice">{html.escape(str(reason))}</p>' if reason else ''
    links = []
    for path in value.get('evidence', []):
        # Evidence paths are local to the report. Never emit active schemes or traversal.
        if isinstance(path, str) and re.fullmatch(r'[a-zA-Z0-9_./-]+', path) and not path.startswith('/') and '..' not in path.split('/'):
            links.append(f'<a href="{html.escape(path, quote=True)}">{html.escape(path)}</a>')
    return (f'<section class="notice"><h2>Cause de l’arrêt</h2><p>{html.escape(str(value.get("message", "")))}</p>'
            f'<p>{html.escape(str(value.get("action", "")))}</p><p>{" · ".join(links)}</p></section>')
