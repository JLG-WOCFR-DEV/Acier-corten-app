# G8 — non-linéaire expérimental, 24 septembre 2026

Ce calcul ne décrit pas la tôle de l'utilisateur. La qualification physique reste `not_evaluated`. Les coques DKT de Code_Aster et S6 de CalculiX qui servent au panneau n'ont pas reçu de drapeau supplémentaire.

## Versions installées

- CalculiX : l'image `oxypanel-calculix:2.20` répond `This is Version 2.20`. Le manuel utilisé est Guido Dhondt, *CalculiX CrunchiX User's Manual*, version 2.20, 31 juillet 2022, <http://www.dhondt.de/ccx_2.20.pdf>.
- Code_Aster : l'image `simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435` contient le paquet `code-aster-18.1.0`, branche `v18.1.0`, date interne `09/07/2026`. Le document d'élément consulté est le manuel U3.12.01 servi par <https://code-aster.org/doc/default/fr/man_u/u3/u3.12.01.pdf>, daté du 24 juillet 2015, révision `7e79b180a3bd`. L'image ne contient pas ce PDF. L'écart de date est conservé : le texte cité est celui publié à cette URL, pas une reconstitution de la 18.1.0.

## Ce que ces textes autorisent

CalculiX 2.20 ne connaît pas d'unités. Le manuel, section 3, demande un système cohérent. Ici : mm, N, MPa, s.

L'élément S6 est un triangle à six nœuds, développé en coins tridimensionnels (section 6.2.13). Ce n'est pas l'élément du calcul ci-dessous. L'élément retenu est le brique C3D8, pour une traction uniaxiale homogène.

`*PLASTIC` définit une plasticité incrémentale et doit suivre `*ELASTIC` (section 7.100). Sans `NLGEOM`, la décomposition est additive (section 6.8.8). Avec `NLGEOM`, elle est multiplicative et la courbe donne la contrainte de von Mises vraie en fonction de la déformation plastique logarithmique (section 6.8.7). `*STATIC` est quasi statique (section 6.9.1). `NLGEOM` active la déformation de Lagrange, les incréments et Newton ; les contraintes imprimées sont les contraintes de Cauchy (section 7.118). Le flambement linéaire est une autre procédure, `*BUCKLE` (section 6.9.4). Une divergence d'incrément n'y est pas un facteur de flambement. Aucun `*BUCKLE` n'a été lancé.

Le mot « follower » n'apparaît pas dans ce manuel. En linéaire, les charges ne se modifient pas entre elles. En `NLGEOM`, le point de vue est lagrangien. Les forces nodales du cas uniaxial sont des forces nominales, comparées à la section d'origine.

`*ELASTIC` garde le potentiel quadratique en déformation (section 6.8.1). Le modèle de Ciarlet, pour les grandes déformations élastiques, porte un autre nom, `CIARLET_EL` (section 6.8.2). Il n'est pas utilisé. La référence grande déformation retenue est donc Saint-Venant-Kirchhoff uniaxial, coefficient de Poisson nul : allongement λ, déformation de Green ½(λ²−1), second Piola-Kirchhoff E fois cette déformation, force nominale λ fois cette contrainte fois l'aire d'origine.

Code_Aster U3.12.01 : seules les modélisations DKT et DKTG ont des possibilités non linéaires matériau, par `STAT_NON_LINE`, avec les lois de contraintes planes. Les déformations admises sont `PETIT` et `PETIT_REAC`. Le document dit que `PETIT_REAC` n'est qu'une approximation des grands déplacements et qu'il faut de très petits incréments. Pour les grands déplacements et surtout les grandes rotations, il recommande `COQUE_3D` avec `DEFORMATION='GROT_GDEP'`. Les jeux DKT linéaires du panneau, opérateur `MECA_STATIQUE` et matériau `ELAS`, ne sont pas devenus non linéaires.

## Protocole fixé avant les calculs

Matière fictive, nommée comme telle : module 210 000 MPa, Poisson 0, limite 250 MPa, écrouissage nul. Barre de 10 mm de côté et de 10 mm de long. Tolérance relative 1 % de l'allongement élastique à la limite, ou de la force de référence.

Sous la limite, après retour à force nulle, l'allongement résiduel est nul. Au-delà, la décharge élastique depuis la limite laisse l'allongement imposé moins l'allongement élastique à la limite. L'équilibre demande que la somme des réactions axiales reste sous 1 % de la force de limite, 25 000 N.

La petite déformation géométrique est un allongement de 0,1 %. La grande est 20 %, sans plasticité. Le cas combiné grande déformation et plasticité n'a pas de formule propre : il n'est pas lancé. La fatigue n'a pas de spectre, d'assemblage ni de méthode : un nombre de cycles ne devient pas une durée de vie.

## Résultats CalculiX 2.20

Les fichiers complets sont dans `artifacts/grok-suite/G8-20260924/`. Le résumé léger est [G8-SYNTHESE.json](../implementation/G8-SYNTHESE.json). Huit incréments sont imprimés pour chaque charge-décharge, quatre ou cinq pour la grande déformation. Aucun incrément non calculé n'est ajouté.

| Cas | Attendu | Obtenu |
|---|---:|---:|
| Sous la limite, résidu | 0 mm | 1,6×10⁻⁶⁴ mm |
| Au-delà, un élément, résidu | 0,01190476 mm | 0,01190476 mm |
| Au-delà, quatre éléments, résidu | 0,01190476 mm | 0,01190476 mm |
| Petite déformation, force `NLGEOM` | 21 031,51 N | 21 031,51 N |
| Grande déformation linéaire | 4 200 000 N | 4 200 000 N |
| Grande déformation `NLGEOM` | 5 544 000 N | 5 544 000 N |
| Même cas, incréments directs | 5 544 000 N | 5 544 000 N |

Les résidus et les forces restent dans la tolérance. L'équilibre axial aussi. Le pas direct et le pas automatique donnent la même force. Aucun calcul n'a divergé, et aucun n'est appelé flambement.

## Ce qui reste fermé

Le cas combiné est `blocked`. La fatigue est refusée. Code_Aster 18.1.0 n'a pas exécuté ce protocole. Le panneau, ses appuis et sa matière réelle ne sont pas concernés.
