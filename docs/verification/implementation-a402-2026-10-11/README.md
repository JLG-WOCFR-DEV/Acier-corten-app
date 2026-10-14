# A4.02 — Journal et reprises, preuves successives

La [vérification finale du 12 octobre](../implementation-a402-2026-10-12/artifacts/README.md) clôt A4.02 dans son périmètre. Les états ci-dessous conservent les preuves et limites de chaque étape historique. Le registre courant compte 29 tâches vérifiées et 23 planifiées ; prochaine tâche A4.03.

Le noyau de publication est intégré à `projects.save`. **A4.02 reste `planned`** : ce dossier prouve une avancée, pas la livraison complète des mutations ni des revues. Les 28 tâches déjà vérifiées restent acquises ; prochaine tâche A4.02.

Le [module](../../../src/oxypanel/review_journal.py) publie des événements immuables dans `review-journal/events`, avec séquence, hash précédent, identifiant de demande et identité locale non déclarée. Une préparation conserve les fichiers avant/après et un manifeste ; l’intention est enregistrée avant le remplacement du projet, puis un événement de fin confirme les fichiers publiés. Fichiers et répertoires du protocole sont synchronisés ; les essais couvrent des arrêts de processus, sans revendiquer un essai de coupure électrique.

Le projet conserve une liaison vers l’intention et des compteurs distincts de découpe/dossier. Changer géométrie, source ou paramètres avance les deux ; la matière hors densité avance uniquement le dossier. Caméra, thème, taille de lecture et nom n’avancent aucun compteur. La restauration explicite d’une copie du fichier projet crée une nouvelle liaison et avance les deux compteurs ; elle n’installe jamais la liaison ancienne comme autorité.

Au niveau d’une publication `save`, un identifiant identique et un contenu identique ne republient pas le projet. Un contenu distinct, un contexte attendu périmé, une publication encore ouverte ou un fichier altéré sont refusés. Le journal tronqué, lié, futur ou incomplet n’est jamais réparé silencieusement. Supprimer le journal d’un projet déjà lié ne déclenche pas une nouvelle initialisation.

**`resume_pending_project`** peut terminer une intention cohérente avant ou après le remplacement du fichier. La reprise valide les copies préparées et les fichiers courants ; elle n’écrase pas une troisième version. Le noyau dispose aussi d’un abandon explicite, permis uniquement si aucun pointeur n’a été publié. Les copies préparées restent conservées. Le mécanisme accepte une publication groupée de quelques métadonnées JSON, éprouvée avec un profil atelier ; les producteurs existants de ces fichiers ne sont pas encore tous intégrés.

Les [schemas Effect](../../../desktop/src/services/contracts/reviewJournal.ts) décodent la liaison persistée dans les réponses de projet, avec identités, séquences et compteurs bornés. Les nouveaux messages donnent une action courte et conservent les diagnostics dans Détails. Un échec de journal pendant une mutation laisse le projet à vérifier. Aucune revue validée ni autorité d’export n’est créée.

## Vérifications de ce noyau

- [Journal](journal-tests.log) : 26 cas, dont **quatre vrais processus temporaires interrompus par SIGKILL** aux frontières préparation, intention, publication et fin. Reprise explicite, demande identique/distincte, contexte périmé, verrou interprocessus, journal tronqué/modifié/manquant/futur/lié, staging altéré, fichier courant changé, compteurs, déplacement et ancien projet.
- [Intégration ciblée](integration-tests.log) : 104 réussis, deux désélectionnés, avant les trois derniers contrôles de flags. Projet, import conservé, contextes des revues et sauvegarde existante. Les [journaux initiaux](integration-initial.log) montrent deux régressions d’annulation corrigées : `save` conserve maintenant les références aux objets d’historique que les calculs utilisent encore.
- [Backend complet](python-tests.log) : **1 192 réussis, un ignoré, 12 désélectionnés** (`not docker and not campaign`). [Frontend](node-tests.log) : **372 réussis**, dont un nouveau contrôle des métadonnées de journal réelles à travers Effect. [Format](format-check.log), [lint](ci-lint-scope.log), [compilation native](native-build.log) et [reçu](native-receipt.json). Le [premier passage Python](python-tests-initial.log) a repéré une fixture héritée qui supprimait la provenance d’un projet moderne sans retirer sa liaison et ses fichiers de journal ; elle représente désormais explicitement l’ancien format.
- [Frontières](boundary-checks.json), [opérations](operation-checks.json), [empreintes](implementation-sources.json), [état d’avancement](progress-checks.json).

## Travail restant pour vérifier A4.02

1. Transmettre l’identifiant du transport natif et les contextes attendus du frontend ; dédupliquer la **commande entière**, notamment celles qui font plusieurs publications. Le noyau actuel déduplique une publication `save`, pas encore une action globale.
2. Intégrer les profils, briefs, recettes et autres mutations persistées pertinentes, avec validations de domaine et réponses qui actualisent correctement le projet affiché. Les producteurs de sidecars ne doivent pas être considérés comme intégrés simplement parce que le noyau sait les publier.
3. Révoquer les anciens accords lors de la restauration d’une **archive** et de toute reprise/restauration d’historique. La copie du fichier projet est couverte ; la restauration ZIP actuelle conserve encore les octets d’origine.
4. Définir et exposer la reprise explicite des journaux endommagés, sans effacer leur copie ni réactiver une ancienne décision ; recetter les interactions entre journal interrompu et copies héritées.
5. Tester ces chemins au vrai worker JSON, avec commandes répétées, réponse perdue, undo/redo et restauration. Décisions et interface de revue restent ensuite A4.03–A4.07.

Aucune recette native de fenêtre ni session humaine n’est revendiquée. U2.06 reste différée et requise par les jalons. Les mesures I3.07 précèdent ce journal ; elles restent une baseline datée et ne prouvent pas l’absence de coût supplémentaire du nouveau protocole. Aucun solveur, fournisseur d’images, envoi externe ou accord atelier n’est lancé.

## Étape suivante réalisée : producteurs

Les [archives, profils et briefs](producers/README.md) sont raccordés au journal et recettés : restauration avec nouvelle liaison, conservation des octets remplacés, profil et projet publiés ensemble, saisie locale conservée lors du rafraîchissement et brief initial contrôlé. Cette étape compte 1 199 tests backend et 376 frontend. Les limites du noyau ci-dessus décrivent son premier état ; les archives courantes/héritées, le profil et le brief sont désormais intégrés. Archives en attente, recettes, requêtes natives/contextes et réparation du journal restent à terminer avant vérification d’A4.02.

## Étape suivante réalisée : recettes

Les [recettes](recipes/README.md) publient maintenant définition, copie précédente et projet ensemble. Les aperçus restent recalculables et séparés ; ouvrir une recette ne la restaure plus implicitement. Restauration explicite et Annuler/Rétablir conservent les révocations. Cette étape compte 1 211 tests backend et 376 frontend, dont trois nouveaux SIGKILL. Les travaux restants ci-dessus décrivent des états historiques : archives courantes/héritées, profils, briefs et définitions de recettes sont intégrés. Commandes entières, identifiants/contextes natifs, autres producteurs, archives en attente et réparation du journal restent à terminer. A4.02 demeure en cours.

## Étape suivante réalisée : transport et contexte

Le [transport](transport/README.md) relie maintenant chaque publication à l’identifiant natif et contrôle le contexte du projet affiché avant 26 mutations, y compris les sauvegardes de récupération en arrière-plan. Le verrou est conservé pendant la demande. 1 239 tests backend, 378 frontend et 21 Rust passent, avec vrai échange Rust/Python et intégration Effect. La commande entière n’est pas encore rejouable : déduplication globale, autres producteurs et réparation restent à terminer. A4.02 demeure en cours.

## Étape suivante réalisée : commandes de projets existants

Les [reçus de commande](commands/README.md) couvrent les 26 mutations natives d’un projet existant. Une demande terminée répétée restitue le résultat sans nouveau travail de domaine ; une interruption exige finalisation du résultat préparé ou arrêt explicite conservant les fichiers et révoquant les deux contextes. 1 255 tests backend, 379 frontend et 21 Rust passent. Les limites précédentes sont historiques : ces commandes existantes sont désormais dédupliquées, tandis que créations/restaurations de projets, autres producteurs et réparation des préparations/journaux détachés restent à terminer. A4.02 demeure en cours.
