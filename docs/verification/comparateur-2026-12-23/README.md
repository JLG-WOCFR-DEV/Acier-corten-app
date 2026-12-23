# D4 · Comparateur

23 décembre 2026. Tâche D4 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

## Ce qui change

- **« Comparer avant et après »** dans la barre d’une proposition, avant de l’appliquer ou de l’abandonner.
- **« Comparer deux projets »** montre aussitôt les deux découpes, sans devoir lancer un calcul.
- **Trois présentations** : côte à côte, volet coulissant (à la souris ou au curseur), différence seule.
- **Un seul cadrage en millimètres** pour les deux dessins : zoom, déplacement et pointeur sont communs. « Écart suivant » cadre chaque ajout ou retrait au même endroit des deux côtés.
- **Un tableau des mesures** : valeurs A et B, écart signé avec son unité, origine de la mesure.
- **Vues 3D appariées** : la caméra, le champ et son échelle étaient déjà communs. S’ajoutent la projection, la coupe, la lumière, la finition, les charges, le maillage, la référence et l’échelle de flèche.

## Quand l’écart est désactivé

Les deux valeurs restent lisibles. L’écart est remplacé par « Écart désactivé » et la raison.

| Situation | Effet | Raison affichée |
|---|---|---|
| Formats différents | Pas de volet ni de différence ; côte à côte à la même échelle | Les deux formats |
| Seuils de contrôle différents | Pas d’écart sur le nombre de constats | Le seuil et ses deux valeurs |
| Appuis, charges, unités, matière, solveur ou méthode différents | Pas d’écart mécanique, pas de vues 3D superposées | Chaque condition, avec ses deux valeurs |

Le moteur décide seul de la compatibilité ; l’interface ne fait qu’afficher sa réponse. Une exception existait déjà : la flèche normale reste comparable quand seuls la découpe ou les appuis diffèrent.

## Défauts trouvés pendant la revue

| Défaut | État |
|---|---|
| Une correction appliquée affichait 522 constats, contre 443 annoncés par la proposition, pour le même dessin | Corrigé : 443 dans les deux cas. Présent avant D4. Écrit avec neuf décimales, le contour mettait en défaut le calcul d’érosion, qui signalait 79 fausses languettes |
| Un arrêt de recherche pouvait attendre la fin d’un calcul en cours | Corrigé. Présent avant D4, trouvé par un test qui échouait 9 fois sur 100 ; 0 sur 160 depuis |
| La croix des deux grands dialogues ne répondait pas au clic : la barre de défilement la couvrait | Corrigé. Présent avant D4 pour « Comparer deux projets » |
| La barre de défilement de la page traversait ces mêmes dialogues | Corrigé. Présent avant D4 |
| Un choix de calcul au nom long faisait défiler le dialogue de côté | Corrigé. Présent avant D4 |
| Tirer le volet sélectionnait le dessin en bleu | Corrigé |
| « Écart suivant » se déplaçait sous le pointeur après le premier clic | Corrigé |
| Des éclats de calcul de 10⁻¹³ mm² comptaient comme du métal retiré | Corrigé : ignorés sous 0,001 mm² |
| Une photo et sa version corrigée passaient pour contrôlées selon des règles différentes | Corrigé |

Un projet déjà corrigé garde ses constats enregistrés jusqu’à sa prochaine analyse.

## Vérification

Revu dans l’application installée, sans écran, sur des copies de test :

| Contrôle demandé par D4 | Résultat |
|---|---|
| Un pont au même endroit dans les deux vues | Pont tracé sur une photo de 1 200 × 1 800 mm : même cadre à X 668,4, Y 136,4 mm, de chaque côté |
| Écart signé, unité, origine | Masse 26,484 → 26,500 kg, +0,0155 kg, « Surface du dessin × épaisseur × masse volumique » |
| Appuis et charges incompatibles | « Appuis : A pourtour encastré, B bord inférieur encastré », « Pression : A 0,00001 MPa, B 0,00002 MPa » |
| Unités incompatibles | Vu avec un cas écrit pour le test : le moteur n’enregistre qu’un système d’unités |
| Coupe, lumière et échelle communes | Coupe Y placée à 0 mm et finition changées d’un seul côté : les deux vues suivent |

Les vues 3D viennent de deux calculs Code_Aster réels et identiques. Le calcul refusé est synthétique : aucun solveur n’est installé sur cette machine.

Vus aussi : thème sombre, 200 %, 960 × 540, fermeture et retour du focus.

Tests : 770 tests de l’interface, dont 7 propres au comparateur ; parcours de navigateur, dont 19 contrôles propres au comparateur à deux tailles (Chromium sans fenêtre) ; suite Python complète. Le bundle passe à 2 186 Kio, budget relevé de 2 170 à 2 187 avec sa raison.

Non vu : écran réel, macOS, Windows, lecteur d’écran.

## Limites

- Pas de carte 3D de la différence entre deux champs : les maillages ne coïncident pas. Les deux champs se lisent côte à côte, à la même échelle.
- La lumière est commune, mais reste en studio dès qu’un champ de résultats est affiché.
- L’origine d’une mesure nomme la méthode et la révision. Les seuils restent provisoires tant qu’Oxymax ne les a pas confirmés.
- Deux projets de formats différents se comparent par leur coin haut gauche, sans recalage du motif.
