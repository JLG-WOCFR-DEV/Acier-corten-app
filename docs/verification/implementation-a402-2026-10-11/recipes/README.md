# A4.02 — Recettes persistées, aperçus séparés

Cette étape poursuit le [noyau](../README.md) et les [archives, profils et briefs](../producers/README.md). **A4.02 reste en cours** : 28 tâches vérifiées, 24 planifiées. La session humaine U2.06 reste à organiser plus tard, conformément à la réponse de l’utilisateur.

La définition de recette et sa copie précédente sont publiées avec le projet dans une seule intention. Adoption, ajout, duplication, modification, choix du résultat et Annuler/Rétablir utilisent cette publication. Les changements de recette préparée avancent le compteur de dossier sans appliquer de nouvelle géométrie. Les compteurs restent croissants lorsque l’historique est parcouru ; une ancienne liaison de revue n’est pas réinstallée.

L’évaluation écrit uniquement des résultats recalculables dans `evaluations/<empreinte de définition>`. Ouvrir le projet ou afficher une étape ne réécrit pas `recipe.json`, ses copies ou le journal. La lecture vérifie la définition liée, la source et les géométries ; un résultat absent, altéré ou futur reste indisponible. Le bouton **Recalculer l’aperçu** permet de reconstruire ces résultats, notamment après une publication interrompue ou pour une ancienne recette. Les champs calculés d’un ancien fichier ne suffisent pas à déclarer un aperçu courant. Les répertoires d’évaluation restent des artefacts locaux, sans identité ni signature de confiance.

Une recette illisible ou absente conserve ses octets. **Restaurer la copie précédente** est une action explicite : elle valide la copie, refuse une version future et toute modification externe d’un autre fichier suivi, puis publie une nouvelle liaison et avance les deux compteurs. Les octets remplacés restent dans la préparation du journal. Ce chemin répare uniquement le fichier de recette ; il ne répare pas un journal tronqué et ne reprend pas automatiquement une intention ouverte.

L’application du résultat recalcule les panneaux, contrôle leurs empreintes et conserve une définition nommée par son contenu complet. Deux recettes donnant la même géométrie ne partagent plus un nom qui pourrait écraser leur définition historique. Cette action comporte encore plusieurs publications : la déduplication de la commande entière reste à réaliser.

Les commandes `recover_recipe` et `evaluate_recipe` ont leurs schémas Effect, sans retry de mutation ajouté. Le panneau utilise une consigne courte, des icônes et les actions **Annuler**, **Rétablir**, **Appliquer au motif**. La restauration et le recalcul sont désactivés lorsque le projet affiché n’est pas utilisable ou que sa saisie n’est pas enregistrée.

## Preuves

- [Backend complet](python-tests.log) : **1 211 réussis, un ignoré, 12 désélectionnés** (`not docker and not campaign`), sur les sources finales. [Cas ciblés](recipe-tests-final.log) : 71 réussis avant les derniers contrôles de validation, tous repris par le passage complet.
- [Nouveaux cas](../../../../tests/test_journal_recipes.py) : **12**, dont **trois processus temporaires interrompus par SIGKILL**, après intention, définition et projet. Ils couvrent aussi lecture sans publication, compteurs de l’historique, copie explicite, version future, changement externe, cache altéré et chemins liés/interdits.
- [Frontend complet](node-tests.log) : **376 réussis**. **62 opérations** correspondent au dispatcher ; **56** sont exécutées dans le corpus réel hors solveur et décodées sans changement de JSON par Effect.
- [Format](format-check.log), [lint du périmètre CI](lint-check-final.log), [lint des recettes](recipe-lint.log), [compilation native](native-build.log), [reçu](native-receipt.json), [empreintes](implementation-sources.json), [avancement](progress-checks.json).

Le premier [passage ciblé](recipe-tests.log) a repéré une mauvaise clé dans une nouvelle assertion de test ; elle a été remplacée par la révision du projet courant. Les anciens tests de restauration automatique vérifient désormais l’absence de réécriture à l’ouverture, puis la restauration explicite de la véritable copie précédente.

Aucune nouvelle recette visuelle de la fenêtre native, session humaine, revue indépendante ou exécution CI distante n’est revendiquée. Les mesures I3.07 précèdent cette intégration et ne prouvent pas son coût d’affichage ou d’écriture. Le nettoyage des anciens caches et les budgets natifs/JS/GPU restent à mesurer. Identifiants et contextes du transport natif, déduplication des commandes entières, autres producteurs et réparation des journaux restent nécessaires avant vérification d’A4.02. Aucune décision persistée ni autorité d’export n’est créée.
