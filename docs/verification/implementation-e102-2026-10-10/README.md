# E1.02 — contrats Schema, 10 octobre 2026

Les 56 opérations du dispatcher ont un schéma de requête et un schéma de réponse attendu. Le service Effect les décode avant IPC et avant remise à React. Les événements de progression ont aussi un schéma. Les versions, unités, états d’exécution, statuts géométriques, configurations et résultats exposés sont contrôlés ; les champs JSON historiques supplémentaires restent conservés aux frontières documentées.

Une configuration applicable et une copie de saisie sont deux contrats distincts. Une épaisseur vide peut être sauvegardée pour reprise, mais ne peut pas devenir un réglage applicable. Les valeurs historiques omises que Python accepte avec ses valeurs par défaut sont vérifiées sans réécrire leur représentation JSON, utilisée dans les empreintes persistées. Un marqueur de recette future ou de lot illisible reste un marqueur d’indisponibilité.

## Preuves

- [267 tests frontend](node-tests.log), dont six tests de contrats et sept de cycle de vie Effect. Champs absents, unités incompatibles, version/statut futur, NaN, index de maillage hors limites et fausse qualification refusés. Une requête invalide n’atteint pas le pilote.
- [Corpus réel](corpus-summary.json) : 56 appels, 50 opérations différentes du dispatcher Python, avec projets temporaires et exports/reprises/corrections réels. Le test vérifie l’égalité exacte du JSON avant/après décodage. Le [générateur](../../../desktop/scripts/worker-contract-corpus.py) supprime uniquement ses dossiers temporaires.
- Les résultats et vues numériques existants de `desktop/public/preview-project.json` et `preview-variants.json` passent les nouveaux contrats. Les réponses de comparaison et d’export de comparaison ont en plus des fixtures de présentation explicitement déclarées ; elles ne prouvent pas une nouvelle exécution ou un nouvel export réel.
- [14 contrôles React StrictMode](browser-checks.json) : abonnements, saisie pendant une réponse, réponse tardive, double lancement et fermeture. Aucune erreur de page.
- [Worker réel via Effect](real-worker.json) : lectures directes et décodées égales, progression reçue et abonnement libéré.
- [Build natif](native-build.log), avec installation npm propre, TypeScript/Vite et Tauri custom-protocol. [Reçu](native-receipt.json) vérifié contre les sources de cette livraison.
- [Ouverture native](native-checks.json), [journal](native.log) et [capture directe de la fenêtre X11](native-project.png) : dimensions 200 × 300 × 3 mm, diagnostic, bibliothèque locale, projet et vue 3D passés par les contrats du service Effect. La fenêtre de test a ensuite été fermée.
- [Poids du bundle](bundle-metrics.json) : les schémas ajoutent du code. Aucun gain de taille ou de latence n’est revendiqué.

## Limites et suite

Aucun solveur n’est lancé. Les opérations de lancement/calcul/reprise numériques ne sont pas déclarées exécutées par ce corpus. Cette livraison contrôle les contrats de la frontière `useWorker` ; la coordination des événements par identifiant et des aperçus, les autres accès `invoke`, dialogues, `fetch` et stockage restent E1.03–E1.06. Les vues conservent temporairement leur type historique `WorkerData` ; elles reçoivent ici des réponses décodées.

Le moteur Python, ses solveurs et ses formats persistés ne sont pas modifiés. Les suites Python/Rust datées précédentes ne sont pas présentées comme relancées. La [roadmap](../../product/ROADMAP_IA_EFFORT_2026-10-10.md) compte désormais 10 tâches vérifiées sur 51. Aucune revue indépendante par agent n’a été effectuée.

## Reproduire

```sh
npm --prefix desktop test
node desktop/scripts/verify-effect-worker.mjs
bash scripts/build-desktop.sh
ACIER_PLAYWRIGHT_MODULE=/chemin/vers/playwright node docs/verification/implementation-e102-2026-10-10/run-browser.cjs
```

Le contrôle navigateur nécessite le serveur Vite local sur `127.0.0.1:5173`. Pour la recette native de référence : `GDK_BACKEND=x11 GDK_SCALE=1 NO_AT_BRIDGE=0 bash scripts/start-desktop.sh --project /tmp/acier-r0-native/project`. La capture utilise l’identifiant observé de cette fenêtre avec ImageMagick `import -window`, pour exclure les autres fenêtres et surfaces du bureau.
