# Lot E — Dessiner pour le lieu et la série

Vérification du 24 décembre 2026, sous Linux. E1 et E2 sont faits ; E3, E4 et E5 restent à faire.

## Ce qui change

- **Besoin explicite (E1).** Chaque situation porte son nom, la position des yeux, la cible et, si on le souhaite, une limite : « au plus » ou « au moins » tant de pour cent de la cible visible, avec une tolérance en points. Le tout est enregistré avec la mesure dans `project.json` (clé `privacy`, schéma 2). Une mesure enregistrée avant ce lot reste lisible, comme une situation sans limite.
- **Verdict.** Sans limite : « Mesuré, objectif non défini ». Avec limite : « Besoin tenu », « Besoin non tenu », ou « À revoir » quand l'écart à la limite est plus petit que la tolérance. La fiche de décision reprend ce verdict : un besoin non tenu bloque la question « Remplit-il son usage ? ».
- **Situations nommées (E2).** Jusqu'à huit : debout, assis, rue, étage, passage le long du panneau. La moins favorable est signalée. La part visible est répartie entre les ajours, les joints et le tour du panneau.
- **Conseil selon la fuite.** Densifier le motif, fermer les joints ou revoir l'implantation, selon l'endroit où la cible se voit le plus.
- **Saisie conservée.** Les situations saisies mais pas encore mesurées sont retrouvées en revenant d'un autre écran. Elles ne survivent pas à la fermeture de l'application.

## Une mesure exacte à la place du doublement de résolution

La recette demandait de doubler la grille de rayons près de la limite. Essayé sur 152 cas, ce doublement n'est pas fiable : à 60 × 40 rayons l'erreur atteint 2,5 points, et doubler la grille ne la révèle pas dans 22 cas. La part visible est donc calculée exactement, par surfaces : la cible moins l'ombre portée du métal, épaisseur comprise. Le lancer de rayons ne sert plus que dans les tests, comme contrôle indépendant. Une vue demande au plus 20 ms.

Pour un passage, la position la plus défavorable est cherchée tous les 25 mm (161 positions au plus), aux alignements avec les joints, puis affinée. Écart avec une recherche tous les 5 mm : 0,03 point au plus, en 2 s au plus.

## Contrôles

| Contrôle | Résultat |
|---|---|
| Suite Python | 2 656 réussis, 1 ignoré |
| Tests d'interface | 811 réussis |
| Contrats Rust | 4 tests, 107 opérations (4 manquaient avant ce lot) |
| Recettes navigateur | besoin d'intimité 19 points, accessibilité 17, espace de travail 11, parcours 12 |
| Recette E1 | 16 % échoue pour 15 % sans tolérance ; joint, hauteur, panneau et épaisseur périment la mesure (tests) |
| Recette E2 | plaque pleine, cadre seul, poteau masquant, jour entre deux plaques (tests) |

Revu dans l'application installée, dans un affichage séparé, sur deux panneaux avec un joint de 40 mm :

- situation renommée, détour par le dossier d'atelier, retour : bloc ouvert et saisie intacte ;
- sans limite, 43,9 % visibles : « Mesuré, objectif non défini » ; limite de 45 % : « Besoin tenu » ; limite de 15 % : « Besoin non tenu », fiche « Bloqué », conseil « Densifier le motif devant la cible » ;
- poteau de 0 mm : 47,6 %, dont 3,6 % par les joints ;
- passage : 80,8 % au plus défavorable, surtout autour du panneau ;
- intervalle modifié : « Mesure périmée », y compris après retour à la valeur d'origine.

## Réserves

- Les limites et tolérances saisies sont des choix de l'utilisateur ; aucune valeur n'est proposée comme norme.
- La mesure ignore végétation, reflets, éclairage et mouvements de l'observateur en hauteur.
- La cible est un rectangle vertical parallèle au panneau.
- Pas de comparaison avec une photo ou une mesure sur site. Pas d'essai au lecteur d'écran, ni sous macOS ou Windows.
- Changer l'intervalle d'un projet dont le dessin couvre plusieurs panneaux change ses proportions : l'analyse est alors refusée, sans déformer le dessin. E3 doit proposer l'adaptation.
