# Baseline avant exécution du plan — 6 octobre 2026

## C0.01 — inventaire et conservation

Point de départ : branche `codex/professional-workbench`, commit `a1143dc`.
L’[inventaire explicite](inventory.json) enregistre les chemins, tailles et empreintes de 214 fichiers modifiés/non suivis (6 788 390 octets). Les [versions des outils](tools.json) sont relevées sur cette machine. Aucun fichier AGENTS.md trouvé dans le dépôt ou ses ancêtres.

Les travaux antérieurs comprennent les prompts SVG pour découpe laser, ponts et exports relus, matériaux 3D, dossier de pliage et banc de section, transfert JSON, icônes et thèmes, tests et preuves historiques. Leur origine est l’arbre de travail existant ; les dates et auteurs déclarés des journaux historiques sont conservés, sans les réattribuer à cette exécution.

Le journal utilisateur `docs/implementation/grok-worklog.jsonl` est conservé octet pour octet : SHA-256 `2f035dc31ed6adf9616090b5a04fa271d01a06eb52db7b256d201ee28a1a53a0`.

Chemins retenus : chaque entrée de l’inventaire, regroupée en sources/tests/fixtures puis documentation/preuves. Les nouveaux fichiers de cette vérification sont ajoutés séparément. Chemins exclus : environnements, node_modules, cibles Rust, caches et sorties de compilation ignorés par Git. Aucun fichier de l’inventaire ne dépasse 5 Mio. Le contrôle ciblé de marqueurs de clés privées et jetons usuels n’a émis aucune alerte ; il ne constitue pas un audit exhaustif de secrets.

Aucune suppression, réinitialisation, modification de solveur ou campagne lourde effectuée. Les modifications déjà présentes dans `tests/test_edge_refinement.py` sont conservées et vérifiées avec le corpus Python. L’inventaire n’est pas une revue exhaustive du code ; les défauts confirmés et suspectés restent traités séparément dans le plan.

Modèle réellement utilisé : `gpt-6.1-sol`, effort `high`. Aucun sous-agent, aucun push.

## C0.02 — vérification

Q0 : tests Python hors marqueurs mesh/docker/campaign, tests Node et build TypeScript/Vite. Les logs sont conservés dans ce dossier. Le build conserve l’avertissement existant sur la taille du chunk 3D. Ces vérifications locales ne prouvent pas le résultat de la CI distante ni les plateformes non testées.

Résultat Q0 courant : **927 passed, 1 skipped, 16 deselected** (51,36 s), **236 tests Node réussis**, build réussi. `git diff --check` des fichiers suivis réussi. Le contrôle indexé des nouveaux fichiers a détecté une ligne vide terminale dans `tokens.css` ; elle a été retirée avant commit (unique modification de la baseline, sans effet CSS). Les empreintes des 214 entrées sont restées identiques pendant les vérifications.

Les journaux bruts historiques sont conservés, y compris les échecs datés du dossier `pro87-grok-tests` et les espaces générés par Vite/pytest. Le contrôle indexé sans les `*.log` passe ; les espaces des logs ne sont pas corrigés pour préserver ces preuves. Sources versionnées dans `9ddc8b8` ; la documentation et les preuves constituent le commit de baseline suivant.

## C0.03 — livraison native

Build et reçu concordants, worker doctor/list_drafts réussis. [Résultats natifs](native-checks.json), [JSON exporté synthétique](native-export.json), [reçu](native-receipt.json) et [build](native-build.log). La recette a réellement utilisé le dialogue Tauri et le sélecteur GTK sous X11 : aperçu, remplacement, fermeture/réouverture, incompatibilité 4 mm et annulation vérifiés. La capture montre l’aperçu partiellement visible dans le dialogue défilable ; elle ne constitue pas un audit exhaustif du responsive. Aucun dossier utilisateur modifié ; projet synthétique temporaire et téléchargements de recette uniquement.

## C0.04 à C0.08 — transport et lisibilité, 7 octobre

- B1 : champs obligatoires explicites, `internal` structuré pour RuntimeError/GEOS/BadZipFile/KeyError/TypeError/StopIteration. Débogage : classe et positions des frames uniquement, sans messages, lignes source ou variables. Les erreurs métier et l’annulation gardent leur code. Le parent Rust traite SIGKILL, pipe manquant, réponse vide et erreur après résultat, sans publier stderr brut. Les tests historiques de débogage sont ajustés à ce contrat de trace ; le message public métier est toujours vérifié.
- B7/B8 : URL `127.0.0.1:5173`, port strict et découverte des `.test.mjs` en concurrence 1. Un corpus temporaire avec échec initial prouve que le fichier suivant s’exécute, que le code final est non nul et que les recettes `.browser.mjs` sont exclues. Le sous-processus de ce test retire `NODE_TEST_CONTEXT` hérité pour lancer un véritable nouveau runner.
- B9 : Ruff 0.16.10 fixé dans l’extra test et les contraintes, commande `bash scripts/lint-python.sh` et job CI dédié. [Inventaire](ruff-inventory.json) : 1 395 constats sur src/tests, principalement les instructions compactées. Le périmètre bloquant porte explicitement sur le worker et ses deux fichiers de tests. Il passe sans désactiver globalement les règles ; les solveurs sont conservés. Installation dans un environnement vide et détection témoin F821 vérifiées. La CI distante n’a pas été exécutée. [Configuration officielle Ruff](https://docs.astral.sh/ruff/configuration/).
- Prettier 3.9.9 fixé en développement, configuration 120 colonnes et commandes format/check sur 15 fichiers. Passage suivant identique octet pour octet. [Équivalence](format-equivalence.json) : AST TypeScript/JSX via Babel, texte React normalisé uniquement pour les éléments intrinsèques/fragments ; PostCSS et AST des sélecteurs, normalisations cosmétiques des décimales et espaces de valeurs. Un test historique de CSS cherchait exactement `.variant-layout{` ; il accepte désormais les espaces du formateur. Commit de formatage `d4c3ecb`, séparé des changements de comportement. [Installation exacte recommandée par Prettier](https://prettier.io/docs/install/).
- Deux problèmes [reproduits sur les fonctions réelles avant extraction](lifecycle-before.json) : écouteur reçu après nettoyage non libéré ; double invoke dont le refus rend busy faux avant la fin du premier. `useWorker`/`workerSession` assurent génération de montage, verrou synchrone, événement unique, annulation et réponses périmées. `useProject` sépare le snapshot de la saisie et conserve les modifications intervenues pendant une réponse lente. La récupération des réglages utilise ce même verrou, en conservant ses erreurs locales. La file de gestes de CorrectionOverlay reste indépendante ; le verrou de concurrence Rust reste la protection globale entre ces deux parcours.

Résultats après correction B1 : **950 tests Python réussis, 1 ignoré, 16 désélectionnés** ; **10 tests Rust réussis**. Après extraction : **252 tests Node réussis**, **13 contrôles React StrictMode réussis** dans T3 et compilation TypeScript/Vite réussie. [Recette des hooks](hooks-browser-checks.json). Aucun solveur modifié ; pas de campagne mécanique. Le nouveau binaire complet sera reconstruit après les extractions et la recette responsive (C0.10/C0.11) ; le reçu C0.03 documente sa version testée antérieure.

Modèle réel pour ces tâches : `gpt-6.1-sol`, effort `high`, y compris les tâches planifiées LM/SM. Aucune commutation de modèle ou revue indépendante simulée.

## C0.09 — extraction des vues

`main.tsx` passe de 2 576 à 25 lignes. `App.tsx` conserve les commandes et le shell ; `views/` contient Library, Geometry (paramètres et inspection), Mechanics, Results (contexte et historique), Variants et l’aperçu commun. Field et les fonctions de présentation sont partagés dans `workbench/`. Les vues ne réimportent ni App ni main ; aucun cycle ajouté. Les enregistrements dynamiques du worker conservent leur type `WorkerData`, tandis que les setters, rappels et contrats de présentation sont explicites.

[Huit comparaisons AST](views-equivalence.json) confirment le contenu et les actions des blocs extraits et des deux vues déjà autonomes. Les assertions TypeScript sans effet runtime sont retirées pour cette comparaison ; les chemins d’imports sont redirigés. 252 tests Node et build TypeScript/Vite réussis. [32 contrôles du véritable App](views-browser-checks.json) vérifient recherche, saisie conservée entre vues, abandon, paramètres mécaniques, résultats/historique, canvas 3D, variantes et retour bibliothèque/projet. Le projet est la démonstration ; aucun solveur ou export natif lancé dans cette recette navigateur.

Écart au séquencement prévu : les blocs de vues ont été déplacés au même point de contrôle, puis comparés séparément par AST et parcourus dans le navigateur. Les captures T3 avant/après ont échoué avec `PreviewAutomationExecutionError`, malgré réinitialisation du preview ; elles ne sont pas prétendues réalisées. La recette native de C0.10/C0.11 complète cette preuve.
