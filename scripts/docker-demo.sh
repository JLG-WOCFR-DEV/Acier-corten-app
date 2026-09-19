#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_dir"
out="${1:-artifacts/demo-$(date +%Y%m%d-%H%M%S)}"
if [ -e "$out" ]; then
  printf 'Choisir un nouveau dossier de sortie : %s existe déjà.\n' "$out" >&2
  exit 2
fi
docker build --target runtime -f docker/app.Dockerfile -t acier-corten-app:local .
container="$(docker create --network none acier-corten-app:local python scripts/run_demo.py --out /tmp/demo --mesh)"
trap 'docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
docker start -a "$container"
result="$(docker inspect --format '{{.State.ExitCode}}' "$container")"
if [ "$result" != "0" ]; then
  printf 'La démonstration a échoué (code %s).\n' "$result" >&2
  exit 1
fi
mkdir -p -- "$out"
docker cp "$container:/tmp/demo/." "$out/"
printf '\nRapport à ouvrir dans le navigateur : %s/index.html\n' "$out"
