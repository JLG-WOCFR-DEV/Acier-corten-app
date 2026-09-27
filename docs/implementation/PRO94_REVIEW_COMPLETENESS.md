# PRO94 — refuser un dossier de revue incomplet

27 septembre 2026. Suite de PRO-4.4, sans changement de l’interface ni des calculs.

## Défaut reproduit et correction

Un paquet exporté pouvait conserver un inventaire cohérent après omission du profil atelier, du rapport géométrique HTML ou de l’aperçu. La commande `review-inspect` le déclarait alors vérifié malgré les liens cassés dans sa page d’accueil. Les inventaires des géométries et des calculs pouvaient aussi référencer des fichiers absents de l’inventaire principal. Enfin, des mentions de qualification non prises en charge pouvaient être présentes dans les JSON sans provoquer de refus.

Huit cas négatifs reproduisent ces défauts avant correction ([journal](../verification/pro94-review-completeness/before.log)). La relecture exige maintenant tous les documents liés, les fichiers de chaque panneau et ceux des calculs dans l’inventaire principal. Le profil doit rester provisoire et la qualification physique non évaluée, conformément au format de revue actuellement produit. Une future qualification devra disposer de son propre contrat et de ses preuves ; ajouter un libellé « confirmé » ne suffit pas.

Les anciens fichiers restent lisibles. Un paquet incomplet reçoit un refus explicite, sans modification ni suppression. Ce contrôle d’intégrité ne constitue ni une signature, ni une protection contre la réécriture intentionnelle de toutes les preuves.

## Validation

- **28 tests Python réussis**, 2 Docker désélectionnés : exports déplacés, liens, géométries, calculs, interruption de publication, comparaisons et huit nouvelles régressions. [Journal](../verification/pro94-review-completeness/python-tests.log).
- Worker installé en `release-ad442a4f09f94a6b`, version précédente `release-eee992e487434fc7` conservée. Les 86 fichiers worker correspondent aux sources ; reçu de construction de l’interface PRO93 vérifié. Pas de reconstruction frontend inutile pour ce changement Python.
- Export réel par le worker installé, dossier déplacé puis relu par la CLI installée : une pièce de 1 mm, acier générique expérimental, aucun calcul compatible joint à cette configuration. Matière, quantité et épaisseur conservées.
- Retrait temporaire du seul profil dans la copie exportée, avec inventaire actualisé : code de sortie 2 et cause « Inventaire de revue incomplet : workshop-profile.json ». Document et inventaire restaurés, nouvelle relecture réussie.
- Les **81 fichiers du projet source sont inchangés**. Aucun solveur lancé. [Résultat installé](../verification/pro94-review-completeness/installation.json), [script reproductible](../verification/pro94-review-completeness/verify_installed.py), [empreintes](../verification/pro94-review-completeness/manifest.json).

Le paquet réel local est conservé dans `artifacts/pro94-review/moved`. La recette du clic d’export dans Tauri reste ouverte ; cette vérification porte sur le worker, la CLI et les fichiers. Aucun nouveau rendu graphique ou test mécanique revendiqué.

## Suite

Recetter le parcours natif complet, confirmer les règles atelier avec leur source et leurs dates, puis définir les données des montages réels. Les quantités restent celles de la composition, une pièce par panneau, et le dossier reste un document de revue. Mac exclu. Grok non lancé, aucune escalade Astra revendiquée ; modèle effectif et tokens non mesurés.
