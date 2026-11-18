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
  # Pour ce processus, choisir x11 (XWayland sous Wayland) si GDK_BACKEND est absente ou vide.
  # Sur le poste Omarchy mesuré, la session exporte déjà wayland,x11,* et l'application tourne en Wayland natif.
  export GDK_BACKEND="${GDK_BACKEND:-x11}"
  # Seul ce second réglage prend sa valeur par défaut sur ce poste. Si la variable est absente ou vide,
  # désactiver DMA-BUF dans WebKitGTK. Avec DMA-BUF actif sur la GTX 1070, WebKitGTK plante au démarrage
  # en Wayland et affiche une page vide en XWayland. XWayland n'apporte rien ici.
  export WEBKIT_DISABLE_DMABUF_RENDERER="${WEBKIT_DISABLE_DMABUF_RENDERER:-1}"
fi
exec "$binary" "$@"
