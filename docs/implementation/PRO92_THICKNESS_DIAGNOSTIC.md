# PRO92 — le découpage dans l’épaisseur influence moins le résidu sur la paire examinée

27 septembre 2026. Le calcul unique prévu est terminé et relu depuis ses fichiers bruts. Passer de six à huit couches uniformes modifie le champ de déplacement résiduel de **0,683 %**, et celui sous charge de **0,0495 %**, aux 17 positions communes. Cela satisfait le seuil descriptif de sensibilité de cette paire, sans établir la convergence globale.

![Diagnostic à six et huit couches](../verification/pro92-thickness/thickness-diagnostic.png)

## Résultat mécanique expérimental

Même plaque fictive 20 × 20 × 1 mm, même pression de 4 MPa puis zéro, même matériau à plasticité parfaite et mêmes faces latérales encastrées. Axes X/Y et pas de chargement 0,025 identiques à PRO88. Les couches Z sont uniformes et non imbriquées entre les deux maillages.

| Maillage C3D20 | Couches Z | UZ central sous charge | UZ central après décharge |
|---|---:|---:|---:|
| 1 944 éléments, référence PRO88 relue | 6 | −51,09889 µm | −3,593471 µm |
| 2 592 éléments, nouveau calcul | 8 | −51,12422 µm | −3,618195 µm |

L’écart normalisé du champ résiduel de 0,683 % est inférieur aux 1,649 % observés lors du dernier raffinement de bord PRO88. Cette observation oriente la suite vers l’examen de l’erreur spatiale restante ; elle ne démontre pas que tout effet de l’épaisseur est négligeable. Le résultat défavorable de PRO88 reste conservé. Les deux écarts ne sont pas soustraits pour faire passer une porte d’acceptation.

L’intégrale volumique de PEEQ varie de 0,636 % sous charge et 0,594 % après décharge. Le volume plastifié estimé par quadrature varie de 1,375 %. Le maximum de PEEQ varie davantage (10,84 % / 10,18 %, normalisation par le plus grand maximum) : les points de Gauss dans l’épaisseur ne sont pas aux mêmes positions. Ce n’est pas une comparaison point par point et aucun critère favorable sur les contraintes ou la plasticité locale n’est revendiqué.

## Déformées réellement calculées

![Surface chargée et déchargée](../verification/pro92-thickness/loaded-unloaded.png)

La surface possède 3 674 nœuds et 7 344 triangles. Les déplacements XYZ sont ceux du calcul, avec vérification des appuis et des sondes. Les couleurs représentent UZ ; aucune contrainte de surface n’est inventée. Amplification ×20 sous charge et ×200 après décharge, annoncée sur la figure. Les données conservent les valeurs physiques non amplifiées.

Le matériau et la plaque sont des références fictives. Ce résidu de quelques micromètres ne prédit ni le comportement d’un panneau Corten de jardin, ni celui de ses fixations, ni sa fatigue. Aucun ajout à la galerie ou à un résultat de projet qualifié.

## Exécution et validation

- Un seul conteneur CalculiX, image identique à PRO88, 2 CPU, 3 Gio, plafond préalable de 900 s. Durée mesurée : **853,90 s**, sans avertissement enregistré. Conteneur nettoyé après terminaison.
- 80 incréments acceptés, pas maximal observé 0,025, fins de charge et décharge complètes. Champs imprimés aux deux fins de phase, pas un historique complet à 80 instants.
- Erreurs normalisées : forces **1,316 × 10⁻⁸**, moments **3,524 × 10⁻¹⁷**, sous le seuil de 1 %.
- 69 984 points d’intégration complets par phase ; volume de quadrature 400 mm³. Charges, volume, travail virtuel polynomial, nœuds communs et refus des données incomplètes testés.
- **89 tests ciblés réussis**. Relecture indépendante des entrées, bruts, métadonnées, incréments, champs, surface et comparaison ; empreintes de référence inchangées. Aucun deuxième calcul.
- Plafond expérimental explicitement porté à 2 592 éléments pour ce protocole ; défaut conservé à 1 024. Pas d’augmentation automatique de ressources ni de nouvelle tentative.

[Protocole préalable](../mechanics/PRO92_THICKNESS_PROTOCOL.md), [vérification](../verification/pro92-thickness/verification.json), [étude légère](../verification/pro92-thickness/study.json), [tests](../verification/pro92-thickness/tests.log).

## Reproduction et suite

Préparer : `python scripts/run_thickness_diagnostic.py --out DOSSIER_NEUF`. Exécuter une fois avec `--run-prepared`, en conservant le journal de commande hors de ce dossier. `--read-existing` extrait une tentative existante seulement si aucune étude finale n’a été publiée. Aucun effacement ou réemploi silencieux d’une tentative.

Relire : `python scripts/verify_thickness_diagnostic.py --study DOSSIER/study.json --out VERIFICATION.json`. Figure de comparaison : `scripts/plot_thickness_diagnostic.py`. Figure de surface : `scripts/plot_plate_surface.py`. Les deux figures ont été inspectées. Matplotlib reste dans l’environnement de tracé isolé, hors dépendances du worker.

La convergence globale reste `not_evaluated`, le maillage de référence conserve son refus spatial, la qualification reste `not_evaluated`. Examiner le maillage intérieur et la sensibilité près des appuis avant toute nouvelle série bornée ; ne pas enchaîner des raffinements jusqu’à obtenir artificiellement un seuil favorable. La présentation du pli permanent dans le produit attend toujours les preuves prévues.

Interface et installation Linux PRO91 inchangées. Recette Tauri et données métier toujours ouvertes, Mac exclu. Pas d’escalade Astra ou de délégation Grok revendiquée ; modèles effectifs et tokens non mesurés.
