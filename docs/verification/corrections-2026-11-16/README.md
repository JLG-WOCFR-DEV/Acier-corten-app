# Corrections de la revue et publication — 16 novembre 2026

Les trois défauts du [rapport pour Claude du 12 novembre](../../product/BILAN_POUR_CLAUDE_2026-11-12.md) sont corrigés dans l’arbre de travail. Travail demandé avec Sol et Astra : Sol a traité B1 et B3, Astra B2 ; Sol a aussi relu la correction asynchrone. Les modifications locales antérieures de portée initiale et d’import SVG ont été conservées.

## Corrections livrées

| Défaut | Comportement corrigé | Régression |
| --- | --- | --- |
| B1 — hauteur incompatible avec la profondeur plantée | `set_framing` appelle `check_embedment` avant toute mutation du projet. | `test_framing_keeps_the_panel_height_above_its_embedment`, modes `crop`, `pad`, `adapt`, `place` : hauteurs 100 et 200 refusées pour une profondeur de 200, fichier inchangé ; hauteur 201 acceptée. |
| B2 — estimation bloquée après changement de rôle ou erreur | Dernière réponse suivie par rôle, séparation des lectures en cours et du cache reçu, erreur visible et bouton de reprise explicite. Une ancienne table reste utilisable aux tailles qu’elle couvre. | Vrai composant React dans Chromium : deux ordres de réponses pendant `cut → metal → cut`, échec initial, échec d’un rôle masqué, extension échouée et reprise, seuil numérique. Test supplémentaire avec l’ordonnanceur natif : requête évincée signalée et nouveau calcul possible. |
| B3 — incohérence d’arrondi au seuil | Couverture comparée en unités source comme la décision de requête, dans TypeScript et Python. | Échelle `0.576`, seuil 20 : la table complète est acceptée sans attente ; une table réellement tronquée reste signalée comme incomplète. |

Fichiers applicatifs : `src/oxypanel/import_framing.py`, `src/oxypanel/motif_gaps.py`, `desktop/src/motifGaps.ts`, `desktop/src/services/motifGaps.ts`, `desktop/src/ImportFramingDialog.tsx`.

## Vérifications

| Commande ou recette | Résultat |
| --- | --- |
| `bash scripts/test-python.sh -q -n 2 -m 'not mesh and not docker and not campaign and not budget'` | **2 206 réussis, 1 ignoré**, 459,54 s — [journal](python-tests-retry.log). |
| `bash scripts/isolated.sh npm --prefix desktop test` | **613 réussis**, aucun échec ou test ignoré, dont les six scénarios Chromium et les deux tests de session — [journal](frontend-tests.log). |
| `npm --prefix desktop run build` | Frontières de services, opérations, TypeScript et Vite réussis — [journal](build.log). |
| `npm --prefix desktop run check:bundle` | Réussi, JavaScript total 1 873,3 Kio. |
| `bash scripts/lint-python.sh` | Réussi. |
| `npm --prefix desktop run format:check` | Réussi. |
| `npm --prefix desktop run lint` | Réussi avec les 10 avertissements déjà présents lors de la revue. |
| `git diff --check` | Réussi. |
| Construction de l’export Sites par `build-site.mjs` | TypeScript et Vite réussis — [journal](site-build.log). |

La première suite Python à parallélisme automatique a terminé avec 2 205 succès et l’arrêt anormal d’un worker sur un test de `test_review_states.py` ; son [journal](python-tests.log) est conservé. La relance complète à deux workers ci-dessus passe. Les suites mesh, Docker, campagnes et budgets ne font pas partie de cette relance rapide. Aucun code Rust n’a été modifié.

La recette visuelle locale a vérifié la bibliothèque de 23 motifs, le projet de démonstration Feuilles, son dessin 2D et la planche cotée. Le navigateur de recette ne dispose pas de WebGL2 : le repli explicite a été observé, mais le rendu GPU 3D n’a pas été validé dans cette session. La publication est attestée par le résultat terminal `succeeded` du connecteur Sites ; aucune recette navigateur de l’URL privée déployée n’est revendiquée.

## Publication demandée

[Ouvrir Acier Corten — aperçu navigateur](https://acier-corten-apercu.jewoc.chatgpt.site).

Périmètre choisi par Jérôme : **aperçu navigateur existant**. Bibliothèque, démonstrations et visualisations sont publiées ; les imports, analyses Python et exports natifs de projets restent dans l’application installée. Le site est privé, accessible à son propriétaire ; aucun élargissement du partage n’a été effectué.

| Référence | Valeur |
| --- | --- |
| Site | `appgprj_6afacb47dce481918130847e10b19472` |
| Commit du dépôt source Sites | `d51f098dd3ce591b3e8f8090f4044323c9b10866` |
| Version | `appgprj_6afacb47dce481918130847e10b19472~appgver_91502cdd82f88191ab1378b8f3b42af9` |
| Déploiement | `appgdep_6afadc15ca4081919cd84949d85b1d34` |
| État | `succeeded`, 16 novembre 2026, 10:34:17 UTC |
| Base du dépôt applicatif | `07b151866d6c99f7da424365ae89f2cd6f958173`, corrections non commitées incluses dans l’export |
| Empreinte de l’export source | `e355ddc935279a9e16206239bfae574e53f1397f64c2577ee46c858059d36bb9` |

La [preuve du déploiement](deployment.json) conserve les références sans identifiant secret. Le helper Sites a construit, commité, poussé et empaqueté la même source. Le dépôt applicatif n’a pas été poussé.

## Reprise par Claude

Considérer B1, B2 et B3 comme corrigés ; le rapport initial et ses sondes restent un historique avant correction. Les régressions durables se trouvent dans les suites de tests. Aucune correction applicative supplémentaire n’est attendue pour ces trois constats.

Pour actualiser le même site, conserver son identifiant et son audience : ouvrir son dépôt source avec le workflow du skill Sites, puis lancer `node scripts/prepare-gpt-site.mjs` depuis le dépôt applicatif. Ce script met à jour `output/sites/acier-corten-preview`, copie les assets partagés, adapte deux chemins d’import et écrit la provenance. Il exige le manifeste `.openai/hosting.json` existant ; ne pas créer un nouveau site si le dossier `output` a été nettoyé. Restaurer d’abord le dépôt source du site existant avec le helper Sites.

Installer les dépendances de l’export si nécessaire (`npm ci`), construire avec le helper `build-site.mjs`, puis empaqueter/pousser via `site-workflow.mjs` avant de publier cette version. Les credentials de courte durée restent en mémoire et passent par stdin ; aucun token ne doit être enregistré dans le dépôt.
