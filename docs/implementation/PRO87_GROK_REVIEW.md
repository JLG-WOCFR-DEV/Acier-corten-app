# PRO87 — revue Grok de l’export des comparaisons

Session identifiée comme Grok 4.7. Aucun autre identifiant de modèle ni aucune consommation n’a été mesurée. Aucun `AGENTS.md` n’est présent dans l’arbre. `HEAD` observé : `ada697935132d100466a2a7c6096e37d80a8e38e`. `116b32d` est un ancêtre. Aucune modification locale de consigne de délégation n’apparaissait dans `git status`. Les fichiers non suivis `docs/verification/pro119-thickness-profiles/`, `scripts/analyze_quarter_thickness_fields.py` et `tests/test_quarter_thickness_fields.py` n’ont pas été modifiés.

## Commande

`.venv/bin/python -m pytest tests/test_project_comparison_package.py tests/test_project_comparison.py tests/test_view3d.py -q`

Sortie complète : `docs/verification/pro87-grok-tests/python-tests.log`.

Résultat observé : **1 failed, 34 passed, 1 skipped**, 3,26 s, code de sortie 1. L’échec est le cas ajouté ci-dessous. `-q` ne nomme pas le test ignoré.

## Fichier de test modifié

`tests/test_project_comparison_package.py` seulement. Pas de modification de production, pas de commit.

Tests ajoutés qui passent :

- une sélection dont le projet change pendant l’écriture de la silhouette laisse `INCOMPLETE`, n’écrit pas `comparison.json`, et un second export vers le même dossier est refusé ;
- après recalcul du manifeste, une page qui affiche « Non convergée » à la place de « Critères enregistrés satisfaits », ou un CSV dont la masse A vaut `999999`, est refusée.

## Défaut reproduit

Impact élevé pour le dossier de revue ouvert dans un navigateur, à condition de réécrire le paquet.

`_render_index_v1` échappe le nom, l’identifiant, le solveur et la matière, mais insère `row['panel']` tel quel (`src/oxypanel/project_comparison_package.py`, rendu de la carte). L’inspection accepte `index.html` dès qu’il est identique à ce rendu, y compris la variante historique. Elle ne vérifie pas que `panel` est l’entier du calcul source.

Cas : `test_refreshed_manifest_cannot_publish_panel_markup`. Après un export synthétique, `results[0].panel` est remplacé par `<img src=x onerror=alert(1)>`, `index.html` est réécrit avec `_render_index_v1`, puis le manifeste est recalculé. `inspect_package` répond `verified`, et la page contient la balise brute : `panneau <img src=x onerror=alert(1)>`. Un export honnête des fixtures, avec un numéro de panneau entier, ne contient pas cette balise.

Correction laissée à Codex : échapper `panel` comme les autres libellés, et refuser à l’inspection un panneau qui n’est pas l’entier du résultat historique. Le test doit alors passer, soit parce que l’inspection lève `InputError`, soit parce que la page vérifiée ne contient plus la balise brute.

## Risques prioritaires déjà tenus

Constatés par les tests automatiques qui passent, sur fixtures synthétiques, sans solveur :

- sélection périmée avant l’export, et pendant la copie ;
- métriques, statut affiché et CSV altérés, y compris après renouvellement du manifeste ;
- export interrompu laissé incomplet, second export non substitué dans le même dossier ;
- chemins `..` et source de cas hors du paquet refusés à la relecture ;
- relecture après renommage des projets sources ;
- étude `not_converged` conservée dans le JSON et la page ;
- contextes incompatibles sans écart `B − A` ;
- nom de projet HTML échappé.

Lecture de code, sans exécution de l’interface : `ProjectResultsComparison` efface l’avis d’export avant l’appel, et n’écrit un nouveau chemin que si `perform` renvoie un résultat. Le worker émet `error` sans événement `result` en cas d’échec ; la commande Tauri `request` renvoie alors une erreur. Cette lecture ne constitue pas une recette de l’application installée.

## Limites

Recette native non effectuée. Aucun essai dans le navigateur, aucune application installée, aucun solveur, aucun Docker. Les tests Python ne valident pas l’interface React. Pas de campagne ni d’accès à `artifacts/`.

## Prochaine action

Codex intègre l’échappement et le contrôle de `panel`, sans toucher aux autres fichiers en cours, puis relance la même commande pytest. Le test `test_refreshed_manifest_cannot_publish_panel_markup` doit passer.
