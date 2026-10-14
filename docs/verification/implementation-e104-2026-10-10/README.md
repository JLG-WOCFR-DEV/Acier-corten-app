# E1.04 — Aperçus de correction coordonnés

Livraison du 10 octobre 2026. `CorrectionOverlay` utilise le même `WorkerService` Effect que les commandes du projet. Son appel direct à Tauri a été supprimé. La roadmap compte désormais 12 tâches vérifiées sur 51 ; E1.05 et E1.06 restent à livrer.

## Comportement livré

- Le pilote natif partagé conserve une seule opération physique, une action utilisateur en attente et le dernier aperçu en attente. Une action passe avant les aperçus ; les demandes remplacées ou annulées en file ne démarrent pas.
- Le composant regroupe les gestes pendant 80 ms. Dès un nouveau geste, la réponse précédente devient périmée. Une erreur ancienne ne masque pas la nouvelle demande. Pendant une opération du projet, le dernier aperçu demandé attend sa fin.
- Le cache exact conserve huit réponses au maximum, clonées pour protéger leur contenu. Sa clé comprend projet, révision, panneau, outil, paramètres, dimensions et identité de source/réglages. Une action du projet, un changement de contexte ou un geste annulé le vide.
- Un aperçu doit renvoyer la révision, le panneau, l’opération et les paramètres attendus, après décodage du contrat. Le dessin, ses mesures et ses observations utilisent le rapport de l’aperçu corrigé. Abandonner le geste restaure le dessin et le rapport enregistrés.
- Seul `preview_correction`, lecture temporaire sans proposition persistée, peut être relancé une fois après `worker_io` ou `worker_unavailable`. Erreurs métier, contrats refusés, mutations, calculs, exports et opérations inconnues ne sont pas relancés. Une lecture explicitement annulée ne repart pas après une panne.
- Le délai de l’aperçu, file et relance comprises, est de 10 secondes, suivi d’une attente d’accusé d’annulation limitée à une seconde. Le délai ne libère pas le verrou physique : il reste détenu jusqu’au dénouement réel du worker. Une expiration en file n’annule pas le calcul d’un autre propriétaire.
- L’annulation capture les demandes concernées avant son exécution Effect. Une annulation tardive ne cible pas le nouvel aperçu du même montage. Fermer le runtime attend les annulations déjà envoyées pendant une durée bornée ; cela corrige une course reproduite dans React.
- Les quatre outils de vue sont des boutons à icône : Agrandir, Réduire, Déplacer à droite, Recentrer. Ils conservent un nom accessible et une infobulle. Entrée reste protégé contre les doubles soumissions ; relâcher hors du panneau ou annuler le geste ne crée aucune proposition.

## Validation

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 288 tests passés | [Journal](node-tests.log) |
| Scénarios de coordination et de délais | 14 tests, inclus dans les 288 | `desktop/tests/correctionPreview.test.mjs` |
| Transport Rust | 19 tests passés | [Journal](rust-tests.log) |
| React StrictMode et gestes réels dans Chromium | 45 contrôles passés | [Résultats](browser-checks.json), [recette](run-browser.cjs) |
| Application Tauri, vrai worker et vrai projet temporaire | 10 contrôles passés | [Résultats](native-checks.json), [recette](run-native.py) |
| Installation propre, TypeScript, Vite et binaire natif | Réussite | [Construction](native-build.log), [reçu](native-receipt.json) |
| Formatage existant et fichiers de service | Réussite | [Interface](format-check.log), [services](service-format-check.log) |

La recette native ajoute un délai de 0,7 seconde aux seules lectures d’aperçu, sans modifier le dispatcher. Deux demandes successives utilisent le worker réel ; la seconde reprend l’arrivée finale du pont. Les réponses restent temporaires et la révision ne change pas. Une lecture des pixels confirme le pont peint, puis l’accessibilité confirme que les observations de métal détaché ont disparu pendant l’aperçu et reviennent après abandon. Le projet et le répertoire de données de cette recette sont isolés et supprimés à sa fermeture. Seule la fenêtre de ce processus est capturée.

![Dernier aperçu natif, rapport corrigé et outils à icône](native-preview.png)

## Portée et limites

Les tests navigateur exécutent le vrai composant, le scheduler et Effect, avec des réponses natives injectées. Les délais sont réduits à 25 ms dans les tests dédiés ; le dépassement natif de dix secondes n’est pas provoqué. Le calcul concurrent est représenté par une promesse physique différée, sans lancer de solveur. Aucun calcul mécanique ni génération payante n’est exécuté ; leurs commandes n’obtiennent aucun retry automatique.

Le cache est local au montage. Il n’est pas un observateur des changements externes des fichiers : rouvrir le projet reste nécessaire après une modification externe. Une interruption frontend ne garantit pas un rollback d’une écriture Python. Les autres frontières `invoke`, dialogues, réseau et stockage restent E1.05–E1.06 ; le parcours produit en trois étapes reste à implémenter.

Le [bundle mesuré](bundle-metrics.json) est descriptif : aucun gain de taille ou de latence n’est annoncé. Le reçu courant correspond au binaire `2390cc7e7dc4956b7d4a5a73fe9127e17d8d7a96603b9f7900d72da822c9725c`. Les preuves des lots précédents restent historiques. Aucune revue indépendante par agent ni modification des modèles planifiés n’est déclarée.
