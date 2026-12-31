import argparse
import html
import json
from pathlib import Path
import sys
from oxypanel.cli import process
from oxypanel.model import Settings

ROOT = Path(__file__).resolve().parents[1]


def run(out, mesh):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Le dossier de sortie doit être vide.")
    rows = []
    # Demonstrate the versioned sources. Regeneration is an explicit authoring
    # operation (create_corpus.py), never a side effect of reading the examples.
    cases = json.loads((ROOT/"examples/manifest.json").read_text(encoding="utf-8"))
    for case in cases:
        print(f"Analyse {case['name']}…",flush=True)
        try:
            report = process(ROOT/"examples"/case["source"],out/case["name"],Settings(panels=case["panels"]),mesh=mesh)
            statuses = [p["geometry_status"] for p in report["panels"]]
            expected = case["expected_geometry"]
            if expected != "any" and any(s != expected for s in statuses):
                raise AssertionError(f"Résultat attendu {expected}, obtenu {statuses}")
            meshes = [p.get("mesh",{}) for p in report["panels"]]
            if mesh:
                for panel in report["panels"]:
                    if panel["geometry_status"] != "rejected" and "triangles" not in panel.get("mesh",{}):
                        raise AssertionError(f"Maillage non exécuté : {panel.get('mesh')}")
            rows.append({"case":case["name"],"passed_expected_checks":True,"geometry":statuses,
                "seconds":report["elapsed_seconds"],"meshes":meshes,
                "report":f"{case['name']}/report.html"})
        except Exception as exc:
            rows.append({"case":case["name"],"passed_expected_checks":False,"error":str(exc)})
            print(f"  Échec : {exc}",file=sys.stderr)
    (out/"summary.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False))
    entries = "".join(f'<tr><td><a href="{html.escape(r.get("report","#"))}">{html.escape(r["case"])}</a></td>'
        f'<td>{html.escape(", ".join(r.get("geometry",[])) or r.get("error",""))}</td>'
        f'<td>{r.get("seconds",0):.2f} s</td></tr>' for r in rows)
    (out/"index.html").write_text(f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Acier-corten-app — corpus de démonstration</title>
<style>body{{font:16px/1.6 system-ui;max-width:1050px;margin:40px auto;padding:0 20px;color:#29231e;background:#f3f0e9}}table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;border-bottom:1px solid #c8b9a8;padding:12px}}a{{color:#793c20}}aside{{border-left:4px solid #9d552d;padding:15px;background:#fff9ed}}</style>
<h1>Acier-corten-app — premiers essais exécutés</h1><aside>Fixtures synthétiques. Aucun panneau n'est approuvé pour fabrication. Profil Oxymax non confirmé ; mécanique non évaluée dans ces rapports.</aside>
<p>Ouvrir un cas pour voir le métal conservé, les défauts détectés, le DXF relu et les mesures de maillage.</p><table><tr><th>Cas</th><th>Contrôle géométrique</th><th>Durée totale</th></tr>{entries}</table></html>''')
    return 0 if all(r["passed_expected_checks"] for r in rows) else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--mesh", action="store_true")
    a = p.parse_args()
    raise SystemExit(run(a.out,a.mesh))
