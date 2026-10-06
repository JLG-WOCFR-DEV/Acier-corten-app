# Recette native responsive — 7 octobre 2026

Périmètre : application Tauri Linux x86_64, WebKitGTK/XWayland, projet synthétique de 200 × 300 × 3 mm avec un ajour. Vérifier l’accès aux paramètres et à l’aperçu, les thèmes et le zoom, puis le chargement de l’étude conservée et les exports. Aucun nouveau calcul mécanique lancé.

## 1. Géométrie et paramètres — corrigés

À la taille minimale, les réglages d’apparence ouverts masquaient presque entièrement la tôle. Ils sont désormais repliés par défaut. Sous 800 px CSS de hauteur, les paramètres sont accessibles dans un volet ; la scène conserve sa place et l’inspection son défilement. La collision d’une ancienne règle `grid-column: 1/-1` à 960 × 540 CSS est corrigée par un placement explicite des deux colonnes.

![Fenêtre minimale : comparaison](minimum-comparison.png)

À gauche : ancienne fenêtre avec GTK 200 %, image ramenée à 1 050 × 700 pour comparer la mise en page. Le viewport ancien est déduit du facteur GTK ; à droite il est mesuré dans l’application. Les captures ne constituent pas une comparaison de pixels à facteur identique.

![Paramètres à 200 %](minimum-light-200-parameters.png)

Le volet s’ouvre et se ferme, ses champs existent et le projet reste conservé. La saisie et l’abandon entre les vues ont aussi leur recette React dans la [baseline](../baseline-2026-10-06/views-browser-checks.json).

## 2. Thèmes et zoom — 12 cas vérifiés

[Mesures exactes](matrix.json) pour 1 050 × 700, 1 440 × 940 et 1 920 × 1 080 pixels demandés, clair/sombre et WebView à 100/200 %. Le facteur GTK est fixé à 1 pour cette matrice ; le facteur hérité de 2 a été relevé séparément. Le zoom de la WebView est réel : par exemple, 1 050 × 700 donne 525 × 350 CSS à 200 %, avec une densité de 2. Une mise à l’échelle fractionnaire du compositeur arrondit parfois la hauteur d’un pixel ; la valeur réelle est conservée dans le JSON.

![Matrice native](matrix-contact-sheet.png)

Aucun débordement horizontal du document mesuré. À 200 %, le défilement est nécessaire pour rejoindre la scène sur les petites hauteurs. Les deux colonnes restent accessibles à 960 × 540 CSS ; la scène a été rejointe par l’API d’accessibilité native, puis capturée.

![Scène accessible à 960 × 540 CSS](960-540-canvas-visible.png)

Le journal de débogage affiche viewport/densité/débordement et propose 100/200 %. Les raccourcis de zoom Tauri sont activés avec leur permission dédiée. [API Tauri](https://v2.tauri.app/fr/reference/javascript/api/namespacewebview/).

## 3. Ramures et exports — vérifiés

La première capture de Ramures affichait `TypeError: Load failed`. La politique de connexion autorisait l’IPC mais pas les ressources de l’application elle-même. Ajouter `'self'` à `connect-src` rétablit le JSON de l’étude conservée. Le canvas, les valeurs et le retour au projet sont ensuite vérifiés à 100/200 %. [Référence CSP Tauri](https://v2.tauri.app/security/csp/).

![Ramures dans Tauri](study-preview-native.png)

Les dialogues natifs ont produit un DXF, un SVG et un ZIP sur le projet synthétique. La [relecture finale](../baseline-2026-10-06/final-native-checks.json) trouve une différence de surface et de frontière nulle, avec la même topologie. L’inventaire des sept fichiers du ZIP passe l’inspecteur. Son objet reste `review_and_quote_not_manufacturing_authorization` ; aucune approbation de fabrication ajoutée.

## Fiabilité des captures et limites

Les captures T3 ont échoué pendant cette session ; la recette navigateur reste une preuve de comportement, distincte de cette recette native. Les écrans sont passés en DPMS éteint. Les captures natives proviennent donc de la fenêtre X11 exacte via ImageMagick, vérifiées après sauvegarde. Une tentative avec deux instances a été écartée : le protocole final impose un seul processus, un ID de fenêtre trouvé par PID/titre, et une taille PNG identique à celle de cette fenêtre. Les images de la matrice finale respectent ces contrôles. Le collage `before-grid-collision-contact.png` conserve le défaut observé avant correction.

Le clavier/focus système n’a pas pu être recetté une fois les écrans éteints ; les actions AT-SPI, le défilement et les boutons de zoom ont été utilisés. Les raccourcis de zoom sont configurés mais pas déclarés testés au clavier sur ce poste. Ces observations ne prouvent pas une conformité WCAG complète. Windows, macOS, le lancement sous Wayland natif, les cas sans XWayland et les profils DPI supplémentaires restent à recetter. Aucun réglage système ou écran n’a été modifié pour contourner ces limites.
