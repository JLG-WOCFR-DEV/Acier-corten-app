# PRO-3.4 — Lecture des états numériques

État : présentation implémentée, tests et recette navigateur effectués ; recette native restante.

## Problème et changement

Le mot « satisfaisant » pouvait être lu comme une conclusion globale alors que, pour un calcul isolé, il décrit les contrôles élémentaires. L’inspecteur expose désormais séparément l’exécution, l’équilibre global, la convergence du maillage, les hypothèses du modèle et la qualification physique. Le comparateur précise également la portée de son statut avant toute ouverture des vues A/B.

Un calcul isolé affiche toujours « Non étudiée · calcul isolé » pour la convergence, même si ses réactions équilibrent les charges. Une étude affiche « Critères de déplacement satisfaits » seulement si les preuves présentes concordent : niveaux terminés en nombre suffisant, dernière comparaison correspondant aux deux derniers niveaux, variations finies dans les tolérances enregistrées, verdict numérique satisfaisant et équilibre global satisfait.

Une donnée absente ne devient pas un zéro. Une preuve incomplète ou contradictoire ne donne pas de conclusion favorable. Les résultats illisibles, refusés ou inachevés ne reprennent pas leurs anciens bilans. Aucune tolérance scientifique n’a été modifiée : la présentation utilise les valeurs enregistrées.

Les alertes restent visibles pour le calcul isolé, le manque de convergence, l’équilibre insuffisant, la vérification numérique insuffisante, les données matière manquantes et le dépassement des hypothèses. Une limite élastique atteinte est distinguée d’un pli permanent calculé. Le détail repliable montre les écarts de forces/moments, tolérances et, pour une étude, variations de déplacement maximal et de champ.

La convergence des déplacements ne démontre pas celle des maxima de contraintes. La qualification physique demeure « Non évaluée » : ce changement d’interface ne qualifie ni la matière, ni le cadre, ni les fixations.

## Preuves

- **57 tests frontend réussis**, dont six nouveaux cas sur les états et preuves. Ils couvrent calcul isolé, étude convergée, niveaux manquants/inachevés, tolérances absentes, mauvais indices de niveaux, valeurs non finies, équilibre contradictoire, résultats refusés et indépendance des avertissements physiques.
- Build réussi ; avertissement existant de taille du chunk Three.js conservé.
- Relecture avec vérification des manifestes des quatre études `mechanical-reference-final` : bandes et plaques carrées, Code_Aster et CalculiX. Les verdicts affichés correspondent à leurs critères de déplacement satisfaits, sur trois ou quatre niveaux.
- Relecture de `grok-suite/G2-20260923/if17-2/aster` : exécution terminée, état numérique non convergé, affichage « Non convergée ».
- Recette navigateur du calcul conservé `calculation-f622eb0a8ec3` : équilibre satisfait, convergence non étudiée, limite élastique atteinte et qualification non évaluée coexistent. Les écarts enregistrés sont affichés avec leur tolérance de 1 %.

Relevé détaillé : [JSON de vérification](PRO3_VERDICT_2026-09-25.json). Captures : [alertes visibles](../product/verdict-2026-09-25/01-alerts.png), [preuves enregistrées](../product/verdict-2026-09-25/02-recorded-checks.png).

Aucun solveur relancé. Les études réelles ont été relues, pas recalculées. La recette visuelle native et l’examen visuel des cas interrompus restent ouverts ; leurs règles d’affichage sont couvertes par les tests.

## IA et effort

Sol high prévu pour les règles reliant états et preuves ; Sol medium pour les composants et la recette. Aucune escalade Astra. Modèle, effort et consommation réels non observables laissés nuls dans le journal. La tranche précédente constituait un progrès vérifié ; cette tranche ajoute le verdict séparé sans déclarer le lot PRO-3 entièrement livré.
