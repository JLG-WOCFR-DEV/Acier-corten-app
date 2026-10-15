# D5.05 — Préparer, télécharger et déclarer une transmission

Le dossier présente deux commandes principales avec icônes : « Préparer le dossier » puis « Télécharger ». La préparation raccorde les producteurs existants et conserve les deux validations courantes. Les plans, versions, résumé et transmission sont repliés. Les [contrats](../../implementation/WORKSHOP_DELIVERY_2026-10-14.md) décrivent les états et leur portée.

Le résumé est copié via le service Effect. « Je l’ai transmis » enregistre une déclaration locale après téléchargement, liée à l’export et à son empreinte. Ni téléchargement ni copie ne créent un envoi confirmé. Le contrat de reçu de connecteur est réservé ; aucune API actuelle ne fait confiance à un reçu envoyé par le client. Réception et acceptation atelier restent non confirmées. Un dossier périmé conserve ses déclarations historiques sans les présenter comme courantes.

## Recette du composant

La [fixture](dispatcher-fixture.json) utilise des snapshots du vrai dispatcher sur un projet temporaire, avec dialogue natif et presse-papiers simulés. Les commandes enchaînent le gel nécessaire et la préparation avec les contextes retournés. Annuler le dialogue n’appelle pas la publication ; perdre la capacité native pendant la sélection l’interrompt. Les saisies non enregistrées et l’action en cours désactivent les commandes. Une quantité modifiée affiche « Dossier à repréparer » et interdit le téléchargement.

Le téléchargement n’affiche que « Fichier enregistré ». Copier affiche « Résumé copié ». Seule la déclaration explicite affiche « Transmission déclarée », sans réception ni accord atelier. Les statuts répétés en notification ont été retirés pour limiter le texte.

Captures : [4K à 200 %](delivery-4k-200.jpg), [700 px à 200 %](delivery-narrow-200.jpg), [formulaire repliable à 200 %](delivery-form-narrow-200.jpg). Les vues restent lisibles sans débordement horizontal, texte racine 26 px. La touche Tab passe de Préparer à Télécharger lorsque celui-ci est disponible. Les onglets de recette sont fermés, la taille réinitialisée et le serveur dédié arrêté. Aucune recette native ou session humaine n’est déduite de ces observations navigateur.

## Vérifications

Le [premier passage backend](delivery-tests-first.log) compte dix réussites. Le [reçu ancien sans projection de transmission](older-receipt.log) reste rejouable sans réécriture. Les [17 contrats finaux](contracts-final.log) passent : 95 opérations typées, 89 exécutées par le vrai dispatcher. TypeScript, lint, format et frontières de services passent. Les suites complètes terminent avec **1 664 tests Python réussis, 1 ignoré, 12 exclus**, **420 tests frontend** et **21 tests Rust**. Les [11 cas de transmission](delivery-tests-final.log) proviennent du passage Python complet ([journal compressé](python-tests.log.gz)).

Le [premier passage frontend](node-tests-first.log) échoue pendant la génération d’une fixture raster : le sous-processus ne renvoie aucun JSON. La cause n’est pas établie. Le [test isolé](import-preview-recheck.log), puis la [suite complète](node-tests.log) après terminaison de Python, passent sans modification des sources. Cet incident reste à surveiller.

La [construction](build.log) réussit après les suites. Les [contrôles finaux](final-checks.json) confirment 183 fichiers sources inchangés, 248 entrées natives et les 43 fichiers frontend du [reçu](native-receipt.json). Empreinte du binaire : `54fedd6ac5911129c7d4391b97cd082d9cf8d3fa414f5948b02475cfbd54dcdb`. Les avertissements de taille de chunks demeurent couverts par T3.02 ; aucun gain de performance n’est déduit de cette construction.

D5.05 est **implémentée, porte native en attente**. Le commit `32a4e076006da63ff36b1b85a5af40ac8e442f7c` contient désormais ce lot et sa [CI du 15 octobre](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38745065931) est verte. Cette preuve distante ne ferme pas la porte native.

La roadmap du 14 octobre remplace l’ordre de conduite précédent. Ce lot D5.05, déjà engagé à sa découverte, est vérifié avant de reprendre cet ordre. Aucun autre lot de développement n’est ouvert. Le registre et son tableau généré portent l’état courant ; aucune durée réelle antérieure au début du chronométrage n’est inventée.

La recette WebView native reste requise, et U2.06 reste à organiser plus tard conformément à la demande de l’utilisateur. Aucun envoi réel, accord humain, réception ou autorisation de fabrication n’est revendiqué.
