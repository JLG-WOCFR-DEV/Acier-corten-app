# Plan d’action pour les claustras IA en Corten

23 novembre 2026 · Plan révisé après relecture par Claude Opus 5.5

**Premier résultat à livrer** — Ouvrir un dessin personnel dans l’application de bureau, choisir une tôle référencée, comparer le motif initial à une version renforcée sous son propre poids, puis produire les DXF de revue correspondant aux deux versions.

Le premier essai utilisera un même feuillage décliné en deux géométries, avec une branche fine puis renforcée. L’équipe peut utiliser dès le départ le parcours ChatGPT par copier-coller. Préparer les essais et instrumenter les temps dès le premier lot évite d’attendre la fin du développement pour découvrir un problème de précision ou de fluidité.

Les résultats obtenus, les fichiers de contrôle et les validations encore ouvertes figurent dans le [bilan du pilote](../../benchmarks/claustras-oxymax/README.md#résultats-numériques-du-pilote).

## 0. Préparer le pilote, dès le lancement

**Responsables proposés** — Produit, méthodes et référent mécanique. Préparer une demande datée à Oxymax pour une référence de tôle, ses règles laser et la revue de deux DXF. Prévoir avec l’atelier le montage, les instruments, le nombre de pièces répétées par variante et les délais de découpe. La commande des pièces intervient après la revue des dessins. Le développement peut commencer sur un profil provisoire.

**Référence de départ** — Chronométrer l’actuel parcours copier-coller sur cinq briefs, dont le feuillage, et conserver les fichiers obtenus. Sur la machine cible, relever le délai du premier affichage et de l’analyse. Budgets initiaux proposés pour le prototype : premier retour visuel dans les 500 ms suivant une modification sur un panneau déjà chargé, analyse des cas étalons sous 5 s pour 3 000 trous et 15 s pour 6 669 trous. Publier séparément le temps du solveur et celui d’attente de l’utilisateur.

Le [dossier pilote](../../benchmarks/claustras-oxymax/README.md) rassemble les géométries, la demande et les relevés.

## 1. Corriger la mesure des cols de métal sur le feuillage

**Responsables proposés** — Géométrie et recette. La sonde de relecture sur un cadre de 400 × 400 mm montre que l’érosion détecte une rupture mais que le constat de métal mince peut pointer dans la feuille et annoncer une largeur moyenne de 84 à 99 mm pour un col réel de 2 mm.

**Recette** — Transformer la sonde en test reproductible avant correction. Vérifier la position dans le col et sa largeur minimale, en mm, sur des longueurs de col de 2, 5 et 30 mm, avec un seuil d’essai de 8 mm. Ajouter la variante renforcée et un témoin sans étranglement pour détecter les fausses alertes. Ces dimensions décrivent le jeu de tests. L’atelier fixera les seuils de production.

## 2. Relier le profil Oxymax au choix de tôle

**Responsables proposés** — Développement et méthodes, avec Oxymax pour la confirmation des références.

- Obtenir pour le pilote une référence écrite ou un devis daté associant nuance, épaisseur nominale et tolérance, format utile, procédé et disponibilité. Associer les règles applicables de pont, trou, bord, amorçage, tolérance et convention DXF. Consigner la provenance de chaque valeur et qui assure la compensation du trait de coupe.
- Versionner le schéma du profil atelier (v4 → v5) pour représenter des options discrètes et mettre à jour le contrôle THICKNESS_OUTSIDE_PROFILE. Conserver les intervalles des anciens projets comme des plages déclarées. Distinguer une capacité machine, une option disponible sur devis et une disponibilité confirmée pour la commande.
- Faire consommer la même révision du profil par le brief IA, les contrôles, le choix de matière et le dossier atelier. Autoriser le travail exploratoire avec des hypothèses identifiées, puis signaler les dossiers à actualiser après changement de profil.

**Recette** — Sur un profil d’essai proposant deux épaisseurs disjointes, une épaisseur intermédiaire reste à confirmer. Un ancien projet se rouvre. La référence retenue et sa source se retrouvent dans le dossier de devis. La confirmation d’Oxymax conditionne l’essai physique et l’appellation « confirmé » pour le domaine concerné.

## 3. Montrer la déformation du dessin personnel sous son poids

**Responsables proposés** — Moteur géométrique, mécanique et interface de bureau. Démarrage possible avec une matière provisoire.

- Partir de la géométrie corrigée utilisée pour le DXF. Calculer la masse sur l’aire nette de métal, l’épaisseur et la masse volumique. Afficher séparément masse en kg et poids en N.
- Réutiliser build_case, la gravité vectorielle et la vue native de résultats. Proposer deux préréglages : plaque horizontale portée sur son pourtour et plaque verticale encastrée au bord inférieur. Dessiner les appuis idéalisés et indiquer « stabilité non évaluée » dans le calcul linéaire vertical. Montrer la direction de la gravité, la forme initiale, la déformée, le déplacement hors plan maximal en mm et sa position. Proposer l’échelle réelle et une amplification indiquée.
- Le calcul natif conserve actuellement le verrou d’écriture du projet. Figer les entrées sous verrou, calculer hors verrou dans un dossier propre au travail, puis rattacher atomiquement le résultat si la révision et la configuration concordent. Permettre l’annulation et la reprise après interruption du worker ou du solveur. Identifier chaque résultat par la géométrie, la matière, les appuis, les charges et les paramètres du calcul. Après ajout d’un pont, changement de pose ou annulation, invalider les résultats périmés. Présenter un motif détaché ou un calcul interrompu avec son motif d’indisponibilité.

**Recette** — Depuis deux SVG personnels, retrouver la masse par un calcul indépendant. Vérifier la direction de déplacement et l’équilibre entre poids et réactions sur un cas de référence. Modifier la largeur d’une branche et retrouver dans les résultats, la vue et le DXF la même révision. Modifier un dessin pendant son calcul, lancer le suivant et vérifier que le premier ne remplace jamais le résultat courant ni une édition enregistrée. Le cas vertical idéal doit pouvoir afficher une flèche hors plan nulle, avec les hypothèses qui expliquent cette valeur.

## 4. Vérifier la précision sur les parties fines et la pose réelle

**Responsables proposés** — Référent mécanique et atelier d’essai. Deux travaux avec des critères de sortie distincts.

**4a · Capacité numérique** — Ajouter au chemin natif une étude des modes de flambement sur une géométrie de référence puis sur le col. Démontrer séparément la faisabilité de la coque non linéaire avec imperfection et décharge. Le modèle web à un mode global reste un terme de comparaison. Si le modèle avancé échoue, conserver la portée linéaire du prototype et consigner la limite.

**4b · Essais physiques** — Lancer la découpe après accord atelier sur les dessins du lot 5. Les préparatifs peuvent avancer en parallèle de 4a et 5.

- Définir les fixations et leurs jeux, les points de mesure, les incertitudes et les critères d’accord avant les essais. Traiter séparément le poids en manutention, le poids en pose et le vent du site. Documenter pression et conditions de montage.
- Utiliser une plaque pleine comme référence, puis les deux feuillages. Raffiner le maillage aux étranglements et aux appuis. Suivre la convergence de la flèche et contrôler l’équilibre des réactions. Examiner les modes locaux de flambement et déclencher un calcul de coque non linéaire avec imperfection et décharge si la géométrie ou les déplacements le justifient.
- Répéter les essais sur plusieurs pièces par version et relever l’épaisseur réelle en plusieurs points. Mesurer masse et forme de référence en sortie de découpe dans une orientation et sur des appuis documentés, puis déplacements aux mêmes points sous charge et après décharge. Comparer l’évolution entre versions en intégrant l’incertitude. Distinguer le voile initial, la déformation élastique, le flambement et un résidu permanent.

**Recette** — Avant découpe, inscrire au protocole les écarts admissibles en mm, la répétabilité des mesures et le critère de convergence. Comme cible numérique initiale à valider, viser moins de 5 % de variation du déplacement entre les deux derniers raffinements, avec un seuil absolu en mm près de zéro. Ne retenir un effet du renforcement que si l’écart dépasse l’incertitude combinée. Le rapport indique pour chaque montage les hypothèses, écarts calcul–mesure, incertitudes et domaine couvert. Un écart hors critère ou un arrêt du solveur donne un résultat indéterminé pour la décision correspondante. Une simulation fiable de la plaque couchée ne vaut que pour les conditions éprouvées.

## 5. Fermer les angles morts du contrôle laser

**Responsables proposés** — Géométrie et méthodes atelier. Le corpus peut être préparé pendant les essais mécaniques.

- Partir des mesures de cols du lot 1 et des détecteurs existants (pointes, ponts longs, îlots et densité de coupe). Les confronter aux règles du lot 2 sur les motifs qui posent problème au laser : pointes longues, évidements serrés, grappes de petites découpes et métal isolé.
- Pour chaque constat, montrer l’emplacement, la largeur ou la densité mesurée, l’unité, le seuil et sa source. Calibrer le risque de voile thermique sur des retours de découpe. Proposer des corrections prévisualisables, puis reprendre tous les contrôles après application.
- Conserver la géométrie nominale dans le DXF lorsque la FAO de l’atelier applique la compensation. Vérifier l’échelle, les contours et la topologie par relecture.

**Recette** — Le corpus contient des cas de part et d’autre des limites, dont un col défaillant dans un contour unique. Un pont ajouté peut résoudre un défaut et en créer un autre : les deux états doivent être correctement expliqués. Faire relire au moins un DXF par l’atelier dans sa chaîne habituelle.

## 6. Intégrer la génération et la correction par IA

**Responsables proposés** — Intégration IA et interface. Le développement peut démarrer après les lots 1 et 2. Le lot 3 permet la comparaison mécanique, les lots 4 et 5 délimitent les indications physiques et atelier affichables.

- Choisir un premier fournisseur après essai comparatif sur le corpus du lot 0. Passer par un adaptateur natif compatible avec la politique réseau de Tauri, garder la clé dans le trousseau système et rendre visible le contenu du brief ou du dessin transmis avant envoi. Lui transmettre les dimensions, le profil applicable, les zones à préserver et le taux d’occultation recherché et sa tolérance. Récupérer un candidat, exécuter le lecteur géométrique strict, puis renvoyer les constats mesurés pour une correction bornée en nombre d’essais, délai et coût. Interrompre la boucle si les constats bloquants cessent de diminuer.
- Comparer les candidats par occultation, pont le plus fin mesuré, masse, déplacement disponible et temps de correction. Afficher les critères indéterminés. Conserver l’original, les modifications et le choix de l’utilisateur.
- Piloter sur cinq briefs avec plusieurs tirages par brief, puis vérifier sur des briefs supplémentaires avant généralisation. Comparer à la référence manuelle chronométrée du lot 0 : part des variantes donnant un DXF relu, temps jusqu’au premier résultat exploitable, corrections humaines et coût par motif retenu.

**Recette** — Une demande de feuillage aboutit à deux variantes comparables. Un SVG invalide, une interruption du fournisseur ou un dépassement de budget laisse le projet récupérable. Le candidat retenu passe par les mêmes contrôles que tout SVG importé.

## 7. Réduire les délais pendant les itérations

**Responsables proposés** — Développement et recette sur la machine cible. Instrumentation dès le lot 0, optimisation après mesure.

- Chronométrer l’import, l’affichage de la masse, l’analyse laser, le maillage et l’affichage de la déformée. Utiliser les deux feuillages et un motif dense sur le matériel de l’atelier. Mesurer à froid puis après modification, avec mémoire maximale et délais médian et au 95e percentile sur au moins vingt répétitions par scénario, en conservant les mesures individuelles.
- Conserver les budgets existants pour l’analyse géométrique de 3 000 et 6 669 trous. Définir séparément avec l’opérateur le délai acceptable pour le premier retour visuel et le calcul mécanique complet.
- Vérifier l’annulation déjà intégrée au lot 3 lors des essais de performance. Réutiliser le maillage si géométrie, politique de raffinement et zones d’appui le permettent. Mettre en cache les résultats selon toutes leurs entrées et la version du solveur.

**Recette** — Modifier rapidement motif, épaisseur et appuis pendant un calcul. L’interface reste manipulable, seule la dernière demande applicable est affichée et son résultat concorde avec un recalcul sans cache. Publier les temps mesurés et les conditions de mesure.

## Jalons de décision

1. **Prototype numérique après les lots 1 à 3.** Sur un SVG personnel, comparer deux variantes en masse et déplacement, avec traçabilité jusqu’au DXF. Les hypothèses matière restent visibles en attendant une confirmation.
2. **Pilote atelier après les lots 4 et 5.** Disposer de la référence de tôle, d’un DXF accepté pour l’essai et des relevés sur plusieurs pièces de chaque variante. Décider quelles configurations peuvent être proposées avec un résultat mécanique vérifié.
3. **Parcours IA intégré après les lots 6 et 7.** Rejouer le corpus pilote sur la machine cible, comparer au parcours manuel et vérifier le résultat sur des briefs inédits. Décider de la mise à disposition selon la qualité des dessins obtenus, le gain de temps observé et le coût.

## Points d’appui dans le projet

- [Profil atelier](../../src/oxypanel/workshop_profile.py), [contrôles géométriques](../../src/oxypanel/geometry.py) et [dossier de devis](../../src/oxypanel/quotation.py).
- [Parcours IA et export laser](../workflows/PROMPTS_DECOUPE_LASER.md), [construction et verrouillage du cas natif](../../src/oxypanel/projects.py), [modèle de cas mécanique](../../src/oxypanel/mechanical_case.py) et [limites de la simulation navigateur](../verification/gpt-site-nonlineaire-2026-11-16/README.md).
- [Données nécessaires aux essais](../qualification/DONNEES_A_OBTENIR.md) et [budgets de performance](../../tests/test_performance_budgets.py).
