#!/usr/bin/env bash
# Installe un préfixe autonome. Le Python reçu sert seulement à créer cet environnement.
set -euo pipefail
if [[ $# -ne 1 ]]; then
  echo 'Usage : bash scripts/install-pilot.sh PREFIXE' >&2
  exit 2
fi
prefix=$1
source_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
base_python="${ACIER_CORTEN_BASE_PYTHON:-$source_dir/.venv/bin/python}"
if [[ ! -x "$base_python" ]]; then
  echo "Interpréteur de construction introuvable : $base_python" >&2
  echo "Indiquer ACIER_CORTEN_BASE_PYTHON. Le préfixe créé n'utilise pas ensuite le .venv du dépôt, et aucun docker pull n'est lancé." >&2
  exit 2
fi
exec "$base_python" -m oxypanel.releases install --prefix "$prefix" --source "$source_dir" --base-python "$base_python"
