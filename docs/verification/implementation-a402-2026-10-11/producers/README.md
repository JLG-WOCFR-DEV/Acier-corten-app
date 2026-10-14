# A4.02 — Archives, profil atelier et brief

Cette étape poursuit le [noyau du journal](../README.md). **A4.02 reste en cours**, avec 28 tâches vérifiées et 24 planifiées. Les commandes entières, identifiants natifs/contextes du frontend, recettes et réparation des journaux restent à intégrer.

## Archives

La restauration vérifie l’archive, extrait ses fichiers dans un dossier temporaire, puis conserve les octets de `project.json`, `project.previous.json` et le manifeste dans un dossier `.restore-…`. Les sources, géométries, calculs, notes et événements historiques restent présents. Avant de publier le dossier restauré, une nouvelle publication du projet avance les deux compteurs de révocation. La réponse indique **`revalidation_required`** : l’intégrité ZIP ne devient jamais un accord de fabrication.

Les tests montrent que le contenu du contexte de découpe peut rester strictement identique alors que les compteurs sont nouveaux. La restauration répétée conserve les copies précédentes. Une archive héritée reçoit sa première liaison. Une archive avec intention en attente est conservée dans sa préparation et refusée à la publication ; sa reprise explicite reste dans le travail de réparation à terminer, sans appliquer automatiquement des fichiers préparés.

## Profil et brief

`workshop_profile.save` valide le profil et conserve l’historique, puis publie profil et projet dans une seule intention. Seul le compteur de dossier avance. Deux processus temporaires interrompus par SIGKILL, après le profil puis après le projet, montrent une intention encore ouverte ; la reprise termine une unique modification du dossier. Une sauvegarde inchangée ne publie aucun événement supplémentaire.

Le vrai worker renvoie le profil et un snapshot courant, décodé par Effect. Le rafraîchissement de métadonnées conserve les dimensions non enregistrées, y compris les edits effectués pendant la demande. Il conserve la copie locale si la géométrie ou le projet a changé, sans la rattacher automatiquement à ces nouvelles données. Si ce rafraîchissement n’est pas possible, le profil reste enregistré et la copie éditée reste conservée, avec projet à vérifier. Aucun affichage « confirmé » n’est déduit d’un profil provisoire.

Le brief ChatGPT initial est aussi publié avec sa liaison au projet avant l’analyse. Ses octets sont ensuite vérifiés par le registre lors des écritures suivantes ; une modification externe n’est pas acceptée comme un nouveau brief courant.

## Preuves

- [Nouveaux producteurs](producer-tests.log) : **7 cas**, dont deux vrais SIGKILL de processus temporaires ; archive normale/héritée/répétée/en attente, conservation des fichiers et réponse du dispatcher.
- [Intégration](integration-tests.log) : **106 réussis** ; [contrôle final des archives](archive-final-guards.log) : **19 réussis**, après ajout de la dernière vérification d’empreinte de l’archive avant publication et conservation du code d’erreur de reprise.
- [Backend complet](python-tests.log) : **1 199 réussis, un ignoré, 12 désélectionnés** (`not docker and not campaign`). Les [premiers contrôles](producer-tests-initial.log) demandaient encore des octets de projet inchangés lors d’un profil ; ils vérifient maintenant les paramètres/mécanique conservés et le nouveau compteur de dossier. L’interruption est injectée à la frontière du journal désormais utilisée.
- [Frontend complet](node-tests.log) : **376 réussis**. Trois nouveaux cas de session préservent copie éditée, sélection et métadonnées ; un nouveau cas Effect vérifie restauration/profil et refuse données absentes ou approbation inventée. [Contrats ciblés](effect-tests.log), [session ciblée](session-tests.log).
- [Format](format-check.log), [lint](ci-lint-scope.log), [compilation native](native-build.log), [reçu](native-receipt.json), [frontières](boundary-checks.json), [opérations](operation-checks.json), [empreintes](implementation-sources.json), [avancement](progress-checks.json).

Le rafraîchissement de l’interface est éprouvé par le réducteur de session et les contrats réels ; aucune nouvelle recette visuelle de la fenêtre native ou session humaine n’est revendiquée. Les essais ne créent aucune décision de revue. Aucune campagne mécanique ni service externe n’est lancé. Les chiffres de conversion I3.07 restent une baseline antérieure au journal.
