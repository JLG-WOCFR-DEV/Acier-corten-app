# G5 — un seul essai après le refus en épaisseur

Note révisable, rédigée sans nouveau solveur. Les chiffres de forme viennent du CSV commun déjà archivé, `artifacts/pro118-quarter-thickness-2026-09-27/common-nodes.csv`, 28 913 positions après décharge. Ils ne relancent pas Code_Aster.

## Ce que les essais déjà faits séparent

| Question | Essai | Résultat à conserver |
|---|---|---|
| Même plaque, modèle réduit | PRO115 | Quart équivalent au complet à 10⁻⁴, pas un critère de convergence. |
| Pas de temps | PRO116 | 0,025 → 0,0125 : déplacement 0,271 % et PEEQ 0,677 % après les définitions du protocole, sous 1 %. |
| Maillage collé aux appuis | PRO117 | Écart de déplacement 0,807 % après décharge, critère local tenu. Intérieur et huit couches Z inchangés. |
| Couches dans l'épaisseur | PRO118 | 8 → 16, X/Y et pas 0,0125 figés. Sous charge 0,116 %. Après décharge **1,635 %**, 3 157 positions, dont 3 097 intérieures. |
| Forme de cet écart | PRO119 et le CSV | Volumes des tranches exacts. Au centre, la différence d'UZ est presque constante dans l'épaisseur. |

Les 1,242 % de PRO113, les 0,271 % temporels et les 0,807 % de bord ne s'additionnent ni ne se retranchent. Les maxima de contrainte ou de PEEQ changent de point d'intégration avec le maillage : ce ne sont pas des comparaisons point à point.

## Forme de l'écart PRO118

Après décharge, l'écart absolu de déplacement vaut au plus 6,06×10⁻⁵ mm, pour une amplitude de phase de 0,003703 mm. Le même écart absolu, sous charge, ne fait que 0,116 % parce que l'amplitude y est 0,05154 mm.

Sur une verticale, cet écart d'UZ ne varie pas dans l'épaisseur : au centre, de −6,0558×10⁻⁵ à −6,0556×10⁻⁵ mm sur 17 positions. À (5 ; 5) mm, il vaut −3,060×10⁻⁵ mm, également constant selon Z. Sur la ligne d'appui x = ±10 mm, y = 0, il vaut 0. Les 3 097 dépassements intérieurs ont tous un écart d'UZ du même signe, entre −6,06×10⁻⁵ et −3,74×10⁻⁵ mm.

C'est une différence de flèche résiduelle dans le plan, nulle à l'appui encastré idéal et maximale au centre. Ce n'est pas un décalage rigide, ni une oscillation d'une couche à l'autre. Les appuis idéaux restent une hypothèse de modèle : PRO117 a déjà borné le raffinement collé au bord, et cet essai ne change pas les conditions d'appui. Aucune solution indépendante, analytique ou issue d'un autre modèle, n'existe pour cette plaque. Le prochain calcul compare encore deux maillages du même solide Code_Aster.

La plasticité fictive reste concentrée près des faces : PRO119 attribue environ 74 % de l'intégrale de PEEQ aux deux tranches extérieures, soit 25 % du volume. Cela explique qu'une flèche puisse changer quand on raffine Z, sans que le profil d'UZ oscille. Cela ne désigne pas à lui seul la couche suivante.

## Essai retenu

**Hypothèse.** La flèche résiduelle qui dépasse 1 % est encore portée par les éléments intérieurs de 1,0 à 1,25 mm, pas par un nouveau pas de temps ni par un nouveau doublement uniforme des couches.

**Seule entrée changée.** À partir du maillage PRO118, 3 136 C3D20, 16 couches Z et pas maximal 0,0125 : couper une fois, de façon imbriquée, les éléments dont l'arête dans le plan vaut au moins 1 mm. On ne change ni les couches Z, ni la bande déjà raffinée au bord, ni le pas, ni le matériau fictif, ni les appuis, ni la pression, ni l'histoire charge-décharge.

Le quart a 14 intervalles d'élément dans chaque direction du plan. Les nœuds montrent 12 pas de 0,625 mm et 4 pas de 0,5 mm sur le quart, donc des éléments d'environ 1,25 et 1,0 mm. Le nombre exact d'éléments doit être écrit avant Docker. **Au-delà de 8 000 C3D20, la préparation s'arrête et aucun conteneur n'est lancé.**

**Coût.** PRO118 a pris 1 316 s pour 3 136 éléments, budget 1 800 s. Une augmentation de l'ordre de deux à deux fois et demie ferait visée 40 à 70 min, sans garantie. **Budget maximal : une tentative, 4 CPU, 6 Gio, quatre threads, 5 400 s.** Dépassement, erreur ou extraction incomplète = résultat défavorable, sans second essai.

**Seuils, fixés avant le calcul.**

- Aux temps 1 et 2, vecteur déplacement sur toutes les positions communes du maillage PRO118 après réflexion, sans retirer les nœuds d'appui. Norme de la différence / amplitude maximale commune ≤ **1 %**. Plancher d'amplitude 10⁻⁶ mm.
- Bilans normalisés de force et de moment ≤ 1 %, sinon le calcul est invalide et non pas « suffisant ».
- Historique inchangé : 160 incréments, pas maximal 0,0125.
- Contraintes et PEEQ : valeurs et positions conservées, hors critère. Deux maxima en des points différents ne tranchent pas.

Succès nommé seulement `interior_displacement_criterion_met`. Convergence globale et qualification restent `not_evaluated`.

**Si l'essai échoue.** Un écart encore supérieur à 1 % après décharge, avec une flèche du même signe au centre, veut dire que couper les grands éléments intérieurs ne porte pas cet écart. On ne lance pas alors 32 couches uniformes, on ne modifie pas le pas, et on n'en déduit pas un montage réel. La question suivante, séparée et elle aussi bornée, serait un regroupement des couches vers les deux faces, là où se trouve l'intégrale de PEEQ, avec les mêmes positions communes. Les grandes rotations combinées à la plasticité, et la qualification d'un cadre réel, restent en dehors de cette décision.
