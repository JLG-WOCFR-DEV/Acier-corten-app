"""Portable, self-contained evidence for a selected pair of historical results."""
import csv
import html
import json
from pathlib import Path

from . import projects
from .mechanical_case import MechanicalCase, case_identity, file_digest, read_geometry, read_json, write_json
from .geometry import polygons
from .model import InputError
from .project_backup import MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES
from .project_comparison import compare, _selected, normalized_case, result_metrics, context_differences
from .review_package import inside, verified_files, require_inventory

KIND = 'ProjectComparisonPackage'
COLUMNS = [('mass_kg','Masse (kg)'), ('weight_N','Poids de référence (N)'),
           ('max_displacement_mm','Déplacement maximal (mm)'), ('min_uz_mm','Uz minimal (mm)'),
           ('max_uz_mm','Uz maximal (mm)'), ('max_von_mises_MPa','Contrainte de von Mises maximale (MPa)')]


def _render_geometry_v1(geometry, width, height):
    """Frozen v1 silhouette, including the historical nine-decimal rounding.

    Keep this independent of changes to the general-purpose SVG exporter so
    existing self-contained comparisons remain readable.
    """
    paths = []
    for polygon in polygons(geometry):
        rings = []
        for ring in [polygon.exterior, *polygon.interiors]:
            points = list(ring.coords)
            rings.append('M ' + ' L '.join(f'{x:.9f},{y:.9f}' for x, y in points[:-1]) + ' Z')
        paths.append(f'<path fill="black" fill-rule="evenodd" d="{" ".join(rings)}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" '
            f'viewBox="0 0 {width} {height}">' + ''.join(paths) + '</svg>')


def write_svg(path, geometry, width, height):
    path.write_text(_render_geometry_v1(geometry, width, height), encoding='utf-8')


def _verified_result(root, folder, filename, outer_files):
    tracked = read_json(folder/'manifest.json')
    verified_files(folder, tracked)
    prefix = folder.relative_to(root).as_posix() + '/'
    require_inventory(outer_files, {prefix+'manifest.json'} | {prefix+name for name in tracked['files']})
    require_inventory(tracked['files'], {filename})
    return read_json(inside(folder, filename))


def _inventory(root):
    return {str(p.relative_to(root)):file_digest(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p.name not in ('INCOMPLETE',) and p != root/'manifest.json'}


def export_package(left, right, destination):
    comparison = compare(left, right, with_views=False)
    sources = [_selected(selection) for selection in (left,right)]
    if not isinstance(destination, str) or not destination:
        raise InputError('Dossier de destination requis')
    dest = Path(destination).resolve()
    if dest.exists():
        raise InputError('Le dossier existe déjà ; aucun fichier remplacé')
    if any(dest.is_relative_to(root) for root,_ in sources):
        raise InputError('Exporter hors des deux projets')
    planned = []
    for index,(root,row) in enumerate(sources):
        project = projects.load(root)[1]
        record = next(r for r in project['history'] if r['id']==row['id'])
        result = projects.local_file(root,record['directory'])/'result'
        tracked = read_json(result/'manifest.json')
        files = verified_files(result,tracked)+[('manifest.json',result/'manifest.json')]
        revision = next(r for r in project['revisions'] if r['id']==record['revision'])
        geometry = projects.local_file(root,str(Path(revision['directory'])/f'panel-{record["panel"]:02d}.wkt'))
        files += [('__geometry__',geometry)]
        planned.append((chr(65+index),row,files))
    sizes = [p.stat().st_size for _,_,items in planned for _,p in items]
    if len(sizes)>MAX_FILES or sum(sizes)>MAX_TOTAL_BYTES or any(size>MAX_FILE_BYTES for size in sizes):
        raise InputError('Dossier trop volumineux : limites de sauvegarde dépassées')
    dest.mkdir(parents=True,exist_ok=False)
    marker = dest/'INCOMPLETE'
    marker.write_text('Export interrompu ou en cours. Ne pas utiliser comme dossier vérifié.\n')
    try:
        copied_total = 0
        for side,row,items in planned:
            for relative,source in items:
                target = dest/side/('geometry.wkt' if relative=='__geometry__' else 'result/'+relative)
                expected = file_digest(source)
                target.parent.mkdir(parents=True,exist_ok=True)
                with source.open('rb') as src,target.open('xb') as dst:
                    copied = 0
                    while block:=src.read(1024*1024):
                        copied += len(block)
                        copied_total += len(block)
                        if copied>MAX_FILE_BYTES or copied_total>MAX_TOTAL_BYTES:
                            raise InputError('Fichiers agrandis pendant la copie ; limite dépassée')
                        dst.write(block)
                if file_digest(target)!=expected:
                    raise InputError('Fichier modifié pendant la copie')
            case = {**row['case'],'source':'geometry.wkt'}
            write_json(dest/side/'case.json',case)
            parsed,geometry = MechanicalCase.load(dest/side/'case.json')
            write_svg(dest/side/'geometry.svg',read_geometry(parsed,geometry),parsed.width_mm,parsed.height_mm)
        # Do not publish a mixture if a source changed during the copy.
        _selected(left)
        _selected(right)
        exported = {**comparison,'kind':KIND,'purpose':'review_only_not_approved_for_manufacturing'}
        for index,row in enumerate(exported['results']):
            row.pop('path',None)
            row['case'] = {**row['case'],'source':chr(65+index)+'/geometry.wkt'}
        write_json(dest/'comparison.json',exported)
        with (dest/'metrics.csv').open('w',newline='',encoding='utf-8') as file:
            csv.writer(file).writerows(_metric_rows_v1(exported))
        write_index(dest,exported)
        write_json(dest/'manifest.json',{'schema_version':1,'files':_inventory(dest)})
        inspected = _inspect(dest,allow_incomplete=True)
        marker.unlink()
        return {'package':str(dest),'report_path':str(dest/'index.html'),'inspection':inspected}
    except Exception as exc:
        raise InputError(f'Export interrompu : {exc}. Fichiers conservés : {dest}',code='comparison_export') from exc


def inspect_package(root):
    try:
        return _inspect(Path(root).resolve())
    except InputError:
        raise
    except (KeyError,TypeError,AttributeError,StopIteration,ValueError) as exc:
        raise InputError('Dossier de comparaison incomplet ou incohérent') from exc


def _inspect(root,allow_incomplete=False):
    if (root/'INCOMPLETE').exists() and not allow_incomplete:
        raise InputError('Export incomplet ; conserver les fichiers et exporter à nouveau dans un autre dossier')
    tracked = read_json(root/'manifest.json')
    required = {'comparison.json','metrics.csv','index.html'}|{side+'/'+name for side in ('A','B') for name in ('case.json','geometry.wkt','geometry.svg','result/manifest.json')}
    if not required.issubset(tracked.get('files',{})):
        raise InputError('Inventaire incomplet')
    verified_files(root,tracked)
    data = read_json(root/'comparison.json')
    if data.get('schema_version')!=1 or data.get('kind')!=KIND or data.get('purpose')!='review_only_not_approved_for_manufacturing' or len(data.get('results',[]))!=2:
        raise InputError('Format de comparaison non pris en charge')
    for side,row in zip(('A','B'),data['results']):
        if type(row.get('panel')) is not int or row['panel'] < 1:
            raise InputError('Numéro de panneau incohérent')
        case_file = inside(root,side+'/case.json')
        if read_json(case_file).get('source')!='geometry.wkt':
            raise InputError('Source du cas hors du dossier de comparaison')
        case,geometry = MechanicalCase.load(case_file)
        if geometry!=inside(root,side+'/geometry.wkt').resolve():
            raise InputError('Géométrie hors du dossier de comparaison')
        shape = read_geometry(case,geometry)
        if inside(root,side+'/geometry.svg').read_text(encoding='utf-8') != _render_geometry_v1(shape,case.width_mm,case.height_mm):
            raise InputError('Silhouette SVG incohérente avec la géométrie calculée')
        result = inside(root,side+'/result')
        proof = _verified_result(root,result,'study.json' if row['study'] else 'run.json',tracked['files'])
        if proof.get('execution_status')!='completed' or proof.get('solver')!=row['solver']:
            raise InputError('État ou solveur incompatible')
        original_case = normalized_case(proof['case'])
        row_case = normalized_case(row['case'])
        if (case_identity(original_case)!=case_identity(case.to_dict()) or case_identity(original_case)!=case_identity(row_case)
                or original_case['source_sha256']!=file_digest(geometry) or row_case['source_sha256']!=file_digest(geometry)):
            raise InputError('Cas ou géométrie incompatibles avec les résultats')
        results = proof.get('results')
        if row['study']:
            last = proof['runs'][-1]
            level = _verified_result(root,inside(result,last['directory']),'run.json',tracked['files'])
            if level.get('execution_status')!='completed' or level.get('solver')!=row['solver'] or case_identity(normalized_case(level['case']))!=case_identity(original_case):
                raise InputError('Dernier niveau incompatible')
            results = last['results']
            if results!=level['results']:
                raise InputError('Résumé et dernier niveau différents')
        if result_metrics(results)!=row['metrics'] or row['thickness_mm']!=case.thickness_mm:
            raise InputError('Valeurs comparées incohérentes avec les preuves')
        if row['numerical_status']!=proof.get('numerical_status') or row['stress_method']!=results.get('stress_method'):
            raise InputError('État numérique ou méthode incohérents')
    a,b = data['results']
    differences = context_differences(a,b)
    delta = {key:b['metrics'][key]-a['metrics'][key] for key in a['metrics']} if not differences else None
    if data['differences']!=differences or data['compatible']!= (not differences) or data['delta_b_minus_a']!=delta:
        raise InputError('Conclusion de comparaison incohérente')
    # The v1 presentation is frozen alongside its schema. Future presentation
    # changes must retain this renderer for old packages or introduce a new version.
    with (root/'metrics.csv').open(newline='',encoding='utf-8') as stream:
        actual_rows=list(csv.reader(stream))
    expected_rows=[[str(value) for value in row] for row in _metric_rows_v1(data)]
    if actual_rows!=expected_rows:
        raise InputError('Tableau CSV incohérent avec les résultats vérifiés')
    page=(root/'index.html').read_text(encoding='utf-8')
    if page not in (_render_index_v1(data),_render_index_v1(data,legacy=True)):
        raise InputError('Rapport HTML incohérent avec les résultats vérifiés')
    return {'status':'verified','kind':KIND,'compatible':not differences,'calculations':2,
            'files':len(tracked['files']),'qualification_status':'not_evaluated','purpose':data['purpose']}


def _metric_rows_v1(data):
    return [['Grandeur','A','B','B moins A']]+[
        [label,*[r['metrics'][key] for r in data['results']],
         data['delta_b_minus_a'][key] if data['compatible'] else '']
        for key,label in COLUMNS]


def write_index(root,data):
    (root/'index.html').write_text(_render_index_v1(data),encoding='utf-8')


def _render_index_v1(data,*,legacy=False):
    def esc(value):
        return html.escape(str(value),quote=True)
    def fmt(value):
        return format(value,'.6g').replace('.',',')
    a,b = data['results']
    statuses = {'satisfactory':'Critères enregistrés satisfaits', 'not_converged':'Non convergée', 'insufficient':'Insuffisante', 'not_evaluated':'Non évaluée'}
    supports = {'clamped_bottom':'Bord inférieur encastré', 'clamped_perimeter':'Pourtour encastré', 'simply_supported_perimeter':'Pourtour simplement appuyé'}
    if legacy:
        statuses={}
        supports={}
    headers = ''.join('<th scope="col">'+side+' · calcul à '+fmt(row['thickness_mm'])+' mm</th>' for side,row in zip(('A','B'),(a,b)))
    table_head='<tr><th scope="col">Grandeur</th>'+headers+'<th scope="col">B − A</th></tr>'
    if legacy:
        table_head='<tr><th>Grandeur</th><th>A</th><th>B</th><th>B − A</th></tr>'
    rows = ''.join('<tr><th scope="row">'+label+'</th>'+''.join('<td>'+fmt(row['metrics'][key])+'</td>' for row in (a,b))+
                   '<td>'+(fmt(data['delta_b_minus_a'][key]) if data['compatible'] else 'Non comparé')+'</td></tr>' for key,label in COLUMNS)
    cards = []
    for side,row in zip(('A','B'),(a,b)):
        case = row['case']
        material = case['material']
        loads = case['loads']
        cards.append(f'''<section><h2>{side} · {esc(row['name'])}</h2><img src="{side}/geometry.svg" alt="Géométrie calculée du panneau {side}"><p>{fmt(case['width_mm'])} × {fmt(case['height_mm'])} mm · épaisseur calculée {fmt(case['thickness_mm'])} mm</p>
<p>Calcul <code>{esc(row['id'])}</code> · panneau {esc(row['panel'])} · {esc(row['solver'])}<br>Révision <code>{esc(row['revision'])}</code> · {'Configuration courante lors de l’export' if row['current'] else 'Calcul historique ; réglages du projet modifiés'}</p>
<p>{'Étude de convergence' if row['study'] else 'Calcul isolé, convergence non étudiée'} · état numérique enregistré : <strong>{esc(statuses.get(row['numerical_status'],row['numerical_status']))}</strong></p>
<p>Matière : {esc(material['name'])} · E {fmt(material['E_MPa'])} MPa · ν {fmt(material['poisson'])} · ρ {fmt(material['density_kg_m3'])} kg/m³<br>Appuis : {esc(supports.get(case['support'],case['support']))}<br>Pression signée : {fmt(loads['pressure_MPa'])} MPa · gravité X/Y/Z : {esc(tuple(loads['gravity_m_s2'])) if legacy else ' ; '.join(fmt(value) for value in loads['gravity_m_s2'])} m/s²</p>
<p>Méthode de contraintes : {esc(row['stress_method'])}</p><p><a href="{side}/case.json">Cas transportable</a> · <a href="{side}/geometry.wkt">Géométrie exacte</a> · <a href="{side}/result/{'study.json' if row['study'] else 'run.json'}">Résultat et état numérique</a> · <a href="{side}/result/manifest.json">Preuves du calcul</a></p><details><summary>Toutes les hypothèses calculées</summary><pre>{esc(json.dumps(case,ensure_ascii=False,indent=2))}</pre></details></section>''')
    reasons = '<ul>'+''.join('<li>'+esc(reason)+'</li>' for reason in data['differences'])+'</ul>' if data['differences'] else '<p>Contextes compatibles pour cette lecture ; les écarts restent descriptifs.</p>'
    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Comparaison — {esc(a['name'])} / {esc(b['name'])}</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#f3f2eb;color:#303630;font:15px/1.6 system-ui,sans-serif}}main{{max-width:1150px;margin:auto;padding:30px 24px}}h1{{font-size:30px;line-height:1.25}}h2{{font-size:20px}}.notice{{padding:16px;background:#fff0d5;border-left:4px solid #985b35}}.pair{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}}section{{min-width:0}}img{{width:100%;height:280px;object-fit:contain;background:#fffefb;padding:16px}}.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse;background:#fffefb}}th,td{{padding:12px;text-align:left;border-bottom:1px solid #d4d8ce}}a{{color:#743e25}}code,pre{{overflow-wrap:anywhere;font-size:12px}}pre{{white-space:pre-wrap}}p{{overflow-wrap:anywhere}}@media(max-width:760px){{.pair{{grid-template-columns:1fr}}table{{min-width:550px}}}}@media print{{body{{background:white}}main{{padding:0}}section{{break-inside:avoid}}}}</style></head><body><main>
<p>ACIER CORTEN · COMPARAISON CONSERVÉE</p><h1>{esc(a['name'])}<br>et {esc(b['name'])}</h1><p class="notice">Dossier de revue, sans accord de fabrication. Qualification physique non évaluée. Un calcul terminé ne prouve pas sa convergence ; les contraintes ne prédisent pas à elles seules le pli permanent.</p>
<h2>Résultats sélectionnés</h2><p>Poids de référence à 9,80665 m/s², hors cadre et fixations. B − A compare des valeurs calculées, pas la précision des solveurs.</p>{reasons}<div class="scroll" tabindex="0" role="region" aria-label="Tableau des résultats"><table><thead>{table_head}</thead><tbody>{rows}</tbody></table></div>
<div class="pair">{''.join(cards)}</div><h2>Lecture hors application</h2><p>Déplacer tout ce dossier et ouvrir index.html. Les silhouettes représentent la géométrie non déformée ; aucune couleur de contrainte n’est reconstruite dans ce rapport. Les champs numériques originaux sont conservés avec leurs manifestes.</p><p><a href="comparison.json">Comparaison JSON</a> · <a href="metrics.csv">Valeurs CSV</a> · <a href="manifest.json">Inventaire et empreintes</a></p><p>Contrôle par le worker : <code>acier-corten comparison-inspect --package DOSSIER</code>. Les empreintes détectent une modification ; elles ne constituent pas une signature de qualification.</p></main></body></html>'''
