# Code_Aster : résolution itérative et contrôle des appuis

29 décembre 2026. Incident observé : Code_Aster refusait `ramures` et `ramures-dense` sous pression, d'abord par `FACTOR_57`, puis par `FACTOR_11` ([historique](CONTOUR_DETAIL_V1.md)). Aucune qualification physique n'est ajoutée.

## Méthode

Le mode **Standard** de Code_Aster impose les appuis par élimination (`AFFE_CHAR_CINE`) et résout par gradient conjugué (`GCPC`, préconditionneur `LDLT_DP`, résidu relatif 10⁻¹⁰, 1 000 itérations au plus). Il remplace la résolution directe à 10⁻⁶ pour tous les nouveaux calculs. Maillage, charges, appuis physiques et contrôles d'acceptation sont inchangés. Le mode **Directe renforcée** (`force`) garde exactement les commandes de l'ancien mode renforcé. Les résultats enregistrés ne sont pas modifiés.

## Contrôle avant calcul

Un solveur itératif peut rendre une flèche finie pour un panneau mal tenu, sans avertir. `check_restraint` refuse donc, avant Code_Aster comme avant CalculiX :

- un maillage en plusieurs morceaux, même s'ils se touchent en un point (`panel_in_pieces`) ;
- des appuis qui laissent un mouvement d'ensemble : les six mouvements de corps rigide doivent être bloqués (`supports_insufficient`).

Les trois appuis de l'application passent ce contrôle sur les 44 panneaux d'un seul tenant du catalogue.

| Plaque mal tenue, contrôle coupé pour l'essai | Ancienne méthode | Nouvelle méthode | CalculiX |
|---|---|---|---|
| Charnière | `FACTOR_11` | rejetée par l'équilibre | rejetée |
| Glissement dans le plan, pression seule | `FACTOR_11` | **acceptée** | **acceptée** |
| Glissement dans le plan, avec poids | `FACTOR_11` | sans convergence (`ALGELINE4_6`) | rejetée |

Avec le contrôle, tous ces cas sont refusés sans lancer de solveur. Il ne doit pas être retiré : il est seul à voir le glissement sous pression.

## Vérification

Linux x86, 27 cas : tôle pleine, `cellules-dense` et `ramures`, trois appuis, trois charges (10 Pa ; poids propre vertical ; 1 kPa avec poids propre).

- **Aboutissement :** 27 sur 27. L'ancienne méthode en refusait 13, dont `cellules-dense` appuyé sur son pourtour sous simple pression.
- **Accord avec l'ancienne méthode** là où elle aboutit (14 cas) : 5,3 × 10⁻⁶ au plus sur les déplacements et rotations.
- **Équilibre des degrés de liberté libres :** 2,8 × 10⁻⁶ au plus.
- **Solution analytique** (tôle pleine appuyée sur son pourtour) : écart de 0,51 %.
- **Écart avec CalculiX sous pression, seule ou avec poids :** 1,5 % au plus.
- **Étude complète de `ramures` par l'application :** `satisfactory` en trois niveaux, 0,5714 mm, 164 s.

## Limites

- **Poids propre seul, panneau vertical :** Code_Aster et CalculiX s'écartent de 20 à 29 % sur `ramures` et jusqu'à 25 % sur la tôle pleine appuyée sur son pourtour, pour des déplacements inférieurs à 0,01 mm. Là où l'ancienne méthode aboutit, l'écart est identique : il ne vient pas du solveur. Sa cause n'est pas établie.
- **Durée :** le troisième niveau d'une étude prend environ quatre fois plus que CalculiX.
- **Non-convergence :** elle donne `solver_not_converged`. N'augmentez pas le nombre d'itérations et ne relâchez pas le résidu pour faire accepter un panneau.
