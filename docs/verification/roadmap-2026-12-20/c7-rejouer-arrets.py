"""Arrête une recherche de renforts à des instants répartis dans la vérification, avec le vrai worker et CalculiX.

Usage, depuis la racine du dépôt : PYTHONPATH=src .venv/bin/python <ce fichier> dossier-de-travail [secondes ...]
Chaque délai compte depuis l'affichage de la meilleure piste. Les criblages terminés sont repris d'un essai à l'autre.
"""

import json
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

sys.path.insert(0, "scripts")
import benchmark_reinforcement_search as bench  # noqa: E402

DELAYS = [float(value) for value in sys.argv[2:]] or [0.2, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 20, 30]


def containers():
    names = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}"], capture_output=True, text=True).stdout
    return {name for name in names.split() if name.startswith("acier-corten-")}


def stop_after(root, delay):
    request = {"operation": "search_reinforcements", "panel": 1, "target_mm": 0.2791, "max_rounds": 4}
    worker = subprocess.Popen(
        [sys.executable, "-m", "oxypanel.desktop_worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    worker.stdin.write(json.dumps({**request, "path": str(root)}) + "\n")
    worker.stdin.close()
    sent, last, armed = [], None, False

    def interrupt():
        sent.append(time.monotonic())
        worker.send_signal(signal.SIGINT)

    for line in worker.stdout:
        last = json.loads(line)
        if last["event"] == "progress" and last["data"].get("search_preview") and not armed:
            armed = True
            threading.Timer(delay, interrupt).start()
    worker.wait()
    return {"delai_s": delay, "arret_s": round(time.monotonic() - sent[0], 2), "reponse": last["data"].get("code")}


if __name__ == "__main__":
    known = containers()
    root = bench.project_for("bambou", Path(sys.argv[1]).resolve(), "arrets")
    before = bench.file_digest(root / "project.json")
    stops = []
    for delay in DELAYS:
        stops.append(stop_after(root, delay))
        print(json.dumps(stops[-1]), file=sys.stderr, flush=True)
    out = {
        "arrets": stops,
        "pire_s": max(stop["arret_s"] for stop in stops),
        "conteneurs_restants": len(containers() - known),
        "projet_inchange": bench.file_digest(root / "project.json") == before,
        "propositions": len(list(root.glob("proposals/*"))),
        "calculs": sorted(path.name[:27] for path in root.glob("calculations/*")),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
