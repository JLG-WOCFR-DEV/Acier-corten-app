# PRO101 — vérifier aussi les valeurs réellement présentées dans les exports

## Défaut reproduit à partir de la proposition de Grok

La session Grok PRO87 (`01a0e3ca-bb7b-7683-9603-dec33d9c66ac`) a proposé deux tests : modifier l’état numérique dans `index.html`, ou une masse dans `metrics.csv`, puis recalculer l’inventaire. Le lecteur vérifiait les résultats JSON mais acceptait encore ces présentations divergentes.

L’appel d’écriture de Grok était encore en attente, sans modification visible de son fichier cible. Codex a extrait sa proposition dans une copie isolée, sans modifier `tests/test_project_comparison_package.py`. Exécution avant correctif : **2 échecs reproduits, 14 réussites**. Cela ne constitue pas une livraison complète ni un bilan final de Grok.

## Correctif intégré par Codex

Après vérification des cas et résultats, la relecture compare désormais les lignes CSV aux valeurs calculées et le HTML aux présentations définies pour le schéma 1. Un nouvel inventaire ne suffit plus à rendre cohérente une page présentant des valeurs différentes de ses preuves.

Les deux présentations historiques du schéma 1 sont conservées : première version technique et version aux libellés français. Le code de rendu de ces versions est désormais figé pour la relecture ; toute nouvelle présentation devra préserver ces lecteurs ou introduire une version explicite. Les exports existants ne sont ni réécrits ni migrés.

Les empreintes et cette vérification de cohérence ne constituent toujours pas une signature d’authenticité ni une qualification physique.

## Preuves

- Tests proposés par Grok intégrés séparément dans `tests/test_comparison_presentation.py`, avec extension Codex aux deux présentations historiques.
- **35 tests ciblés réussis, 1 ignoré** ; aucun solveur exécuté pour ce correctif.
- Deux vrais dossiers historiques PRO87 déplacés sont relus avec succès ; tous leurs fichiers restent identiques.
- Journaux avant/après et empreintes : `docs/verification/pro101-comparison-rendering/`.
- Aucun changement d’interface. La recette du clic d’export dans Tauri reste ouverte.

## Installation Linux

Version `release-6a59cb4ef75c45d7`, précédente conservée `release-702a42344ea343a4`. Les 87 fichiers worker et le reçu de l’interface correspondent au dépôt. Le CLI installé relit le dossier historique, puis refuse avec le code 2 une copie au CSV altéré même avec un inventaire recalculé. Les 76 fichiers originaux restent inchangés. Aucun nouveau calcul mécanique pour cette recette.
