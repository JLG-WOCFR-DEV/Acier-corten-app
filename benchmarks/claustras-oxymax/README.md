# Pilote claustra Oxymax · 23 novembre 2026

## Dessins pilotes

Les deux SVG représentent du métal noir sur un panneau de 400 × 400 mm avec un cadre de 20 mm. La longueur libre du col est de 30 mm. Sa largeur passe de 2 à 12 mm, ce qui ajoute 300 mm² de métal. À 3 mm et 7 850 kg/m³, la différence de masse nominale vaut 7,065 g. Ces valeurs de matière et le seuil d’essai de 8 mm sont des hypothèses du pilote.

## Données publiques Oxymax vérifiées le 23 novembre 2026

Oxymax présente les claustras et les brise-vue parmi ses réalisations courantes. Sous « Nuances en stock », l’entreprise cite le Corten et les désignations **S355JOWP** (lettre O dans le texte publié) et **S355J2WP**. La page ne détaille ni les épaisseurs ni les formats disponibles par nuance. Pour préparer un nouveau brief, S355J2WP est donc une nuance publiée que l’on peut citer en laissant la tôle de 3 mm à confirmer. [Agencement, mobilier urbain et décoration](https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/)

Oxymax annonce la découpe laser fibre et CO₂ et quatre dimensions de table en mm : 4 000 × 2 000, 8 000 × 2 000, 8 000 × 2 500 et 12 000 × 2 500. La page indique une épaisseur minimale générale de 0,5 mm et des maxima de 50 mm en acier, 30 mm en inox et 30 mm en aluminium. Le panneau de 400 × 400 mm entre dans l’enveloppe de toutes ces tables. Le format utile de la tôle Corten pour la commande demeure inconnu. [Découpe laser](https://www.oxymax.fr/nos-services/decoupe-laser/)

Ces données publiées vivent désormais dans l’application, dans `src/oxypanel/data/oxymax_public.json` (source, date de relevé, liste de ce qui n’est pas publié). Le contrôle de panneau signale un format hors des tables publiées ou une épaisseur hors de 0,5 à 50 mm ; l’écran Profil atelier, la demande de devis et le prompt de génération les citent comme publiées, jamais comme confirmées.

Les pages consultées ne chiffrent pas le pont minimal, le diamètre minimal d’évidement ou la compensation du trait pour ces deux dessins. Le seuil de 8 mm reste un paramètre d’essai. Aucun devis, détail de fixation réelle ou relevé sur pièce n’a été fourni pour le pilote. Les appuis et déplacements décrits ci-dessous relèvent de la simulation et du protocole proposé.

## Demande préparée pour Oxymax

Pourriez-vous indiquer la nuance autopatinable, les épaisseurs nominales disponibles, les tolérances d’épaisseur, les formats utiles, le procédé et le délai pour ces deux géométries ? Merci de préciser les largeurs recommandées des ponts, évidements et bords, les conditions d’amorçage, la tolérance dimensionnelle, les zones à risque de voile et la convention DXF attendue, y compris la prise en charge de la compensation du trait de coupe. Nous souhaitons connaître la faisabilité d’une série pilote de trois pièces par version, issues du même lot, et obtenir votre avis sur le col de 2 mm avant découpe. La commande fera l’objet d’une décision ultérieure.

## Mesures sur pièces à convenir avec l’atelier

Identifier le lot, chaque pièce, le fichier de coupe et son empreinte. Relever la masse et l’épaisseur au centre du métal et près de quatre points du cadre. Photographier les appuis et relever leurs positions, leur rigidité et leur jeu. Comparer les deux séries sur un appui périphérique horizontal puis sur un encastrement inférieur vertical. Repérer les mesures au milieu du col (35, 200), sur la feuille (150, 200) et sur le cadre (10, 200), dans le repère SVG en mm. Relever la forme initiale, le déplacement sous charge connue et la forme après décharge dans le même montage de référence. Documenter l’orientation et la gravité dans chaque mesure. Fixer avec le référent les incertitudes (balance, micromètre, comparateur ou scan), la répétabilité et l’écart admissible avant essais.

## Référence manuelle

Brief commun : SVG en millimètres, noir = métal, une pièce connectée, panneau de 400 × 400 mm, cadre de 20 mm. Corten nominal 3 mm, pont demandé de 8 mm, ouverture minimale de 3 mm, valeurs provisoires.

| Essai | Demande à saisir dans le parcours ChatGPT |
|---|---|
| Feuillage | Une feuille large reliée au cadre, et une variante où seule sa tige est renforcée. |
| Bambou | Trois tiges de hauteurs différentes, toutes reliées au cadre. |
| Vagues | Trois vagues horizontales continues avec des ouvertures arrondies. |
| Treillis | Un réseau de losanges relié aux quatre côtés du cadre. |
| Ramures | Un tronc se divisant en branches sans feuille isolée. |

Pour chacun, enregistrer le SVG brut, le SVG accepté et le DXF relu. Relever fournisseur/version, coût, temps de copie/génération, corrections humaines, temps de contrôle et délai jusqu’au DXF. Pour le premier affichage, chronométrer du changement de réglage à la première trame affichant la nouvelle valeur. Les mesures locales automatisées de l’analyse figurent dans baseline.json. Le parcours manuel avec opérateur, les mesures sur poste atelier, l’accord fournisseur et les essais physiques restent à recueillir.

### Consignes de relevé

Inclure la pointe (260, 200) par mesure optique, ainsi que les cadres opposés (390, 200), (200, 10) et (200, 390) pour retirer le mouvement rigide. La charge du premier essai est uniquement le poids distribué, de résultante verticale m × 9,80665 N. En flexion élastique, effectuer deux mesures horizontales retournées avec les mêmes lignes de portée et le même repère solidaire du panneau. Après recalage des points du cadre, la demi-différence signée isole la part réversible liée à la gravité. Revenir à la première orientation pour vérifier la répétabilité. En présence de jeu, glissement, perte de contact, pli permanent ou défaut de symétrie des appuis, interrompre cette interprétation. Alterner les deux variantes. Suspendre l’essai si une liaison change de forme de façon permanente ou ne peut être manipulée avec le maintien prévu.

Les SVG fournis sont les étalons géométriques. Pour les essais IA, conserver une occultation frontale de 30 % ± 5 points et employer le prompt complet copié dans l’application avec le brief de la ligne. Faire trois tirages indépendants par brief avec le même opérateur. Relever son expérience, compter chaque retouche et chaque nouvelle demande, conserver les abandons. Départ au premier copier-coller, fin à l’export du premier DXF accepté par le contrôle de relecture. Utiliser releves.csv pour chaque tentative et conserver le prompt exact avec les fichiers. Le cas fin doit signaler la séparation par érosion et le métal mince. Les deux variantes déclenchent une alerte d’ajour. Le calcul indicatif de porte-à-faux signale aussi la version renforcée. Cette différence d’alertes appelle une comparaison mécanique des deux dessins.

Demande préparée le 23 novembre 2026 pour le service méthodes/devis Oxymax. Révision pilote 1, fichiers et empreintes dans pieces.json. Date d’envoi, référence du devis et réponses à compléter après échange. Pour chaque règle noter valeur, unité, domaine, référence du document, date et interlocuteur.

### Critères proposés au référent le 23 novembre 2026

Commencer par une plaque pleine de 400 × 400 mm de la même coulée. La bande numérique de 30 × 400 mm sert à vérifier un mode de poutre. Pour les feuillages, relever trois pièces par version et trois remises en position par pièce. Cibles proposées pour l'essai pilote : répétabilité en déplacement ≤ 0,10 mm, incertitude élargie sur la différence ≤ 0,20 mm, écart calcul–mesure ≤ max(0,30 mm, 10 % de la mesure). Fixer les incertitudes réelles avant d'engager la découpe. Sur les deux derniers maillages, viser une variation ≤ max(0,02 mm, 5 % du déplacement) et ≤ 5 % du facteur modal suivi. Comparer les formes de mode avant d'apparier les facteurs.

Distinguer la manutention horizontale avec portée périphérique, la pose verticale avec encastrement inférieur et un éventuel essai au vent. Ce dernier exige une pression et un montage fournis par le responsable du site. Consigner séparément pour la densité laser les zones mesurées, le lot, l'épaisseur, le procédé, la séquence de coupe et le voile initial puis final. Reporter les limites éprouvées dans le profil avec leur source datée.

## Utiliser le prototype de bureau

1. Ouvrir **Décrire un motif** ou importer l’un des deux SVG pilotes. Dans les réglages atelier, charger le profil, désigner la référence de tôle et préciser les éventuels rectangles à conserver en métal plein. Une confirmation de disponibilité concerne la référence et le dessin de cette commande.
2. Dans **Prompt**, choisir le copier-coller ou **Générer deux variantes avec une IA locale**. Le parcours natif attend un serveur compatible avec llama.cpp sur 127.0.0.1, port 8080 par défaut. Pour un serveur démarré sur un autre port, lancer l’application avec `OXYPANEL_AI_PORT` réglé sur ce port. `OXYPANEL_AI_MODEL` permet de choisir le modèle servi. En mode paramétrique, le modèle choisit des formes, le moteur construit leurs contours et règle l’aire. En mode SVG libre, le modèle trace le dessin. Les deux parcours relisent le SVG et affichent les constats.
3. Examiner une variante, vérifier le dessin et créer le projet. Pour comparer deux poses, ouvrir la mécanique, sélectionner **Poids propre · plaque couchée sur son pourtour** ou **Poids propre · plaque dressée sur son bord inférieur**, puis lancer CalculiX. La vue 3D donne la masse, le poids et le déplacement en mm avec sa position. L’amplification règle l’affichage. Garder la même échelle pour comparer deux résultats.
4. Exporter le DXF nominal pour revue. Les calques sont `DECOUPE_INTERIEURE` et `DECOUPE_EXTERIEURE`. Les pièces et leurs empreintes se trouvent dans [l’inventaire des fichiers pilotes](pieces.json).

## Résultats numériques du pilote

Plaque de 400 × 400 × 3 mm, acier élastique provisoire, masse volumique 7 850 kg/m³, gravité 9,80665 m/s². Aucune pression de vent dans ce tableau. CalculiX 2.20, pas nominal 6 mm, raffinement local de 1 puis 0,5 mm avec une distance de transition de 20 mm.

| Grandeur | Col de 2 mm | Col de 12 mm |
|---|---:|---:|
| Masse nette | 1,108 kg | 1,115 kg |
| Poids | 10,87 N | 10,93 N |
| Flèche maximale vers le bas, plaque couchée | 4,54 mm | 1,78 mm |
| Déplacement maximal en pose verticale, essentiellement dans le plan | 7,06 mm | 0,061 mm |
| Variation du déplacement maximal entre les deux derniers maillages, pose couchée | 0,16 % | 0,04 % |
| Variation en pose verticale | 0,39 % | 0,16 % |

![Déplacement calculé sur les deux feuilles, échelle commune de flèche en millimètres](fleche-poids-propre.png)

La flèche horizontale maximale se trouve à la pointe de la feuille, vers (260, 200) mm. Le renforcement ajoute 7,065 g de métal. Le déplacement hors plan du col fin dépasse l’épaisseur en pose horizontale. Les résultats linéaires appellent donc une vérification en grands déplacements. Les huit calculs des deux derniers raffinements ont été rejoués sur une copie figée du moteur, avec la même image CalculiX. Les pics de contrainte évoluent encore au dernier raffinement. [Résultats et comparaison des premiers modes](raffinement.json)

Les neuf études de cycle vérifient les réactions en charge et en décharge. En position verticale, les premiers facteurs de flambement du calcul raffiné sont 51,46 et 69,05. La comparaison des formes normales du premier mode donne un coefficient MAC supérieur à 0,999 pour les deux pièces. La bande pleine de 30 × 400 mm fournit une référence de flambement de poutre. Les cycles de coque avec défaut initial de 0,4 mm utilisent un maillage nominal de 6 mm et une loi élastique. Ces neuf calculs historiques portent chacun sur un seul maillage. La campagne de raffinement ci-dessous reprend les deux poses. [Déplacements signés, points du protocole, réactions et empreintes des cycles](stabilite.json)

Pour rejouer l’étude, utiliser `scripts/run_claustra_pilot.py DESTINATION --local-mm 0.5 --refine-distance-mm 20`. Le sous-programme natif `acier-corten mechanical-stability --run DOSSIER_CALCUL --out NOUVEAU_DOSSIER --imperfection-mm 0.4 --shape mode_1` part d’un calcul vertical vérifié. Le défaut global accepte aussi le cas horizontal porté sur le pourtour. L’option `--modes-only` limite l’étude aux modes verticaux. Pour comparer les maillages, passer à `--run` le dossier de résultats d’une étude de convergence statique satisfaisante. Avec `--modes-only`, le `study.json` produit rassemble les facteurs des trois premiers modes, leur variation et leur corrélation hors plan (MAC) entre niveaux successifs. Les dossiers `level-1` à `level-3` ou `level-4` conservent les sorties CalculiX.

### Flambement sur trois maillages · 1ᵉʳ décembre 2026

CalculiX 2.20, poids propre, panneau vertical encastré sur le bord inférieur. Le tableau donne le multiplicateur critique du poids propre sur le maillage le plus fin et la variation du premier facteur depuis le niveau précédent.

| Pièce de 3 mm | Pas global successif (mm) | Pas local successif (mm) | Premier facteur | Dernière variation |
|---|---|---|---:|---:|
| Bande pleine 30 × 400 mm | 12 / 6 / 3 | — | 252,63 | 0,10 % |
| Feuille, col de 2 mm | 24 / 12 / 6 | 2 / 1 / 0,5 | 51,62 | 0,46 % |
| Feuille, col de 12 mm | 12 / 6 / 3 | 4 / 2 / 1 | 69,05 | 0,13 % |

La bande fournit un contrôle indépendant, avec un facteur analytique de poutre sous poids propre voisin de 251. Sur chaque feuillage, les trois formes hors plan gardent un MAC supérieur à 0,999 entre les deux derniers maillages. Le calcul concerne la bifurcation élastique de la géométrie nominale sous cet appui idéal. La résistance réelle avec défauts de planéité et fixations requiert un essai. [Paramètres, facteurs, corrélations et empreintes par maillage](flambement-multimaillage.json)

### Cycle de charge-décharge sur trois maillages · 1ᵉʳ décembre 2026

CalculiX 2.20 applique progressivement le poids propre puis le retire, avec une coque en grands déplacements et une loi élastique. Les déplacements partent de la géométrie imparfaite initiale. La bande et les feuilles dressées sont encastrées en bas et reçoivent une courbure quadratique de +0,4 mm en tête. La feuille couchée repose sur un appui bilatéral simple sur le pourtour et reçoit un défaut sinusoïdal de +0,4 mm au centre. Les feuilles mesurent 400 × 400 × 3 mm.

| Pièce et pose | Déplacement maximal en charge aux trois niveaux (mm) | Pic hors plan signé au dernier niveau (mm) | Écart vectoriel entre les deux derniers niveaux (mm) |
|---|---:|---:|---:|
| Bande pleine dressée | 0,001451 / 0,001453 / 0,001454 | +0,001454 | 0,00000135 |
| Feuille à col de 2 mm, dressée | 6,839 / 6,915 / 6,977 | +0,004701 | 0,06243 |
| Feuille à col de 12 mm, dressée | 0,06020 / 0,06105 / 0,06145 | +0,004747 | 0,000396 |
| Feuille à col de 2 mm, couchée | 4,379 / 4,478 / 4,513 | −4,513 | 0,03513 |

À pleine charge, le contrôle compare le vecteur déplacement et sa composante normale aux mêmes positions sur le métal (trois points par sous-triangle de la coque S6). Il contrôle aussi les pics nodaux. Pour chaque grandeur, l’écart doit rester inférieur ou égal au plus grand de 0,02 mm et de 5 % du pic correspondant sur le maillage fin. Après retrait du poids, le seuil est absolu, à 0,02 mm. Les quatre cas respectent ces critères entre les deux derniers niveaux. Pour les quatre, les réactions équilibrent les charges aux deux états sur chaque maillage et le déplacement résiduel au dernier niveau est inférieur à 0,000001 mm.

Dans l’application native, ouvrir **Mécanique → Cycle de charge-décharge** après une étude statique de convergence satisfaisante. En ligne de commande, utiliser `acier-corten mechanical-stability --run DOSSIER_ETUDE_STATIQUE --out NOUVEAU_DOSSIER --imperfection-mm 0.4`. Pour une feuille verticale, `--shape mode_1` utilise le premier mode du maillage initial, normalisé puis interpolé aux mêmes positions sur les maillages suivants. Deux cycles supplémentaires sur la feuille dressée à col de 2 mm testent cette forme avec les amplitudes −0,4 et +0,4 mm. Les deux convergent. Inverser le défaut inverse le pic hors plan (−0,00556 et +0,00556 mm) et donne dans les deux cas un déplacement maximal de 6,977 mm à la pointe de la feuille.

La vérification porte sur les déplacements à pleine charge et à charge nulle. L’évolution entre ces deux états et la déformation plastique demandent des vérifications distinctes. Les contraintes font l’objet de la campagne suivante. Le retour numérique vers la forme initiale est celui du modèle élastique. [Déplacements, réactions, critères et empreintes des trois maillages par cas](cycle-multimaillage.json)

### Contraintes pendant le cycle de poids propre · 1ᵉʳ décembre 2026

Les six cas du cycle précédent sont rejoués sur les mêmes géométries, appuis, défauts initiaux et maillages. À pleine charge et après retrait du poids, CalculiX écrit les six composantes du tenseur aux neuf points de Gauss de chaque élément S6. L’étude calcule von Mises en MPa à ces points, puis conserve le maximum par élément. Le rapport situe le pic par son élément, son point de Gauss et le centre de cet élément dans le plan nominal.

Deux critères numériques s’appliquent entre les deux derniers maillages. En charge, la variation du pic doit rester dans les 5 % du pic fin. Pour détecter aussi un déplacement de la zone sollicitée, le moteur superpose les triangles des deux maillages et pondère le carré des différences de leurs maxima locaux par l’aire de chaque intersection. Cet écart quadratique moyen (racine comprise) doit rester dans les 5 % de la valeur quadratique moyenne du champ fin. En décharge, les deux tolérances sont absolues et valent 0,1 MPa. Ce sont des choix de comparaison numérique. Des données absentes ou des domaines incompatibles laissent le verdict indéterminé.

| Cas | Pic en charge aux trois niveaux (MPa) | Dernier écart du pic | Dernier écart RMS du champ¹ |
|---|---:|---:|---:|
| Col de 2 mm, dressé | 197,4 / 196,6 / 214 | 8,147 % | 32,36 % |
| Col de 12 mm, dressé | 7,039 / 8,838 / 10,87 | 18,68 % | 21,38 % |
| Bande pleine, dressée | 0,03799 / 0,04125 / 0,04635 | 11 % | 1,271 % |
| Col de 2 mm, couché | 123,8 / 134,5 / 147,1 | 8,537 % | 14,87 % |
| Col de 2 mm, dressé, défaut modal −0,4 mm | 197,4 / 196,6 / 214 | 8,135 % | 32,35 % |
| Col de 2 mm, dressé, défaut modal +0,4 mm | 197,4 / 196,6 / 214 | 8,135 % | 32,35 % |

¹ Écart quadratique pondéré par la surface, rapporté à la valeur quadratique moyenne sur le maillage fin. Les six cas passent en décharge et dépassent au moins un seuil en charge. Sur la feuille dressée à col de 2 mm avec défaut global, le pic du dernier niveau est dans un élément centré en (21,18 ; 200,83) mm, à la racine du col. Les valeurs sont des résultats de maillage à cet endroit, sans validation expérimentale. [Résultats par phase, positions et empreintes des calculs](contraintes-multimaillage.json)

Le tableau de l’application distingue déplacements et contraintes et détaille les écarts par phase. La commande `mechanical-stability` sur une étude multi-maillage rend un code de sortie nul quand les deux verdicts convergent. Les contraintes aux points de Gauss décrivent l’intérieur de la tôle. Une vérification de résistance demanderait aussi de traiter les faces, le rayon réel au raccord et la loi de comportement du matériau.

### Raffinement ciblé à la racine du col de 2 mm

Feuille dressée de 400 × 400 × 3 mm, encastrée au bord inférieur, sous poids propre avec le même défaut initial global de +0,4 mm. Le niveau 0 reprend le dernier maillage de la campagne précédente. Les trois subdivisions suivantes visent des disques de rayons 5, 4 puis 3 mm centrés en (20, 200) mm. Chaque triangle touché est divisé en quatre. Les voisins qui partagent une arête divisée sont raccordés aux mêmes nœuds. Ce procédé conserve le contour, les ouvertures et les appuis, y compris les angles vifs aux points (20, 199) et (20, 201) mm.

Le champ est comparé sur toute la plaque et sur le métal d’une fenêtre fixe de 4 × 4 mm centrée sur la racine. Le critère de 5 % en charge s’applique séparément au pic et à l’écart quadratique moyen (RMS) des maxima de von Mises par élément, pondéré par l’aire. Après décharge, le seuil est de 0,1 MPa pour les deux grandeurs.

| Niveau | Triangles dans un rayon de 2 mm¹ | Taille locale médiane¹ (mm) | Pic à la racine en charge (MPa) | Écart du pic | Écart RMS du champ à la racine |
|---|---:|---:|---:|---:|---:|
| 0 | 13 | 1,112 | 214,0 | — | — |
| 1 | 53 | 0,556 | 280,1 | 23,6 % | 30,6 % |
| 2 | 211 | 0,278 | 358,1 | 21,8 % | 24,7 % |
| 3 | 847 | 0,139 | 459,2 | 22,0 % | 18,2 % |

¹ Triangles dont le centre se situe à 2 mm au plus du centre de la racine. La taille est la médiane de leur plus grande arête. Les contraintes proviennent des neuf points de Gauss de chaque élément S6.

Le pic en charge continue de monter en se rapprochant d’un angle rentrant du raccord. Les contraintes après décharge passent le contrôle entre les deux derniers niveaux. Ces valeurs décrivent la sensibilité du modèle élastique à un angle idéalement vif. Pour chiffrer une contrainte de pièce, il faudrait connaître le rayon de découpe réel et vérifier le comportement du matériau au raccord. [Déplacements, réactions, pics, comparaisons locales et empreintes](contraintes-racine-col.json)

Pour reproduire la campagne depuis le SVG du dépôt, exécuter `.venv/bin/python scripts/study_leaf_root.py NOUVEAU_DOSSIER` avec Gmsh et l’image CalculiX. L’option `--source DOSSIER_CALCUL` reprend un calcul statique vérifié du même pilote. Le code de sortie 4 indique que la convergence des contraintes reste à démontrer. Les fichiers de chaque niveau et le bilan `study.json` sont conservés.

### Congé nominal de 1 mm à la racine du col

Deux quarts de cercle tangents au cadre et aux bords du col remplacent les angles rentrants en (20, 199) et (20, 201) mm. Le rayon de 1 mm est une hypothèse sans mesure atelier. Chaque arc est représenté par douze cordes (écart maximal à l’arc de 0,00215 mm). L’ajout de métal est de 0,434 mm² sur la représentation maillée. Le feuillage et la largeur de métal de 2 mm au-delà du raccord restent identiques. [Géométrie étudiée](feuille-fin-r1.svg)

La position dressée, l’encastrement, le poids propre, le défaut initial et les seuils sont repris du cas à angles vifs. Le maillage initial est régénéré sur le nouveau contour. Les écarts de convergence comparent deux niveaux consécutifs de la même géométrie.

| Niveau | Taille locale médiane (mm) | Pic à la racine en charge (MPa) | Écart du pic | Écart RMS du champ local |
|---|---:|---:|---:|---:|
| 0 | 0,434 | 272,8 | — | — |
| 1 | 0,217 | 288,9 | 5,57 % | 20,68 % |
| 2 | 0,109 | 304,3 | 5,08 % | 13,64 % |
| 3 | 0,054 | 320,2 | 4,96 % | 7,03 % |
| 4 | 0,027 | 336,7 | 4,90 % | 3,63 % |

Le cinquième maillage subdivise les éléments dans un disque de rayon 2,828 mm autour du raccord, qui couvre la fenêtre de comparaison de 4 × 4 mm. Il compte 27 614 triangles au total. Les quatre premiers niveaux reprennent les sorties CalculiX vérifiées de la campagne précédente.

Entre les niveaux 3 et 4, les deux écarts locaux en charge passent pour la première fois sous le seuil de 5 %. Le contrôle en décharge passe également, ainsi que l’équilibre des réactions dans les deux phases. Le pic augmente encore de 16,5 MPa. Ce résultat porte sur le maillage du contour à douze cordes par quart de cercle. La contrainte maximale sur un congé de découpe réel reste à vérifier. [Mesures, réactions et empreintes des cinq calculs](contraintes-racine-col-r1.json)

Pour reproduire les cinq niveaux, exécuter `.venv/bin/python scripts/study_leaf_root.py --fillet --refine-fillet NOUVEAU_DOSSIER`.

### Sensibilité du pic au tracé du congé

En conservant les 27 614 triangles du cinquième maillage et tous les nœuds intérieurs, on déplace uniquement les nœuds des deux arcs vers le contour plus fin. Le rayon nominal, le matériau, le chargement et le cycle sont identiques. Les réactions s’équilibrent en charge et en décharge.

| Cordes par quart de cercle | Pic local en charge (MPa) | Écart rapporté au nouveau pic |
|---:|---:|---:|
| 12 | 336,71 | — |
| 24 | 308,24 | 9,24 % |
| 48 | 297,72 | 3,53 % |

Le dernier écart passe sous 5 %. Le pic reste du même côté du raccord, avec environ 0,033 mm entre les centres des éléments critiques à 24 et 48 cordes. Ces résultats montrent une stabilisation à ce niveau de maille. Le rayon de découpe réel reste à mesurer. [Résultats et empreintes des deux variantes](discretisation-conge-r1.json)

Après la campagne à cinq niveaux ci-dessus, exécuter `.venv/bin/python scripts/study_leaf_arc.py DOSSIER_REFERENCE DOSSIER_REFERENCE/static/run.json SORTIE_24 24`, puis répéter avec `SORTIE_48 48`. Si le calcul statique a été fourni par `--source`, utiliser son fichier `run.json`.

### Convergence conjointe du contour et du maillage au congé R1

La plaque dressée sous poids propre est calculée avec deux maillages et deux discrétisations des quarts de cercle. Les deux nouveaux cycles au niveau 3 complètent les cycles vérifiés du niveau 4.

| Pic de von Mises en charge à la racine | 24 cordes | 48 cordes |
|---|---:|---:|
| Niveau 3 · 13 484 triangles | 300,24 MPa | 293,52 MPa |
| Niveau 4 · 27 614 triangles | 308,24 MPa | 297,72 MPa |

Le raffinement du contour abaisse le pic, tandis que le raffinement du maillage le relève. Leur effet combiné peut donc sous-estimer la sensibilité à chaque paramètre. Les trois comparaisons aboutissant au niveau 4 à 48 cordes satisfont séparément les seuils du pilote.

| Raffinement vers le cas le plus fin | Écart du pic | Écart RMS du champ |
|---|---:|---:|
| Contour seul | 3,53 % | 0,20 % |
| Maillage seul | 1,41 % | 3,62 % |
| Contour et maillage | 0,84 % | 3,61 % |

Le pic est pris sur tout le métal de chaque modèle dans la fenêtre de 4 × 4 mm. Le champ est comparé sur leur surface métallique commune, avec un seuil relatif de 5 % en charge et absolu de 0,1 MPa en décharge. L’équilibre des réactions est vérifié sur les quatre cycles. Cette convergence numérique s’applique aux niveaux étudiés et au rayon nominal de 1 mm. [Contrôles par phase et empreintes des quatre cas](convergence-conjointe-r1.json)

Pour reproduire le croisement, ajouter `--level 3` aux deux commandes de discrétisation du contour en choisissant deux nouveaux dossiers de sortie. Puis exécuter `.venv/bin/python scripts/compare_leaf_joint.py DOSSIER_REFERENCE/study.json L3_24 L3_48 L4_24 L4_48 bilan.json` avec les dossiers des quatre calculs dans cet ordre.

### Sensibilité au rayon de découpe au raccord

Les rayons de 0,75 et 1,25 mm encadrent le cas nominal de 1 mm. Cette plage est une hypothèse du banc. Le rayon obtenu par Oxymax reste à mesurer sur pièce. Sur le panneau dressé sous son poids propre, la largeur du col reste de 2 mm. Chaque quart de cercle utilise 48 cordes. Les nœuds proches des raccords sont repositionnés en conservant la connectivité de chaque maillage.

| Rayon | Pic sur 13 484 triangles | Pic sur 27 614 triangles | Écart au cas de 1 mm sur maille fine |
|---|---:|---:|---:|
| 0,75 mm | 311,44 MPa | 316,16 MPa | +6,19 % |
| 1,00 mm | 293,52 MPa | 297,72 MPa | référence |
| 1,25 mm | 282,70 MPa | 286,18 MPa | −3,88 % |

Le pic se situe au raccord dans les six calculs. Réduire le rayon de 0,25 mm depuis la référence augmente le pic de 18,44 MPa. L’augmenter d’autant le réduit de 11,54 MPa. Entre les deux maillages, les écarts maximaux sont de 1,49 % sur le pic et 3,67 % sur le champ local en charge. La décharge et l’équilibre des réactions passent les contrôles du pilote. [Résultats et empreintes des six cas](sensibilite-rayon-col.json)

Pour reproduire cette comparaison, utiliser les commandes du banc de discrétisation à 48 cordes avec `--radius 0.75`, `--radius 1` et `--radius 1.25`, chacune avec `--level 3` puis `--level 4`. Rassembler les six sorties avec `.venv/bin/python scripts/compare_leaf_radii.py DOSSIER_REFERENCE/study.json R075_L3 R075_L4 R1_L3 R1_L4 R125_L3 R125_L4 bilan.json`.

### Sensibilité à la largeur du col après découpe

Les largeurs de 1,75 et 2,25 mm encadrent la largeur nominale de 2 mm. Cette plage est une hypothèse du banc. La largeur minimale obtenue après découpe reste à mesurer sur pièce. Sur le panneau de 400 × 400 × 3 mm dressé sous son poids propre, les deux bords du col sont décalés symétriquement sur ses 30 mm de longueur, avec les deux congés de 1 mm représentés par 48 cordes par quart de cercle. Les nœuds proches du col suivent le déplacement du contour en conservant la connectivité de chaque maillage.

| Largeur du col | Pic sur 13 484 triangles | Pic sur 27 614 triangles | Écart au col de 2 mm sur maille fine |
|---|---:|---:|---:|
| 1,75 mm | 373,20 MPa | 378,03 MPa | +26,98 % |
| 2,00 mm | 293,52 MPa | 297,72 MPa | référence |
| 2,25 mm | 237,99 MPa | 241,64 MPa | −18,84 % |

Le pic de von Mises reste à la racine du col sur les six simulations. Entre les deux maillages, l’écart maximal en charge atteint 1,51 % sur le pic et 3,66 % sur le champ local. Les six cycles passent le contrôle d’équilibre et les contraintes en décharge satisfont le critère du pilote. Le calcul utilise un modèle d’acier élastique sans limite d’élasticité renseignée. [Résultats et empreintes des six cas](sensibilite-largeur-col.json)

Pour reproduire la comparaison, utiliser les commandes du banc de discrétisation à 48 cordes avec `--neck-width 1.75`, `--neck-width 2` et `--neck-width 2.25`, chacune avec `--level 3` puis `--level 4`. Rassembler les six sorties avec `.venv/bin/python scripts/compare_leaf_widths.py DOSSIER_REFERENCE/study.json W175_L3 W175_L4 W2_L3 W2_L4 W225_L3 W225_L4 bilan.json`.

### Effet combiné de la largeur du col et du rayon de découpe

Les trois largeurs et les trois rayons sont croisés sur la même plaque dressée sous son poids propre. Chaque géométrie conserve les deux congés à 48 cordes par quart de cercle. Les quatre nouvelles combinaisons complètent les cinq cas déjà calculés. Les dimensions étudiées restent des hypothèses autour du col nominal de 2 mm et du rayon de 1 mm.

| Largeur du col | Rayon de 0,75 mm | Rayon de 1 mm | Rayon de 1,25 mm |
|---|---:|---:|---:|
| 1,75 mm | 400,13 MPa | 378,03 MPa | 364,91 MPa |
| 2,00 mm | 316,16 MPa | 297,72 MPa | 286,18 MPa |
| 2,25 mm | 257,04 MPa | 241,64 MPa | 231,25 MPa |

Le tableau donne les pics de von Mises au raccord sur 27 614 triangles. Dans la plage étudiée, la largeur a l’effet dominant. Passer de 2,25 à 1,75 mm relève le pic de 134 à 143 MPa selon le rayon. Passer d’un rayon de 1,25 à 0,75 mm le relève de 26 à 35 MPa selon la largeur.

Pour comparer les effets, l’estimation additive part du pic nominal et y ajoute les variations de largeur seule et de rayon seul, relevées sur le même maillage. Les écarts à cette estimation ont le même signe sur les deux maillages et leur valeur absolue atteint au plus 3,66 MPa sur le maillage fin. Le couple de 1,75 mm et 0,75 mm donne le pic le plus élevé, à 400,13 MPa contre 396,47 MPa par addition. Ce pic dépasse la référence de 34,40 %. Le couple de 2,25 mm et 1,25 mm réduit le pic de 22,33 %.

L’équilibre des réactions est vérifié sur les 18 cycles. Entre les deux maillages, les écarts en charge atteignent au plus 1,52 % sur le pic et 3,71 % sur le champ local. Les contraintes en décharge satisfont le critère du pilote. Les valeurs correspondent au modèle élastique, dont la limite d’élasticité reste à renseigner pour la nuance réelle. [Comparaison des neuf couples, contrôles et empreintes](sensibilite-largeur-rayon-col.json)

Pour reproduire la campagne, lancer le banc de discrétisation à 48 cordes avec chaque couple `--neck-width` et `--radius`, aux niveaux 3 et 4. Exécuter ensuite `.venv/bin/python scripts/compare_leaf_width_radius.py DOSSIER_REFERENCE/study.json` suivi des 18 dossiers de calcul, triés dans l’ordre croissant par largeur, rayon puis niveau, et du chemin du bilan JSON.

### Plastification du col dans le cas le plus défavorable

La plaque dressée sous son poids propre, encastrée en bas, reprend le col de 1,75 mm et le congé de 0,75 mm. Les calculs CalculiX ajoutent au modèle élastique un palier parfaitement plastique à 355 MPa, choisi comme hypothèse en l’absence de caractérisation de la tôle. Le même maillage, la même imperfection initiale et le même cycle de poids propre puis de décharge sont utilisés pour les deux lois.

| Résultat au raccord ou sur le panneau | Élastique, maillage fin | Élastoplastique, maillage fin |
|---|---:|---:|
| Pic de von Mises au raccord sous charge | 400,13 MPa | 355,00 MPa |
| Pic résiduel au raccord après décharge | < 0,001 MPa | 47,24 MPa |
| Déformation plastique équivalente maximale après décharge | — | 0,03193 % |
| Déplacement résiduel maximal du panneau | < 0,001 µm | 0,270 µm |

Sur le maillage de 27 614 triangles, la déformation plastique apparaît aux deux bords du raccord. Son maximum se trouve dans un élément centré vers (20,625 mm, 199,116 mm), dans le repère mécanique. La déformation plastique équivalente mesurée aux points de Gauss persiste après décharge. Le déplacement maximal sous charge reste de 10,279 mm pour les deux lois à la précision affichée, principalement dans le plan. [Manuel CalculiX 2.20, sorties aux points d’intégration](https://www.dhondt.de/ccx_2.20.pdf#page=456)

Le maillage de 13 484 triangles retrouve la plastification et donne 0,268 µm de déplacement résiduel. La contrainte résiduelle locale passe de 40,22 à 47,24 MPa entre ces deux maillages et la déformation plastique maximale passe de 0,02489 à 0,03193 %. Ces variations de 17 % et 28 % par rapport au maillage grossier limitent la précision des pics locaux. Les forces s’équilibrent en charge et en décharge sur les deux maillages. [Valeurs par phase et empreintes des calculs](plastification-col-defavorable.json)

Pour reproduire, utiliser les deux dossiers élastiques du couple `--neck-width 1.75 --radius 0.75`. Pour chaque niveau, exécuter `.venv/bin/python scripts/study_leaf_plastic.py solve ELASTIQUE RUN_JSON SORTIE_PLASTIQUE`, où `RUN_JSON` est le calcul statique source du banc. Rassembler les résultats avec `.venv/bin/python scripts/study_leaf_plastic.py compare DOSSIER_REFERENCE/study.json ELASTIQUE_L3 PLASTIQUE_L3 ELASTIQUE_L4 PLASTIQUE_L4 bilan.json`.

### Convergence locale après plastification

Le col de 1,75 mm et le congé de 0,75 mm à 48 cordes sont conservés. Le maillage précédent est subdivisé dans deux disques de rayon 0,33 mm autour des zones plastifiées. La subdivision suivante est limitée à deux disques concentriques de rayon 0,105 mm qui englobent les éléments portant les pics. Les centres des disques, dans le repère mécanique, sont (20,60 mm, 199,10 mm) et (20,60 mm, 200,90 mm). Le cycle sous poids propre et la loi parfaitement plastique à 355 MPa sont repris du calcul précédent.

| Niveau | Triangles | Taille locale¹ | Déformation plastique maximale | Pic de von Mises résiduel au raccord | Déplacement résiduel maximal |
|---|---:|---:|---:|---:|---:|
| 4 | 27 614 | 0,01100 mm | 0,03193 % | 47,24 MPa | 0,270 µm |
| 5 | 40 168 | 0,00550 mm | 0,03980 % | 53,86 MPa | 0,271 µm |
| 6 | 59 080 | 0,00275 mm | 0,04810 % | 60,56 MPa | 0,271 µm |

¹ Médiane de la plus grande arête des triangles dont le centre tombe dans l’un des deux disques de rayon 0,105 mm. Les mesures du tableau sont prises après décharge.

Entre les niveaux 5 et 6, les écarts rapportés au niveau 6 s’élèvent à 17,26 % pour la déformation plastique maximale (au-dessus de 5 %), 11,07 % pour le pic de contrainte résiduelle (au-dessus de 5 %) et 0,05 % pour le déplacement résiduel maximal (sous 5 %). Les réactions s’équilibrent en charge et en décharge. [Résultats complets et empreintes des maillages](convergence-plastification-col.json)

Pour reproduire, la commande de base est `.venv/bin/python scripts/refine_leaf_plastic.py benchmarks/claustras-oxymax/plastification-col-defavorable.json MAILLAGE_L4 RUN_JSON`. Lui ajouter `prepare SORTIE` pour générer les maillages et entrées, puis `solve SORTIE/L5` et `solve SORTIE/L6` pour les calculs. Utiliser enfin `compare SORTIE/L5 SORTIE/L6 bilan.json`. `MAILLAGE_L4` désigne le fichier `mesh.json` du cas défavorable avant raffinement, et `RUN_JSON` le fichier `run.json` du calcul statique source.

### Convergence locale avec un congé à arêtes courbes

Le col reste à 1,75 mm et le rayon à 0,75 mm. Les nœuds de bord, y compris les milieux d’arête des éléments S6, sont projetés sur les quarts de cercle tangents. Le déplacement des nœuds intérieurs est amorti sur une bande de 0,02 mm. La connectivité, le poids propre appliqué aux nœuds, le cycle et la limite d’élasticité supposée de 355 MPa sont repris des trois maillages précédents. Le passage du contour polygonal au cercle modifie l’aire de moins de 0,00016 mm².

Les éléments à arêtes quadratiques approchent le cercle. L’écart radial maximal échantillonné est d’environ 2,42 × 10⁻¹⁰ mm et une borne positive du jacobien plan est vérifiée sur chaque élément. La taille locale reportée ci-dessous est celle du maillage parent avant projection.

| Taille locale | Déformation plastique maximale, polygonal | Déformation plastique maximale, lissé | Pic de contrainte résiduelle, polygonal | Pic de contrainte résiduelle, lissé | Déplacement résiduel, lissé |
|---|---:|---:|---:|---:|---:|
| 11,00 µm | 0,03193 % | 0,02284 % | 47,24 MPa | 39,28 MPa | 0,272 µm |
| 5,50 µm | 0,03980 % | 0,02322 % | 53,86 MPa | 39,97 MPa | 0,273 µm |
| 2,75 µm | 0,04810 % | 0,02344 % | 60,56 MPa | 40,32 MPa | 0,273 µm |

Sur le congé lissé, les écarts entre les deux maillages les plus fins sont de 0,93 % pour le pic de déformation plastique (sous 5 %), 0,86 % pour le pic de contrainte résiduelle (sous 5 %) et 0,02 % pour le déplacement résiduel maximal (sous 5 %). Les réactions s’équilibrent en charge et en décharge sur les trois niveaux. [Comparaison détaillée, contrôles et empreintes des calculs](convergence-conge-lisse.json)

La commande de base est `.venv/bin/python scripts/study_leaf_smooth.py benchmarks/claustras-oxymax/convergence-plastification-col.json RUN_JSON`. Ajouter `run MAILLAGE SORTIE NIVEAU` pour chacun des niveaux 4, 5 et 6, puis `compare MAILLAGE_L4 MAILLAGE_L5 MAILLAGE_L6 SORTIE_L4 SORTIE_L5 SORTIE_L6 bilan.json`. Les maillages sont les fichiers `mesh.json` de la campagne polygonale, et `RUN_JSON` est le fichier `run.json` du calcul statique source.

### Congé lisse sous un vent de 600 Pa

CalculiX reprend le col de 1,75 mm, le rayon de 0,75 mm à arêtes quadratiques, l’encastrement inférieur et la loi parfaitement plastique à 355 MPa du banc précédent. Le poids propre de 10,86 N et la pression uniforme de 600 Pa le long de l’axe mécanique +Z montent simultanément, puis sont retirés ensemble si la pleine charge est atteinte. La pression est appliquée sur le métal à sa surface nominale et représente 28,22 N. La direction reste fixe pendant la déformation.

| Niveau | Triangles | Dernière pression acceptée | Fraction du poids propre à cet incrément | Tentatives avec réduction du pas en charge | Statut |
|---|---:|---:|---:|---:|---|
| 3 | 13 484 | 600,00 Pa | 100,000 % | 3 | Cycle complet |
| 4 | 27 614 | 600,00 Pa | 100,000 % | 2 | Interrompu (limite de 40 min) |
| 5 | 40 168 | 585,00 Pa | 97,500 % | 2 | Interrompu (limite de 40 min) |
| 6 | 59 080 | 570,00 Pa | 95,000 % | 1 | Interrompu (limite de 40 min) |

Le seul cycle complet est celui de 13 484 triangles. Le maximum hors plan sous vent se situe à la pointe de la feuille, aux coordonnées nominales (260 mm, 200 mm). La comparaison utilise le même maillage pour le poids propre seul et pour le vent.

| Grandeur au niveau 3 | Poids propre seul | Poids propre et 600 Pa |
|---|---:|---:|
| Déplacement maximal hors plan sous charge | 0,00468 mm | 53,20 mm |
| Déplacement résiduel maximal hors plan après retrait des deux charges | 0,00000044 mm | 38,43 mm |
| Norme maximale du déplacement résiduel | 0,00027 mm | 61,11 mm |
| Déformation plastique équivalente maximale après décharge | 0,02190 % | 7,73 % |

Les réactions s’équilibrent en charge et en décharge sur ce niveau. Le niveau 4 accepte la pleine charge, puis atteint la limite de durée avant export d’un cycle complet. Les niveaux 5 et 6 s’arrêtent pendant la montée en charge. À l’issue de cette première campagne, la convergence en maillage à 600 Pa restait indéterminée. Les déplacements et déformations ci-dessus dépendent de la loi parfaitement plastique supposée. [États du solveur, empreintes et données par maillage](conge-lisse-vent-600-pa.json)

Pour reproduire, la commande de base est `.venv/bin/python scripts/study_leaf_wind.py benchmarks/claustras-oxymax/convergence-conge-lisse.json benchmarks/claustras-oxymax/sensibilite-largeur-rayon-col.json RUN_JSON`. Ajouter `run MAILLAGE SORTIE NIVEAU` pour chacun des niveaux 3 à 6 et `run MAILLAGE_L3 GRAVITE_L3 3 --gravity-only` pour compléter le cas de référence. Rassembler les résultats avec `compare MAILLAGE_L3 MAILLAGE_L4 MAILLAGE_L5 MAILLAGE_L6 SORTIE_L3 SORTIE_L4 SORTIE_L5 SORTIE_L6 GRAVITE_L3 bilan.json`. En cas de dépassement du délai Docker, une copie de `panel.sta` prise pendant le calcul peut être conservée sous `progress.sta` dans le dossier du niveau pour analyser les incréments achevés.

### Convergence sous vent à 600 Pa après relance

Les niveaux 4 à 6 ont été relancés avec les mêmes fichiers CalculiX. Le délai a été porté à deux heures pour les niveaux 4 et 5 et à trois heures pour le niveau 6. Les niveaux 4 et 5 ont utilisé un thread CalculiX et le niveau 6 en a utilisé deux. Le niveau 3 reprend le calcul achevé précédemment. Le cycle maintient le congé lissé de 0,75 mm, le col de 1,75 mm, le poids propre et la pression de 600 Pa. La décharge retire la pression et le poids propre.

| Niveau | Triangles | Temps du calcul | Flèche normale sous charge | Flèche normale résiduelle | Déformation plastique maximale après décharge | Pic de contrainte au raccord après décharge |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 13 484 | 16,8 min | 53,2018 mm | 38,4340 mm | 7,7315 % | 355,00 MPa |
| 4 | 27 614 | 44,9 min | 53,1771 mm | 38,4086 mm | 7,7297 % | 355,00 MPa |
| 5 | 40 168 | 69,6 min | 53,1777 mm | 38,4093 mm | 7,7299 % | 355,00 MPa |
| 6 | 59 080 | 81,6 min | 53,1774 mm | 38,4090 mm | 7,7298 % | 355,00 MPa |

Les écarts sont calculés par rapport au maillage le plus fin de chaque paire. Le seuil est fixé à 5 % pour les quatre grandeurs comparées en charge et en décharge.

| Grandeur, niveaux 5 et 6 | Écart en charge | Écart après décharge |
|---|---:|---:|
| Flèche normale maximale | 0,001 % | 0,001 % |
| Norme maximale du déplacement | 0,001 % | 0,001 % |
| Déformation plastique équivalente maximale | 0,001 % | 0,001 % |
| Pic de contrainte au raccord | 0,000 % | 0,000 % |

Les quatre grandeurs satisfont le critère de convergence des pics pour les deux phases. L’équilibre des forces est vérifié sur les deux phases de chaque cycle complet. Ces résultats portent sur la loi parfaitement plastique à 355 MPa et les conditions du banc. [Comparaisons par phase, réglages et empreintes des résultats](conge-lisse-vent-600-pa-convergence.json)

Pour reproduire, utiliser la commande du banc sous vent avec `--timeout-seconds 7200` pour les niveaux 4 et 5. Pour le niveau 6, utiliser `--timeout-seconds 10800 --solver-threads 2`. La commande `compare` lit les nouvelles sorties et le niveau 3 de référence.

### Col élargi à 2,25 mm sous un vent de 600 Pa

Les deux variantes conservent le congé lissé de 0,75 mm, l’encastrement inférieur et la loi parfaitement plastique à 355 MPa. Le poids propre et la pression de 600 Pa suivant l’axe mécanique +Z montent simultanément, puis sont retirés ensemble. La géométrie élargie reçoit 28,23 N de force de vent contre 28,22 N pour le col de 1,75 mm, à pression égale.

| Grandeur au niveau 4, 27 614 triangles | Col de 1,75 mm | Col de 2,25 mm | Variation |
|---|---:|---:|---:|
| Flèche normale maximale sous charge | 53,177 mm | 15,559 mm | −70,74 % |
| Flèche normale maximale après décharge | 38,409 mm | 0,290 mm | −99,25 % |
| Norme maximale du déplacement après décharge | 61,078 mm | 0,482 mm | −99,21 % |
| Déformation plastique maximale après décharge | 7,7297 % | 0,2863 % | −96,30 % |
| Pic de contrainte au raccord après décharge | 355,00 MPa | 327,49 MPa | −7,75 % |

Pour le col de 2,25 mm, les cycles sur 13 484 et 27 614 triangles se terminent en charge et en décharge avec équilibre des réactions. L’écart maximal entre maillages est de 1,10 % sur les grandeurs suivies. Les grandeurs suivies satisfont le critère de 5 %. Le col élargi plastifie encore localement dans le modèle à 355 MPa. [Champs résumés, écarts par phase et empreintes des calculs](conge-lisse-col-225-vent-600-pa.json)

Pour reproduire, utiliser `.venv/bin/python scripts/study_leaf_wide_wind.py benchmarks/claustras-oxymax/conge-lisse-vent-600-pa-convergence.json benchmarks/claustras-oxymax/sensibilite-largeur-rayon-col.json RUN_JSON` comme commande de base. Ajouter `run MAILLAGE SORTIE NIVEAU` pour chacun des niveaux 3 et 4 du cas 2,25 mm et 0,75 mm. Rassembler les résultats avec `compare MAILLAGE_L3 MAILLAGE_L4 SORTIE_L3 SORTIE_L4 bilan.json`. Chaque calcul dispose d’un délai de deux heures et de deux threads.

### Col de 2,5 mm sous un vent de 600 Pa

Le congé lissé de 0,75 mm, l’encastrement inférieur et la loi parfaitement plastique à 355 MPa sont repris du cas à 2,25 mm. Le poids propre et la pression de 600 Pa montent simultanément, puis sont retirés ensemble.

| Grandeur au niveau 4, 27 614 triangles | Col de 2,25 mm | Col de 2,5 mm | Variation |
|---|---:|---:|---:|
| Flèche normale maximale sous charge | 15,559 mm | 14,621 mm | −6,03 % |
| Flèche normale maximale après décharge | 0,290 mm | 0,024 mm | −91,68 % |
| Norme maximale du déplacement après décharge | 0,4823 mm | 0,0393 mm | −91,85 % |
| Déformation plastique maximale après décharge | 0,2863 % | 0,2001 % | −30,11 % |
| Pic de contrainte au raccord après décharge | 327,49 MPa | 254,76 MPa | −22,21 % |

Les deux maillages du col de 2,5 mm détectent une déformation plastique équivalente supérieure au seuil de lecture de 10⁻¹⁰ aux points d’intégration. Le pic du maillage fin se situe dans un élément centré vers (20,618 mm, 198,740 mm) dans le repère mécanique. Le déplacement résiduel diminue après élargissement et la plastification locale persiste.

Les cycles sur 13 484 et 27 614 triangles se terminent en charge et en décharge avec équilibre des réactions. L’écart maximal entre maillages est de 1,25 % sur les grandeurs suivies. Les grandeurs suivies satisfont le critère de 5 %. [Comparaison par phase et empreintes des calculs](conge-lisse-col-250-vent-600-pa.json)

Pour reproduire, utiliser `.venv/bin/python scripts/study_leaf_250_wind.py benchmarks/claustras-oxymax/conge-lisse-col-225-vent-600-pa.json` comme commande de base. Ajouter `prepare DOSSIER_R1 benchmarks/claustras-oxymax/contraintes-racine-col-r1.json MAILLAGES` pour reconstruire les maillages. Exécuter `run MAILLAGES RUN_JSON SORTIE_3 3` et `run MAILLAGES RUN_JSON SORTIE_4 4`, puis `compare MAILLAGES RUN_JSON SORTIE_3 SORTIE_4 bilan.json`. Chaque calcul dispose d’un délai de deux heures et de deux threads.

### Col de 3 mm sous un vent de 600 Pa

Les deux maillages détectent une plastification au raccord du col de 3 mm. Le calcul reprend le congé lissé de 0,75 mm, l’encastrement inférieur et la limite élastique supposée de 355 MPa. La pression et le poids propre sont appliqués ensemble, puis retirés ensemble.

| Grandeur au niveau 4, 27 614 triangles | Col de 2,5 mm | Col de 3 mm | Variation |
|---|---:|---:|---:|
| Flèche normale maximale sous charge | 14,621 mm | 13,541 mm | −7,39 % |
| Flèche normale maximale après décharge | 0,02410 mm | 0,00186 mm | −92,27 % |
| Déformation plastique équivalente maximale après décharge | 0,20012 % | 0,10054 % | −49,76 % |
| Pic de contrainte de von Mises au raccord après décharge | 254,76 MPa | 147,06 MPa | −42,28 % |

Le pic de déformation plastique se trouve au raccord, dans un élément centré à x = 20,59 mm et y = 198,48 mm. La flèche maximale se produit à la pointe de la feuille, à x = 260 mm et y = 200 mm. Entre 13 484 et 27 614 triangles, le pic plastique passe de 0,09892 % à 0,10054 %. L’écart de 1,61 % est le plus élevé des grandeurs suivies et respecte le critère de 5 %. Les deux cycles atteignent la décharge complète. Ces valeurs sont des simulations sur géométrie nominale. [Résultats et empreintes des calculs](conge-lisse-col-300-vent-600-pa.json)

Pour reproduire, suivre les commandes de la section précédente avec `conge-lisse-col-250-vent-600-pa.json` comme bilan de référence et ajouter `--neck-width 3` à la commande `prepare`.

### Col de 3,5 mm sous un vent de 600 Pa

Les deux maillages détectent une plastification au raccord. Du col de 3 mm à celui de 3,5 mm, le pic plastique diminue de 57,0 %. Le calcul conserve le congé lissé de 0,75 mm, l’encastrement inférieur et la loi élastique parfaitement plastique à 355 MPa. Le poids propre et la pression sont appliqués puis retirés ensemble.

| Grandeur au niveau 4, 27 614 triangles | Col de 3 mm | Col de 3,5 mm |
|---|---:|---:|
| Flèche normale maximale sous charge | 13,541 mm | 12,763 mm |
| Flèche normale maximale après décharge | 0,001862 mm | 0,000242 mm |
| Déformation plastique équivalente maximale après décharge | 0,10054 % | 0,04323 % |
| Pic de contrainte de von Mises au raccord après décharge | 147,06 MPa | 71,65 MPa |

Le pic plastique se trouve dans un élément centré à x = 20,55 mm et y = 198,23 mm. Il passe de 0,04234 % à 0,04323 % entre les maillages de 13 484 et 27 614 triangles, soit un écart de 2,06 % rapporté au maillage fin. L’écart maximal sur les grandeurs suivies atteint 2,20 %, sous le critère de 5 %. Les deux cycles atteignent 600 Pa et la décharge complète. [Résultats et empreintes des calculs](conge-lisse-col-350-vent-600-pa.json)

Pour reproduire, reprendre la procédure du col de 2,5 mm avec `conge-lisse-col-300-vent-600-pa.json` comme bilan de référence et `--neck-width 3.5` à la commande `prepare`.

## Résultats IA et performances

- **IA paramétrique.** Cinq briefs pilotes et deux briefs inédits ont été joués trois fois chacun sur un modèle local Qwen de 4 milliards de paramètres, exécuté sur CPU. Les 21 tirages ont chacun produit au moins un DXF relu dans la cible de 30 % ± 5 points. Sur les 63 propositions et corrections, 63 DXF passent la relecture géométrique, 55 respectent la cible et les 63 présentent une alerte d’ajour. La relecture avec la version corrigée retrouve l’alerte d’ajour sur les 63 dessins et une alerte de densité de coupe sur huit. À la cible demandée, environ 70 % du panneau est ouvert, au-dessus du repère provisoire de 50 %. L’ajustement de l’occultation est effectué par le moteur. La qualité visuelle, la conformité atelier et le gain de temps par rapport à un opérateur restent à mesurer. [Tirages, SVG, empreintes DXF et constats](essais-ia.json) · [Relecture finale des 63 dessins](relecture-ia.json)
- **SVG libre.** Sur le même poste CPU, l’essai de feuillage a atteint sa limite de 120 s. Le premier dessin avait une occultation de 81 % et une bordure interrompue. Une correction dépassait le panneau. Le parcours conserve ces résultats pour examen. [Essai libre et réponses originales](essai-svg-libre.json)
- **Calcul mécanique.** Vingt répétitions sur chacun des deux dessins, sur ce poste, maillage nominal de 8 mm. Pour le col fin, le calcul horizontal prend 3,21 s en médiane et 3,57 s au 95e percentile. Une demande identique prend 0,29 et 0,31 s respectivement. Le changement de pose prend 3,15 et 3,73 s. Pour le col renforcé, les médianes sont de 3,28 s, 0,28 s et 3,14 s. Le contrôle séparé par recalcul forcé retrouve le même pic signé de −4,415618 mm au même point sur le col fin. [Chronos de maillage, de solveur et d’ouverture du résultat](temps-mecaniques.json) · [Comparaison avec le recalcul forcé](cache-equivalence.json)
- **Affichage.** Une fois les champs chargés, le rendu mutualise les demandes de dessin sur une trame. Sur 20 alternances de la pièce et de sa déformée dans Chromium sans écran avec SwiftShader, les 95es percentiles passent de 1 787 à 298 ms pour la géométrie et de 1 160 à 257 ms pour la déformée. Les premiers affichages à froid restent plus lents. Ces mesures excluent le chargement des champs, la résolution et le transfert natif. [Trames individuelles avant et après optimisation](affichage.json)
- **Analyse laser.** Après modification d’épaisseur, le 95e percentile local est de 177 ms pour la feuille fine, 140 ms pour la renforcée et 694 ms pour le motif dense du catalogue. Les passages à cache vide et à dessin identique sont publiés séparément. [Mesures d’import, de masse et d’analyse](iterations.json)

## Relecture et décision atelier

Opus 5.5 a relu séparément les étapes 0 à 7. Ses contre-épreuves ont notamment reproduit puis vérifié les corrections des confirmations de tôle, de la localisation des cols, de la conservation du projet pendant le calcul, de l’équilibre mécanique, de la provenance des dessins et de la réutilisation des résultats. La préparation locale du pilote est utilisable. La qualification physique et la décision de lancer une découpe restent ouvertes.

Le 23 novembre 2026, la suite Python a compté 2 263 réussites et 21 tests ignorés. La suite de l’interface a compté 632 réussites et celle du composant natif Rust en a compté 27. Après le dernier ajustement des cols en V, les 51 comparaisons de référence de l’analyse ont aussi été rejouées avec succès.

La décision de fabrication reste ouverte pour la tôle de cette commande et la relecture du DXF dans la FAO de l’atelier. La calibration du voile, la comparaison aux mesures sur pièces et le chronométrage avec opérateur exigent les relevés prévus plus haut.
