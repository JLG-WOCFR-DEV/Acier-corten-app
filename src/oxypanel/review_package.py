"""Portable review documents and strict file inventory; never manufacturing approval."""
import html
from pathlib import Path
from .mechanical_case import read_json, file_digest
from .model import InputError


def inside(root, relative):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise InputError('Chemin de dossier de revue refusé')
    path = Path(root)/relative
    if not path.resolve().is_relative_to(Path(root).resolve()) or path.is_symlink():
        raise InputError('Lien ou fichier hors du dossier de revue')
    return path


def verified_files(root, manifest):
    files = manifest.get('files')
    if not isinstance(files, dict) or not files:
        raise InputError('Inventaire de fichiers absent')
    result = []
    for name, expected in files.items():
        path = inside(root, name)
        if not path.is_file() or file_digest(path) != expected:
            raise InputError(f'Fichier de revue absent ou modifié : {name}')
        result.append((name, path))
    return result


def require_inventory(files, names):
    """Every advertised dependency must travel in the outer package inventory."""
    missing=set(names)-files.keys()
    if missing:
        raise InputError('Inventaire de revue incomplet : '+', '.join(sorted(missing)))


def inspect_review(root):
    try:
        return _inspect_review(root)
    except (KeyError, TypeError, AttributeError, StopIteration) as exc:
        raise InputError('Structure du dossier de revue incomplète ou incompatible') from exc


def _inspect_review(root):
    root = Path(root).resolve()
    manifest=read_json(root/'manifest.json')
    verified_files(root, manifest)
    require_inventory(manifest['files'], {
        'review.json','geometry-report.json','geometry-report.html','index.html',
        'overview-dimensioned.svg','overview.svg','workshop-profile.json'})
    review = read_json(root/'review.json')
    if type(review.get('schema_version')) is not int or review['schema_version'] not in (1,2) or review.get('kind') != 'AcierCortenReview' or review.get('purpose') != 'review_only_not_approved_for_manufacturing':
        raise InputError('Version ou objet de revue non pris en charge')
    profile=read_json(root/'workshop-profile.json')
    if review['schema_version']==1:
        profile_ok=(review.get('supplier_profile_confirmed') is False
                    and profile.get('schema_version')==1 and profile.get('status')=='provisional')
    else:
        from .workshop_profile import describe
        try:
            workshop=describe(profile)
            profile_ok=(review.get('supplier_profile_confirmed') is (workshop['status']=='confirmed')
                        and review.get('workshop_profile_sha256')==workshop['etag'])
        except InputError:
            profile_ok=False
    if not profile_ok or review.get('qualification_status')!='not_evaluated':
        raise InputError('Qualification ou profil atelier non pris en charge par ce dossier de revue')
    geometry = read_json(root/'geometry-report.json')
    require_inventory(manifest['files'],geometry['artifacts'])
    verified_files(root, {'files': geometry['artifacts']})
    if geometry['source']['sha256'] != review['source_sha256'] or geometry['settings'] != review['settings']:
        raise InputError('Géométrie et dossier de revue incompatibles')
    if review['material']!=review['mechanical']['material'] or review['material']['density_kg_m3']!=review['settings']['density_kg_m3']:
        raise InputError('Matière et masse volumique incohérentes')
    for piece in review['pieces']:
        dependencies={f'panel-{piece["panel"]:02d}.wkt',f'panel-{piece["panel"]:02d}.svg'}
        if piece.get('dxf'):
            dependencies.add(piece['dxf'])
        require_inventory(manifest['files'],dependencies)
        if piece['quantity']!=1:
            raise InputError('Quantité de pièce incompatible avec la composition')
        if piece.get('dxf') and file_digest(inside(root,piece['dxf'])) != piece['dxf_sha256']:
            raise InputError('DXF incompatible avec la pièce exportée')
        expected=next((p for p in geometry['panels'] if p['index']==piece['panel']),None)
        if expected is None or piece['dxf']!=expected.get('dxf_file') or piece['mass_kg']!=expected['metrics']['mass_kg'] or piece['geometry_status']!=expected['geometry_status']:
            raise InputError('Pièce incompatible avec le rapport géométrique')
        for field,setting in [('width_mm','panel_width_mm'),('height_mm','panel_height_mm'),('thickness_mm','thickness_mm')]:
            if piece[field]!=review['settings'][setting]:
                raise InputError('Dimensions de pièce incohérentes')
        if file_digest(inside(root,f'panel-{piece["panel"]:02d}.wkt'))!=piece['wkt_sha256']:
            raise InputError('Géométrie de pièce incohérente')
    if [p['panel'] for p in review['pieces']]!=[p['index'] for p in geometry['panels']] or review['quantity']!=len(review['pieces']):
        raise InputError('Composition exportée incohérente')
    for run in review.get('mechanical_runs',[]):
        folder=inside(root,run['id'])
        require_inventory(manifest['files'],{run['id']+'/manifest.json'})
        tracked=read_json(folder/'manifest.json')
        verified_files(folder,tracked)
        require_inventory(manifest['files'],{run['id']+'/'+name for name in tracked['files']})
        name='study.json' if run['study'] else 'run.json'
        if name not in tracked['files']:
            raise InputError('Résumé mécanique absent du manifeste')
        payload=read_json(folder/name)
        case=payload['case']
        piece=next((p for p in review['pieces'] if p['panel']==run['panel']),None)
        if piece is None or case.get('source_sha256')!=piece['wkt_sha256'] or payload['solver']!=run['solver']:
            raise InputError('Calcul lié à une autre pièce')
        if any(case.get(key)!=review['mechanical'][key] for key in ('support','loads','material')):
            raise InputError('Calcul lié à une autre configuration mécanique')
        if any(case.get(key)!=piece[key] for key in ('width_mm','height_mm','thickness_mm')):
            raise InputError('Dimensions du calcul différentes de la pièce')
        if payload['execution_status']!=run['execution_status'] or payload.get('numerical_status','not_evaluated')!=run['numerical_status']:
            raise InputError('État mécanique exporté incohérent')
        if run.get('report') and (run['report']!=run['id']+'/report.html' or 'report.html' not in tracked['files']):
            raise InputError('Lien de rapport mécanique incohérent')
    return {'status':'verified','project':review['project'],'revision':review['revision'],
            'pieces':len(review['pieces']),'mechanical_runs':len(review.get('mechanical_runs',[])),
            'qualification_status':'not_evaluated','purpose':review['purpose']}


def dimensioned_overview(root, settings):
    from xml.etree import ElementTree as ET
    width,height,count,gap = (settings[k] for k in ('panel_width_mm','panel_height_mm','panels','gap_mm'))
    total=width*count+gap*(count-1)
    font=max(total,height)*.018
    pad=font*4
    drawing=ET.fromstring((Path(root)/'overview.svg').read_text())
    drawing.attrib.update(x=str(pad),y=str(pad),width=str(total),height=str(height))
    inline=ET.tostring(drawing,encoding='unicode')
    def horizontal(x1,x2,y,label):
        return f'<path d="M{x1} {y-font/2}v{font}m0 {-font/2}H{x2}m0 {-font/2}v{font}"/><text x="{(x1+x2)/2}" y="{y-font*.6}" text-anchor="middle">{label}</text>'
    lines=horizontal(pad,pad+total,pad*.55,f'{total:g} mm hors tout')
    for i in range(count):
        x=pad+i*(width+gap)
        lines+=f'<rect x="{x}" y="{pad}" width="{width}" height="{height}" stroke-dasharray="{font/3} {font/3}"/>'
        lines+=horizontal(x,x+width,pad+height+font*2,f'P{i+1:02d} · {width:g} mm')
    lines+=f'<path d="M{pad+total+font} {pad}h{font}m{-font/2} 0v{height}m{-font/2} 0h{font}"/><text transform="translate({pad+total+font*2.5},{pad+height/2}) rotate(90)" text-anchor="middle">{height:g} mm</text>'
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total+2*pad} {height+2.4*pad}" role="img" aria-label="Plan d’ensemble coté, dimensions en millimètres">
<rect width="100%" height="100%" fill="#fffefb"/>{inline}
<g stroke="#495247" stroke-width="{font/18}" fill="none">{lines}</g>
<style>text{{fill:#303630;stroke:none;font:{font}px sans-serif}}</style>
<text x="{pad}" y="{height+2.1*pad}">Intervalle : {gap:g} mm · épaisseur : {settings['thickness_mm']:g} mm · plan de revue</text></svg>'''
    (Path(root)/'overview-dimensioned.svg').write_text(svg)


def write_index(root, review):
    from .report import verdict_html
    esc=html.escape
    def fmt(value):return f'{value:.4g}'.replace('.',',')
    rows=[]
    statuses={'checked_in_supported_scope':'Contrôles exécutés','review_required':'À examiner','rejected':'Rejetée'}
    for piece in review['pieces']:
        index=piece['panel']
        dxf=f'<a href="{esc(piece["dxf"],quote=True)}">DXF P{index:02d}</a>' if piece.get('dxf') else 'DXF non fourni'
        rows.append(f'<tr><th>P{index:02d}</th><td>{piece["quantity"]}</td><td>{fmt(piece["width_mm"])} × {fmt(piece["height_mm"])}</td><td>{fmt(piece["thickness_mm"])}</td><td>{fmt(piece["mass_kg"])}</td><td>{statuses.get(piece["geometry_status"],esc(piece["geometry_status"]))}</td><td>{esc(piece.get("verdict") or "—")}</td><td>{dxf} · <a href="panel-{index:02d}.svg">SVG</a></td></tr>')
    calculations=[]
    for run in review['mechanical_runs']:
        labels={'completed':'Terminée','failed':'Échouée','cancelled':'Annulée','timed_out':'Délai dépassé','satisfactory':'Critères enregistrés satisfaits','not_converged':'Non convergée','insufficient':'Insuffisante','not_evaluated':'Non évaluée'}
        link=f'<a href="{esc(run["report"],quote=True)}">Rapport détaillé</a>' if run['report'] else 'Rapport absent'
        calculations.append(f'<li><strong>P{run["panel"]:02d} · {esc(run["solver"])}</strong> — {"Étude de convergence" if run["study"] else "Calcul isolé, convergence non étudiée"}<br>Exécution : {labels.get(run["execution_status"],esc(run["execution_status"]))} · Vérification : {labels.get(run["numerical_status"],esc(run["numerical_status"]))}. {link}</li>')
    refused=''.join(f'<li>{esc(row["id"])} : {esc(row["reason"])}</li>' for row in review['refused_results'])
    material=review['material']
    settings=review['settings']
    workshop_html='<p>Profil historique provisoire ; aucune règle confirmée.</p>'
    if review['schema_version']==2:
        from .workshop_profile import describe
        workshop=describe(read_json(Path(root)/'workshop-profile.json'))
        profile=workshop['profile']
        rules=''.join(f'<tr><th>{esc(label)}</th><td>{esc(row["value"]) or "Non renseigné"}</td>'
            f'<td>{"Confirmation déclarée" if row["status"]=="confirmed" else "Provisoire"}</td>'
            f'<td>{esc(row["source"]) or "—"}</td><td>{esc(row["date"]) or "—"}</td>'
            f'<td>{esc(row["confirmed_by"]) or "—"}</td></tr>'
            for key,label in workshop['fields'].items() for row in [profile['rules'][key]])
        workshop_html=f'<p>Atelier : {esc(profile["name"]) or "Non renseigné"} · révision {profile["revision"]} · {workshop["confirmed_count"]}/{len(workshop["fields"])} règles avec confirmation déclarée.</p><div class="table workshop"><table><thead><tr><th>Règle</th><th>Valeur / domaine</th><th>Statut</th><th>Source</th><th>Date</th><th>Confirmée par</th></tr></thead><tbody>{rules}</tbody></table></div>'
    page=f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(review['project'])} — dossier de revue</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#f3f2eb;color:#303630;font:15px/1.6 system-ui,sans-serif}}main{{max-width:1120px;margin:auto;padding:40px 28px}}h1{{font-size:34px;line-height:1.2}}h2{{font-size:21px;margin-top:32px}}.kicker{{letter-spacing:.12em;font-size:12px;color:#82503b}}.notice{{padding:16px;background:#f5ecd8;border-left:4px solid #9a613a}}img{{width:100%;max-height:550px;background:#fffefb}}.table{{overflow:auto}}table{{border-collapse:collapse;width:100%;background:#fffefb}}th,td{{padding:12px;text-align:left;border-bottom:1px solid #d5d9cf;white-space:nowrap}}a{{color:#743e25}}li{{margin-bottom:12px}}code{{overflow-wrap:anywhere;font-size:12px}}details{{margin-top:24px}}pre{{white-space:pre-wrap;font-size:12px}}.workshop td{{white-space:pre-wrap;min-width:140px;max-width:340px;overflow-wrap:anywhere}}@media print{{body{{background:white}}main{{padding:0}}a{{color:inherit}}.table{{overflow:visible}}}}</style>
<main><p class="kicker">ACIER CORTEN · REVUE LOCALE</p><h1>{esc(review['project'])}</h1><p>Révision <code>{esc(review['revision'])}</code> · {review['quantity']} pièce(s) · masse totale {fmt(sum(p['mass_kg'] for p in review['pieces']))} kg</p>
<p class="notice"><strong>Dossier de revue — aucun accord de fabrication.</strong><br>Les confirmations atelier sont des déclarations documentées. Qualification physique non évaluée. Les appuis communs, le cadre et les fixations ne sont pas vérifiés.</p>
<h2>Composition et dimensions</h2><img src="overview-dimensioned.svg" alt="Composition des panneaux et dimensions en millimètres"><p><a href="overview-dimensioned.svg">Ouvrir le plan coté</a> · <a href="overview.svg">Aperçu sans cotes</a></p>
<p>Matière déclarée : <strong>{esc(material['name'])}</strong> · densité {fmt(material['density_kg_m3'])} kg/m³ · épaisseur {fmt(settings['thickness_mm'])} mm. Hors cadre et fixations. Les données déclarées ne constituent pas un certificat matière.</p>
<h2>Pièces et fichiers de revue</h2><div class="table"><table><thead><tr><th>Pièce</th><th>Qté</th><th>Largeur × hauteur mm</th><th>Épaisseur mm</th><th>Masse kg</th><th>Géométrie</th><th>Verdict</th><th>Fichiers</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>{verdict_html(review.get('verdict'))}<p><a href="geometry-report.html">Contrôles géométriques détaillés</a></p>
<h2>Calculs de cette configuration</h2>{'<ul>'+''.join(calculations)+'</ul>' if calculations else '<p>Aucun calcul mécanique joint pour cette configuration.</p>'}<p>Un calcul terminé ne suffit pas à établir sa convergence. Les contraintes dépendent de la méthode d’extraction ; aucune résistance du montage réel n’est validée ici.</p>
{'<h3>Résultats refusés</h3><ul>'+refused+'</ul>' if refused else ''}
<h2>Profil atelier</h2>{workshop_html}<p>Règles consignées pour revue ; elles ne modifient pas automatiquement les seuils géométriques, la matière du calcul ou les quantités du tableau des pièces. Vérifier leur concordance avant fabrication.</p>
<h2>Provenance et lecture autonome</h2><p>Les liens sont relatifs : conserver tout le dossier lors de son déplacement. Ouvrir ce fichier index.html. Les saisies non enregistrées et les anciens calculs d’autres configurations ne sont pas exportés.</p><p><a href="review.json">Descriptif JSON</a> · <a href="manifest.json">Empreintes des fichiers</a> · <a href="workshop-profile.json">Profil atelier</a></p><p>Vérification avec le worker : <code>acier-corten review-inspect --package DOSSIER</code>. Les empreintes détectent une modification accidentelle ; elles ne constituent pas une signature de l’atelier.</p></main></html>'''
    (Path(root)/'index.html').write_text(page)
