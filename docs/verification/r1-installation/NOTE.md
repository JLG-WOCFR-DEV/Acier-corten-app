# R1 — installation alignée sur le dépôt

Contrôle du 28 septembre 2026, Linux x86_64. Préfixe `/home/legoussejerome/.local/opt/acier-corten`.

| Rôle | Identifiant | Créé (UTC) |
|---|---|---|
| `current` | `release-58ba79ab89a0432c` | 2026-09-28T19:05:17Z |
| `previous` | `release-a815ed6fceb140f7` | 2026-09-27T19:19:16Z |

Commit source des 89 fichiers du worker : `4882e8b6d92d0a440862a28e6c6cab2a3b5db2c0` (`4882e8b`, branche `codex/professional-workbench`). Ce commit contient la vue Résultats à `min-height:220px` (`e1d4c83`) et le correctif d’export (`34b615e`). Version annoncée 0.1.0. Les fichiers de mission déjà modifiés dans l’arbre n’entrent pas dans le paquet : les empreintes du worker installé sont celles de `HEAD`.

## Construction et identité

`scripts/build-desktop.sh`, puis `scripts/install-pilot.sh` sur le préfixe existant. Le mécanisme a ajouté le release et basculé les liens. `release-506cc00163844ed2` reste dans `releases/` ; ses cinq empreintes de `release.json` coïncident encore. Le release précédent `release-a815ed6fceb140f7` a les mêmes octets qu’avant cette installation. Le projet `plein-20260928-053206-mtq12ubh` est inchangé (`project.json` SHA-256 `c99ed3021864fc5b58e75781e0375792570348566751161dd53932e1bb7060a3`). Vingt-neuf releases sont présents.

Diagnostic lancé depuis `/tmp`, avec `PATH` limité au préfixe, `/usr/bin` et `/bin`, sans `PYTHONPATH`. Le worker exécuté est celui de `release-58ba79ab89a0432c`, état `verified`, Python 3.14.7, module sous `site-packages/oxypanel` de ce release. Gmsh 4.15.2. Docker `linux/x86_64`. Code_Aster et CalculiX annoncés `available`. Qualification `not_evaluated`.

Les cinq fichiers de `release.json` du nouveau release coïncident, dont `bin/acier-corten-desktop.bin` (`8bf10dfc…dff79`, 203 572 280 octets). L’empreinte Python `d78f9cf7…a70c` est la même que dans le release précédent : l’interpréteur de base n’a pas changé. Le manifeste worker et le binaire d’interface, eux, ont changé.

## Vue agrandie

La feuille `desktop/dist/assets/index-VHNipKw4.css` contient `.is-workbench .mode-results .view3d-stage{flex:auto;min-height:220px}`. Son contenu compressé par Tauri (12 316 octets) est présent dans le binaire installé, à côté du nom `/assets/index-VHNipKw4.css`. Le binaire de `release-a815ed6fceb140f7` ne contient pas ce bloc.

## Export sur une copie

Deux copies de `plein-20260928-053206-mtq12ubh`, hors du dossier des projets. Le nom de la copie A a été remplacé par un fragment `<img …>`. Le worker installé a exporté `calculation-460bd96cbd8d` depuis chaque copie, sans solveur. `acier-corten comparison-inspect` répond `verified`, 75 fichiers, `purpose` `review_only_not_approved_for_manufacturing`. Le HTML contient le nom échappé et pas la balise brute. Le même dossier reste `verified` après déplacement des deux copies.

Sur des copies du paquet : un `geometry.wkt` remplacé par un lien vers un fichier extérieur de mêmes octets est refusé (`Lien ou fichier hors du dossier de revue`) ; un numéro de panneau réécrit en balise, avec HTML réécrit et inventaire recalculé, est refusé (`Numéro de panneau incohérent`) alors que le HTML échappe cette balise.

Les paquets du 27 septembre `artifacts/pro87-installed-2026-09-27/package-moved` et `artifacts/pro87-installed-2026-09-27-r2/package-moved` restent `verified`. Leurs `comparison.json` n’ont pas été modifiés.

## Retour

`installation-activate` sans argument a rendu `release-a815ed6fceb140f7` courant ; son diagnostic était `verified`. Une seconde activation a rétabli `release-58ba79ab89a0432c`, avec l’ancien release de nouveau en `previous`.

## Limites

La fenêtre n’a pas été ouverte : la règle CSS est dans le binaire, la hauteur affichée n’a pas été mesurée. Les deux côtés de l’export sont le même calcul copié, donc une preuve d’emballage, pas une comparaison d’épaisseurs. Le refus d’une sélection modifiée pendant la copie n’a pas été rejoué. Aucun solveur lancé. Mac exclu. `ETAT_LIVRAISON.md` cite encore l’ancien release.
