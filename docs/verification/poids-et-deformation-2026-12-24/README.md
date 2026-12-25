# Lot G — Montrer le poids, la déformation et ce que valent les chiffres

Vérification du 24 décembre 2026, sous Linux. G1 à G6 sont faits.

Les appuis des calculs sont idéaux. Aucune valeur d'Oxymax n'a été confirmée : nuance, limites et seuils restent provisoires. Le code de calcul gelé n'a pas été modifié.

## Ce qui change

| ID | Dans l'application | Ce qui est garanti |
|---|---|---|
| G1 | Carte « Masse et charges », dans Mécanique et Résultats | Surface, épaisseur, densité et sa source, masse de tôle, poids réellement appliqué. Les accessoires non pesés restent inconnus, donc la masse posée aussi. Le poids de référence n'est pas ajouté au calcul. |
| G2 | Trois fiches : manutention à plat, tôle dressée, pose de site | Les deux premières se calculent et se rejouent. La troisième est marquée « estimation seulement ». Un pourtour encastré ne la remplace jamais. |
| G3 | Déformée au repos, réelle ×1 ou amplifiée, contour au repos, sonde au maximum, coupe | L'amplification ne change aucun chiffre. Un déplacement invisible à ×1 est expliqué. Un calcul inachevé montre le modèle seul et la raison. |
| G4 | Jusqu'à trois renforts distincts, longueur maximale de pont, zones protégées | Chaque solution est recalculée séparément. Une solution identique n'est jamais ajoutée pour faire nombre. |
| G5 | Cartes comparées en flèche, masse, longueur visible et coupe ajoutée | Les solutions refusées passent en dernier avec leur motif. Celle qu'une autre égale ou dépasse partout le dit. Les épaisseurs et montages, estimés par une poutre, restent à part. |
| G6 | Tableau « Ce que valent ces chiffres » | Flèche, contrainte locale, flambement, retour après décharge, déformation permanente et voile ont chacun leur état. |

## Mesures

Écart entre les deux feuilles pilotes : 7,065 g, comme prévu. La finition graphique ne change pas la masse.

**03-feuillage**, posé à plat sur ses bords, sous son poids. Flèche de départ : 0,1873 mm. Flèche visée : 0,1573 mm. Maille de 3 mm, une seule maille.

| Solution | Flèche | Masse ajoutée | Barre visible | Coupe ajoutée |
|---|---|---|---|---|
| Liaison courte | 0,1419 mm | 4,8 g | 15,2 mm | 0 mm |
| Congés de 6 mm (masse minimale) | 0,1562 mm | 2,8 g | aucune | −31 mm |
| Grande barre (flèche minimale) | 0,1408 mm | 18,3 g | 54,3 mm | +55 mm |

La grande barre ne gagne que 1 % de flèche sur la liaison courte, pour près de quatre fois plus de métal. L'écran montre donc la liaison courte en premier. Avec une limite de 50 mm, la grande barre est refusée et il reste deux solutions.

| Cas de G6 | Flèche | Contrainte locale |
|---|---|---|
| Coupon de 400 mm dressé, mailles 12, 6 et 3 mm | 0,0614 mm, confirmée (0,57 % entre les deux dernières) | 5,9 → 8,0 → 10,7 MPa : non convergée |
| 900 × 1 800 mm, mémoire limitée à 1 100 Mo | 0,0010 mm à 24 mm, non confirmée : la maille de 12 mm a été arrêtée | non calculée |
| 900 × 1 800 mm, mémoire limitée à 700 Mo | aucune : arrêt au premier maillage | non calculée |

Chiffres complets : [g-mesures.json](g-mesures.json).

## Défauts trouvés en ouvrant l'application installée

Les tests ne les avaient pas vus. Tous sont corrigés.

- **Bloc « Étude de stabilité » recopié** en pile dans les résultats. Le défaut existait avant ce lot.
- **Fausse flèche** de −0,0000000001 mm sur une tôle dressée : c'était l'arrondi du calcul. L'écran dit maintenant que la tôle reste dans son plan.
- **Solutions périmées** : après l'application d'un renfort, les autres restaient proposées et leur application échouait avec un message inquiétant. Elles restent lisibles, sans bouton, et l'écran demande de relancer la recherche.
- Dessin mal placé sous un calcul inachevé, mention « à confirmer » écrite deux fois, résumé de recherche sans le nom de la solution qu'il décrit.

## Écran de secours

Ajouté en même temps : si l'affichage plante, la fenêtre montre un message et un moyen d'en sortir, au lieu de rester blanche. Vérifié dans le navigateur (10 points), pas provoqué dans l'application installée.

## Contrôles

| Contrôle | Résultat |
|---|---|
| Suite Python | 2 848 réussis, 1 ignoré |
| Tests d'interface | 862 réussis, et le test qui pilote le navigateur |
| Contrats Rust | 4 tests |
| Recettes navigateur | accessibilité 17 points, espace de travail 12, parcours 11, écran de secours 10, site 12, planche 17, vues liées 20, session 17 |
| Format, analyse statique, taille | réussis ; 2 342,7 Kio pour un budget relevé à 2 344 |

**Revu dans l'application installée**, sur un écran invisible :

- fiches de cas, cartes de masse, tableau de validité, sur le coupon et sur le 900 × 1 800 interrompu ;
- déformée au repos, à ×1 et amplifiée, sonde inchangée par l'amplification, coupe par la liaison ;
- recherche sans limite (trois solutions) puis limitée à 50 mm ; choix d'une carte, application, annulation, rétablissement, fermeture puis réouverture ;
- recalcul du feuillage renforcé : 0,1419 mm, la valeur annoncée par la carte ;
- déformée et résultats en thème sombre à 1 000 px de large, Mécanique en thème sombre.

**Couvert par les tests seulement** : surcharge de manutention et nouveau constat qui écartent une solution, solution « à calculer » faute de mémoire, traverses pesées.

## Réserves

- **Écran réel** : tout a été vu sur un écran invisible, sous Linux. macOS, Windows et lecteur d'écran n'ont pas été essayés.
- **Étude de convergence avec Code_Aster** sur le feuillage renforcé : la maille de 3 mm aboutit (0,1344 mm), celle de 1,5 mm est refusée pour précision insuffisante. L'écran l'annonce et laisse la flèche « non confirmée ». Cause non cherchée : ce code est gelé.
- **Changer d'avis après avoir appliqué** un renfort demande une nouvelle recherche, même après « Annuler ».
- **Autres solutions** : seule la piste principale reçoit la correction automatique des constats de découpe. Les constats des autres sont affichés. Levé le 25 décembre, voir [I4](../suite-2026-12-25/README.md#i4--petits-restes).
- **Vue 3D d'aperçu** : elle ne montre le renfort qu'une fois appliqué. Le dessin 2D le montre dès la proposition.
