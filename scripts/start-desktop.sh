#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
# Le binaire ne cherche plus le .venv du dépôt. Ce lanceur de développement le désigne explicitement.
export ACIER_CORTEN_PYTHON="${ACIER_CORTEN_PYTHON:-$project_dir/.venv/bin/python}"
if [[ ! -x "$ACIER_CORTEN_PYTHON" ]]; then
  echo "Worker introuvable : $ACIER_CORTEN_PYTHON" >&2
  echo 'Définir ACIER_CORTEN_PYTHON ou installer un préfixe avec bash scripts/install-pilot.sh. Aucun .venv n’est deviné.' >&2
  exit 2
fi
binary="$project_dir/desktop/src-tauri/target/debug/acier-corten-desktop"
if [[ ! -x "$binary" ]]; then
  echo 'Construire l’application : bash scripts/build-desktop.sh' >&2
  exit 2
fi
if [[ "$(uname -s)" == Linux ]]; then
  # Per-process workaround verified on the reference Wayland/GBM environment.
  export GDK_BACKEND="${GDK_BACKEND:-x11}"
  export WEBKIT_DISABLE_DMABUF_RENDERER="${WEBKIT_DISABLE_DMABUF_RENDERER:-1}"
fi
exec "$binary" "$@"
