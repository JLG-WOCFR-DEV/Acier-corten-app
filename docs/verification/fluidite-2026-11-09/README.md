# Fluidité de l'interface — 9 novembre 2026

Question posée : faut-il quitter Tauri pour GPUI ou Rune afin de gagner en fluidité ? Avant de répondre, il fallait mesurer la fluidité de l'interface elle-même, dans le binaire natif reconstruit, puis comparer les mêmes gestes sous Chromium.

## Conditions

| Élément | Valeur |
|---|---|
| Commit | `fe52b79` |
| Binaire | `bash scripts/build-desktop.sh` réussi le 9 novembre (22 s) ; SHA-256 `9a50ebd87784e9fedf16692c444f91476d5932317ba7bb236c06a48e1d248f83` |
| Poste | Hyprland (Omarchy), NVIDIA GeForce GTX 1070, pilote propriétaire 580.178 ; mesures sur l'écran HDMI-A-2, 2560 × 1440 à 60 Hz, échelle 1 |
| WebKitGTK | 2.54.1, le moteur du binaire Tauri sous Linux ; le processus web charge `libnvidia-glcore`, le rendu passe donc bien par la carte |
| Chromium | 155, en mode fenêtre d'application (`--app`), Wayland ; WebGL rapporte « ANGLE (NVIDIA GeForce GTX 1070, OpenGL ES 3.2) » |
| Bibliothèque | `XDG_DATA_HOME` dans un dossier temporaire : rien n'est écrit dans la bibliothèque de l'utilisateur |

**Même page partout :** l'étude Ramures en vue 3D (« Ramures · étude et vue 3D »), fenêtre plein écran, toile 3D d'environ 2246 × 780 px. La sonde ([`sonde/probe.js`](sonde/probe.js)) est injectée de l'extérieur : par l'inspecteur distant de WebKit (`WEBKIT_INSPECTOR_HTTP_SERVER`, [`sonde/wk.mjs`](sonde/wk.mjs)) ou par le protocole DevTools ([`sonde/cdp.mjs`](sonde/cdp.mjs)). Le code livré n'est pas modifié.

**Gestes, une action par image :**

- défilement de la bibliothèque ;
- filtres de collection ;
- zoom à la molette en 3D, en carte de contraintes puis en métal (cartes PBR scannées, HDRI, ombres) ;
- survol de la plaque ;
- vues prédéfinies ;
- changement de finition.

**Unités :**

- **Latence** : du clic à la deuxième image peinte. Le plancher est de 33 ms à 60 Hz.
- **Image longue** : une image de plus de 25 ms.
- **Arrondi** : WebKit arrondit ses horloges à la milliseconde.

## Configuration réelle de l'application

`scripts/start-desktop.sh` pose `GDK_BACKEND=x11` (XWayland) seulement si la variable est vide. Or Omarchy l'exporte déjà (`wayland,x11,*`) dans toute la session : **l'application tourne en Wayland natif**. Le compositeur le confirme (`xwayland=false`) sur les sept passes natives. Seul `WEBKIT_DISABLE_DMABUF_RENDERER=1` s'applique.

Sur ce poste, WebKitGTK ne fonctionne qu'avec ce réglage :

| WebKitGTK (MiniBrowser) | Résultat |
|---|---|
| Wayland, DMA-BUF actif | plante au lancement (`Error 71 (Protocol error) dispatching to Wayland display`) |
| XWayland, DMA-BUF actif | page vide (`Failed to create GBM buffer … Invalid argument`) |
| Wayland ou XWayland, DMA-BUF désactivé | fonctionne |

Sans DMA-BUF, WebKitGTK ne peut pas passer l'image rendue par le GPU directement au compositeur : il la recopie à chaque image. C'est l'explication la plus probable des écarts ci-dessous. Elle n'est pas démontrée ici, faute de pouvoir activer DMA-BUF sur cette carte.

## Résultats

| Geste | Binaire natif (WebKitGTK), 7 passes | Chromium, 3 passes |
|---|---|---|
| **Zoom 3D, métal** | médiane 54,3 images/s ; **3 passes sur 7 à 43–45 images/s** (11 à 49 images longues sur 240, jusqu'à 67 ms) | **59,9 images/s** à chaque passe, aucune image longue |
| Zoom 3D, contraintes | médiane 56,7 images/s (45 à 59,4) | 59,9 images/s |
| Survol de la plaque | 59,5 à 62,3 images/s | 59,9 images/s |
| Défilement de la bibliothèque | 59 à 64 images/s | 60 images/s |
| Vues prédéfinies, métal | 37 à 55 ms | 33 ms (plancher) |
| Filtre « Atelier » | **155 à 245 ms** | 33 à 70 ms |
| Filtre « Historiques » | 85 à 107 ms | 26 à 33 ms |
| **Changement de finition** | **350 à 433 ms** | **335 à 384 ms** |

MiniBrowser, en Wayland sans DMA-BUF, a été mesuré sur une seule passe : 58,1 images/s en métal et 60,3 en contraintes. Ses latences de filtres sont les mêmes que celles du binaire. Les fichiers bruts sont dans [`mesures/`](mesures/). La capture [`natif-3d.png`](natif-3d.png) montre la vue métal du binaire en fin de passe.

## Lecture

1. **La 3D est fluide la plupart du temps, mais pas de façon constante sous WebKitGTK avec ce pilote NVIDIA.** Chromium tient 60 images/s sans aucune image longue. Le binaire tombe à 43–45 images/s sur une passe sur deux ou trois, et c'est perceptible. Ce défaut vient du moteur web et de son chemin sans DMA-BUF, pas du code de l'application.
2. **Les filtres de la bibliothèque sont 3 à 5 fois plus lents sous WebKit.** Ils restent sous le quart de seconde. Cause probable : le décodage des vignettes SVG des motifs, non profilé.
3. **Le changement de finition coûte environ 350 ms dans tous les moteurs : c'est l'application.** Un profil Chromium sur une version non minifiée ([`sonde/cdp-prof.mjs`](sonde/cdp-prof.mjs)) l'attribue à l'effet unique de `Plate3D.tsx` qui reconstruit toute la scène :
   - **compilation des shaders** des nouveaux matériaux : 145 ms, dont 118 ms d'attente dans `getProgramInfoLog` ;
   - **cartes procédurales**, calculées sur le fil principal : environ 110 ms (`surfaceSample` 72 ms, `noise` 36 ms) ;
   - **géométrie de la plaque**, reconstruite alors qu'elle n'a pas changé : 62 ms (`resultGeometry`).
4. **Ce que ces mesures ne couvrent pas :**
   - les autres postes : AMD ou Intel avec Mesa, où WebKitGTK garde DMA-BUF ; Windows, où Tauri utilise WebView2, c'est-à-dire Chromium ; macOS, où il utilise WKWebView sur Metal ;
   - les écrans à échelle fractionnaire ;
   - la vraie souris : les gestes sont des événements synthétiques, identiques dans chaque moteur.

## Ce qui en découle

- **Le moteur web n'explique qu'une partie des lenteurs.** Le défaut moteur ne concerne que Linux avec un pilote NVIDIA propriétaire. Une réécriture en GPUI le supprimerait, mais un moteur Chromium sous Linux aussi, sans réécriture. Le changement de finition et les filtres resteraient à corriger dans tous les cas.
- **Corrections côté application, sans changer de pile :**
  - changement de finition : fait le 10 novembre, voir la section suivante ;
  - profiler puis alléger les vignettes de la bibliothèque.
- **Lanceur documenté.** Les commentaires de `scripts/start-desktop.sh` et le guide d’utilisation précisent désormais que le lanceur conserve `GDK_BACKEND=wayland,x11,*` sur le poste Omarchy mesuré. L’application tourne en Wayland natif et seul le réglage par défaut `WEBKIT_DISABLE_DMABUF_RENDERER=1` s’applique. XWayland n’apporte rien sur ce poste.

## Correctif du changement de finition — 10 novembre

Trois causes, trois corrections :

| Cause | Correction |
|---|---|
| L'effet de scène de `Plate3D.tsx` dépendait de l'apparence : chaque finition reconstruisait la géométrie de la plaque, les repères et le décor. | Un effet séparé remplace les matériaux sur les maillages existants. La géométrie n'est plus touchée ; seules les coordonnées de texture sont recalculées quand la taille de tuile change (zinc, 450 mm). Le décor n'est refait que si l'on passe du studio au jardin ou l'inverse. |
| La clé de programme du shader (`macro-notile-${amount}-${hue}`) changeait d'une finition à l'autre, et les anciens matériaux étaient libérés avant le premier rendu des nouveaux : three recompilait le shader à chaque fois. | Clé fixe (`macro-notile`) : les quantités étaient déjà des uniformes propres à chaque matériau. Les anciens matériaux ne sont libérés qu'après le premier rendu des nouveaux, de sorte que le programme partagé reste compilé. Les finitions brossées (anisotropie) gardent un programme à elles. |
| Les cartes procédurales de la face étaient recalculées à chaque création des matériaux. | Cache des cartes des huit dernières finitions (`proceduralSurface`). Chaque création reçoit ses propres textures, qui peuvent être libérées séparément. |

**Profil Chromium** (acier → zinc, première fois) : `getProgramInfoLog` et `resultGeometry` ont disparu. Il reste le calcul des cartes procédurales d'une finition jamais affichée et le recalcul des coordonnées pour la tuile du zinc.

| Changement de finition, du clic à la 2ᵉ image | Avant | Après |
|---|---:|---:|
| Chromium | 335 à 384 ms | 117 à 135 ms ; **35 ms** pour une finition déjà affichée |
| WebKitGTK (MiniBrowser), avant/après en alternance, 3 passes chacun | 273 à 370 ms | 177 à 241 ms ; **49 à 65 ms** pour une finition déjà affichée |
| Binaire natif reconstruit, 3 passes | 350 à 433 ms | 161 à 225 ms ; **54 à 72 ms** pour une finition déjà affichée |

**Vérifications :**

- **Zoom métal (alternance avant/après dans WebKitGTK) :** 49,1 / 45,9 / 57,3 images/s avant, 59,2 / 47,7 / 57,7 après. Aucune régression. L'écart d'une passe à l'autre vient du poste : le 10 novembre, juste après un redémarrage, la charge était de 4,7 à 7,8 et le GPU à 38 % sans la sonde.
- **Rendu identique :** le zinc atteint par changement de finition est identique entre l'ancienne et la nouvelle version (écart moyen 0,0 par canal sur la vue de face). Le Corten revient correctement après acier → zinc → Corten en natif.
- **Tests :** 587 tests frontend réussis, plus un test ajouté dans `tests/metalRendering.test.mjs` : clé de programme partagée, uniformes propres à chaque matériau, cartes réutilisées dans de nouvelles textures. `tsc`, `lint`, `format:check` et `check:services` réussis ; bundle 1 866,6 KiB.
- **Binaire :** reconstruit le 10 novembre, SHA-256 `e67e20a86f053153f02d0a925a97ece71dcfcfd99c10bf5bf7754e811dbd5a03`.

**Reste possible :** pour une finition jamais affichée, les cartes procédurales (environ 100 ms sur le fil principal) pourraient être calculées en basse résolution en attendant les scans, ou dans le worker des scans. Non fait : leur rôle de rendu de secours, quand les scans manquent, demande la pleine résolution.

## Dialogue « Placer le motif sur la plaque » — 12 novembre

Les mesures du 9 novembre ne couvraient pas ce dialogue. Sur une source SVG dense, déplacer le motif ou changer sa taille y était saccadé.

**Cas mesuré :** SVG de 6 669 cercles (57 × 117) sur une plaque de 900 × 1 800 mm, binaire natif en plein écran sur HDMI-A-2, bibliothèque temporaire. La sonde [`sonde/placement.js`](sonde/placement.js) fait un pas de geste par image : glisser le motif, tirer un coin, puis flèches du clavier. Une image longue dépasse ici 34 ms.

| Geste, 3 passes | Avant (`3f56cd4`) | Après |
|---|---:|---:|
| Déplacement | 9,6 à 9,9 images/s, jusqu'à 189 ms par image | **62,4 à 63,8 images/s**, au plus 36 ms, 1 image longue sur 360 |
| Changement de taille | 9,7 à 9,9 images/s, jusqu'à 184 ms | **60,4 à 64,2 images/s**, au plus 37 ms, 2 images longues sur 360 |
| Flèches du clavier | 4,5 à 4,6 images/s | 34,5 à 37,5 images/s |

Fichiers bruts : `mesures/placement-natif-avant-*.json` et `mesures/placement-natif-apres-*.json`.

**Causes, établies en masquant les éléments un à un dans le binaire :**

| Cause | Correction |
|---|---|
| Le plan dessinait la source deux fois en `<image>` SVG (fond à 15 % et masque de la plaque). WebKit redessine toutes les formes d'une image SVG dès qu'elle bouge ou change de taille. | Pendant que le placement change, le plan affiche un bitmap de la source, dessiné une fois à la taille de l'aperçu. Le dessin exact revient 200 ms après le dernier changement. |
| L'aperçu 3D reconstruisait les plaques à chaque pas, en décodant de nouveau la source. | L'aperçu 3D attend la même pause de 200 ms. |
| Sans couches de composition, WebKitGTK repeint aussi la page derrière le dialogue, sur le rectangle englobant tout ce qui a changé : fond pointillé de la zone de dessin (`radial-gradient` répété, environ 12 ms par image), dessin du projet, vue 3D de l'atelier. Donner sa propre couche au dialogue (`will-change`, `translateZ`) ne change rien sur ce poste. | La zone de dessin est masquée tant que le dialogue est ouvert ; les volets autour restent visibles sous le voile. Elle revient à la fermeture, et le focus retourne sur « Cadrer l'image ». |

Étape intermédiaire mesurée : avec le seul fond pointillé retiré, 44 à 48 images/s et une image sur deux à 40 ms.

**Ce qui reste :**

- À l'arrêt du geste, le retour au dessin exact et la mise à jour de la 3D coûtent une image d'environ 100 ms.
- Au clavier, une image dure encore 26 à 31 ms : chaque flèche change aussi les champs X et Y, plus loin du plan, ce qui agrandit la zone repeinte.

**Rendu inchangé :** captures du dialogue avant et après dans WebKitGTK (MiniBrowser, page de recette, SVG simple), dans les quatre cadrages et les deux rôles : les huit paires sont identiques au pixel près.

Les notifications « Process crashed: chromium » visibles en haut de la capture viennent de l'arrêt des fenêtres Chromium de mesure, pas de l'application.
