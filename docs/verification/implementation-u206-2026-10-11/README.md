# U2.06 — Recette préparée, session utilisateur restante

État au 11 octobre 2026 : **partiellement réalisée, tâche encore `planned`**. La recette visuelle porte sur l’application réelle en lecture seule dans le navigateur intégré Codex. La recette du moteur utilise le vrai worker Python et ses fichiers temporaires. Aucun essai humain ni parcours des dialogues natifs n’a été réalisé dans cette livraison.

Le bandeau des paramètres de Motif affichait des unités mécaniques inutiles. Il affiche maintenant seulement **mm**. Les unités de Mécanique restent dans Avancé. Cette correction est capturée sur les sources courantes après compilation ; elle ne change aucune transformation physique.

## Parcours observé

| Étape | État et observation | Capture fraîche |
|---|---|---|
| 1. Bibliothèque | Lisible : trois entrées distinctes, dimensions et masse visibles. Import indisponible avec raison dans le navigateur. | [Bibliothèque](01-bibliotheque.jpg) |
| 2. Recherche et aperçu | Lisible : Ramures trouvé, aperçu et dimensions accessibles ; création native non évaluée. | [Aperçu](02-apercu-motif.jpg) |
| 3. Motif | Navigation claire ; les dimensions passent dans un tiroir dans cette fenêtre. | [Motif](03-motif-demo.jpg) |
| 3b. Paramètres | Défaut confirmé puis corrigé : unités mécaniques superflues dans Motif. | [Avant](03b-parametres.jpg), [après reconstruction](08-parametres-build-courant.jpg) |
| 4. Découpe | À compléter : démonstration sans défaut, aucun pont appliqué par cette interface. | [Découpe](04-decoupe-demo.jpg) |
| 5. Dossier atelier | Lisible en lecture seule ; export et accès au fichier via dialogues natifs non évalués. | [Dossier](05-dossier-demo.jpg) |
| 6. HDPI 200 % | Lisible : texte agrandi et colonnes empilées, défilement nécessaire. Réglage remis à 100 % après capture. | [HDPI](06-dossier-hdpi.jpg) |
| 7. Correction de contexte | Confirmée : mm dans Motif ; unités mécaniques présentes dans Avancé. | [Motif courant](08-parametres-build-courant.jpg), [Mécanique](09-unites-mecanique.jpg) |

![Paramètres de Motif après correction](08-parametres-build-courant.jpg)

Les [notes d’audit](audit-notes.md) distinguent observations et hypothèses. Dix captures nouvelles sont [identifiées par empreinte](capture-manifest.json). Elles ne prouvent ni réussite autonome, ni conformité d’accessibilité, ni manipulation d’un dialogue natif. Le statut « Contours vérifiés » et la commande Analyser désactivée en démonstration sont une question à observer pendant la session, sans hésitation humaine prétendue.

## Recette du moteur et compilation

| Contrôle | Résultat | Preuve |
|---|---|---|
| Import → défaut → proposition → application → export ZIP relu | 11 assertions réussies, vrai worker et fichiers | [Résultats](backend-checks.json), [script](run-worker.py), [requêtes](backend-requests.json), [journal](backend-run.log) |
| Frontend | 339 tests réussis | [Journal](node-tests.log) |
| Frontières Effect et inventaire | 138 sources, 56 opérations, aucune violation | [Frontières](boundary-checks.json), [opérations](operation-checks.json) |
| Installation propre, TypeScript, Vite et Rust | Réussite ; reçu cohérent avec les sources | [Build](native-build.log), [reçu](native-receipt.json) |
| Formatage | Réussite | [Journal](format-check.log) |

L’[exercice SVG](inputs/motif-a-relier.svg) est une copie exacte de `examples/04-island.svg`, 900 × 1 800 mm, avec un morceau détaché. L’export initial est refusé sans créer d’archive ni modifier le projet. La proposition de pont n’est pas appliquée implicitement. L’application explicite produit une source distincte et un panneau connecté ; l’original reste récupérable. Le ZIP contient la révision attendue et deux exemplaires ; SVG, DXF, inventaire et empreintes sont relus.

Le [ZIP de preuve](exports/dossier-exercice.zip) et son [manifest](package-manifest.json) servent à la revue et au devis ; ils ne donnent aucune autorisation de fabrication. Cette preuve ne passe ni par le transport Tauri ni par les dialogues de fichiers. Les [empreintes des sources](implementation-sources.json) et le reçu situent exactement cette livraison. Le build natif est vérifié comme compilation ; `native_ui_tested` reste faux pour cette recette. Aucun solveur, fournisseur payant, workflow distant ou agent indépendant lancé.

## Session à réaliser

Le [protocole](PROTOCOLE_UTILISATEUR.md) propose cinq objectifs sans dicter les clics, avec dossier d’exercice isolé, import réel, correction, deux exemplaires exportés, fichier retrouvé et reprise avec HDPI. Le [compte rendu](SESSION_UTILISATEUR.md) est vierge : aucun temps ni résultat utilisateur n’est inventé.

Restent à observer : import et export via les dialogues natifs, localisation d’un défaut et confirmation du pont dans cette interface, accès autonome au ZIP, compréhension de sa portée, temps, hésitations, corrections et reprise. U2.06 garde son statut tant que ces preuves manquent. I3.01, dont la dépendance E1.06 est vérifiée, peut progresser indépendamment.

Le 11 octobre, l’utilisateur a demandé « Session à organiser plus tard ». Aucun résultat humain ni rendez-vous n’est ajouté. U2.06 reste ouverte et requise pour clore les jalons ; les développements d’import peuvent avancer sur le parcours U2.05 déjà livré. Le registre conserve explicitement ce réordonnancement.
