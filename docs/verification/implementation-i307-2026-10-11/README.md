# I3.07 — Inspecteur intégré et mesures de conversion

L’inspecteur rejoint **Découpe**, depuis la barre d’outils et les paramètres. Source/Masque/Contours, nettoyage en mm², Avant/Après, contrôle de tous les panneaux et application utilisent les mêmes services Effect que dans Motif. Les champs et curseurs partagent les mêmes valeurs, y compris au clavier. Les réglages avancés de contour sont repliés. La taille des poignées suit le mode HDPI.

Quitter conserve la saisie sans publier le candidat. Revenir retrouve les valeurs, puis exige un candidat contrôlé pour le contexte courant. Une saisie incomplète retire l’ancienne image et désactive son curseur ; les mêmes valeurs valides peuvent retrouver le cache. Le cadrage est disponible depuis Découpe et l’inspecteur, après enregistrement ou application des réglages. Il conserve le parcours existant d’application et de contrôle. Un projet à vérifier bloque aussi ces commandes.

La sélection des repères du dessin principal et la liste des observations partagent désormais la même sélection. Les propositions de correction en cours bloquent l’ouverture de l’inspecteur, afin de conserver une comparaison liée à la source enregistrée.

## Recette fonctionnelle

- [Frontend](node-tests.log) : **368 tests réussis**, dont trois nouveaux scénarios avec réponses réelles : contrats complets, trois demandes successives avec réponse ancienne écartée, cadrage et matrice physique modifiée.
- [Navigateur](browser-checks.json) : **16 contrôles**, huit captures. Composants React, hooks de projet/worker et file Effect réels ; transport, disponibilité native, publication, cadrage et préférences simulés. Aucun test de la fenêtre Tauri ni session humaine ici. Le banc initial a été aligné sur `setUnsaved(true)` de l’application ; les vérifications de transition attendent la fin réelle de l’action.
- [Annulation réelle](cancellation-checks.json) : un enfant raster effectivement observé est interrompu par SIGINT du worker. Aucun résultat réussi, enfant récolté, projet inchangé et fichiers temporaires supprimés. [Scénario](run-cancellation.py), [journal](cancellation.log).
- [Qualité du corpus](quality.json) : **14 cas**, sept familles et deux résolutions. Surface comparée au masque indépendant, topologie, échelle uniforme, inverse, intervalles et îlot du panneau central. La vectorisation de l’arbre présente un écart de surface mesuré ; l’enveloppe de test reste celle d’un pixel sur les bords. Aucune conservation parfaite des pixels n’est revendiquée.
- La suite backend de [I3.06](../implementation-i306-2026-10-11/python-tests.log) comptait **1 116 tests réussis**. Les six fichiers backend enregistrés dans ses preuves sont inchangés ; cette livraison ajoute un protocole de benchmark et des contrôles de qualité/annulation, sans modifier les solveurs.
- [Compilation native](native-build.log), [reçu](native-receipt.json), [frontières](boundary-checks.json), [opérations](operation-checks.json), [format](format-check.log), [lint](ci-lint-scope.log). L’avertissement existant du chunk 3D supérieur à 500 Ko reste à traiter dans Q7.

## Mesures

Le [corpus versionné](../../../benchmarks/import-inspector/README.md) et le [protocole](../../../scripts/benchmark_import_inspector.py) distinguent conversion complète et réutilisation de géométrie, avec un worker neuf pour chaque mesure. Le chronométrage va du lancement du processus à sa fin observée : démarrage, conversion ou réutilisation et émission JSON inclus ; lecture/décodage côté client, délai de saisie, cache JavaScript et rendu exclus. Le cache système n’est pas vidé. La mémoire RSS du worker et de ses descendants est échantillonnée à 10 ms, avec possibilité de double comptage des pages partagées.

**280 demandes**, 20 par famille et mode à 2 048 pixels, séquentielles, sans serveur d’aperçu, tests ni build parallèles. Machine : AMD Ryzen 5 3600, 12 processeurs logiques, environ 31 Gio RAM, Linux 7.2.5, Python 3.14.7, VTracer 0.6.15 et Pillow 12.3.0. Le [rapport](measurements/benchmark.json) conserve versions, charge et protocole ; les [observations](measurements/samples.json) et leurs [contrôles](measurement-checks.json) sont disponibles. Les percentiles utilisent le rang supérieur : pour 20 observations, le p95 est la 19e valeur triée. Ce petit corpus synthétique reste une baseline locale, sans intervalle de confiance.

| Famille | Froid p50 / p95 (s) | Réutilisé p50 / p95 (s) | RSS maximum froid / réutilisé (Mio) |
|---|---:|---:|---:|
| Silhouette | 1,418 / 1,466 | 0,656 / 0,674 | 240,8 / 123,9 |
| Arbre | 1,479 / 1,522 | 0,666 / 0,690 | 232,9 / 123,8 |
| Dense | 3,560 / 3,581 | 0,657 / 0,689 | 241,6 / 124,1 |
| Bruit | 1,611 / 1,657 | 0,656 / 0,687 | 233,4 / 124,0 |
| Transparence | 1,431 / 1,462 | 0,656 / 0,680 | 232,3 / 123,9 |
| Portrait | 1,411 / 1,455 | 0,662 / 0,697 | 241,4 / 123,8 |
| Triptyque | 1,434 / 1,462 | 0,657 / 0,679 | 239,8 / 123,9 |

La cible proposée de **p95 < 1,5 s à froid** est dépassée pour **arbre, dense et bruit**. Le maximum observé est 3,619 s ; la réponse la plus volumineuse est de 89 148 octets. La réutilisation à contexte exact existait déjà dans I3.05 : ces mesures caractérisent ce mécanisme et ne prouvent pas une optimisation introduite par I3.07. La qualité numérique passe pour les 14 cas, avec notamment un écart de surface de 1,84 % sur l’arbre à 2 048 pixels (3,58 % à 1 024 pixels), à conserver dans l’évaluation de qualité.

Les [budgets locaux de non-régression](local-regression-budgets.json) fixent une alerte de latence à **p95 mesuré × 1,25**, arrondie à la milliseconde supérieure, et une alerte mémoire à **RSS maximum observé × 1,25**, arrondie au Kio supérieur. Comparer au moins 20 demandes par cas et mode, avec mêmes machine, versions, corpus et protocole ; examiner la charge si une alerte survient. La marge de 25 % est une règle d’ingénierie, pas un intervalle statistique ni un objectif universel. Q7.01 reste planifiée pour les scènes, interactions, mémoire native/JavaScript/GPU et objectifs UX, avec U2.06 différée.

Le [pilote](pilot/benchmark.json) ne possède qu’une observation par cas et mode ; ses champs p50/p95 ne sont pas des estimations utilisables pour les budgets.

## Captures

1. [Outils dans Découpe](01-cutting-tools.jpg).
2. [Dernier masque et réglages](02-latest-mask.jpg).
3. [Candidat courant](03-current-candidate.jpg).
4. [Sélection synchronisée dans le dessin](04-cutting-findings.jpg).
5. [Cadrage depuis Découpe](05-framing-from-cutting.jpg).
6. [Masque après cadrage](06-framed-mask.jpg).
7. [4K à 200 %](07-4k-hdpi-200.jpg).
8. [Fenêtre étroite à 200 %](08-compact-hdpi-200.jpg).

U2.06 reste différée à la demande de l’utilisateur et nécessaire aux jalons. Aucune session humaine, CI distante, revue par un agent indépendant ou approbation de fabrication n’est revendiquée.
