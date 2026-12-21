"""Portable, verified geometry package for workshop review and quotation."""
import hashlib
import html
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

from . import projects, panel_export, workshop_profile
from .cutting_workflow import load_project_brief
from .mechanical_case import file_digest
from .model import InputError


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()


def inspect_package(path):
    """Verify inventory without extraction; enforce size and path limits before reading."""
    try:
        with zipfile.ZipFile(path) as archive:
            infos=archive.infolist()
            names=[item.filename for item in infos]
            if (len(names)>121 or len(names)!=len(set(names)) or 'manifest.json' not in names
                    or sum(item.file_size for item in infos)>120_000_000
                    or any(item.file_size>20_000_000 for item in infos)
                    or any(PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts or '\\' in name for name in names)):
                raise ValueError('Inventaire incompatible')
            manifest=json.loads(archive.read('manifest.json'))
            if isinstance(manifest,dict) and manifest.get('purpose')=='preindustrial_validated_by_user':
                from .workshop_package import inspect_manifest
                return inspect_manifest(path)
            if len(names)>100 or sum(item.file_size for item in infos)>100_000_000:
                raise ValueError('Inventaire historique incompatible')
            if not isinstance(manifest,dict) or type(manifest.get('schema_version')) is not int or manifest.get('schema_version') not in (1,2) or manifest.get('kind')!='CuttingReviewPackage':
                raise ValueError('Manifest incompatible')
            if manifest.get('purpose')!='review_and_quote_not_manufacturing_authorization':
                raise ValueError('Objet de paquet incompatible')
            if manifest['schema_version']==2:
                quantities=manifest['quantities_by_panel']
                panels=manifest['panels']
                if (not isinstance(quantities,list) or not 1<=len(quantities)<=3
                        or any(type(q) is not int or not 1<=q<=10000 for q in quantities)
                        or not isinstance(panels,list) or len(panels)!=len(quantities)
                        or any(not isinstance(p,dict) or type(p.get('panel')) is not int or p['panel']!=i+1
                               or type(p.get('quantity')) is not int or p['quantity']!=quantities[i] for i,p in enumerate(panels))
                        or manifest.get('quantity_per_panel')!=(quantities[0] if len(set(quantities))==1 else None)):
                    raise ValueError('Quantités incompatibles')
            files=manifest['files']
            if not isinstance(files,dict) or not files or any(not isinstance(value,dict) or type(value.get('bytes')) is not int or value['bytes']<0 or not isinstance(value.get('sha256'),str) or len(value['sha256'])!=64 for value in files.values()):
                raise ValueError('Empreintes incompatibles')
            if set(names)!=set(files)|{'manifest.json'}:
                raise ValueError('Inventaire incomplet')
            for name, expected in files.items():
                value=archive.read(name)
                if len(value)!=expected['bytes'] or hashlib.sha256(value).hexdigest()!=expected['sha256']:
                    raise ValueError('Empreinte incorrecte : '+name)
            return manifest
    except InputError:
        raise
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, RuntimeError) as error:
        raise InputError('Archive atelier illisible ou modifiée : '+str(error)) from error


def export_package(root, destination, expected_revision, quantity=1, quantities=None):
    if quantities is None and (type(quantity) is not int or not 1<=quantity<=999):
        raise InputError('Quantité par panneau : entier de 1 à 999 requis.')
    with projects.project_writer(root):
        root, project=projects.load(root)
        if quantities is not None:
            from .dossier_inputs import describe
            state=describe(root,project)
            if (not isinstance(quantities,list) or any(type(q) is not int for q in quantities)
                    or state['quantity_state']!='current' or quantities!=state['inputs']['quantities']['values']):
                raise InputError('Les quantités ont changé. Enregistrez-les avant l’export.',code='dossier_conflict')
            quantity=quantities[0] if len(set(quantities))==1 else None
        revision, folder, report=projects.active(root,project)
        if expected_revision!=revision['id']:
            raise InputError('La révision a changé : relancez l’export du dossier atelier.')
        if any(panel['geometry_status']=='rejected' or not panel.get('dxf_roundtrip',{}).get('passed') for panel in report['panels']):
            raise InputError('Tous les panneaux doivent passer les contrôles géométriques et la relecture DXF avant l’export atelier.')
        brief=load_project_brief(root)
        if brief and report.get('cutting_brief',{}).get('sha256')!=file_digest(root/'cutting-brief.json'):
            raise InputError('Le brief a changé depuis l’analyse ; réanalysez avant l’export atelier.')
        profile=workshop_profile.load(root)
        if not isinstance(destination,str) or not destination.strip():
            raise InputError('Destination ZIP requise.')
        target=Path(destination).expanduser().resolve()
        if target.suffix.lower()!='.zip':
            raise InputError('L’archive doit porter l’extension .zip.')
        if target.is_relative_to(root.resolve()):
            raise InputError('Exportez le dossier atelier hors du projet.')
        if target.exists():
            raise InputError('Destination déjà présente ; aucun fichier remplacé.')
        if not target.parent.is_dir():
            raise InputError('Le dossier de destination doit exister.')
        temporary=None
        try:
            files={}
            rereads=[]
            with tempfile.TemporaryDirectory(prefix='acier-atelier-') as work:
                work=Path(work)
                for panel in report['panels']:
                    index=panel['index']
                    svg=panel_export.export_svg(root,index,str(work/f'panel-{index:02d}.svg'),revision['id'])
                    dxf=panel_export.export_dxf(root,index,str(work/f'panel-{index:02d}.dxf'),revision['id'])
                    rereads.append({'panel':index,'svg':svg['svg_roundtrip'],'dxf':dxf['dxf_roundtrip']})
                for name,expected in report['artifacts'].items():
                    # active() already validates relative paths; recheck bytes copied into the archive.
                    value=(folder/name).read_bytes()
                    if hashlib.sha256(value).hexdigest()!=expected:
                        raise InputError('Fichier géométrique modifié pendant l’export.')
                    files['geometry/'+name]=value
                value=(folder/'report.json').read_bytes()
                if hashlib.sha256(value).hexdigest()!=revision['report_sha256']:
                    raise InputError('Rapport modifié pendant l’export.')
                files['geometry/report.json']=value
                from .report import write_html
                write_html(work/'report.html',report,[files[f'geometry/panel-{p["index"]:02d}.svg'].decode() for p in report['panels']])
                files['geometry/report.html']=(work/'report.html').read_bytes()
            if brief:
                value=(root/'cutting-brief.json').read_bytes()
                if hashlib.sha256(value).hexdigest()!=report['cutting_brief']['sha256']:
                    raise InputError('Brief modifié pendant l’export.')
                files['cutting-brief.json']=value
            files['workshop-profile.json']=encoded(profile)
            settings=project['settings']
            panels=[{'panel':p['index'],'quantity':quantities[p['index']-1] if quantities is not None else quantity,'width_mm':settings['panel_width_mm'],
                     'height_mm':settings['panel_height_mm'],'thickness_mm':settings['thickness_mm'],
                     'geometry_status':p['geometry_status'],'manufacturing_status':p['manufacturing_status'],
                     'metrics':p['metrics'],'findings':p['findings']} for p in report['panels']]
            supplier=profile['profile']['name'] or (brief['spec']['supplier'] if brief else 'Atelier à renseigner')
            material=brief['spec']['material'] if brief else profile['profile']['rules']['material']['value'] or 'Matière à confirmer'
            manifest={'schema_version':2 if quantities is not None else 1,'kind':'CuttingReviewPackage',
                      'purpose':'review_and_quote_not_manufacturing_authorization',
                      'revision':revision['id'],'project_name':project['name'],
                      'supplier':supplier,'material':material,'quantity_per_panel':quantity,
                      **({'brief_arbitration':brief['arbitration']} if brief and 'arbitration' in brief else {}),
                      'panels':panels,'rereads':rereads,'workshop_status':profile['status']}
            if quantities is not None:
                manifest['quantities_by_panel']=quantities
            files['index.html']=index_html(manifest).encode()
            manifest['files']={name:{'sha256':hashlib.sha256(value).hexdigest(),'bytes':len(value)} for name,value in files.items()}
            with tempfile.NamedTemporaryFile(prefix='.acier-atelier-',suffix='.zip',dir=target.parent,delete=False) as stream:
                temporary=Path(stream.name)
                with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as archive:
                    for name,value in files.items():
                        archive.writestr(name,value)
                    archive.writestr('manifest.json',encoded(manifest))
                stream.flush()
                os.fsync(stream.fileno())
            if encoded(inspect_package(temporary))!=encoded(manifest):
                raise InputError('Relecture de l’archive incohérente.')
            os.link(temporary,target)
            return {'file':str(target),'revision':revision['id'],'sha256':file_digest(target),
                    'panels':len(panels),'quantity_per_panel':quantity,'archive_verified':True,
                    **({'quantities_by_panel':quantities} if quantities is not None else {})}
        except OSError as error:
            raise InputError(f'Export atelier interrompu : {error}. Aucun fichier existant remplacé.') from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def index_html(manifest):
    def escape(value):
        return html.escape(str(value),quote=True)
    rows=''.join(f'<tr><td>{p["panel"]}</td><td>{p["quantity"]}</td><td>{p["width_mm"]} × {p["height_mm"]}</td><td>{p["thickness_mm"]}</td><td>{len(p["findings"])}</td></tr>' for p in manifest['panels'])
    observations=''.join(f'<li>Panneau {p["panel"]} — {escape(f["code"])} : {escape(f["message"])}</li>' for p in manifest['panels'] for f in p['findings'])
    return f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dossier atelier</title>
<style>body{{font:16px system-ui;color:#171717;background:#fff;max-width:960px;margin:2rem auto;padding:1rem;line-height:1.6}}table{{border-collapse:collapse;width:100%}}th,td{{padding:.5rem;border:1px solid #737373;text-align:left}}th{{background:#f5f5f5}}a{{color:#1747a6}}code{{overflow-wrap:anywhere}}</style>
<h1>Dossier pour revue et devis</h1><p>{escape(manifest['project_name'])} · Révision <code>{escape(manifest['revision'])}</code></p>
<p>Atelier : {escape(manifest['supplier'])}<br>Matière déclarée : {escape(manifest['material'])}</p>
<p>Les déclarations et seuils atelier restent à examiner avec le fournisseur. Ce dossier ne constitue pas une autorisation de fabrication ni une vérification de résistance mécanique.</p>
<table><caption>Quantités et dimensions nominales</caption><thead><tr><th>Panneau</th><th>Quantité</th><th>Format (mm)</th><th>Épaisseur (mm)</th><th>Observations</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Observations géométriques</h2><ul>{observations or '<li>Aucune observation dans le périmètre contrôlé.</li>'}</ul>
<p><a href="geometry/report.html">Rapport géométrique détaillé</a> · <a href="manifest.json">Inventaire et empreintes SHA-256</a> · <a href="workshop-profile.json">Profil atelier et provenance des déclarations</a></p>
<p>Les fichiers panel-XX.svg et panel-XX.dxf se trouvent dans geometry/. SVG : noir = métal conservé. DXF : contours fermés sur DECOUPE_INTERIEURE et DECOUPE_EXTERIEURE, unités mm ; aucune compensation de kerf ajoutée. Les deux formats ont été relus et comparés à la géométrie appliquée.</p></html>'''
