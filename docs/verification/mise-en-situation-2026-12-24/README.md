# D6 · Mise en situation

24 décembre 2026. Tâche D6 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

Une première version dessinait une pelouse plate et un mannequin en capsules. Le rendu a été jugé insuffisant et remplacé par des lieux photographiés à 360°, dont la lumière éclaire aussi le panneau.

## Ce qui change

- **« En situation »** dans la vue 3D d’un projet : le panneau vu à hauteur des yeux. Distance, hauteur des yeux, décalage de côté, face regardée et garde au sol se règlent en millimètres.
- **Trois lieux photographiés** : « Jardin au soleil », « Terrasse pavée » et « Cour plantée », plus un sol « Neutre, sans texture ». La photo est projetée sur le sol et autour du panneau. Le ciel, le soleil et leur énergie sont relevés dans la même image et éclairent le métal : reflets, ombres et couleur concordent.
- **Ombre au sol** découpée selon le motif. Sous un ciel couvert, une ombre douce de contact.
- **Personnes habillées**, assise (avec chaise et table de jardin) ou debout, devant ou derrière le panneau.
- **« Grande vue »** : la scène remplit la fenêtre, réglages à droite. Échap en sort.
- **Appuis déclarés dans le projet** dessinés d’après le site enregistré. Rien n’est dessiné sans eux.
- **Photo du site** en fond, avec horizon et repère de taille. Elle reste en mémoire pour la session : ni copiée dans le projet, ni envoyée.
- **Reprise** des situations de la mesure d’intimité, et de la mesure enregistrée du projet.

## Contrôles de la feuille de route

| Contrôle | Preuve |
|---|---|
| Décor et fixations non calculées portent une légende | Sur la vue, sous la vue et sur l’image exportée : « décor illustratif, fixations non calculées », lieu « photographié ailleurs que sur votre site » |
| Une photo sans référence n’autorise aucune mesure | Aucune distance n’est affichée ni réglable tant que l’horizon et le repère ne sont pas placés |
| Scène sans texture | Fichiers photographiques refusés : sol neutre et mannequin simple, la vue reste utilisable |
| Retour 2D après perte du contexte GPU | Message, réglages bloqués, « Revenir au dessin 2D » en un clic |
| Sans orientation du site, ne rien projeter | Règle conservée pour le sol neutre et la photo du site. Dans un lieu photographié, l’ombre est celle du décor. La légende dit : « elles ne disent rien de l’ensoleillement de votre site » |

La taille du panneau à l’écran suit la distance : 372 px pour 371 attendus à 3 m, 186 pour 185 à 6 m.

## Défauts trouvés pendant la revue

- Grande vue limitée aux deux tiers de la hauteur par une règle de la page. Visible seulement dans l’application installée. Corrigé.
- Liseré blanc autour des cheveux, dû aux bords de la texture. Corrigé dans la préparation des fichiers.
- Site du projet lu au mauvais endroit : aucun appui n’était jamais dessiné. Corrigé, avec son test.

## Vérifications

| Vérification | Résultat |
|---|---|
| Tests de l’interface | 791 réussis. Un passage antérieur, machine très chargée, a vu un test de navigateur dépasser son délai ; il passe seul et dans la série suivante |
| Tests Python | 2 617 réussis, 1 ignoré, 1 mesure de temps échouée pendant que d’autres recettes tournaient puis réussie seule. Aucun code Python de l’application n’a changé |
| Recette `situation` | Réussie sur la carte graphique et en rendu logiciel, à 1 300 et 560 px de large, et sans textures |
| Autres recettes de l’atelier et `materialLight` | Réussies. Au premier démarrage du serveur de test, deux recettes ont échoué parce que la page se rechargeait ; elles passent ensuite |
| Retour à l’atelier | Après deux lieux, l’image de l’atelier est identique au point près |
| Application installée (Linux, WebKit, rendu logiciel) | Les trois lieux, la grande vue, Échap au clavier, fenêtre de 960 × 540. Fichiers du projet identiques avant et après |

**Non vérifié** : écran réel, macOS, Windows, fluidité sur une carte graphique intégrée.

## Poids

17,4 Mo de fichiers s’ajoutent à l’application : 16,4 pour les lieux, 1,1 pour les personnes. Ils sont lus à la demande, un lieu à la fois ; son image occupe environ 130 Mo de mémoire graphique.

## Sources

Lieux et mobilier : Poly Haven, CC0. Personnes : Microsoft Rocketbox, licence MIT, dont le texte accompagne les fichiers. Détail dans [SOURCES.md](../../../desktop/public/materials/SOURCES.md).

## Limites

- Le décor ne reproduit pas le site de l’utilisateur. Pour cela, il y a la photo.
- S’éloigner beaucoup en tournant autour du panneau étire les objets proches du décor : la photo n’a pas de relief.
- L’ambiance « Jardin » des réglages de matière garde son décor dessiné.
