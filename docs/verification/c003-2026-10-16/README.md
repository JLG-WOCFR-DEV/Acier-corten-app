# C0.03 — Push groupé et suivi de la CI

Le 16 octobre 2026, l’utilisateur a autorisé explicitement : « Oui, commiter les documents puis faire le push unique ».

La branche cible est `codex/professional-workbench`, sur le dépôt `JLG-WOCFR-DEV/Acier-corten-app`. Six commits locaux précèdent le commit documentaire : `86abb42`, `7bcf9e5`, `54b58b9`, `5f55bd2`, `e96296b`, `ec99ec1`. Le push groupé doit donc publier sept commits.

Les contrôles locaux et le build natif sont consignés dans les preuves [C0.01](../c001-2026-10-16/README.md) et [C0.02](../c002-2026-10-16/README.md). Les documents sont vérifiés par `scripts/registry_status.py --check` et `tests/test_registry_status.py`.

Au moment du commit documentaire, le push et la CI restaient à exécuter ; ils sont maintenant constatés ci-dessous. Aucun workflow, job ou matrice GitHub Actions n’a été ajouté ou modifié dans ce lot.

## Résultat constaté

Les sept commits ont été publiés par un seul push, jusqu’à `b6881b810e657ff7a0299b87a491d8ed11b54a34`. La [CI du commit publié](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38915079603) est terminée avec succès. Le [relevé structuré](ci-run.json) lie le SHA et les sept résultats.

| Job existant | Résultat |
|---|---|
| desktop-web | Réussite |
| Rust bridge and Tauri compilation | Réussite |
| Python 3.12 (fast suite) | Réussite |
| Mesh and demo (ubuntu-24.04) | Réussite |
| Python 3.14 (fast suite) | Réussite |
| python-lint | Réussite |
| Mesh and demo (ubuntu-24.04-arm) | Réussite |

L’arbre était propre après le push. Ce suivi et le registre sont actualisés localement après le résultat ; aucun second push n’est effectué.

## Suite native

La recette [F1.01](../recette-f101-2026-10-14/README.md) reprend sur le build vérifié `5fce9891…497387`. Le rendu 3D et les dialogues du portail `flea` restent à observer. C0.02 conserve cette porte native ; les dix tâches A4/D5 ne sont pas promues sans leurs observations.
