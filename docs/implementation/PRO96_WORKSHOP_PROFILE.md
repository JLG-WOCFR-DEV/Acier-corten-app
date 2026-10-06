# PRO96 — profil atelier sourcé, enregistré et exporté

27 septembre 2026. PRO-4.5 : contrat, formulaire et transport des données présents. Les règles d’un atelier réel restent à obtenir.

## Parcours utilisateur

La commande **Profil atelier** de l’en-tête ouvre un formulaire par projet. Dix rubriques couvrent la nuance, les épaisseurs disponibles, le DXF, les ponts, les évidements, les bordures, les tolérances, la finition, la manutention/pose et les quantités finales.

Chaque règle contient une valeur avec son domaine et ses unités, une source identifiée, une date, un statut provisoire ou une confirmation déclarée, et le nom de la personne confirmant. Une confirmation exige tous ces champs ainsi que le nom de l’atelier. Modifier une valeur ou sa provenance remet sa confirmation en provisoire ; changer d’atelier remet toutes les règles en provisoire. Aucune règle réelle ni valeur métier par défaut n’est inventée.

La saisie non appliquée possède une copie locale récupérable après fermeture. Un conflit avec une autre fenêtre ou une version enregistrée différente est signalé ; aucune restauration implicite. La copie illisible reste conservée et consultable. **Cette copie locale n’est pas incluse dans le ZIP avant enregistrement.** Une panne d’enregistrement conserve les champs. Le focus revient au nom après restauration ou sauvegarde, et à la commande d’ouverture après fermeture.

![Formulaire sur fenêtre étroite](../verification/pro96-workshop/form-320.png)

## Données et garanties

- Fichier de projet `workshop-profile.json`, schéma 2, identité `WorkshopProfile`, révision explicite. Enregistrement atomique sous le verrou du projet ; comparaison de l’empreinte précédente contre les écritures périmées.
- Valeurs bornées, date ISO stricte, structure et rubriques contrôlées ; taille maximale 64 Kio. Fichier futur, illisible ou lien symbolique refusé et conservé.
- État précédent conservé dans `workshop-history/` avant publication du suivant. Une interruption peut laisser une entrée historique supplémentaire ; elle ne remplace pas le profil courant par un fichier partiel.
- Profil et historique voyagent dans les sauvegardes/restaurations et copies de projets via l’inventaire existant. Le projet mécanique, ses réglages et ses calculs ne sont pas modifiés.
- Export de revue au schéma 2, profil lié par empreinte, tableau lisible dans le HTML. Les revues historiques au schéma 1 restent acceptées selon leur ancien contrat provisoire. Les mentions de confirmation du nouveau format sont vérifiées contre le contenu du profil ; elles ne deviennent jamais une qualification physique.

Les valeurs sont **consignées pour revue**. Elles ne pilotent pas automatiquement les seuils géométriques, la matière des solveurs ou les quantités du tableau des pièces. Leur concordance doit être examinée avant fabrication. Ce lot n’ajoute ni règle Oxymax, ni signature, ni certificat matière, ni accord de fabrication. Un lien/source saisi reste du texte ; aucun document externe n’est téléchargé automatiquement.

## Validation

**48 tests Python ciblés réussis, 2 Docker désélectionnés ; 85 tests frontend réussis ; construction TypeScript/Vite/Tauri réussie.** Cas nouveaux : provenance incomplète, date impossible, gros payload, modification concurrente, schéma futur et fichier illisible, interruption avant publication, historique, sauvegarde/restauration, export lié au profil, HTML échappé et lecture des anciennes revues. L’avertissement existant de taille du module 3D reste inchangé.

Recette navigateur avec le composant réel et un worker **simulé explicitement** : saisie, confirmation, invalidation après modification, fermeture/récupération, échec puis reprise, sauvegarde et focus. Pas de débordement horizontal à 320 px (dialogue : 271 px client et contenu). En-tête de l’application consulté à 1024 px : toutes les commandes restent dans la fenêtre. Cette recette ne remplace pas les clics dans Tauri.

Version Linux installée : **`release-04b24efc20e04cb8`**, précédente `release-ad442a4f09f94a6b`. **87 fichiers worker** concordants et reçu frontend/binaire vérifié. Une copie du projet réel a reçu une seule règle entièrement fictive via le protocole du worker installé ; chargement dans un nouveau processus, sauvegarde ZIP, restauration, export et relecture après déplacement réussis. Le profil est resté provisoire (1/10 confirmations déclarées), la qualification `not_evaluated`. Les **81 fichiers du projet original et 80 fichiers préexistants de la copie sont inchangés**. Aucun solveur lancé.

Le rapport autonome a été inspecté dans le navigateur : valeurs, source/date/personne et statuts présents. [Capture du rapport](../verification/pro96-workshop/report-workshop.png). Le paquet local est dans `artifacts/pro96-workshop/moved-review` ; il ne contient que des déclarations atelier fictives. [Preuves](../verification/pro96-workshop/manifest.json), [protocole installé](../verification/pro96-workshop/verify_installed.py), [résultat](../verification/pro96-workshop/installation.json).

## Suite

Obtenir les règles réelles avec leurs sources et les saisir avec l’atelier. Recetter l’ouverture et l’enregistrement depuis Tauri, ainsi que l’accessibilité réelle. La confirmation déclarée n’établit pas la résistance du montage. Les autres chantiers restent ceux de [l’état de livraison](../archive/ETAT_LIVRAISON.md), notamment convergence du pli permanent et SSH réel. Mac exclu. Modèle effectif et tokens non mesurés ; aucune exécution Grok ni escalade Astra revendiquée.
