# Détail des contours mécaniques — contrat v1

Option du JSON `MechanicalCase.mesh` : `"contour_detail": "simplified_v1"`. La valeur par défaut `exact` est omise à la sérialisation : les anciens cas, projets et signatures ne changent pas.

## Incident

Le 29 décembre 2026, avec les réglages par défaut d'un nouveau projet (maille de 50 mm, politique `legacy`), `bambou-dense`, `cellules-dense`, `cellules` et `frondes` (900 × 1 800 mm) échouaient. `ramures` échouait aussi avec un champ de taille et ses contours exacts. Deux causes :

- la politique `legacy` propage la longueur des segments dessinés dans toute la tôle : 46 000 à 178 000 triangles, et un solveur arrêté à 3 072 Mio ;
- les dessins tracés contiennent des segments bien plus courts que toute tolérance de découpe, jusqu'à 10⁻⁷ mm, que Gmsh doit conserver : angles proches de 0°.

## Contrat

`simplified_v1` retire des sommets des contours **maillés**, à 0,05 mm près (Douglas-Peucker, topologie préservée). Le dessin, le DXF, l'analyse géométrique et l'identité physique gardent les contours exacts. L'option participe à l'identité des entrées du calcul.

GEOS peut dépasser la tolérance qu'on lui donne (0,084 mm mesurés pour 0,05), selon le seul point de départ de chaque contour. Dans ce cas, et seulement dans ce cas, une seconde passe est faite à 0,025 mm ; `simplify_setting_mm` consigne la passe retenue. Le contrôle final reste à 0,05 mm, donc le contrat ne change pas de nom, et un cas déjà simplifié garde le même maillage. Sans cette passe, le panneau revenait aux contours exacts : 55 671 triangles au lieu de 5 954 pour `ramures` nettoyé, et CalculiX à court de mémoire sur `ramures-dense`.

Contrôles : polygone valide, même nombre d'évidements, dimensions et coins identiques, écart maximal mesuré ≤ 0,05 mm, surface modifiée de moins de 0,1 %. Si l'un échoue, les contours exacts sont maillés et la raison est enregistrée. `contour_detail` consigne sommets avant/après, écart, surface et empreintes. Les charges et la masse du calcul portent sur la surface maillée ; leur intégrale est vérifiée séparément. Changer la tolérance ou un contrôle requiert un nouveau nom.

## Réglages des nouveaux projets

Maille de 50 mm, 12,5 mm près des découpes, `background_field`, `simplified_v1`, 4 096 Mio. Un projet existant garde les siens ; **Réglages avancés → Préparation du maillage → Motifs ajourés** les active.

## Mesures

CalculiX 2.20, pourtour encastré, 1 kPa, 3 mm, Mac M4 chargé (les durées ne sont pas retenues). Référence : contours exacts, maille de 40/10 mm.

| Motif | Triangles | Angle minimal | Flèche | Écart à la référence |
|---|---:|---:|---:|---:|
| `bambou` | 6 174 | 8,7° | 8,823 mm | 1,24 % |
| `bambou-dense` | 9 876 | 2,7° | 10,293 mm | référence en échec |
| `cellules` | 6 279 | 2,2° | 4,360 mm | 0,83 % |
| `cellules-dense` | 6 564 | 2,3° | 3,972 mm | 0,99 % |
| `frondes` | 7 080 | 18,5° | 3,172 mm | 0,60 % |
| `gradient` | 21 802 | 3,9° | 3,434 mm | sans référence |
| `ramures` | 5 596 | 2,5° | 56,724 mm | référence en échec |
| `ramures-dense` | 6 570 | 2,0° | 65,974 mm | sans référence |

- **Simplification seule**, à tailles de maille égales sur `cellules-dense` : flèche −0,33 %, pic de von Mises −8 % (74,0 contre 68,0 MPa). Le pic dépend du maillage et des angles ; il ne fonde aucune conclusion de résistance.
- **Étude de convergence de `bambou-dense`** : 9 876, 19 377 puis 49 198 triangles ; dernier écart de 0,75 % sur la flèche et 0,79 % sur le champ, étude `satisfactory`. Le troisième niveau atteint 3 396 Mio : il échoue à 3 072 et aboutit à 4 096.

## Code_Aster : `ramures` et `ramures-dense` refusés

Vérification du 29 décembre 2026 sur Linux x86, commit `7004d66`, réglages des nouveaux projets, 10 Pa, 3 mm. Les deux solveurs reçoivent les mêmes réglages de maillage.

| Motif | Code_Aster | CalculiX | Écart |
|---|---:|---:|---:|
| `bambou` | 0,0887 mm | 0,0882 mm | +0,58 % |
| `bambou-dense` | 0,1035 mm | 0,1029 mm | +0,52 % |
| `cellules` | 0,0435 mm | 0,0436 mm | −0,33 % |
| `cellules-dense` | 0,0401 mm | 0,0397 mm | +0,85 % |
| `frondes` | 0,0322 mm | 0,0317 mm | +1,45 % |
| `gradient` | 0,0345 mm | 0,0343 mm | +0,41 % |
| `ramures` | refusé, `FACTOR_57` à 6,4 × 10⁻⁶ | 0,5672 mm | – |
| `ramures-dense` | refusé, `FACTOR_57` à 3,6 × 10⁻⁶ | 0,6597 mm | – |

La limite est `RESI_RELA` = 10⁻⁶. **Elle ne se relâche pas pour faire accepter ces panneaux.** Leur flèche venait donc de CalculiX seul, sans contre-vérification, jusqu'à la [résolution itérative](ASTER_ITERATIVE_V1.md).

Essais sur `ramures-dense`, tous refusés :

| Variante | Angle minimal | Erreur |
|---|---:|---:|
| Mode renforcé | 1,96° | 2,5 × 10⁻⁶ |
| Contours `canonical_v1`, puis avec le mode renforcé | 1,96° | 3,6 puis 2,1 × 10⁻⁶ |
| Maille de 6 mm, puis de 3 mm près des découpes | 2,99°, puis 4,14° | 2,6 puis 3,0 × 10⁻⁶ |
| Segments courts affinés, puis avec le mode renforcé | 7,97° | 1,7 puis 1,9 × 10⁻⁶ |
| Épaisseur de 1,5, 6 puis 12 mm | 1,96° | 4,2, 3,1 puis 2,5 × 10⁻⁶ |

- **Triangles fins :** ils viennent du maillage, car le coin de métal le plus aigu fait 79,7°. Les réduire divise l'erreur par deux environ, sans passer la limite. `cellules` passe avec 2,24° alors que `ramures` est refusé avec 2,50°.
- **Souplesse :** une tôle de 12 mm est encore refusée, et le `ramures` de septembre, plus souple (0,88 mm), passe.
- **Attaches fines :** aucune. Les deux panneaux restent d'un seul tenant après retrait de tout col de moins de 16 mm.
- **Conclusion :** aucune de ces causes ne suffit seule, et la cause reste non établie.

### `ramures` avec les réglages de septembre

Le motif du catalogue n'est plus celui de septembre ([PRO106](../implementation/PRO106_CONTOUR_UI.md)) : il a été redessiné les 17 et 18 octobre (`5ffdb90`, `cb9691e`).

| | Septembre | Catalogue actuel |
|---|---:|---:|
| Évidements | 14 | 16 |
| Surface de métal | 511 351 mm² | 635 536 mm² |
| Segment le plus court | 1,42 mm | 1,2 × 10⁻⁷ mm |
| Segments de moins de 0,05 mm | 0 | 565 |

Code_Aster, commit `406d565`, 10 Pa. Réglages de septembre : maille de 80/20 mm, `background_field`, `canonical_v1`, mode renforcé.

| Réglages | Dessin de septembre | Dessin actuel |
|---|---|---|
| Septembre, contours exacts | 0,8763 mm (CalculiX : 0,8666 mm) | maillage refusé |
| Septembre, contours simplifiés | non essayé | `FACTOR_57` à 4,0 × 10⁻⁶ |
| Ancien défaut, standard et renforcé | non essayé | maillage refusé (872 692 triangles) |
| Nouveau défaut | 0,8757 mm (CalculiX : 0,8737 mm) | `FACTOR_57` à 6,4 × 10⁻⁶ |

Le refus suit donc le dessin d'octobre, pas les nouveaux réglages : les anciens réglages par défaut échouaient dès le maillage, pour `ramures` comme pour `ramures-dense` (232 943 triangles).

### Après nettoyage des dessins

Les segments de moins de 0,05 mm ont ensuite été retirés à la source ([collection atelier](../product/COLLECTION_ATELIER.md)). Même machine Linux, mêmes réglages, 10 Pa, avec la seconde passe de simplification :

| Motif | Triangles | Angle minimal | Code_Aster | CalculiX | CalculiX avant nettoyage |
|---|---:|---:|---|---:|---:|
| `ramures` | 5 954 | 1,42° | refusé, `FACTOR_11` | 0,5668 mm | 0,5672 mm |
| `ramures-dense` | 7 200 | 1,14° | refusé, `FACTOR_11` | 0,6598 mm | 0,6597 mm |

**Les segments microscopiques n'étaient donc pas la cause du refus.** L'erreur change : la matrice est jugée « singulière ou presque singulière » (pivot quasi nul sur DZ), alors que CalculiX trouve une solution équilibrée sur le même maillage. Avec les contours exacts (55 671 triangles, angle de 7,2°), Code_Aster refuse aussi, par `FACTOR_57` à 7,1 × 10⁻⁴. `NPREC` et `RESI_RELA` n'ont pas été relâchés.

Code_Aster accepte en revanche ces deux dessins sous poids propre par la méthode des [bases du navigateur](../verification/gpt-site-poids-propre-2026-11-16/README.md#motifs-nettoyés-29-décembre-2026) : appuis imposés par élimination, solveur itératif au résidu de 10⁻¹⁰, équilibre vérifié à 10⁻⁵ près. Le dessin n'est donc pas en cause à lui seul. L'essai suivant isole ce qui compte.

### Essai du solveur itératif sous pression

Même machine, commit `711de2e`, 10 Pa, réglages des nouveaux projets, mêmes maillages. Essai hors application, critères fixés d'avance : équilibre à 10⁻⁵, flèche à moins de 2 % de CalculiX, témoins (`cellules-dense`, `frondes`) identiques à l'application.

| Méthode Code_Aster | Témoins | `ramures` | `ramures-dense` |
|---|---|---:|---:|
| Application actuelle | acceptés | refusé, `FACTOR_11` | refusé, `FACTOR_11` |
| Appuis par élimination (`AFFE_CHAR_CINE`), solveur inchangé | identiques | refusé, `FACTOR_11` | refusé, `FACTOR_11` |
| Appuis par élimination et GCPC, résidu 10⁻¹⁰ | identiques | 0,5677 mm | 0,6627 mm |
| La même, bloc plan non chargé éliminé | identiques | 0,5677 mm | 0,6627 mm |
| CalculiX | +0,85 % et +1,45 % pour Code_Aster | 0,5668 mm | 0,6598 mm |

Études de convergence de la troisième méthode, `satisfactory` en trois niveaux :

| Motif | Triangles, niveau 3 | Code_Aster | CalculiX | Écart | Dernière variation Code_Aster |
|---|---:|---:|---:|---:|---:|
| `ramures` | 35 955 | 0,5714 mm | 0,5756 mm | −0,74 % | 0,22 % |
| `ramures-dense` | 42 274 | 0,6692 mm | 0,6746 mm | −0,80 % | 0,32 % |

L'équilibre reste sous 4 × 10⁻⁷. **Le solveur itératif est donc nécessaire ici ; changer seulement les appuis ne suffit pas.** Il n'a pas été essayé avec les appuis actuels. L'écart avec CalculiX change de signe et grandit légèrement en raffinant. Le troisième niveau prend 119 et 138 s, environ quatre fois plus que CalculiX. L'application utilise désormais cette méthode par défaut ([résolution itérative](ASTER_ITERATIVE_V1.md)) : Code_Aster accepte ces deux motifs.

## Limites

Une seule étude complète a été menée. Un panneau dont le premier niveau dépasse environ 12 000 triangles peut encore manquer de mémoire au troisième ; c'est probable pour `gradient`, dont seul le calcul simple a été vérifié. Ces flèches dépassent souvent 0,2 épaisseur : le modèle linéaire reste à examiner. Aucune qualification physique n'est ajoutée.
