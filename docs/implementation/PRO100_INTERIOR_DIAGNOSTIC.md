# PRO100 — diagnostic du maillage intérieur

État : un calcul lancé, résultat non encore extrait. Aucun verdict de convergence ajouté.

Les essais PRO88 et PRO92 ont examiné séparément les bords et l’épaisseur ; l’intérieur comportait toujours des cellules de 2,5 mm. Le [protocole préalable](../mechanics/PRO100_INTERIOR_PROTOCOL.md) impose leur subdivision complète dans [-7,5 ; 7,5] mm en X/Y, avec les bords et les six couches Z de PRO79 inchangés. Cette référence permet de respecter le plafond existant : 2 400 éléments, 2 CPU, 3 Gio, maximum 900 s. Elle ne prétend pas vérifier l’intérieur du maillage à bords plus fins PRO88.

19 tests ciblés réussis : imbrication de tous les nœuds historiques, zone raffinée, bords et appuis conservés, volume 400 mm³, résultante -1 600 N, travail virtuel quadratique de pression, empreintes, budget, conservation d’un timeout et interdiction de relance. L’image locale CalculiX a été vérifiée identique à PRO79 avant le lancement, sans téléchargement.

Le lanceur `scripts/run_interior_diagnostic.py` prépare un dossier neuf et conserve les empreintes avant toute exécution. Il réutilise les extracteurs existants et le comparateur des champs nodaux communs de PRO97. Aucun code de production ou paquet installé modifié.

Sorties en cours : `artifacts/pro100-interior-2026-09-27/`, journal externe `artifacts/pro100-interior-execution.log`. Session d’exécution : 93084. Attendre son état terminal avant de lire la conclusion. En cas d’interruption après le solveur, `--read-existing` permet une extraction sans recalcul ; ne jamais refaire `--run-prepared` sur une tentative existante.

La convergence spatiale globale et la qualification restent `not_evaluated`. Le refus des bords PRO88 reste `not_converged`, quel que soit le futur résultat de cette paire. La vue produit du pli permanent n’est pas encore livrée.
