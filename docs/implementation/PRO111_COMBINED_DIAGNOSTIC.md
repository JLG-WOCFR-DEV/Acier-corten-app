# PRO111 — essai combiné du pli permanent

**État à cette étape : calcul lancé, résultats non disponibles.** Une seule exécution autorisée par le [protocole](../mechanics/PRO111_COMBINED_PROTOCOL.md), sans relance automatique. Ce lot ne ferme pas la convergence globale et ne livre pas de vue produit du pli permanent.

## Changement et préparation vérifiée

Le nouveau lanceur expérimental `scripts/run_combined_diagnostic.py` prépare un candidat de 26 × 26 × 8 = 5 408 éléments C3D20, soit 25 029 nœuds. Il combine la subdivision de l’intérieur et un niveau supplémentaire aux bords, en conservant les huit couches Z de PRO92. Le plafond maximal explicite du générateur expérimental passe à 5 408 ; son défaut de 1 024 et les budgets des lanceurs historiques restent inchangés.

39 tests ciblés passent : imbrication de toutes les positions de référence, 17 sondes, symétrie, appuis, dimensions, volume 400 mm³, charge -1 600 N, travail virtuel quadratique, pas de 0,025, refus de budget/entrée/référence/protocole modifiés et de relance après expiration. 15 tests supplémentaires passent sur les comparaisons nodales et la relecture indépendante, dont vecteur 3-4-5, données non finies, CSV altéré et promotion de statut refusée. Total **54 tests réussis**. Une première commande contenait un mauvais nom de fichier de test et n’a exécuté aucun test ; son journal est conservé séparément.

Le budget du nouvel essai est explicite : 4 CPU, 6 Gio, 1 800 s. Le fichier d’entrée observé dans le conteneur correspond à l’empreinte gelée ; les premiers incréments sont enregistrés. Aucune modification de paramètres pendant le calcul. Image identique à la référence, sans réseau dans le conteneur.

## Suivi à reprendre sans relancer

- Session d’exécution : **19206**.
- Conteneur observé actif : **7160057121f4**, nom `acier-corten-3b69e70c90ea45d2abc7a99317743176`.
- Dossier : `artifacts/pro111-combined-2026-09-27/`.
- Sortie du lanceur : `docs/verification/pro111-combined/run.log`.
- Après terminaison : lire `study.json`, puis exécuter `scripts/verify_combined_diagnostic.py --study artifacts/pro111-combined-2026-09-27/study.json --out docs/verification/pro111-combined/verification.json` ; ce vérificateur ne lance aucun solveur.

Ne pas conclure à un arrêt sur la seule absence de sorties locales : les fichiers bruts sont récupérés en fin d’exécution. Vérifier la session ou le conteneur côté hôte. La liste des processus de l’environnement isolé ne montre pas nécessairement les processus hôtes.

Sources, entrées, référence et protocole sont liés par empreintes dans [protocol.json](../verification/pro111-combined/protocol.json). Aucun résultat physique nouveau n’est revendiqué avant extraction et relecture. Installation utilisateur inchangée, `release-506cc00163844ed2` ; ce lanceur expérimental ne modifie pas l’interface.
