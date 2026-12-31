# Lot H — Vérifier le gain pour l'utilisateur

État au 24 décembre 2026, sous Linux.

**Le gain humain n'est pas mesuré.** Aucune personne n'a encore fait les parcours chronométrés, la lecture à l'aveugle ou les mesures sur pièces. Tout est prêt pour ces trois étapes : voir le [mode d'emploi](../../../benchmarks/claustras-oxymax/pilote-h/README.md). Ce rapport donne le temps du moteur seul et la recette sur une installation propre.

| ID | État | Reste à faire |
|---|---|---|
| H1 | Moteur mesuré : 5 familles, 3 passes, 2 versions. Temps d'opérateur : **non mesuré** | 30 séances chronométrées |
| H2 | Plan alterné, chronomètre et bilan prêts, deux briefs inédits réservés | Les faire avec une personne habituée |
| H3 | Pages de lecture à l'aveugle et décompte prêts | Trois lecteurs |
| H4 | Fiche de mesure et bilan prêts, critères proposés | L'accord de l'atelier, puis les pièces |
| H5 | Recette passée sur une installation propre, sans réseau ni accès au poste de développement | Vérification sur matériel réel |

## Temps du moteur (H1)

De l'import de l'image au dossier relu, sans personne ni écran. Médiane de trois passes, plage entre parenthèses. Version du 17 décembre (`f0eb4b6`) contre version du 24 (`940175e`).

| Dessin | 17 décembre | 24 décembre | dont DXF relu | dont relecture | Points cochés |
|---|---|---|---|---|---:|
| feuillage | 41,2 s (35,0–50,9) | 35,8 s (29,6–44,3) | 8,4 s | 18,3 s | 38 |
| bambou | **arrêt** aux îlots, après 22,4 s | 279,7 s (262,6–285,7) | 49,0 s | 191,9 s | 179 |
| vagues | 13,8 s (11,0–14,2) | 10,2 s (9,5–11,3) | 2,8 s | 3,9 s | 11 |
| treillis | 101,3 s (93,5–114,1) | 91,0 s (88,4–107,1) | 8,6 s | 70,7 s | 100 |
| ramures | **arrêt** aux îlots, après 7,3 s | 122,3 s (101,2–138,5) | 33,5 s | 57,1 s | 74 |

- **Le gain visible est la réussite, pas la vitesse.** L'ancienne version s'arrête sur le bambou et les ramures. La nouvelle termine les cinq. Une personne pouvait sans doute contourner l'arrêt en réimportant l'image par l'import ordinaire, qui sait retirer les petits îlots. Le script ne l'essaie pas.
- Sur les trois dessins terminés par les deux, l'écart reste dans le bruit de la machine, qui servait à autre chose en même temps.
- **La relecture domine.** Chaque point coché est une commande complète. Sur les dessins denses, elle prend 47 à 78 % du temps du moteur.
- Pour le bambou, proposer deux variantes prend 4 à 5 s de plus. Une seule configuration a été mesurée, pas 0, 1 et 2 variantes sur chaque famille.
- Ces temps ne comptent ni lecture, ni réflexion, ni saisie. Le moteur tourne dans un seul processus, alors que l'application en ouvre un par commande.
- Les temps d'IA du [banc de retouches](../../../benchmarks/claustras-oxymax/raster/README.md) ne sont pas comparables : autre étape, autre machine, autre mesure.

- La mesure s'arrête au commit `940175e`. Les deux correctifs suivants (texte du dossier, bouton « Relier les îlots ») n'y sont pas.

Chiffres complets : [h-mesures.json](h-mesures.json).

### Relecture par type de constat

Depuis `8b8b446`, une seule réponse vaut pour tous les constats du même type sur un panneau. La liste point par point reste disponible, avec les numéros du dessin.

| Dessin | Points | Réponses | Un par un | Par type |
|---|---:|---:|---|---|
| feuillage | 38 | 13 | 18,3 s | 8,9 s (7,1–13,1) |
| bambou | 179 | 14 | 191,9 s | 8,4 s (7,8–13,1) |
| vagues | 11 | 7 | 3,9 s | 3,8 s (3,2–5,0) |
| treillis | 100 | 9 | 70,7 s | 6,5 s (5,2–8,7) |
| ramures | 74 | 15 | 57,1 s | 13,2 s (8,8–13,4) |

- « Un par un » reprend le tableau ci-dessus. « Par type » : médiane de trois passes sur la relecture seule. Refaites le même jour à l'ancienne manière, feuillage et vagues prennent 19,3 et 4,7 s.
- Le gain vient des dessins denses. Sur les vagues, presque chaque constat est seul de son type : l'écart ne dépasse pas le bruit.
- Dans l'application installée, écran invisible, le bambou demande 9 cases pour la découpe au lieu de 174, soit 20 s de machine, puis 5 pour le dossier.
- Ce temps ne compte pas le regard. Répondre pour 50 points d'un coup ne dit pas que les 50 ont été regardés. L'application montre l'étendue des mesures et mène au plus étroit ; le reste revient à la personne.

## Recette sur une installation propre (H5)

L'installation tournait dans un bac à sable sans réseau, où le dossier de développement était caché.

| Étape | Résultat |
|---|---|
| Restaurer un projet fait et sauvegardé par la version du 17 décembre | Même source, même révision, mêmes 178 constats, réanalyse identique |
| Traiter le bambou | 17 miettes retirées, 1 pont, une seule pièce |
| Comparer deux variantes | 2 retenues sur 9 essayées, 9 et 16 constats, comparées avec les mêmes règles |
| Publier et consulter le dossier hors ligne | 18 fichiers, 179 points relus, archive vérifiée |
| Revenir à la version précédente | Elle ouvre une copie de la variante et une copie du projet publié. Les originaux n'ont pas changé |

**Lecture par un tiers.** Un lecteur automatique (un agent sans connaissance du projet, pas une personne) n'a reçu que le dossier. Il a retrouvé le dessin, les cotes, la quantité et le fichier à couper. Mais il a dû fouiller les fichiers techniques pour découvrir les 173 constats et un col de 0,25 mm pour 8 mm demandés. La demande de devis ne citait que les limites, ce qui se lisait comme « respecté ». C'est corrigé ci-dessous. Le dossier corrigé n'a pas été relu par un tiers.

## Défauts trouvés et corrigés

- **Bambou et ramures sans issue.** Le tracé laissait de minuscules miettes de métal, jusqu'à 66 sur les ramures. Aucun pont ne peut s'y accrocher, et l'export restait refusé. Elles sont retirées à l'import, avec un message et une étape annulable. Pour les anciens projets, « Relier les îlots » les retire.
- **Bouton « Relier les îlots »** : il répondait « Format refusé » à chaque clic depuis le panneau des constats. Seul l'essai dans l'application installée l'a montré.
- **Dossier trompeur** : la première page et la demande de devis donnent maintenant le nombre de constats, la plus petite cote mesurée face à chaque limite, et ce que l'atelier doit encore confirmer. Les archives déjà publiées restent valides.
- **Nuance contradictoire** : le profil atelier, le brief, le calcul et la fiche de pliage ont chacun leur nuance, et rien ne signalait un écart. L'auteur le voit maintenant en revoyant le dossier, et l'atelier le lit en première page et dans la demande de devis. Une nuance normalisée écrite dans le brief sert aussi au calcul, au lieu du S355J2W par défaut.
- **Mots du dossier** : « gel », « kerf », « Provenance » et « Décisions locales » ont disparu des pages lues par l'atelier. La première page donne le format, l'épaisseur et la nuance demandée. Les archives publiées avec l'ancien texte restent valides. « Banc de mesure » et « S355 fictif », cités comme un défaut, étaient des valeurs fictives de notre script, pas des mots de l'application.
- **Analyse lente des dessins denses** : 9,7 s → 3,9 s sur le bambou, avec exactement les mêmes constats sur les cinq images.
- **Bords en marches d'escalier** : le bambou et les ramures étaient tracés en suivant les pixels, avec environ 1 100 et 500 petites marches dans le métal. L'image est maintenant nettoyée puis tracée comme à l'import ordinaire. Voir ci-dessous.
- **Copie neuve du dépôt** : la construction échouait sans les fichiers de calcul du navigateur, absents de git.

### Contours tracés depuis une image

![Bambou en haut, ramures en bas, avant à gauche et après à droite, fenêtre de 40 mm](contours-avant-apres.png)

Mesure du 25 décembre sur les cinq images, panneau de 400 × 400 mm, après l'import et avant toute correction.

| Dessin | Segments du contour | Marches | Constats |
|---|---|---|---|
| bambou | 7 190 → 1 925 | 1 098 → 0 | 170 → 126 |
| ramures | 5 702 → 1 696 | 518 → 0 | 71 → 58 |
| feuillage, treillis, vagues | inchangés | 0 | inchangés |

- Une partie des constats du bambou et des ramures venait des marches, pas du dessin : les pointes fines des ramures passent de 21 à 4.
- L'image nettoyée peut perdre ou boucher un détail de moins de trois pixels. L'application le dit à l'import, en millimètres.
- Un dessin qui contient déjà ces marches reçoit le constat « Contour en marches d'escalier ». Les anciens projets le voient à leur prochaine analyse. Il faut réimporter l'image ; l'application ne lisse pas un contour existant.
- La simplification proposée (0,15 mm au plus) ne suffit pas : une marche mesure 0,3 à 0,6 mm.
- L'effet sur le temps de découpe et sur l'état du bord n'est pas mesuré. Seul un essai en atelier le dirait.
- Les temps du moteur et le nombre de points à relire donnés plus haut datent d'avant ce changement. Rejoués une seule fois depuis, de l'image au dossier relu : bambou 25,0 s et 134 points, ramures 19,8 s et 62 points. Une partie du gain vient de la relecture par type.

### Largeur du métal après le tracé

Le moteur de tracé gardait le coin extérieur de chaque marche de pixel. Les bords droits étaient exacts, mais chaque bord oblique ou courbe débordait de sa forme : les trous grandissaient de 0,3 à 0,4 pixel par bord et le métal s'amincissait. Depuis le 25 décembre, chaque côté est recalé sur le milieu des pixels de bord, sans changer le nombre de pièces ni de trous.

Écart moyen par bord, par rapport à l'image noir et blanc lue par le moteur :

| Dessin | Avant | Après | Masse calculée | Constats |
|---|---|---|---|---|
| feuillage | −0,29 px | −0,01 px | 2,309 → 2,329 kg | 33 → 33 |
| bambou | −0,35 px | −0,04 px | 1,489 → 1,519 kg | 126 → 145 |
| vagues | −0,27 px | −0,01 px | 2,317 → 2,328 kg | 5 → 5 |
| treillis | −0,28 px | 0,00 px | 1,321 → 1,348 kg | 94 → 82 |
| ramures | −0,32 px | −0,02 px | 1,155 → 1,178 kg | 58 → 59 |

- **Plus de constats sur le bambou, et c'est plus juste.** Les ouvertures trop larges cachaient des pointes et des cols trop étroits. Contrôle : un contour connu de 152 constats, transformé en image puis retracé, en rend 149 au lieu de 136.
- Contrôle élargi : 24 essais sur les contours du bambou, des ramures et du feuillage (deux tracés de départ, images de 1 000 et 1 254 pixels, en gris et en noir et blanc). La surface fausse baisse dans tous les cas, de 14 à 71 %. Les constats par type se rapprochent du vrai 21 fois et restent à la même distance 3 fois.
- Une image nettoyée sur une grille plus fine gardait aussi des marches ; elles sont retirées.
- **Un projet déjà enregistré ne change pas tant qu'il n'est pas réanalysé.** S'il part directement d'une image, sa prochaine analyse retrace le dessin : le métal gagne environ 0,3 pixel par bord et la découpe est à relire.

## Réserves

- **Matériel réel non vérifié** : écran réel, macOS, Windows, lecteur d'écran, imprimante, machine de découpe, logiciel de FAO de l'atelier.
- Les noms, la quantité et l'atelier de la recette sont fictifs. Aucune valeur d'Oxymax n'a été confirmée.

## Contrôles

| Contrôle | Résultat |
|---|---|
| Suite Python | 2 871 réussis, 1 ignoré |
| Tests d'interface | 863 réussis, et le test qui pilote le navigateur |
| Contrats Rust | 4 tests |
| Recettes navigateur | parcours 11 points, espace de travail 12, accessibilité 17 |
| Format, analyse statique, taille | réussis ; fichier principal 519,5 Kio, limite relevée de 519 à 520 ; total 2 343,3 Kio pour 2 344 |
| Application installée, écran invisible | ancien projet ouvert, îlots reliés, appliqués, annulés, rétablis |
| Nuances et mots du dossier | suite Python 2 890 réussis, 1 ignoré ; interface 866 ; deux archives publiées avec l'ancien texte relues par la version installée ; avertissement vu dans l'application installée, écran invisible |
| Contours tracés depuis une image | suite Python 2 900 réussis, 1 ignoré ; interface 866, et le test qui pilote le navigateur ; ancien projet de ramures réanalysé dans l'application installée, écran invisible : le nouveau constat est en tête de liste. Message d'import vérifié par test, pas à l'écran |
| Largeur du métal après le tracé | suite Python 2 915 réussis, 1 ignoré ; interface 866 ; formes de cotes connues (barre droite, à 15° et 30°, disque, tige de 6 px), en métal et en ouverture ; projet de treillis fait par la version précédente, ouvert puis réanalysé dans l'application installée, écran invisible : 99 → 84 constats, 1,177 → 1,207 kg |
| Relecture par type (`8b8b446`) | suite Python 2 874 réussis, 1 ignoré ; interface 866 ; contrats Rust 4 et moteur Rust 31 ; mêmes recettes navigateur ; fichier principal 516,6 Kio, total 2 346,4 Kio pour 2 347 |
| Relecture par type, application installée, écran invisible | groupe coché, un point seul coché, constat le plus étroit montré, découpe du bambou validée avec ses 174 points nommés |
| Pages du pilote, navigateur sans fenêtre | réponses et temps gardés après rechargement, exports relus par les bilans, aucun appel réseau |
