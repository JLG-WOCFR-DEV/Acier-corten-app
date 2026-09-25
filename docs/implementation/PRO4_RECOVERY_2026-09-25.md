# PRO-4.1 — Copie automatique des réglages en cours

État : stockage, protocole et interface implémentés ; tests et recette navigateur effectués. La recette graphique native et la distribution actualisée restent à exécuter.

## Comportement

Une modification des dimensions, du matériau, des appuis, des charges ou des réglages raster produit une copie de saisie distincte du projet enregistré. Les champs numériques vides sont conservés comme `null`, puis proposés à la correction : ils ne sont pas assimilés à zéro et ne deviennent pas un cas mécanique valide.

L’interface conserve d’abord la copie dans son stockage local. Dans l’application native, après 700 ms sans nouvelle modification et lorsque le worker est disponible, elle écrit aussi une copie dans `editing-drafts/<session>.json`, à l’intérieur du projet. Le message distingue la copie locale et l’écriture du fichier. Une erreur de stockage reste visible et permet de réessayer ; aucun échec n’est présenté comme une sauvegarde réussie.

À la réouverture, « Restaurer les réglages » remet la saisie dans les formulaires et marque l’état comme non enregistré. L’utilisateur doit toujours enregistrer explicitement, puis analyser ou calculer. Les révisions et résultats conservés ne sont ni écrasés ni réattribués à la saisie récupérée.

Chaque copie contient une identité de session, une séquence et une empreinte de la configuration de départ, de la source et de la révision. Une requête ancienne ne remplace pas une saisie plus récente ; deux sessions ont des fichiers distincts. La restauration ouvre une nouvelle session de saisie. Une copie dont la base a changé reste consultable, avec conflit explicite et sans restauration automatique.

Les écritures utilisent le verrou de projet et le remplacement atomique déjà employés dans le moteur. Une interruption laisse l’ancienne copie complète. Les fichiers de format futur ou illisibles sont signalés et conservés. « Écarter cette copie » ferme la session de récupération ; le fichier est marqué, pas supprimé. « Abandonner » dans le formulaire revient aux réglages enregistrés ; la copie de récupération reste disponible tant qu’elle n’est pas écartée. Une copie égale aux réglages finalement enregistrés n’est plus proposée.

Le stockage local évite de dépendre d’un worker occupé. Il ne remplace pas une sauvegarde externe du projet ; son effacement peut supprimer une saisie qui n’avait pas encore atteint le fichier. Une copie antérieure non traitée n’est pas écrasée silencieusement par une nouvelle session. Le message indique de la restaurer ou de l’écarter.

## Vérification

- **27 tests Python réussis, 2 Docker désélectionnés** : écritures et réouvertures, champs incomplets, projet enregistré inchangé, séquences tardives, sessions indépendantes, conflits de base, résolution après enregistrement, fermeture d’une session, interruption atomique, format futur, types refusés et redémarrage réel du processus worker.
- **62 tests frontend réussis** : copie JSON des champs vides, structure/version refusées, projets distincts et densité normalisée selon la règle de l’enregistrement explicite.
- Build et `git diff --check` réussis. L’avertissement existant sur la taille du chunk Three.js reste présent.
- Navigateur : épaisseur changée de 1 à 2,5 mm sans enregistrement ; rechargement complet ; réouverture de la démonstration ; proposition de récupération ; restauration à 2,5 mm. Le calcul conservé indique toujours **1 mm**, sa masse d’origine **0,0785 kg** et **Ancienne configuration**.

[Capture après récupération](../product/recovery-2026-09-25/01-recovered-old-result.png) · [Relevé JSON](PRO4_RECOVERY_2026-09-25.json).

Aucun calcul solveur n’a été lancé. Le projet de démonstration reste une consultation navigateur ; sa copie locale ne modifie aucun dossier réel. Les tests worker couvrent le fichier durable, mais ne remplacent pas le parcours Tauri installé. Le binaire et le préfixe de PRO-5.1 précèdent cette fonctionnalité : ils doivent être reconstruits/réinstallés avant recette native, conformément au contrôle de concordance ajouté précédemment.

IA prévue : Sol high pour les règles de concurrence, de récupération et d’invalidation ; Sol medium pour les composants après fixation du contrat. Aucune escalade Astra. Les valeurs réelles de modèle, effort et consommation non observables restent nulles dans le journal.
