# PRO95 — vérification globale et état de livraison consolidé

27 septembre 2026. [État courant des 38 tâches](../archive/ETAT_LIVRAISON.md).

La vérification rapide globale a trouvé un test obsolète : `test_edge_refinement.py` refusait toute limite de ressources supérieure à 1 944 éléments, alors que PRO92 avait introduit un plafond expérimental explicite de 2 592 éléments pour son diagnostic d’épaisseur. L’échec est conservé dans [before.log](../verification/pro95-release-check/before.log).

Le test refuse maintenant 2 593 et plus. Le contrôle d’acceptation explicite, le plafond par défaut de 1 024 et les tests PRO92 de refus sans extension ou au-delà de l’extension restent en place. **Aucune modification du code de production, des formulations ou des tolérances numériques.**

Validation après correction :

- `.venv/bin/python -m pytest -m 'not docker and not campaign and not mesh' -q` : **594 réussis, 1 ignoré, 15 désélectionnés**, 39,55 s. La première passe avait 593 réussis et cet unique échec.
- `npm --prefix desktop test` : **83 réussis**.
- `cargo test --locked -j 2 --manifest-path desktop/src-tauri/Cargo.toml` : **5 réussis**.
- Version installée `release-ad442a4f09f94a6b` relue : 86 fichiers worker conformes aux sources et reçu frontend/binaire conforme. Aucune réinstallation nécessaire.

[Preuves et empreintes](../verification/pro95-release-check/manifest.json). Ces résultats ne remplacent pas les campagnes solveur ni la recette graphique native. Aucune nouvelle exécution de solveur, recette GPU ou vérification distante CI revendiquée.

La synthèse distingue les fonctions présentes, les preuves historiques et les critères encore ouverts. Elle corrige notamment l’ancienne limite de récupération des noms, déjà traitée par PRO70, et rappelle que les variantes générales sont présentes depuis PRO84–86. Elle conserve les engagements G0–G8 et du plan initial ; ce n’est pas une réduction du périmètre ni une clôture du projet.

Prochain développement indépendant identifié dans le code : PRO-4.5, profil atelier sourcé et distinction provisoire/confirmé. Le profil exporté actuel est vide. Les règles réelles nécessitent les données de l’atelier ; les outils de saisie peuvent être construits et testés avec des données fictives explicitement identifiées. Les autres chantiers restent la recette Linux, l’accessibilité réelle, la convergence non linéaire, SSH réel et la qualification métier. Mac exclu.
