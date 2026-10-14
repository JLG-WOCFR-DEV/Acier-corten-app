# D5.04 — Préparation, publication et reprise des exports

Les préparations sont persistées dans le projet et liées au gel, aux accords, aux décisions, aux compteurs du journal et au profil atelier. Le ZIP est vérifié et synchronisé avant d’être prêt. Sa publication vers un nouveau fichier est exclusive et laisse une preuve temporaire locale tant que son enregistrement n’est pas confirmé. Les [contrats](../../implementation/WORKSHOP_EXPORTS_2026-10-13.md) détaillent les étapes et les limites.

La reprise explicite peut terminer une copie déjà préparée, sans reconstruire le ZIP, ni relancer un solveur. Elle vérifie la liaison des fichiers, leurs empreintes et l’identité de la publication. Un fichier créé par une autre action n’est pas adopté, même avec les mêmes octets. Une interruption sans preuve suffisante reste conservée et ne devient pas un dossier courant. L’annulation conserve les fichiers ; un dossier déjà publié n’est pas annulé rétroactivement.

Les cinq opérations passent par Effect et le contrôle des publications natives. La reprise de commande existante peut terminer le domaine depuis ses copies, même sans résultat natif enregistré avant l’arrêt. Les snapshots recoupent leur projection et leurs références. Les anciens projets sans exports conservent leur snapshot et ne chargent pas le moteur PDF à l’ouverture.

## Vérifications réalisées

Les [quatre premiers cas natifs](native-preparation-first.log) passent, avec répétition des reçus et reprise après SIGKILL depuis les octets existants. Le [passage élargi initial](export-tests.log) compte 13 réussites et une attente de test incorrecte : la source remplacée est refusée par le chargeur du projet avant que l’inspection puisse renvoyer une projection. Le cas vérifie désormais ce refus et la projection non courante depuis le dernier snapshot validé.

Les [cas supplémentaires initiaux](extra-tests.log) confirment source remplacée et deux publications simultanées ; l’attente de clé de la sauvegarde utilisait `file` au lieu de `archive`. Le [cas de restauration corrigé](backup-final.log) passe : ZIP conservé, accord courant non réactivé. Les [deux frontières du journal](journal-boundary-final.log) passent : l’écriture préparée est résolue avant l’abandon de la commande, sans publication de destination.

Les [17 contrats finaux](contracts-all-operations.log) passent : **93 opérations typées, 87 exécutées par le vrai dispatcher**. [TypeScript](typescript-final.log), [lint](lint-final.log), [format](format-check-final.log) et [services](services-final.log) passent. La [fixture](dispatcher-fixture.json) crée un projet temporaire et des décisions API déclarées, sans accord humain ni dialogue natif de téléchargement.

## Suites complètes et construction

- [Python complet](python-tests.log) : **1 651 réussis**, un ignoré et 12 désélectionnés (`not docker and not campaign`), code de sortie 0. Les [18 cas export extraits de ce passage](targeted-results.json) couvrent reçus répétés, préparation et publication après SIGKILL, résultat de reprise lui-même interrompu, journal partiellement publié, quantité changée, source remplacée, destination existante/lien/race de contenu identique, annulation, ZIP endommagé, deux écrivains simultanés et sauvegarde/restauration.
- [Frontend complet](node-tests.log) : **418 réussis**, code de sortie 0. Les nouvelles projections et références passent les contrats Effect ; états futurs, étape contradictoire, projection fictive et empreinte de demande manquante sont refusés.
- [Transport Rust/Python](native-tests.log) : **21 réussis**, code de sortie 0. Le vrai protocole prépare le paquet, le publie et répète son reçu sans nouvelle copie, dans une copie temporaire. Aucune décision humaine ni dialogue UI natif n’est revendiqué.
- [Construction finale](native-build.log) et [reçu vérifié](native-receipt.json) : **245 entrées natives**, SHA-256 du binaire `dd9b0b37f53194d6b0794a4b53be7f9216d029e20706361c88de6c94a1791a18`. Les empreintes du frontend compilé ont aussi été comparées. Les [170 empreintes finales](implementation-sources.json) restent conformes aux sources testées. Les [processus dédiés](suite-runners.json) ont tous terminé avant la construction ; aucun changement de source ni test n’a chevauché celle-ci. L’avertissement de taille du rendu 3D reste suivi dans Q7.

Les [contrôles finaux](final-checks.json) consignent les résultats et les portes restantes. Les copies des scénarios sont uniquement des fixtures API temporaires ; leurs accords ne prouvent pas une session humaine ni une autorisation de fabrication.

**D5.04 reste `planned` / `in_progress`** pour la recette native des portes précédentes et du parcours de reprise. Le parcours court de téléchargement/transmission relève de D5.05 ; aucun envoi n’est déduit. U2.06 reste à organiser plus tard et reste requise pour les jalons. Les 29 tâches vérifiées / 23 planifiées et les affectations IA/efforts sont conservées.
