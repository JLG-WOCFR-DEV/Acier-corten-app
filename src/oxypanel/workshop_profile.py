"""Project workshop declarations, separate from geometry and physical qualification."""
from datetime import date
import json
from pathlib import Path

from .mechanical_case import digest, read_json, write_json
from .model import InputError

FIELDS = {
    'material': 'Nuance et référence matière',
    'thicknesses': 'Épaisseurs disponibles',
    'dxf': 'Convention DXF',
    'bridges': 'Largeur minimale des ponts',
    'holes': 'Dimensions minimales des évidements',
    'borders': 'Bordures et distances aux bords',
    'tolerance': 'Tolérances de découpe',
    'finish': 'Finition',
    'handling': 'Manutention et pose',
    'quantities': 'Quantités finales',
}
FILENAME = 'workshop-profile.json'


def default_profile():
    return {'schema_version': 2, 'kind': 'WorkshopProfile', 'revision': 0,
            'name': '', 'rules': {key: {'value': '', 'source': '', 'date': '',
                'status': 'provisional', 'confirmed_by': ''} for key in FIELDS}}


def text(value, label, maximum):
    if (not isinstance(value, str) or len(value) > maximum
            or any(ord(c) < 32 and c not in '\n\t' for c in value)):
        raise InputError(f'{label} : texte requis, au plus {maximum} caractères')
    return value.strip()


def validate(profile):
    if (not isinstance(profile, dict) or set(profile) != {'schema_version','kind','revision','name','rules'}
            or type(profile['schema_version']) is not int or profile['schema_version'] != 2
            or profile['kind'] != 'WorkshopProfile'
            or type(profile['revision']) is not int or profile['revision'] < 0):
        raise InputError('Profil atelier incompatible ; fichier conservé')
    name=text(profile['name'], 'Nom de l’atelier', 120)
    if not isinstance(profile['rules'], dict) or set(profile['rules']) != set(FIELDS):
        raise InputError('Rubriques du profil atelier incomplètes ou inconnues')
    rules={}
    for key,label in FIELDS.items():
        rule=profile['rules'][key]
        if not isinstance(rule,dict) or set(rule) != {'value','source','date','status','confirmed_by'}:
            raise InputError(f'{label} : structure incomplète')
        row={field:text(rule[field],label,limit) for field,limit in
             [('value',2000),('source',1000),('date',10),('confirmed_by',120)]}
        if row['date']:
            try:
                parsed=date.fromisoformat(row['date'])
                if parsed.isoformat()!=row['date']:raise ValueError()
            except ValueError:
                raise InputError(f'{label} : date AAAA-MM-JJ requise') from None
        if rule['status'] not in ('provisional','confirmed'):
            raise InputError(f'{label} : statut inconnu')
        if rule['status']=='confirmed' and (not name or not all(row.values())):
            raise InputError(f'{label} : valeur, source, date, nom de l’atelier et personne confirmant requis')
        rules[key]={**row,'status':rule['status']}
    result={**profile,'name':name,'rules':rules}
    if len((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())>65536:
        raise InputError('Profil atelier trop volumineux (64 Kio maximum)')
    return result


def describe(profile):
    profile=validate(profile)
    confirmed=sum(row['status']=='confirmed' for row in profile['rules'].values())
    return {'profile':profile,'etag':digest(profile),'fields':FIELDS,
            'confirmed_count':confirmed,'status':'confirmed' if confirmed==len(FIELDS) else 'provisional',
            'missing':[key for key,row in profile['rules'].items() if not row['value']]}


def load(root):
    path=Path(root)/FILENAME
    if path.is_symlink():raise InputError('Lien de profil atelier refusé ; fichier conservé')
    if not path.exists():return describe(default_profile())
    if not path.is_file() or path.stat().st_size>65536:raise InputError('Profil atelier illisible ou trop volumineux')
    try:return describe(read_json(path))
    except (ValueError,OSError) as exc:raise InputError('Profil atelier illisible ; fichier conservé') from exc


def save(root, expected, profile):
    from .projects import project_writer, load as load_project
    with project_writer(root) as root:
        load_project(root)
        current=load(root)
        if expected!=current['etag']:
            raise InputError('Le profil atelier a changé. Rechargez-le avant de réappliquer votre saisie.',code='workshop_conflict')
        profile=validate(profile)
        if profile['revision']!=current['profile']['revision']:
            raise InputError('Révision du profil atelier périmée',code='workshop_conflict')
        if profile==current['profile']:return current
        history=root/'workshop-history'
        if history.is_symlink():raise InputError('Lien d’historique atelier refusé')
        history.mkdir(exist_ok=True)
        # A failed publication can leave an extra valid history entry, never erase the live profile.
        previous=history/(str(current['profile']['revision'])+'-'+current['etag']+'.json')
        if previous.is_symlink():raise InputError('Lien d’historique atelier refusé')
        if previous.exists():
            if read_json(previous)!=current['profile']:raise InputError('Historique atelier incohérent, conservé')
        else:write_json(previous,current['profile'])
        saved={**profile,'revision':profile['revision']+1}
        write_json(root/FILENAME,saved)
        return describe(saved)
