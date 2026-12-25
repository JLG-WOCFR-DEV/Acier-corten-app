import html
import json

from .finding_names import title


ICONS = {"ok": "✓", "review": "◐", "blocked": "●"}


def verdict_html(verdict):
    """Six lines of the per-criterion verdict, or nothing for a report that predates it."""
    if not verdict:
        return ""
    esc = html.escape
    rows = "".join(
        f'<tr class="{esc(line["status"])}"><th>{ICONS[line["status"]]} {esc(line["label"])}</th>'
        f'<td>{esc(line["status_label"])}</td><td>{esc(line["source_text"])}</td>'
        f'<td>{esc(line.get("detail") or ", ".join(f"panneau {n}" for n in line.get("panels", [])))}</td></tr>'
        for line in verdict["criteria"])
    return (f'<p class="verdict {esc(verdict["status"])}"><strong>Verdict : {esc(verdict["label"])}</strong></p>'
            f'<table class="verdict-lines"><thead><tr><th>Critère</th><th>État</th><th>Source des seuils</th>'
            f'<th>Détail</th></tr></thead><tbody>{rows}</tbody></table>')


def occlusion_text(occlusion):
    """« 62 % de face · 73 % à 45° »: share of the view stopped, edges included (occlusion.py)."""
    return " · ".join(f"{round(value * 100)} % " + ("de face" if angle == 0 else f"à {angle}°")
                      for angle, value in zip(occlusion["angles_deg"], occlusion["occluded"]))


def finding_name(code):
    name = title(code)
    return name[:1].upper() + name[1:]


def write_html(path, report, previews):
    esc = html.escape
    cards = []
    for panel,svg in zip(report["panels"],previews):
        m = panel["metrics"]
        issues = "".join(f'<li><strong>{esc(finding_name(f["code"]))}</strong> — {esc(f["message"])}</li>' for f in panel["findings"])
        review = panel.get("dxf_roundtrip",{}).get("passed",False)
        link = f'<a href="{esc(panel["dxf_file"])}">DXF de revue</a>' if panel.get("dxf_file") else "DXF non exporté : géométrie rejetée"
        mesh = panel.get("mesh",{})
        meshtext = f'{mesh.get("triangles", "—")} triangles · {mesh.get("seconds",0):.2f} s' if mesh.get("passed_basic_checks") else "Non effectué ou à revoir"
        if mesh.get("triangles") and not mesh.get("passed_basic_checks"):
            meshtext = f'À revoir : angle minimal {mesh.get("minimum_angle_deg",0):.3f}°'
        occluded = f'<dt>Occultation</dt><dd>{occlusion_text(m["occlusion"])}</dd>' if m.get("occlusion") else ""
        status = {"rejected":"Géométrie rejetée","review_required":"Géométrie à revoir", "checked_in_supported_scope":"Contrôles géométriques exécutés"}[panel["geometry_status"]]
        cards.append(f'''<article><div class="drawing">{svg}</div><div><h2>Panneau {panel['index']:02d}</h2>
<p class="status">{status}</p>{verdict_html(panel.get("verdict"))}<dl>
<dt>Masse indicative</dt><dd>{m['mass_kg']:.2f} kg</dd><dt>Surface ajourée</dt><dd>{m['open_area_percent']:.1f} %</dd>{occluded}
<dt>Longueur de coupe</dt><dd>{m['cut_length_mm']/1000:.2f} m</dd><dt>Pièces de métal</dt><dd>{m['metal_components']}</dd>
<dt>Trous</dt><dd>{m['holes']}</dd><dt>DXF relu</dt><dd>{'Identique à la tolérance définie' if review else 'Non vérifié'}</dd>
<dt>Maillage expérimental</dt><dd>{meshtext}</dd></dl><ul>{issues or '<li>Aucun défaut détecté dans le périmètre des contrôles exécutés.</li>'}</ul>
<p>{link} · <a href="panel-{panel['index']:02d}.svg">SVG normalisé</a></p></div></article>''')
    data = json.dumps(report,ensure_ascii=False,indent=2)
    path.write_text(f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Acier-corten-app — rapport de prototype</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3f0e9;color:#27231f;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1150px;margin:auto;padding:36px 24px}}
h1{{font-size:32px;line-height:1.1;margin:12px 0}}h2{{font-size:22px}}.label{{letter-spacing:.12em;font-size:12px}}.notice{{border-left:4px solid #9d552d;background:#fff9ed;padding:16px;margin:24px 0}}article{{display:grid;grid-template-columns:minmax(160px,35%) 1fr;gap:30px;border-top:1px solid #bfb4a4;padding:28px 0}}.drawing{{background:#e4e0d5;min-height:250px;display:flex;align-items:center;justify-content:center;padding:12px}}svg{{display:block;max-height:520px;width:100%;height:auto}}svg path{{fill:#854326}}dl{{display:grid;grid-template-columns:1fr 1fr;gap:6px}}dt{{color:#635b52}}dd{{margin:0}}li{{margin:8px 0}}a{{color:#733718}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}}.status{{font-family:monospace}}table{{border-collapse:collapse;width:100%;font-size:14px;margin:12px 0}}th,td{{text-align:left;vertical-align:top;padding:4px 8px 4px 0;border-bottom:1px solid #d8cfc2}}tr.review th,p.verdict.review{{color:#8a5a00}}tr.blocked th,p.verdict.blocked{{color:#9b1c1c}}@media(max-width:600px){{article{{grid-template-columns:1fr}}main{{padding:24px 16px}}}}
</style><main><div class="label">Acier-corten-app / PROTOTYPE 0.1</div><h1>Du motif à la géométrie de coupe</h1>
<p>Source : {esc(report['source']['name'])} · {esc(report['created_utc'])}</p>
<div class="notice"><strong>Document de revue — pas un bon pour fabrication.</strong><br>Profil atelier non confirmé. Tenue mécanique non évaluée. Un maillage réussi n'est pas un calcul mécanique validé.</div>
<p>Convention de l'aperçu : brun = métal conservé. Dimensions par panneau : {report['settings']['panel_width_mm']} × {report['settings']['panel_height_mm']} mm ; tôle {report['settings']['thickness_mm']} mm.</p>
{verdict_html(report.get("verdict")) if len(report["panels"]) > 1 else ""}{''.join(cards)}<details><summary>Données et provenance</summary><pre>{esc(data)}</pre></details></main></html>''')
