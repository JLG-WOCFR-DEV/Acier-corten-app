# PRO111 — essai combiné du pli permanent

**État final : délai de 1 800 s dépassé avant la fin de décharge.** Une seule exécution autorisée par le [protocole](../mechanics/PRO111_COMBINED_PROTOCOL.md), sans relance automatique. Ce lot ne ferme pas la convergence globale et ne livre pas de vue produit du pli permanent.

## Changement et préparation vérifiée

Le nouveau lanceur expérimental `scripts/run_combined_diagnostic.py` prépare un candidat de 26 × 26 × 8 = 5 408 éléments C3D20, soit 25 029 nœuds. Il combine la subdivision de l’intérieur et un niveau supplémentaire aux bords, en conservant les huit couches Z de PRO92. Le plafond maximal explicite du générateur expérimental passe à 5 408 ; son défaut de 1 024 et les budgets des lanceurs historiques restent inchangés.

39 tests ciblés passent : imbrication de toutes les positions de référence, 17 sondes, symétrie, appuis, dimensions, volume 400 mm³, charge -1 600 N, travail virtuel quadratique, pas de 0,025, refus de budget/entrée/référence/protocole modifiés et de relance après expiration. 15 tests supplémentaires passent sur les comparaisons nodales et la relecture indépendante, dont vecteur 3-4-5, données non finies, CSV altéré et promotion de statut refusée. Total **54 tests réussis**. Une première commande contenait un mauvais nom de fichier de test et n’a exécuté aucun test ; son journal est conservé séparément.

Le budget du nouvel essai est explicite : 4 CPU, 6 Gio, 1 800 s. Le fichier d’entrée observé dans le conteneur correspond à l’empreinte gelée ; les premiers incréments sont enregistrés. Aucune modification de paramètres pendant le calcul. Image identique à la référence, sans réseau dans le conteneur.

## Exécution terminée — ne pas relancer ce dossier

- Session d’exécution **19206**, terminée avec code 1 attendu pour cet échec.
- Conteneur **7160057121f4**, nom `acier-corten-3b69e70c90ea45d2abc7a99317743176`, nettoyé après expiration ; absence confirmée côté hôte.
- Dossier : `artifacts/pro111-combined-2026-09-27/`.
- Sortie du lanceur : `docs/verification/pro111-combined/run.log`.
- Relecture effectuée sans solveur : `scripts/verify_combined_diagnostic.py --study artifacts/pro111-combined-2026-09-27/study.json --out docs/verification/pro111-combined/verification.json` ; ce vérificateur ne lance aucun solveur.

Ne pas conclure à un arrêt sur la seule absence de sorties locales : les fichiers bruts sont récupérés en fin d’exécution. Vérifier la session ou le conteneur côté hôte. La liste des processus de l’environnement isolé ne montre pas nécessairement les processus hôtes.

Sources, entrées, référence et protocole sont liés par empreintes dans [protocol.json](../verification/pro111-combined/protocol.json). La relecture finale confirme les empreintes et le statut `timed_out` ; l’extraction reste `not_evaluated`, faute de décharge complète. Aucun résidu final ni nouvelle courbe de convergence ne sont publiés. Installation utilisateur inchangée, `release-506cc00163844ed2` ; ce lanceur expérimental ne modifie pas l’interface.

## Suivi suivant, sans nouvelle exécution

La session 19206 et le conteneur 7160057121f4 ont été confirmés actifs à nouveau. Dernier historique lu : phase de charge, incrément 11, temps de phase 0,275, pas 0,025. Ce relevé n’est ni le résultat final ni une estimation du temps restant. L’empreinte du fichier d’entrée dans le conteneur a été comparée au protocole : identique.

Vérification indépendante tentée pendant le calcul : aperçu navigateur local sur le port 5208, accueil affiché ; le raccourci de zoom n’a pas modifié l’affichage. L’API disponible ne fournit qu’une largeur/hauteur de viewport, aucun zoom. Le zoom réel 200 % et la recette native restent donc non vérifiés ; aucun audit d’accessibilité complet ni correctif CSS n’est revendiqué. Onglet temporaire fermé, serveur Vite arrêté (code 130). Aucun projet utilisateur modifié.

## Ressources réellement appliquées et piste de performance

Le relevé [live-resource-observation.json](../verification/pro111-combined/live-resource-observation.json) vérifie le conteneur actif, l’entrée gelée, le plafond de 4 CPU, 6 Gio et `NetworkMode=none`. Le relevé d’incréments associé est partiel : il ne remplace pas une sortie finale.

Le lanceur conserve `OMP_NUM_THREADS=1` et `OPENBLAS_NUM_THREADS=1`. Le quota Docker n’impose donc pas quatre threads de calcul. Aucun réglage n’est changé dans PRO111. Le [manuel officiel CalculiX 2.20, chapitre 2, pages 12–13](https://www.dhondt.de/ccx_2.20.pdf#page=12) distingue les variables de parallélisme de l’assemblage, des résultats et du solveur ; SPOOLES parallèle nécessite aussi une compilation adaptée. Il faut vérifier cette capacité dans l’image avant de proposer un essai de performance. Aucun gain ni équivalence numérique multithread n’est revendiqué.

Le paquet interrogé dans le conteneur est `calculix-ccx 2.20-1`, comme le Dockerfile. Les [règles de compilation Debian de cette version](https://sources.debian.org/src/calculix-ccx/2.20-1/debian/rules/) activent `USE_MT=1`. Cela justifie une future vérification bornée du parallélisme ; ce n’est pas une mesure de performance ni une preuve d’équivalence des résultats. Le réglage courant à un thread reste inchangé.

La pleine charge a ensuite été atteinte et la décharge a commencé. Une copie séparée de `panel.dat` (28 488 834 octets), du journal et des incréments est conservée dans `artifacts/pro111-partial-observation-2026-09-27/`, avec marqueur `INCOMPLETE` et empreintes. Le lecteur normal refuse effectivement cette capture : « Charge ou décharge nodale absente ». Elle n’est pas présentée comme calcul complet, convergé ou qualifié. Voir [capture partielle](../verification/pro111-combined/partial-observation.json) et [refus observé](../verification/pro111-combined/partial-rejection.json).

## Conclusion de cet essai

- Durée mesurée, conteneur inclus : **1 800,262 s**. Exécution `timed_out`, sans relance.
- La pleine charge a été atteinte. La dernière capture avant l’échéance contient la décharge à **32,5 %**, à 19:04:50 UTC ; elle ne prétend pas être le dernier incrément atteint au moment exact de l’arrêt.
- Empreintes brutes, sources gelées, image, ressources et états vérifiés par le vérificateur indépendant. Exécution de ce vérificateur : zéro solveur.
- Aucun champ complet charge/décharge accepté ; pas de valeur de pli permanent ni de conclusion spatiale nouvelle. L’échec de délai ne démontre ni divergence mécanique ni flambement.
- Les sorties partielles sont marquées `INCOMPLETE` dans un dossier distinct, jamais réutilisées comme réussite de la tentative. Le conteneur a été nettoyé.

Suite retenue : avant tout autre maillage de cette taille, vérifier la capacité multithread de l’image et mesurer, sur un cas de référence plus petit, son effet sur les résultats et le temps. Cette décision ne modifie ni le seuil de 1 %, ni les preuves de PRO111, ni les hypothèses physiques. Aucun nouvel essai n’est lancé dans cette livraison.

Reproduction après PRO112 : la relecture PRO111 a été effectuée avec les sources figées correspondant à `46f35e9`. Le lanceur a évolué ensuite pour tracer les threads ; le vérificateur historique refuse donc à juste titre les sources courantes différentes. Utiliser la version enregistrée pour reproduire cette vérification, sans modifier les empreintes conservées.
