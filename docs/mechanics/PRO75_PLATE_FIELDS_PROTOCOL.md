# PRO-6.3-D3.2 — localiser la plasticité, avant de raffiner davantage

Protocole du 25 septembre 2026 fixé avant exécution. PRO74 refuse la convergence du résidu (variation 51,70 %). Ce diagnostic caractérise les champs de la même plaque fictive, sans modifier le maillage ni déclarer le pli fiable.

Trois calculs CalculiX instrumentés, 32/256/864 éléments, pression 4 MPa puis décharge, mêmes matière, appuis, incréments et petites déformations que PRO73/74. Budget : **3 calculs maximum, 2 CPU, 3 Gio, 360 s chacun**, arrêt au premier échec. Aucun calcul Aster supplémentaire ni quatrième maillage. Les sorties historiques sont vérifiées par leurs empreintes ; les jeux d’entrée doivent être identiques après retrait des seules demandes supplémentaires d’impression.

Lecture de Sxx/Syy/Szz/Sxy/Sxz/Syz, PEEQ et COORD aux **27 points d’intégration** de chaque C3D20, en repère global, sans extrapolation ni lissage. Selon le [manuel officiel CalculiX 2.20, §6.2.4 et §7.51](https://www.dhondt.de/ccx_2.20.pdf), `FREQUENCY` affecte aussi les sorties nodales et les fins de pas sont toujours imprimées. `FREQUENCY=200` conserve ici seulement t=1 et t=2. Ce n’est pas un nouvel historique complet des incréments ; ces deux états nodaux et leurs réactions doivent rester exactement ceux des calculs historiques.

Les sources officielles 2.20 (`gauss.f`, `printoutint.f`, archive https://www.dhondt.de/ccx_2.20.src.tar.bz2) fixent l’ordre X puis Y puis Z des abscisses −√(3/5),0,+√(3/5). Les coordonnées calculées depuis la brique structurée initiale sont confrontées à COORD, tolérance absolue 10⁻⁵ mm liée à l’impression. Les poids tensoriels 5/9,8/9,5/9 intègrent le volume initial. Les tableaux doivent être complets, finis, sans doublon et la PEEQ non négative.

Régions physiques fixées avant lecture : coins si |X| et |Y| ≥7,5 mm ; bandes de bord si une seule de ces conditions est vraie ; centre si |X| et |Y| ≤2,5 mm ; intérieur restant. Rapport : maxima locaux de von Mises et PEEQ, coordonnées des maxima, nombre de points avec PEEQ>10⁻¹⁰, volume plastifié estimé et intégrale volumique de PEEQ par quadrature. Les volumes de régions coupant les éléments restent approximatifs. Aucun nombre de points n’est assimilé à un pourcentage volumique.

Comparer t=1 et t=2, localiser les points actifs dans le plan et dans l’épaisseur. Une PEEQ résiduelle n’est ni une rupture ni une mesure de fatigue. Les maxima et volumes ne sont pas déclarés convergés. Les contraintes restantes après décharge sont conservées. Le résultat doit orienter le prochain diagnostic ou raffinement ; pas d’augmentation automatique de la pression ou du seuil.

Modèle/effort prévu : Sol high, sans escalade Astra pour un lecteur ou un format localisé. Qualification réelle, grandes rotations et affichage utilisateur du pli permanent restent à traiter.

## Exécution et constat

```sh
.venv/bin/python scripts/run_plate_fields.py --out artifacts/pro75-plate-fields-2026-09-25 --run
```

Sans `--run`, préparation seule. `--out DOSSIER --read-existing` relit exclusivement les sorties existantes, après archivage du résumé antérieur, sans lancer de solveur. Le script requiert les bruts historiques locaux vérifiés ; les résumés du dépôt ne les remplacent pas.

Les trois exécutions terminent ; les deux fins de pas nodales restent identiques aux références. La plasticité détectée se concentre dans les bandes de bord, vers les faces, avec maxima et volume sensibles au maillage. [Bilan PRO75](../implementation/PRO75_PLATE_FIELDS_2026-09-25.md). La convergence PRO74 reste refusée ; ces champs sont un diagnostic et non une nouvelle qualification.
