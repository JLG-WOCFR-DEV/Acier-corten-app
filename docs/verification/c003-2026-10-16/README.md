# C0.03 — Push groupé et suivi de la CI

Le 16 octobre 2026, l’utilisateur a autorisé explicitement : « Oui, commiter les documents puis faire le push unique ».

La branche cible est `codex/professional-workbench`, sur le dépôt `JLG-WOCFR-DEV/Acier-corten-app`. Six commits locaux précèdent le commit documentaire : `86abb42`, `7bcf9e5`, `54b58b9`, `5f55bd2`, `e96296b`, `ec99ec1`. Le push groupé doit donc publier sept commits.

Les contrôles locaux et le build natif sont consignés dans les preuves [C0.01](../c001-2026-10-16/README.md) et [C0.02](../c002-2026-10-16/README.md). Les documents sont vérifiés par `scripts/registry_status.py --check` et `tests/test_registry_status.py`.

Au moment de ce commit documentaire, le push et la CI restent à exécuter. Aucun succès de CI n’est présumé. Aucun workflow, job ou matrice GitHub Actions n’a été ajouté ou modifié dans ce lot.

Après le push, relever le SHA publié, l’URL de la CI et le résultat des sept jobs existants. La recette native [F1.01](../recette-f101-2026-10-14/README.md) reste nécessaire, y compris pour le rendu 3D que le navigateur intégré ne permet pas de vérifier.
