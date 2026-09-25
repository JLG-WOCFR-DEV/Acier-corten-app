# PRO-0 — bibliothèque intégrée : bilan du 25 septembre 2026

Le catalogue est désormais partagé et installable. La nouvelle page Bibliothèque affiche huit motifs décoratifs, un filtre par famille, un aperçu agrandi et une collection distincte de sept références/tests. Le navigateur permet de les examiner, puis d’ouvrir le projet de démonstration existant. La galerie remplace l’ancienne modale de listes textuelles.

Dans le code du parcours natif, « Utiliser ce motif » appelle `create_motif_draft` sans sélecteur de fichier ou de dossier. Le worker crée une copie indépendante, conserve sa provenance et la retrouve au redémarrage. « Importer mon fichier… » reste une action séparée. La recette visuelle native de ce clic reste à exécuter : les outils de cette session ne pilotent pas les applications natives.

## État des tâches

| Tâche | Résultat | Preuve / limite |
|---|---|---|
| PRO-0.1 | Vérifiée | Métadonnées communes, refus incohérences/ressources altérées, provenance conservée |
| PRO-0.2 | Vérifiée pour le worker installé | 15 créations/réouvertures dans un environnement isolé ; aucun import du checkout ; assets aussi présents dans le build Vite |
| PRO-0.3 | Implémentée et testée sous Linux | Deux créations simultanées distinctes ; publication interrompue récupérable ; stockage inaccessible expliqué ; recette native restante |
| PRO-0.4 | Vérifiée dans le navigateur | Miniatures réelles, filtre, aperçu, page sans modale ni double défilement |
| PRO-0.5 | Implémentée ; recette native restante | Protocole worker testé depuis le paquet ; appel UI sans sélecteur ; garde des réglages non enregistrés présente |
| PRO-0.6 | Vérifiée dans le navigateur et le catalogue | Huit motifs décoratifs séparés de sept références/cas techniques ; import nommé explicitement |
| PRO-0.7 | Vérifiée dans le navigateur | Collection, filtre et aperçus utilisables ; accès au projet de démonstration ; limites locales expliquées |
| PRO-1.1 | Amorcée | Route Bibliothèque/atelier ; refonte globale de l’atelier non réalisée |

**La porte L1 reste ouverte** : effectuer la recette de l’application Linux installée, avec clic de création, réouverture après fermeture, import, erreur et réglages non enregistrés. La galerie navigateur et le protocole installé sont deux preuves complémentaires ; ils ne remplacent pas cette recette native.

## Validations

- Python rapide : **227 réussis, 1 ignoré, 12 désélectionnés**, 21,20 secondes. Pas de campagne solveur relancée pour cette interface.
- Frontend : **41 tests réussis**, compilation TypeScript et build Vite réussis. Avertissement existant : module 3D de 611,62 kB avant gzip.
- Wheel installé hors checkout : 15 exemples relus, anciens alias fonctionnels, géométrie des trous ronds analysée, catalogue worker identique, brouillon créé et retrouvé par processus distincts. Empreinte et détail dans le manifeste adjacent.
- Créations concurrentes et interruption de publication : tests dédiés réussis. Une copie complète reste ouvrable sous son nom temporaire ; une copie incomplète reste signalée, jamais supprimée automatiquement.
- Navigateur : huit miniatures décoratives chargées, filtre Végétal → quatre motifs, aperçu Feuillage visible, Tests techniques → sept entrées et images chargées. À 390 px, pas de débordement horizontal. Retour au projet de démonstration observé.
- `git diff --check` réussi. La CI a été complétée, mais n’a pas été exécutée à distance pendant cette tranche.

Captures : [galerie](../product/gallery-2026-09-25/01-library.png), [aperçu](../product/gallery-2026-09-25/02-detail.png), [petit écran](../product/gallery-2026-09-25/03-narrow.png). Les journaux complets sont conservés localement dans `artifacts/pro-library-2026-09-25/` ; le manifeste versionnable reprend les résultats essentiels.

## Suite ciblée

1. Fermer la recette native L1 et tester la préservation des réglages en situation réelle.
2. PRO-1.2–1.6 : alléger l’en-tête, améliorer la hiérarchie et les contrastes, garder la tôle au centre sans la pousser sous l’écran.
3. PRO-2 : enrichir les motifs décoratifs. Les exemples hérités restent simples ; ils ne représentent pas encore la collection de référence demandée par l’utilisateur.
4. PRO-3 : rendre les charges, unités et échelles de déformation plus lisibles, puis poursuivre les limites mécaniques documentées dans PRO-6.

Le [plan IA](../product/PLAN_IA_EFFORT_2026-09-25.md) reste la règle d’affectation. Les réglages prévus sont consignés ; le modèle et l’effort réellement employés par cette session ne sont pas vérifiables via les outils et restent `null` dans le journal. Aucun routage automatique ni pourcentage d’économie n’est revendiqué.
