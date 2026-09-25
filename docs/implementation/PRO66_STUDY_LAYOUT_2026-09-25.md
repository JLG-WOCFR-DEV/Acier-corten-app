# Consultation 3D — panneau, valeurs et légende visibles ensemble

La consultation de l’étude Ramures utilise maintenant deux zones sur écran de bureau : résultats et hypothèses à gauche, scène 3D à droite. Les valeurs proviennent toujours du même JSON vérifié ; aucun résultat n’a été recalculé ni rattaché au projet modifiable en échec.

## 1. État initial — lecture fragmentée

Dans la capture initiale à 1366 × 768, la page mesure 1 134 px de haut. La légende commence vers 936 px, hors de la fenêtre ; le panneau est tronqué au bas de l’écran.

![Avant](../verification/local-evidence/pro66-study-layout-2026-09-25/01-study-before.png)

## 2. Consultation sur bureau — corrigée

À 1366 × 768 et 1024 × 768, la page conserve la hauteur de la fenêtre. La scène entière, les commandes essentielles et la légende MPa sont visibles ensemble. La masse, le poids de référence, le déplacement maximal, la contrainte extraite et les conditions restent à côté. Les doublons de masse dans l’en-tête de la scène sont masqués uniquement dans cette disposition ; les mêmes valeurs restent accessibles dans le résumé.

Les textes d’échelle et de sonde sont placés au-dessus et au-dessous du canvas, afin de ne pas masquer une partie de la tôle. Les champs scientifiques, le repère, les interactions de la caméra et les palettes ne sont pas modifiés.

![Après à 1366 × 768](../verification/local-evidence/pro66-study-layout-2026-09-25/02-study-1366-after.png)

![Après à 1024 × 768](../verification/local-evidence/pro66-study-layout-2026-09-25/03-study-1024-after.png)

## 3. Déformation et preuves — consultables

Les commandes non déformée, déformée réelle ×1 et amplification restent distinctes. L’essai de l’amplification donne ×204, toujours indiqué dans le champ et la légende de la scène. Aucun pli permanent n’est déduit de cette amplification.

![Amplification explicitement indiquée](../verification/local-evidence/pro66-study-layout-2026-09-25/04-study-amplified.png)

L’ouverture des empreintes allonge uniquement le contenu défilant du panneau gauche ; elle ne déplace pas la scène. Ce panneau reçoit le focus au clavier. Les détails avancés de la scène restent accessibles par défilement si leur ouverture dépasse l’espace disponible : le critère de visibilité simultanée concerne l’état principal, détails fermés.

## 4. Petite fenêtre — mode empilé

Sous 900 px de large ou 600 px de haut, les informations et la scène se suivent dans une page défilante. Le contrôle à 320 × 568 ne montre pas de débordement horizontal. Ce test ne remplace pas une recette de zoom texte à 200 % ni un test de lecteur d’écran.

## Validation

Version locale **release-4ad4e042b1704812** installée ; précédente `release-8573077de472408f` conservée. Manifeste vérifié, worker identique à la version précédente et données de consultation conformes au reçu de construction. [Preuve de livraison](../verification/local-evidence/pro66-study-layout-2026-09-25/verification.json).

- 67 tests frontend réussis ; compilation TypeScript/Vite et binaire Linux reconstruits.
- Captures après chargement complet ; mesures DOM de la scène et de la légende dans [layout-proof.json](../verification/local-evidence/pro66-study-layout-2026-09-25/layout-proof.json).
- Vue ×1 et ×204 inspectée ; données numériques et avertissements inchangés.
- Défilement clavier indépendant confirmé avec Fin dans la région des hypothèses : 259 px défilés, légende toujours dans la fenêtre ; [preuve](../verification/local-evidence/pro66-study-layout-2026-09-25/provenance-keyboard.json).
- Aucun solveur lancé, aucun changement du worker Python.

Recette native toujours ouverte. Cette étape corrige la consultation indépendante, sans déclarer convergé le projet Ramures réanalysé.

Plan IA : Sol `medium`, sans Astra ni agent parallèle ; modèle/effort effectifs et coût non mesurés. Suite prioritaire : revue de l’ensemble des modifications accumulées avant commit/push, puis les gates natifs et physiques restant explicitement ouverts.
