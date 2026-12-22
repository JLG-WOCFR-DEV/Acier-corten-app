"""Rejoue l'abandon et la reprise d'une recherche de renforts avec le vrai worker et CalculiX.

Usage, depuis la racine du dépôt : PYTHONPATH=src .venv/bin/python <ce fichier> dossier-de-travail [--abandon-seul]
Le signal envoyé est celui du bouton « Annuler » : SIGINT au processus du worker.
"""

import json
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

sys.path.insert(0, "scripts")
import benchmark_reinforcement_search as bench  # noqa: E402

DESTINATION = Path(sys.argv[1]).resolve()
OPTIONS = {"operation": "search_reinforcements", "panel": 1, "target_mm": 0.2791, "max_rounds": 4}


def containers():
    names = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}"], capture_output=True, text=True).stdout
    return {name for name in names.split() if name.startswith("acier-corten-")}


def ask(request, stop=None):
    """stop = (début du message, attente en s) : abandonne à ce moment."""
    worker = subprocess.Popen(
        [sys.executable, "-m", "oxypanel.desktop_worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    worker.stdin.write(json.dumps(request) + "\n")
    worker.stdin.close()
    sent, previews, last = [], [], None

    def interrupt():
        sent.append(time.monotonic())
        worker.send_signal(signal.SIGINT)

    started = time.monotonic()
    for line in worker.stdout:
        last = json.loads(line)
        if last["event"] == "progress":
            data = last["data"]
            if data.get("search_preview"):
                shown = data["search_preview"]
                previews.append({"s": round(time.monotonic() - started, 1), "mm": shown["max_displacement_mm"]})
            if stop and not sent and data["message"].startswith(stop[0]):
                threading.Timer(stop[1], interrupt).start()
                stop = None
    worker.wait()
    ended = time.monotonic()
    return last, {
        "duree_s": round(ended - started, 1),
        "arret_s": round(ended - sent[0], 2) if sent else None,
        "apercus": previews,
    }


def state(root):
    size = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    return {
        "propositions": len(list(root.glob("proposals/*"))),
        "calculs": sorted(path.name[:27] for path in root.glob("calculations/*")),
        "taille_mo": round(size / 1e6, 2),
    }


def project(name):
    shutil.rmtree(DESTINATION / name, ignore_errors=True)
    return bench.project_for("bambou", DESTINATION, name)


if __name__ == "__main__":
    known, out = containers(), {}
    root = project("abandonnee")
    request, before = {**OPTIONS, "path": str(root)}, bench.file_digest(root / "project.json")
    # 50 s après le début du criblage, le premier lot est fini et le second tourne.
    answer, out["abandon_criblage"] = ask(request, ("Tour 1 : criblage", 50))
    out["abandon_criblage"].update(reponse=answer["data"].get("code"), **state(root))
    out["conteneurs_restants"] = len(containers() - known)
    if "--abandon-seul" not in sys.argv:
        answer, reopened = ask({"operation": "open_project", "path": str(root)})
        out["reouverture"] = {"evenement": answer["event"], **reopened, **state(root)}
        answer, out["abandon_verification"] = ask(request, ("Vérification sur maille", 15))
        out["abandon_verification"].update(reponse=answer["data"].get("code"), **state(root))
        out["projet_inchange"] = bench.file_digest(root / "project.json") == before
        out["conteneurs_restants"] += len(containers() - known)
        resumed, out["relance"] = ask(request)
        search = resumed["data"]["reinforcement_search"]
        out["relance"].update(calculs_repris=search["reused_runs"], **state(root))
        other = project("temoin")
        plain, out["temoin"] = ask({**OPTIONS, "path": str(other)})
        reference = plain["data"]["reinforcement_search"]
        out["temoin"].update(calculs_repris=reference["reused_runs"], **state(other))
        out["identiques"] = {
            "etapes": resumed["data"]["parameters"] == plain["data"]["parameters"],
            "classement": search["rounds"] == reference["rounds"],
            "contour": resumed["data"]["geometry_sha256"] == plain["data"]["geometry_sha256"],
            "fleches": [[v["baseline_mm"], v["final_mm"]] for v in search["verification"]]
            == [[v["baseline_mm"], v["final_mm"]] for v in reference["verification"]],
        }
    print(json.dumps(out, ensure_ascii=False, indent=1))
