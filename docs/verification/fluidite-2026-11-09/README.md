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
  - sur un changement de finition, ne pas reconstruire la géométrie ;
  - garder les programmes de shaders déjà compilés ;
  - mettre en cache ou déplacer dans un worker les cartes procédurales ;
  - profiler puis alléger les vignettes de la bibliothèque.
- **Lanceur :** `scripts/start-desktop.sh` annonce un repli XWayland qui ne s'applique pas sous Omarchy. Il faut corriger le script ou son commentaire. XWayland n'apporte rien ici : sans DMA-BUF, il fonctionne comme Wayland, et avec DMA-BUF il affiche une page vide.

Les notifications « Process crashed: chromium » visibles en haut de la capture viennent de l'arrêt des fenêtres Chromium de mesure, pas de l'application.
