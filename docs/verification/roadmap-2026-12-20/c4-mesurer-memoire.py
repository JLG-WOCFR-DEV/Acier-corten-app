"""Lance une commande et relève la mémoire de ses processus et des conteneurs Docker qu'elle démarre.

Usage : python3 c4-mesurer-memoire.py sortie.json commande [arguments]. Linux, cgroup v2 et Docker sous systemd.
Tout autre conteneur démarré pendant la mesure serait compté : ne rien lancer d'autre.
"""

import glob
import json
import os
import subprocess
import sys
import time

MIB = 2**20


def scopes():
    return set(glob.glob("/sys/fs/cgroup/system.slice/docker-*.scope"))


def available_mb():
    with open("/proc/meminfo") as lines:
        return next(int(line.split()[1]) for line in lines if line.startswith("MemAvailable")) / 1024


def tree_mb(root):
    children = {}
    for path in glob.glob("/proc/[0-9]*/stat"):
        try:
            with open(path) as stat:
                parent = int(stat.read().rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError):
            continue
        children.setdefault(parent, []).append(int(path.split("/")[2]))
    todo, total = [root], 0
    while todo:
        pid = todo.pop()
        todo += children.get(pid, [])
        try:
            with open(f"/proc/{pid}/statm") as statm:
                total += int(statm.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / MIB
        except OSError:
            pass
    return total


def containers_mb(known):
    total = 0
    for scope in scopes() - known:
        try:
            with open(scope + "/memory.stat") as stat:
                total += int(dict(line.split() for line in stat)["anon"]) / MIB
        except (OSError, KeyError):
            pass
    return total


if __name__ == "__main__":
    known, started, free = scopes(), time.time(), available_mb()
    process = subprocess.Popen(sys.argv[2:])
    peak = {"tree_mb": 0, "containers_mb": 0, "sum_mb": 0, "min_available_mb": free}
    while process.poll() is None:
        tree, containers = tree_mb(process.pid), containers_mb(known)
        for key, value in (("tree_mb", tree), ("containers_mb", containers), ("sum_mb", tree + containers)):
            peak[key] = max(peak[key], value)
        peak["min_available_mb"] = min(peak["min_available_mb"], available_mb())
        time.sleep(0.15)
    peak.update(wall_s=time.time() - started, code=process.returncode, available_at_start_mb=free)
    with open(sys.argv[1], "w") as output:
        json.dump(peak, output, indent=1)
