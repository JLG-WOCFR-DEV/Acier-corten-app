# PRO97 — le champ nodal complet confirme le refus de convergence

27 septembre 2026. Relecture des calculs conservés, **aucun solveur supplémentaire**.

Les 17 sondes historiques ne masquaient pas un écart résiduel plus important sur les positions communes des maillages examinés. Entre les deux niveaux de bord les plus fins, la différence vectorielle maximale reste **1,649 %**, au-dessus du critère de 1 %. Le passage de six à huit couches reste à **0,6833 %**, mais ses positions communes ne couvrent qu’une partie des deux maillages. Aucune conclusion de convergence globale ou de qualification physique n’est ajoutée.

## Comparaison réellement effectuée

Chaque paire utilise les déplacements XYZ imprimés aux fins de charge et décharge, appariés par coordonnées physiques. Pas d’interpolation ni de correspondance par numéro de nœud. Le [protocole](../mechanics/PRO97_NODAL_DIAGNOSTIC.md) a été écrit avant l’analyse.

| Paire | Nœuds communs | Nœuds de chaque maillage | Écart vectoriel sous charge | Écart vectoriel après décharge |
|---|---:|---:|---:|---:|
| Bord 1 → 2 | 5 865 | 5 865 / 7 565 | 0,19453 % | 2,64183 % |
| Bord 2 → 3 | 7 565 | 7 565 / 9 481 | 0,12763 % | 1,64900 % |
| Six → huit couches Z, XY fixe | 3 857 | 9 481 / 12 293 | 0,04960 % | 0,68334 % |

Les écarts sont normalisés par le plus grand déplacement vectoriel des deux champs sur leurs positions communes, avec un plancher de 10⁻⁶ mm. Les écarts UZ et les 17 sondes originales sont également conservés dans le JSON. La normalisation des 17 sondes utilise leur propre échelle, conformément aux essais antérieurs.

Pour bord 2 → 3, l’écart résiduel absolu maximal est **0,000059257 mm**, soit **0,059257 µm**, à X = Y = 0, Z = −0,416666667 mm. Le maximum sous charge du champ vectoriel se situe dans la bande de bord et vaut 0,12763 %, légèrement supérieur au contrôle par les anciennes sondes, mais toujours sous 1 %.

La différence résiduelle dans la bande de bord vaut encore 1,61688 % pour cette paire. Le déplacement du centre peut donc changer lorsqu’on raffine le bord ; la position du maximum de différence n’identifie pas à elle seule la source de l’erreur de discrétisation. Les ensembles de points diffèrent entre paires : leurs maxima régionaux ne constituent pas une preuve d’ordre de convergence ou de monotonie locale.

## Figure de diagnostic

![Différences résiduelles sur les nœuds du plan médian](../verification/pro97-nodal-diagnostic/residual-differences.png)

Couleurs : différence absolue UZ après décharge, en micromètres, aux nœuds communs à Z = 0. Chaque point correspond à une position calculée. Ce n’est ni une déformée, ni une carte de contraintes, ni une estimation de résistance. La figure ne couvre pas les autres plans Z ; le tableau ci-dessus provient du champ commun complet.

## Preuves et reproduction

- **41 tests ciblés réussis**, dont détection d’un écart hors des 17 sondes, appariement après renumérotation, couverture partielle, collision de positions, champ incomplet, valeurs non finies et échelle nulle.
- Entrées, topologies, métadonnées, sorties nodales et incréments confrontés aux empreintes conservées de PRO79/88/92. Même image solveur, 80 incréments et mêmes dimensions/appuis/pression/matière. Les sources de calcul et les bruts ne sont pas modifiés.
- **34 574 lignes CSV**. Recalcul séparé des différences XYZ, maxima et normalisations depuis ce CSV : concordance vérifiée. [Vérification](../verification/pro97-nodal-diagnostic/verification.json), [résumé complet](../verification/pro97-nodal-diagnostic/diagnostic.json), [tests](../verification/pro97-nodal-diagnostic/tests.log), [empreintes](../verification/pro97-nodal-diagnostic/manifest.json).
- CSV local : `artifacts/pro97-common-nodal-2026-09-27/common-nodes.csv` (environ 6,5 Mio), non ajouté à Git. Les dépendances de lecture et le Python sont identifiés dans `runtime.json` ; les calculs volumineux d’origine restent dans leurs artefacts locaux.

Reproduire sans solveur : `python scripts/analyze_common_nodal_fields.py --out DOSSIER_NEUF`. Vérifier : `python scripts/verify_common_nodal_fields.py --diagnostic DOSSIER_NEUF/diagnostic.json --out VERIFICATION.json`. Tracer avec Matplotlib dans l’environnement de figures existant : `scripts/plot_common_nodal_fields.py --csv DOSSIER_NEUF/common-nodes.csv --out FIGURE.png`. La figure a été inspectée ; aucune dépendance ajoutée au worker.

## Décision pour la suite

Le diagnostic ne justifie pas de multiplier les sondes pour faire disparaître le refus : il le confirme. Aucun nouveau calcul n’est lancé dans ce lot. Un éventuel dernier raffinement de bord doit conserver ces comparaisons du champ commun et ses limites, avec budget fixé et arrêt même si le seuil de 1 % n’est pas atteint. La discrétisation intérieure, maintenue identique dans la série de bord, reste une dimension non vérifiée indépendamment ; réussir un prochain critère de bord ne suffirait pas à valider le pli permanent dans l’application.

Interface et installation PRO96 inchangées. Qualification toujours `not_evaluated`, refus PRO88 conservé. Mac exclu ; aucun lancement Grok ni escalade Astra revendiqué. Modèle et tokens effectivement consommés non mesurés.
