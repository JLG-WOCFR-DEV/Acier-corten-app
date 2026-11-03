# three r187, diffusion rugueuse, composition en Worker et WebKitGTK — 3 novembre 2026

Suite des [finitions photographiques du 1er novembre](../materials-2026-11-01/README.md).

## three.js : r187, pas « r188 alpha »

La demande portait sur r188 alpha. **r188 n'est pas publiée** : npm s'arrête à 0.187.0 (30 octobre), le jalon r188 est prévu le 25 novembre. La branche `dev` a 22 commits de plus que r187, presque tous pour WebGPU et TSL ; ses fichiers construits datent de r187. Une « alpha » demanderait de construire three depuis les sources, sans version ni types publiés : écartée. Passage à **0.187.0** (et `@types/three` 0.187.0), à reprendre à la sortie de r188.

## Améliorations du moteur appliquées (r185 → r187)

| Version | Changement | Usage ici |
|---|---|---|
| r187 | `MeshPhysicalMaterial.diffuseRoughness` et sa carte : diffusion rugueuse EON (Oren-Nayar à énergie conservée) | Rouille et calamine diffusent comme une surface poudreuse. Par pixel : la rugosité diffuse est rangée dans le canal R, libre, de la carte ORM (1 sur la rouille, 0,3 sur la calamine) ; 0,6 pour l'acier brut et la peinture, 0 pour les métaux nus. Sa lecture passe par l'échantillonnage anti-répétition, alignée sur la couleur. À 1 an, la face mate est un peu plus sombre de face (moyenne 98 contre 107) ([r186, r187 lambertien, r187 EON](r186-r187-eon.jpg)). |
| r187 | PMREM sur cibles cubiques, rampe de rugosité corrigée | Automatique ; les environnements photographiés restent compatibles, l'inox ne bouge pas (moyenne 166 avant et après). |
| r185 | `DataTextureLoader.createDataTexture()` | Le HDR, lu en octets par le service, devient une texture configurée en une ligne. |
| r186 | Compensation multi-diffusion et conservation d'énergie corrigées | Automatique (déjà actif en 0.186). |

Écartés : `SunLight` à ombres en cascades (r186) — sa documentation la déconseille pour une scène bornée comme la nôtre, où tout tombe dans la dernière cascade ; le `Sky` plus réaliste (r186) — le jardin a son propre dôme ; les priorités et le cache HTTP des loaders (r187) — nos fichiers passent par le service.

## Composition dans un Web Worker

Le fil principal ne fait plus que décoder les images (via le service). `view3d/scanWorker.ts` prépare les couches une fois et compose chaque finition ; les cartes reviennent par transfert, sans copie. Une file sert une composition à la fois et saute celles dont le matériau a été jeté entre-temps : un glissé du curseur compose le stade en cours et le dernier, pas chaque stade traversé. Sans Worker, ou s'il meurt, la page compose elle-même, à l'identique.

Mesure (Chromium, tâches longues de la page par `PerformanceObserver`) : première ouverture 736 ms, dont une seule tâche longue de 114 ms (décodage) ; chaque changement de stade ensuite 292 à 328 ms dans le Worker, **aucune tâche longue sur la page**.

## WebKitGTK, le moteur de l'application native

`MiniBrowser` de WebKitGTK 2.54.1, avec les réglages de `start-desktop.sh` (XWayland, rendu DMA-BUF désactivé), sur l'écran secondaire, vrai GPU. La fixture écrit son état dans le titre de la fenêtre :

| Cas | Titre de la fenêtre (extrait) |
|---|---|
| Corten 1 mois | three r187 · textures photographiques · environnement photographié · composition worker · Apple GPU |
| Corten 3 ans | idem |
| Inox brossé | idem |
| Corten 1 mois **sous la CSP de `tauri.conf.json`** | idem |

WebKit masque le nom du GPU (« Apple GPU ») mais le rendu est matériel. WebP, `createImageBitmap` sans conversion de couleur, Worker de module, HDR et CSP passent. Couleurs moyennes identiques à Chromium (patine 3 ans 87,43,23 contre 86,43,22 ; inox 157 contre 163). Vue 3D complète en studio et au jardin ([captures](webkitgtk-app.jpg), [échantillons](webkitgtk-swatches.jpg)).

Non vérifié : le binaire Tauri lui-même (même moteur, même CSP, mais pas reconstruit pour ce lot).

## Vérifications

| Vérification | Résultat |
|---|---|
| Tests frontend | 581 réussis, aucun échec ; 3 nouveaux tests (composeur, file et saut des matériaux jetés, repli sans Worker ou après sa mort) et les assertions EON |
| Frontières de services, opérations du worker | réussies |
| Budgets | `three` 614,1 Kio (budget 610 → 615, r187) ; total 1 860,0 Kio (1 850 → 1 865 : r187 et les blocs à la demande `scanWorker` 6,8 Kio et `scanComposer` 6,0 Kio) |

## Outillage

- `tests/materialSwatch.fixture.html` affiche la révision de three, le lieu de la composition (`worker` ou `page`) et le GPU, et recopie l'état dans le titre ; `?eon=0` revient à la diffusion lambertienne.
- Les modes « une passe » de Chromium sans interface (`--virtual-time-budget`, `--timeout`) n'attendent pas un Worker : les captures passent par le protocole DevTools, en temps réel.

## M2 : une apparence par matière

Le catalogue passe de 7 finitions à plat à **19 finitions rangées dans 6 matières** : Corten, acier, acier galvanisé, inox 304L/316L, aluminium AG3/AG4, thermolaquage ([les finitions](m2-finitions.jpg)). Le panneau choisit la matière, puis sa finition quand elle en a plusieurs.

| Matière | Finitions | Construction |
|---|---|---|
| Corten | stade d'exposition | scans (inchangé) |
| Acier | brut laminé à chaud | scan de calamine (inchangé) |
| Acier galvanisé | fleurs de zinc, stade d'exposition | **cristaux calculés**, grain fin tiré du scan de calamine |
| Inox | 2B, brossé, poli miroir | calculé pour 2B et miroir, scan brossé |
| Aluminium | brut laminé, brossé, anodisé naturel, bronze, noir | scan brossé ramené à la teinte de la finition |
| Thermolaquage | RAL 7016, 7022, 9005, 9010, lisse mat ou fine texture | calculé |

**Matière par défaut** : elle suit la nuance du projet (S355J2W, S355J2WP, S235J2W → Corten ; S355JR, S235JR → acier brut), dans la vue 3D, le pliage atelier et la comparaison de projets. Le panneau affiche « Selon le projet : Acier (S235JR) » ; choisir une matière arrête ce suivi, et ce choix est mémorisé. Une nuance hors catalogue laisse la dernière matière choisie. Rien de cela ne touche la nuance, la masse ou les calculs ([panneau](m2-panneau.jpg)).

**Préférences** en `schema_version: 3`, avec migration : une finition autre que Corten était forcément choisie et le reste ; Corten était aussi la valeur par défaut, il passe donc au suivi du projet.

**Zinc** : chaque cristal, d'environ 11 mm, a sa propre inclinaison, sa rugosité et ses dendrites ; c'est ce qui le fait accrocher la lumière. Le stade d'exposition le fait passer d'un zinc brillant à un gris mat (valeurs estimées, à calibrer comme le Corten). La tuile passe à 450 mm : à 300 mm, un motif régulier se voyait en vue large (corrélation à une tuile de 0,18, ramenée à 0,09 ; [vue large](m2-zinc-large.jpg)).

**Scans disponibles** : aucun scan CC0 de tôle galvanisée plane (le seul zinc de Poly Haven, `corrugated_iron_02`, est ondulé). Les fiches ambientCG Metal027 à 029 (thermolaquage) et Metal050 (aluminium lisse) sont étiquetées « procédural » : pas plus photographiques que nos cartes, donc non téléchargées.

Correction au passage : une finition sans scan (peinture, poli) écrivait à tort « Textures photographiques indisponibles » dans la console.

| Vérification | Résultat |
|---|---|
| Tests frontend | 584 réussis, aucun échec (3 nouveaux : catalogue et nuances, légendes et ternissement du zinc, composition du zinc ; migration v3) |
| Typage, lint, formatage, frontières de services | réussis |
| Panneau dans la vraie vue 3D (S235JR) | suit le projet (`steel-raw`), bascule en aluminium, bronze, zinc avec curseur, retour au projet ; préférence stockée correcte |
| Budgets | `metalRendering` 21,9 Kio (20 → 23, le catalogue) ; total 1 865,7 Kio (1 865 → 1 870) |

Captures : Chromium sans interface, WebGL 2 par SwiftShader (le navigateur intégré à l'application n'a pas WebGL).

**Limites** :

- M2 n'a pas été revérifié dans WebKitGTK ni dans le binaire Tauri ; aucun nouveau format de fichier n'entre en jeu.
- Thermolaquage, inox 2B et miroir restent calculés, faute de scan. Ce sont des surfaces uniformes, mais la fine texture reste le rendu le moins photographique du catalogue.
- Inox brossé et aluminium brut laminé se ressemblent à l'écran : ils partagent le même scan.
- Le grain 240 et le grain 320 ne sont pas distingués. La nuance d'un projet ne propose jamais d'inox ou d'aluminium : `STEEL_GRADES` ne contient que des aciers.
