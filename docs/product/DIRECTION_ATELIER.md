# Direction de l’interface — bibliothèque et atelier

Direction implémentée progressivement à partir de l’audit du 25 septembre. Les schémas initiaux étaient des propositions ; cette version décrit les décisions effectivement traduites dans le code, qui restent ajustables après usage.

## Organisation

- **Bibliothèque** : page de choix visuel, filtre par famille, aperçu, import distinct, reprise des copies locales. La collection décorative reste séparée des cas techniques.
- **Atelier** : tôle au centre ; paramètres de l’étape à gauche ; observations ou résultats à droite. Les inspecteurs défilent indépendamment. Le choix du calcul appartient à l’inspecteur de résultats.
- **Géométrie** : dimensions, épaisseur, analyse ; vectorisation seulement lorsque la source courante est une image ; corrections et poignées seulement lorsque l’outil est ouvert.
- **Mécanique** : appuis et charges visibles ; données matière, répétitions et options détaillées repliables. Les unités et conventions restent explicites.
- **Résultats** : lecture de la révision sélectionnée, masse, poids de référence, épaisseur, solveur ; passage explicite à la configuration pour modifier le cas. Aucun formulaire de vectorisation.
- **Outils & commandes** : palette accessible avec recherche, actions avancées et journal. Suppression du doublon Bibliothèque/Nouveau et du bouton Journal permanent.

## Fondations

`desktop/src/workbench.css` introduit les tokens surface, texte principal/secondaire, bordure, action, avertissement, erreur et focus, ainsi que les tailles et espacements de base. Le fond reste minéral clair, le texte vert charbon et l’action brun corten. Les palettes scientifiques des contraintes ne sont pas remplacées par les couleurs de marque.

Les contrôles doivent rester reconnaissables, leurs unités lisibles et les textes courants suffisamment contrastés. La migration des anciens styles se poursuit : la présence des tokens ne signifie pas que chaque écran secondaire a déjà été audité.

## Espace et interactions

À partir de 900 px de largeur et 600 px de hauteur, l’atelier occupe la fenêtre. À 1024 × 768, trois colonnes fixes restent disponibles. À partir de 1050 px, les séparateurs sont ajustables à la souris et aux flèches du clavier. Les largeurs des deux inspecteurs sont bornées ensemble afin de préserver au moins 340 px de vue centrale.

Sur une fenêtre plus étroite ou moins haute, retour au défilement normal : vue centrale en premier, puis paramètres et résultats. L’ouverture d’explications détaillées peut faire défiler le panneau concerné ; elle ne doit pas masquer définitivement une commande.

La palette de commandes utilise un dialogue modal natif HTML, avec fond inerte, focus sur la recherche, boucle Tab, Escape et restauration du focus. Les raccourcis d’étape ne changent pas le fond pendant son ouverture.

## Contraintes scientifiques conservées

Le calcul sélectionné, ses unités et son appartenance à une révision restent explicites. L’échelle des contraintes reste visible. Les commandes ×0, ×1 et amplification gardent leur signification. L’alerte d’hypothèses et « pli permanent non calculé » restent visibles ; les explications complètes sont dépliables. Le poids de référence ne rajoute aucune charge au calcul. Le résultat numérique ne devient jamais une qualification du montage.

## Acceptation restante

Recette native Tauri, zoom texte réel à 200 %, écran raster, variantes et tous les états de panne. Les captures navigateur de géométrie/résultats et les tests de dimensions ne suffisent pas à déclarer une conformité d’accessibilité globale.
