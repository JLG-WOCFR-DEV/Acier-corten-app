# D5 · Rendu matière

23 décembre 2026. Tâche D5 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

Les scans, les textures en millimètres et le jardin existaient. D5 ajoute une lumière, corrige ce qui gênait la lecture et prouve que rien de tout cela n’atteint le projet.

## Ce qui change

- **Trois ambiances** : « Studio neutre », « Studio, lumière rasante » (12° au-dessus de la face, venue de la gauche) et « Jardin ».
- **« Placer à contre-jour »** dans les réglages du soleil : le panneau tourne le dos au soleil, l’heure ne change pas. Le texte dit si la face est éclairée, rasée ou à contre-jour.
- **Papier du studio en gris moyen**, aux bords fondus. Sur l’ancien papier clair, un panneau blanc RAL 9010 se confondait avec le fond.
- **Arête visuelle** de 0,4 mm au plus entre chant et face. C’est un effet de lumière dans le rendu du chant : aucun sommet ne bouge. Elle s’efface quand elle devient plus fine qu’un pixel.
- **« Aspect indicatif »** ouvre la légende de la vue et figure sur l’image exportée.
- **Bouton « Repères »** : masque les numéros des constats, qui cachaient la matière sur un panneau chargé.
- **Gravité des constats en 3D** : une erreur est un disque plein, comme sur le plan 2D (limite laissée par D3).
- **Vue étroite** : la légende prend sa propre ligne au lieu de couvrir le haut du panneau.

Changer de lumière ne recompose plus les textures.

## Contrôles de la feuille de route

| Contrôle | Preuve |
|---|---|
| Les ajours traversent à angle rasant | Panneau de 3 mm vu à 8° de son plan, en noir puis en blanc : au centre d’un rond de 200 mm, d’un carré de 160 mm et d’une fente de 40 mm, la lumière est identique au point près. On voit donc le fond, pas la tôle. Vrai dans les trois ambiances |
| L’épaisseur est respectée | Une fente de 8 mm se ferme sous 20,6° pour 3 mm d’épaisseur : fermée à 12°, ouverte à 35° |
| Le chanfrein ne modifie aucune cote | Test : le programme de sommets reste intact, l’arête n’agit que sur l’éclairage |
| L’échelle des grains est verrouillée | Test : même période en millimètres sur trois formats, de 200 × 300 à 1 500 × 3 000 mm |
| Patine, heure et lumière ne changent ni DXF, ni masse, ni résultat | Dans l’application installée, sur la copie d’un projet calculé avec Code_Aster : lumières, trois heures, contre-jour, stades de patine et thermolaquage. Les 146 fichiers du projet, DXF et résultats compris, ont la même empreinte avant et après. Masse affichée inchangée : 6,359 kg. Un test vérifie aussi qu’aucun service ni export ne lit l’apparence |

## Défaut trouvé pendant la revue

L’analyse d’une photo pouvait s’arrêter sur un fichier introuvable. Pendant le nettoyage d’un tracé, le moteur retire un fichier avant d’écrire le suivant ; la surveillance de sa taille pouvait passer entre les deux. Présent avant D5, vu une fois, corrigé à part avec son test.

## Vérifications

| Vérification | Résultat |
|---|---|
| Tests Python | 2 618 réussis, 1 ignoré |
| Tests de l’interface | 775 réussis |
| Recette `materialLight` | 23 contrôles, sur la carte graphique (GTX 1070) |
| Autres recettes de navigateur | Toutes réussies |
| Application installée | Revue sans écran, en 1440 × 940 et 960 × 540 |
| Taille | 2 187,9 Kio ; budget 2 187 → 2 190 |

## Complément : Corten plus riche et évolution sur un an

Même jour, après D5. La rouille était trop unie. L’image de référence fournie a servi d’inspiration seulement : elle n’est ni copiée ni conservée dans le dépôt.

- **Matière** : la couche de rouille vient du scan Rust009 d’ambientCG (CC0), la patine reste Rust004. Par-dessus, l’application compose des nuages brun sombre, des dépôts dorés en grain et des restes de calamine, avec leur relief.
- **« Voir un an d’évolution »** : la tôle passe de la livraison à un an, étape par étape. Les nuages et les dépôts restent aux mêmes endroits d’une étape à l’autre.
- **Légende et image exportée** : elles nomment l’étape visible sur la tôle. Pendant la préparation de l’étape suivante, la légende l’annonçait déjà ; corrigé, avec un contrôle qui échoue sans la correction.
- **Coupures droites dans la rouille** : elles venaient d’un tirage pseudo-aléatoire imprécis sur la carte graphique, remplacé par un calcul entier exact.

| Vérification | Résultat |
|---|---|
| Tests de l’interface | 776 réussis |
| Recette `materialLight` | 25 contrôles, en rendu logiciel |
| Autres recettes de navigateur | Toutes réussies |
| Application installée | Évolution rejouée sur le projet calculé : six étapes, légende et tôle en accord ; les fichiers du projet sont identiques avant et après |
| Taille | 2 192,1 Kio ; budget 2 190 → 2 194 |

La version finale de la recette n’a pas pu finir sur la carte graphique : sa mémoire était occupée par d’autres programmes et la vue 3D s’arrêtait à un endroit différent à chaque essai. La version précédente, sans le contrôle de la légende, y était passée.

Les durées d’exposition et les teintes sont indicatives : elles ne prédisent pas la patine d’un site et restent à confirmer avec l’atelier.

## Limites

- L’application installée a été revue en rendu logiciel. Pas encore vue sur un écran réel, ni sur macOS ou Windows.
- La plaque ne reçoit pas d’ombre portée sur elle-même : l’épaisseur d’un ajour n’est pas assombrie par son propre bord.
- Les teintes et les patines restent à confirmer avec l’atelier.
- Mettre le claustra dans son site (distance, hauteur des yeux, photo) relève de D6.
