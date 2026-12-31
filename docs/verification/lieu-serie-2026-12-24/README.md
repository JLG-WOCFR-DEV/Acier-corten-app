# Lot E — Dessiner pour le lieu et la série

Vérification du 24 décembre 2026, sous Linux. E1 à E5 sont faits.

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
| Suite Python | 2 725 réussis, 1 ignoré |
| Tests d’interface | 825 réussis |
| Contrats Rust | 4 tests, 110 opérations (4 manquaient avant ce lot) |
| Recettes navigateur | besoin d'intimité 28 points, accessibilité 17, espace de travail 11, parcours 12 |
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
- Changer l'intervalle d'un projet dont le dessin couvre plusieurs panneaux change ses proportions : l'analyse est alors refusée, sans déformer le dessin.

## E3 — Adapter à un autre format

« Adapter à un autre format… » (réglages du motif, ou commandes) prépare un aperçu avant/après à la même échelle, puis crée une **copie indépendante**, déjà analysée. Le projet d'origine n'est que lu.

- **Ce qui ne bouge pas** : la largeur du cadre de chaque côté, les perçages, les réserves de métal du brief et les zones fixées par l'utilisateur. Chaque élément garde sa taille et sa distance au bord auquel il est rattaché (gauche, milieu, droite ; haut, milieu, bas).
- **Répartir les ajours** : chaque ajour garde sa taille, les intervalles changent. **Recadrer** : le dessin est centré, agrandi sans déformation s'il le faut, et coupé par le cadre ; il n'est jamais réduit, pour ne pas amincir le métal.
- **Perçages repérés** : ajours ronds de 20 mm au plus, hors du champ du dessin, 12 au plus par panneau. Au-delà, ce sont des points du dessin. La liste est montrée et modifiable.
- **Élément hors format** ou recouvrant un autre : aucune copie possible avant d'avoir donné sa nouvelle position.
- La copie repart d'un historique vide : les révisions et calculs de l'original décrivent un autre panneau. La mesure d'intimité et les données de dossier ne sont pas reprises.

| Contrôle E3 | Résultat |
|---|---|
| 900 × 1 800 → 914,4 × 1 828,8 mm, six perçages, deux modes | cotes de perçage au bord et cadre de 60 mm inchangés ; métal autour de chaque perçage jamais réduit |
| Les 38 motifs du catalogue, +1,6 % | aucun dessin rendu non découpable par l'adaptation |
| Les mêmes, largeur −10 % | 3 cas où la répartition fait se toucher des ajours et détache du métal (signalés), 5 où un ajour ne tient plus (refus expliqué) |
| Copie relue depuis ses fichiers | même dessin que l'aperçu, à moins de 1 mm² par panneau |
| Application installée | aperçu, zone hors format, repositionnement, copie ouverte, original intact |

Essai dans l'application : 24,3 → 25,5 kg en répartissant ; 25,0 kg et 1,8 % d'agrandissement en recadrant.

**Défaut trouvé en chemin, corrigé à part.** Le comparateur de compositions (lot B) rendait la fenêtre entièrement blanche à l'affichage des résultats, et la retouche IA contenait la même erreur. Reproduit puis corrigé dans l'application installée pour le comparateur ; la retouche IA n'a été vérifiée que par les tests.

## E4 — Un dessin sur deux ou trois panneaux

« Composer une série… » prépare la vue montée, puis crée une copie indépendante, déjà analysée.

- **Répété** (une seule pièce à découper), **miroir** (deux pièces) ou **panorama** (le dessin est agrandi sur toute la largeur et continue derrière les montants).
- L'intervalle est calculé et expliqué : largeur du montant + deux fois le jeu, ou le jeu seul sans montant. Ces valeurs sont déclarées par l'utilisateur, à confirmer avec l'atelier et le poseur.
- Sens de lecture pour le miroir et le panorama ; haut, milieu ou bas du dessin pour le panorama.
- Chaque pièce est découpée dans son cadre, puis retrouve ses marges, ses perçages et ses réserves. Les pièces sont repérées P1, P2, P3, vue de face, de gauche à droite ; les identiques sont signalées.
- Le montant déclaré est repris par la mesure d'intimité tant que l'intervalle n'a pas changé.

| Contrôle E4 | Résultat |
|---|---|
| 2 et 3 panneaux, avec et sans montant, trois dispositions | chaque pièce est d'un seul tenant, marges et perçages identiques à l'original |
| Ligne oblique en panorama, montants de 0, 60 et 200 mm | la ligne ressort du montant à moins de 1 mm de sa prolongation |
| Trois DXF relus et remontés à l'intervalle de 70 mm | conformes à l'aperçu, écart total sous 3 mm² |
| 37 motifs du catalogue × 3 dispositions | 110 essais sur 111 sans pièce détachée |
| Application installée | panorama de trois panneaux : 2 840 mm, trois pièces, copie ouverte et découpable selon les seuils provisoires |

Réserves E4 : l'essai en échec est un dessin **sans marge**, dont l'ajour va jusqu'au bord de la plaque ; la pièce détachée est signalée dans l'aperçu. Le panorama agrandit un dessin prévu pour un panneau (3,4 fois sur trois panneaux) : pour garder la finesse du motif, mieux vaut partir d'une image large. Les montants eux-mêmes, leurs fixations et leur tenue ne sont pas calculés.

## E5 — Densifier seulement la bande utile

Quand une situation « au plus » n'est pas tenue, le bloc d'intimité propose « Chercher où densifier ». La bande utile est la partie des panneaux traversée par les lignes de vue vers la cible, passage compris. Le métal n'est ajouté que dans les ajours qu'elle touche ; rien n'est jamais retiré.

- **Trois façons**, chacune arrêtée au plus petit changement qui tient la limite : **resserrer** les ajours, **ajouter des barres** horizontales (environ une tous les 60 mm, d'un bord à l'autre de l'ajour), **fermer** les ajours qui montrent le plus la cible.
- **Pour chacune** : dessin obtenu, masse et longueur de coupe totales, part visible avant et après par situation, verdict du panneau, constats nouveaux.
- **Règles et besoin incompatibles** : une façon qui enfreint une règle ou ferme une vue à garder ouverte est classée après les autres et le dit. Si toutes en enfreignent une, l'incompatibilité est annoncée, avec un retour vers l'implantation.
- **Limite d'implantation** : si la cible reste trop visible avec tous les ajours utiles fermés, aucun dessin n'est proposé. La part qui passe par les joints ou à côté du panneau est donnée, et « Revoir l'implantation » mène au champ à changer.
- **Appliquer** analyse et remesure aussitôt ; « Annuler la correction » rend le dessin d'avant. Les perçages et les zones protégées ne sont pas touchés.

| Contrôle E5 | Résultat |
|---|---|
| « Terrasse assise », trois façons | besoin tenu, métal identique hors des ajours touchés, aucun métal retiré, mesure refaite égale à celle annoncée |
| Les 38 motifs du catalogue, limite à la moitié de la part mesurée | 2 cachent déjà la cible ; pour les 36 autres, au moins une façon tient, en 7 s au plus, sans règle bloquante nouvelle |
| Joint ouvert seul en cause | limite nommée, aucune variante ; poteau aussi large que le joint : besoin tenu |
| Application installée, deux panneaux, cible de 600 mm | 31,9 → 20,0 % en resserrant deux ajours, +0,46 kg, appliqué et remesuré |
| Même plaque, cible de 1 200 mm | les trois façons dépassent la flexion admise au vent : incompatibilité annoncée |

Défaut trouvé pendant cette revue et corrigé : les cartes annonçaient « à examiner » pour un panneau que l'application jugeait ensuite « Non découpable ». Elles donnent maintenant le verdict complet, vent compris.

Réserves E5 : les seuils, dont le vent et la flexion, sont provisoires et non confirmés par Oxymax. Un ajour qui déborde largement de la bande n'est ni resserré ni fermé ; seules les barres le traversent. L'effet esthétique reste à juger à l'œil.

## Complément — Le verdict complet dans les aperçus de E3 et E4

« Adapter à un autre format… » et « Composer une série… » donnent maintenant le verdict du panneau, vent compris, et nomment les constats que l'original n'avait pas. Une règle enfreinte est signalée à part. La copie reste possible : on peut vouloir épaissir ensuite.

| Contrôle | Résultat |
|---|---|
| 38 motifs × 5 adaptations, copie ouverte et comparée | 187 verdicts et listes de constats identiques à l'aperçu ; les 3 autres essais sont le panneau plein, refusé en série avec explication |
| Copies jugées « Non découpable » | 50 sur ces 187 ; le motif d'origine peut déjà l'être. L'ancien aperçu ne donnait que le nombre de constats |
| Application installée | 900 → 1 400 mm : « Non découpable » annoncé avec sa raison, même verdict à l'ouverture de la copie ; série en miroir, verdict par pièce |

Trois défauts trouvés par cette comparaison, et corrigés :

- **Copie impossible après un aperçu correct.** Agrandi, un ajour ouvert sur le bord de la plaque pouvait s'arrêter à 5 × 10⁻¹¹ mm de celui-ci, et le fichier était refusé. Il est maintenant posé exactement sur le bord.
- **Miroir d'un dessin ouvert d'un seul côté.** Retourné dans le même cadre, un cercle venait toucher le bord opposé en un point. Sans perçage ni réserve, la pièce entière est retournée, marges comprises. Avec des éléments fixes, le cadre reste en place et un contact de ce genre est refusé dès l'aperçu, avec la raison.
- **« 49 ajours sont coupés par le cadre »** alors qu'aucun ne l'était. Le compte se fait désormais sur la surface ; cette correction est testée, mais n'a pas été revue dans l'application.
