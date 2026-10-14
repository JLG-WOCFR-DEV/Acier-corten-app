# E1.06 — Frontières Effect vérifiables

Livraison du 10 octobre 2026. Le build appelle maintenant deux contrôles : analyse du code TypeScript et comparaison du dispatcher Python avec les contrats de requête et de réponse. Le workflow CI installe le vrai worker, lance ces contrôles et conserve la preuve d’intégration Effect. Les commandes passent localement ; le workflow distant n’a pas été exécuté.

L’analyse refuse les SDK natifs hors des deux adaptateurs autorisés, les accès système hors de leur service, les imports dynamiques indéterminés, les services avec `any`, les réponses `invoke` affirmées sans décodage et une désactivation du typage strict. Les tests couvrent les alias, propriétés calculées, réexports, lectures de fichiers, téléchargements et code témoin interdit. Le contrôle lit l’arbre TypeScript réel ; les commentaires et fonctions locales ne sont pas confondus avec des accès système.

Le dispatcher Python est lu par AST, sans import ni exécution. Une opération littérale sans contrat ou un routage dynamique non inventoriable fait échouer le contrôle. Les tests de contrats utilisent désormais cet inventaire courant au lieu d’un fichier historique.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Frontières de production | 128 sources acceptées | [Inventaire](boundary-checks.json) |
| Couverture du worker | 56 opérations, aucun contrat manquant | [Comparaison](operation-checks.json) |
| Suite frontend | 314 tests, dont 8 tests de garde | [Journal](node-tests.log) |
| Worker réel | 3 lectures directes et 3 via Effect, mêmes données, abonnement libéré | [Résultat](real-worker.json) |
| React StrictMode et remontages | 41 contrôles, 8 remontages, zéro abonnement restant | [Résultat](cleanup-browser-checks.json), [recette](run-cleanup.cjs) |
| Tauri et worker Python réels | 11 contrôles, dernier aperçu peint et abandon sans révision | [Résultat](native-checks.json), [recette](run-native.py) |
| Transport Rust | 19 tests | [Journal](rust-tests.log) |
| Installation propre et build natif | Réussite | [Journal](native-build.log), [reçu](native-receipt.json) |

Le reçu natif lie les sources d’interface au binaire. Les scripts de garde et le workflow ont leurs [empreintes séparées](policy-sources.json). Le [bundle](bundle-metrics.json) et les temps de lancement du worker sont des mesures descriptives, sans annonce de gain.

Les remontages React utilisent un pilote natif retardé et injectable ; la recette native séparée utilise réellement Tauri et Python. Aucun solveur ni fournisseur payant n’a été lancé. Les contrôles statiques préviennent les contournements directs et aliasés testés ; ils ne constituent pas une frontière de sécurité contre toute forme de réflexion. Aucune revue indépendante par agent n’est déclarée. Le parcours simplifié reste le travail suivant, U2.
