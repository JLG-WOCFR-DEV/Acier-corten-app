"""Screening of an elastic result, never a plasticity or fatigue simulation.

Numerical verification, model limitations and physical qualification are separate.
No load multiplier, residual set or fatigue lifetime is extrapolated from a peak.
"""
from .mechanical_case import Material, Loads, number, strict


DEFLECTION_REVIEW_RATIO = .2  # Existing indicative software threshold, not a design code.


def assess_limits(material, loads, thickness_mm, max_stress_MPa, max_normal_mm):
    material = strict(Material,material) if isinstance(material,dict) else material
    loads = strict(Loads,loads) if isinstance(loads,dict) else loads
    t = number(thickness_mm,'thickness_mm',1e-6)
    stress = number(max_stress_MPa,'max_stress_MPa',0)
    w = number(max_normal_mm,'max_normal_mm',0)
    messages=[]
    fy=material.yield_strength_MPa
    yield_status='missing_data'
    ratio=None
    if fy is None:
        messages.append('Limite élastique absente : le risque de plastification ne peut pas être examiné.')
    elif not material.yield_thickness_min_mm <= t <= material.yield_thickness_max_mm:
        yield_status='thickness_outside_source'
        messages.append('Épaisseur hors de la plage de la donnée matière : limite élastique non appliquée.')
    else:
        ratio=stress/fy
        yield_status='limit_reached' if ratio>=1 else 'below_supplied_limit'
        if ratio>=1:
            messages.append('Le calcul élastique atteint ou dépasse la limite renseignée : plastification possible. La redistribution des contraintes et le pli permanent exigent un calcul élastoplastique avec déchargement.')
    deflection_ratio=w/t
    large=deflection_ratio>DEFLECTION_REVIEW_RATIO
    if large:
        messages.append('Flèche normale supérieure à 0,2 épaisseur : examiner la non-linéarité géométrique. Ce seuil indicatif ne prouve pas une plastification.')
    fatigue_status='requires_assessment' if loads.application=='repeated' else 'not_assessed'
    if loads.application=='repeated':
        messages.append('Charge répétée : fatigue à évaluer, même sous la limite élastique. Le nombre de cycles ne suffit pas à calculer une durée de vie.')
    status=('beyond_elastic_model' if yield_status=='limit_reached' else
            'review_required' if large or fatigue_status=='requires_assessment' else
            'missing_data' if yield_status in ('missing_data','thickness_outside_source') else
            'no_limit_detected')
    return {'schema_version':1, 'status':status,
        'yield':{'status':yield_status,'strength_MPa':fy,'stress_MPa':stress,'ratio':ratio,
                 'source':material.yield_strength_source,
                 'thickness_range_mm':[material.yield_thickness_min_mm,material.yield_thickness_max_mm] if fy is not None else None,
                 'criterion':'max_von_mises_over_supplied_yield_no_safety_factor'},
        'geometric':{'status':'review_required' if large else 'no_alert','max_normal_mm':w,'deflection_over_thickness':deflection_ratio,
                     'indicative_threshold':DEFLECTION_REVIEW_RATIO,'normative':False},
        'fatigue':{'status':fatigue_status,'application':loads.application,'cycles':loads.cycles,'life_cycles':None},
        'permanent_set':{'status':'not_computed','residual_displacement_mm':None},
        'buckling':{'status':'not_assessed'}, 'qualification_status':'not_evaluated',
        'messages':messages,
        'limitations':['Les pics sont sensibles aux singularités, au maillage et à la méthode d’extraction.',
                       'Une moyenne nodale ou des contraintes aux seuls points de Gauss peuvent masquer un pic local ; un maximum extrait inférieur à la limite ne suffit pas à exclure toute plastification.',
                       'Sous la limite renseignée ne signifie pas montage vérifié : fatigue, instabilité et assemblages restent à examiner.',
                       'Aucune déformation résiduelle, aucun nombre de cycles avant rupture et aucun facteur de sécurité ne sont calculés.']}


def limits_from_result(case, results):
    # Historical immutable files are interpreted without adding today's material data.
    normal=max(abs(results['min_uz_mm']),abs(results['max_uz_mm']))
    return assess_limits(case.get('material',{}),case['loads'],case['thickness_mm'],results['max_von_mises_MPa'],normal)


def limits_html(limits):
    import html
    titles={'beyond_elastic_model':'Limite élastique atteinte — pli permanent non calculé',
            'review_required':'Hypothèses mécaniques à examiner',
            'missing_data':'Données matière manquantes ou inapplicables',
            'no_limit_detected':'Aucune alerte détectée sur ces indicateurs — résistance non qualifiée'}
    y=limits['yield']
    ratio='non évalué' if y['ratio'] is None else f'{100*y["ratio"]:.4g} %'
    notes=''.join(f'<li>{html.escape(m)}</li>' for m in limits['messages']+limits['limitations'])
    return f'<section class="notice"><h2>{titles[limits["status"]]}</h2><p>Contrainte / limite renseignée : {ratio} ; flèche / épaisseur : {limits["geometric"]["deflection_over_thickness"]:.4g}.</p><p>Déformation permanente : non calculée. Fatigue et flambement : non évalués.</p><ul>{notes}</ul></section>'
