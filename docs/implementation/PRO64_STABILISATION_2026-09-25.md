# Stabilisation et livraison locale

La version **release-27a06bf60827428a** est installée dans `/home/legoussejerome/.local/opt/acier-corten`. La précédente, `release-2861922144c44a41`, est conservée. Les 72 fichiers du worker correspondent aux sources ; le manifeste vérifie aussi le binaire et les composants suivis. Les projets ne sont pas modifiés par cette installation.

La livraison inclut le diagnostic précis d’une fonction Code_Aster indisponible. Elle conserve la bibliothèque intégrée, la consultation 3D Ramures et les protections contre l’attribution d’un ancien résultat à une nouvelle géométrie. Aucun nouveau réglage mécanique issu des deux essais refusés n’est livré.

## Vérifications

- `.venv/bin/python -m pytest -q -m 'not docker and not campaign'` : **381 réussis, 1 ignoré, 11 désélectionnés**, 31,72 s. Les intégrations Docker et campagnes longues sont exclues de cette recette.
- `npm --prefix desktop test` : **67 tests réussis**, aucun échec.
- Construction TypeScript/Vite et binaire Tauri réussie ; avertissement de taille du module 3D toujours présent.
- Installation versionnée terminée ; empreintes vérifiées et worker identique aux sources.
- Appel du Python installé en mode isolé depuis `/tmp` : le journal réel `FERMETUR_4` est classé `solver_feature_unavailable`.

Une première invocation directe de `.venv/bin/pytest` a échoué à la collecte de `scripts.run_solvers` ; l’invocation documentée `python -m pytest` ci-dessus passe. Les deux journaux restent conservés. Ce bilan ne revendique pas la compatibilité de tous les modes de lancement de pytest.

[Preuve agrégée](../verification/local-evidence/pro64-regression-2026-09-25/verification.json). Les journaux complets des tests, construction et installation se trouvent dans le même dossier.

## Limites et prochaine étape

La recette graphique native reste ouverte : compiler Tauri et tester le worker ne prouvent pas les dialogues et interactions dans l’application installée. La réanalyse du projet Ramures reste refusée au troisième niveau ; la vue 3D historique utilise son propre résultat vérifié. Les déformations permanentes et la qualification d’un montage réel ne sont pas validées par ces travaux.

Prochaine priorité produit : recette native du parcours bibliothèque → choix d’épaisseur → analyse → sauvegarde/réouverture → consultation des résultats. Toute reprise numérique Ramures doit commencer par un cas réduit ou un protocole indépendant, sans nouvelle campagne identique.

Plan IA : Sol `medium` pour cette stabilisation ; aucun agent parallèle ni escalade Astra. Modèle/effort réels et coût non mesurés. Aucun commit ou push réalisé dans cette étape ; la revue du vaste ensemble de changements accumulés reste à faire avant publication.
