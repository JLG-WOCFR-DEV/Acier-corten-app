# Propositions de rendu PBR des matières — 25 octobre 2026

Objectif : un aperçu 3D plus réaliste, qui montre par exemple à quoi ressemble une tôle Corten après quelques mois d'exposition, et une apparence propre à chaque matière proposée par Oxymax. Constat fait sur `codex/professional-workbench` (`2897b97`). Un prototype jetable (three.js r128, non versionné) a servi à valider l'approche ; il n'est pas une mesure de performance.

## 1. Point de départ

Le lot du 2 octobre ([compte rendu](../verification/materials-2026-10-02/README.md)) a posé les bases : 9 finitions, cartes procédurales de couleur, rugosité et normales (`desktop/src/metalRendering.ts`), échelle en millimètres, anisotropie de l'inox brossé, environnement de studio PMREM, tone mapping ACES, ambiances Studio et Jardin. Ce qui limite le réalisme aujourd'hui :

| Limite | Effet visible |
|---|---|
| **Métallicité scalaire** par finition (`metalness: preset.metalness`) | Impossible de montrer la calamine métallique et la rouille mate **sur la même tôle** : c'est précisément l'aspect des premières semaines. |
| Couleur = interpolation de **deux teintes** sur un bruit | Pas de taches qui s'étendent, pas de coulures ; « patine naissante » et « développée » ne diffèrent que par la teinte. |
| **3 états Corten figés** (`corten-raw`, `-young`, `-aged`) | On ne peut pas répondre à « et après 3 mois ? ». |
| Tuile de 140–180 mm répétée | Motif répétitif visible sur une tôle de 2 m. |
| **Chant gris unique** (`#77797b`) pour tous les états Corten | Un chant coupé au laser à l'oxygène est noir d'oxyde, puis rouille avec la face. |
| `RoomEnvironment` (pièce intérieure) aussi en ambiance Jardin | Reflets d'intérieur dehors ; la rouille se juge sous ciel couvert. |
| Catalogue où matière et finition sont mêlées, sans lien avec la nuance du projet | Un projet en S355J2W s'ouvre en « Corten · patine développée » par défaut, un projet en S235JR aussi. |

## 2. Propositions

### M1 — Corten : curseur d'exposition · 2 j

- Remplacer les trois finitions Corten par une matière **Corten** et un **stade d'exposition** : Livraison, 2 semaines, 1 mois, 3 mois, 6 mois, 1 an, 3 ans et plus.
- Couches calculées par pixel :
  1. **calamine** gris-bleu, métallique (métal 0,7, rugosité 0,4) ;
  2. **masque de rouille** : seuil sur un bruit multi-échelle qui s'abaisse avec le stade, d'où des taches qui naissent, s'étendent puis se rejoignent ;
  3. **teinte de rouille** sur une rampe orange vif → orange-brun → brun violacé, avec variation locale ;
  4. **coulures** : bruit étiré selon l'axe vertical physique de la tôle (les UV sont déjà en millimètres, `physicalUVs`), plus marquées entre 1 et 3 mois.
- Ajouter une **carte de métallicité**, regroupée avec la rugosité dans une seule texture au format glTF ORM (R occlusion, G rugosité, B métal) : une texture de plus, pas deux.
- Préférences en `schema_version: 2`, avec migration : `corten-raw` → Livraison, `corten-young` → 1 mois, `corten-aged` → 1 an.
- Légende : « Corten · 3 mois d'exposition · aperçu indicatif ». Texte d'aide : vitesse typique en extérieur sec-humide alterné ; la patine se forme mal sous abri permanent, en humidité continue ou en ambiance chlorurée (bord de mer, sels de déverglaçage).

Valeurs de départ, **estimées, à calibrer** (voir §3) :

| Stade | Rouille | Teinte dominante (sRGB) | Métal | Rugosité |
|---|---|---|---|---|
| Livraison | 0 % | calamine `#424A52`–`#646C74` | 0,7 | 0,4 |
| 2 semaines | ≈ 40 %, taches | `#C46C30` orange vif | mixte | mixte |
| 1 mois | ≈ 70 %, coulures | `#BB6730` | mixte | mixte |
| 3 mois | ≈ 95 % | `#A25B31` | ≈ 0,05 | 0,85–0,95 |
| 6 mois | 100 % | `#8A4F32` | 0,02 | 0,85–0,95 |
| 1 an | 100 % | `#6E402C` | 0,02 | 0,8–0,9 |
| 3 ans et plus | 100 % | `#543227` brun violacé | 0,02 | 0,75–0,85 |

La rugosité baisse légèrement avec l'âge : la patine stabilisée a un grain plus fin et serré que la rouille jeune.

### M2 — Une apparence par matière Oxymax · 2 j

Restructurer le catalogue en **matière → finitions**, la matière par défaut venant de la nuance du projet (`STEEL_GRADES` dans `mechanical_case.py` : S355J2W, S355J2WP, S235J2W → Corten ; S235JR, S355JR → acier), modifiable dans le panneau.

| Matière (pages Oxymax) | Finitions proposées | Signature visuelle | Cartes |
|---|---|---|---|
| **Corten** S355J2W(P), S235J2W | stade d'exposition (M1) | calamine → taches → patine, coulures | couleur, ORM, normales |
| **Acier** S235JR / S355JR | brut laminé à chaud (calamine), galvanisé, thermolaqué | calamine bleutée mouchetée, sans patine protectrice | idem |
| **Galvanisé** | neuf → patiné (même curseur d'exposition) | fleurs de zinc (cellules de Voronoï, rugosité par cellule) qui se ternissent en gris mat | rugosité par cellule, métal qui baisse |
| **Inox** 304L / 316L | 2B (laminé à froid, laiteux), brossé grain 240/320, poli miroir | reflets étirés dans le sens du grain | anisotropie existante |
| **Aluminium** AG3 / AG4 | brut laminé, brossé, anodisé naturel / bronze / noir | traces de laminage ; anodisé teinté mais métallique | couleur, rugosité |
| **Thermolaquage** (tout support) | RAL 7016, 9005, 9010, 7022… ; lisse mat ou fine texture sablée | métal 0, grain sablé fin | normales fines |

Les finitions restent présentées comme **à confirmer au devis**, comme aujourd'hui : les pages Oxymax citent les matières, pas un catalogue de finitions.

### M3 — Chants selon le procédé de coupe · 0,5 j

- Laser à l'**oxygène** (acier, Corten) : chant gris-noir d'oxyde, stries de coupe verticales ; dès 1 mois d'exposition, le chant prend la rouille de la face, un peu plus sombre.
- Laser à l'**azote** (inox, aluminium) : chant clair et métallique, stries fines.
- Thermolaqué : chant revêtu, même teinte que la face.
- Les stries utilisent la projection des chants déjà calculée dans `physicalUVs`.

### M4 — Lumière extérieure · 1 j

- Ambiance Jardin : ciel procédural (`Sky` des addons three.js) passé dans `PMREMGenerator`, réglable en **ciel couvert** ou **plein soleil**. Aucun fichier ajouté.
- Alternative si le ciel procédural ne suffit pas : un HDRI CC0 (Poly Haven) en 1K, ≈ 1–2 Mo, embarqué dans l'application (la CSP `'self'` le permet), chargé seulement en ambiance Jardin.
- Occlusion de contact au pied de la tôle.

### M5 — Résolution, répétition, fluidité · 1 j

- **Deux échelles** : une carte macro qui couvre toute la tôle (taches, coulures, teinte ; 512 px) et une carte de détail répétée (grain ; 256 px, 60–100 mm). Plus de motif répétitif visible, mémoire GPU maîtrisée.
- Génération dans un **Web Worker** (transfert des `Uint8Array`), cache par (matière, finition, stade, taille) ; budget : moins de 150 ms par changement, sans image figée.

### M6 (optionnel) — Textures scannées CC0

Scans de rouille et de métaux (ambientCG, Poly Haven, licence CC0) en KTX2 via `KTX2Loader`. Réalisme maximal à l'arrêt, mais 3 à 10 Mo par matière, pas de vieillissement paramétrable et répétition à gérer. À n'utiliser qu'en **couche de détail** si les captures de M1–M2 sont jugées insuffisantes.

## 3. Calibration

Les teintes du §2 sont des estimations. Pour qu'elles décrivent les tôles d'Oxymax : photographier des échantillons Corten à plusieurs âges (atelier, chantiers livrés) sous ciel couvert, avec une charte couleur (ColorChecker) dans le champ, puis relever l'albédo par stade et remplacer le tableau. La date de pose et l'exposition de chaque échantillon sont à noter.

## 4. Critères d'acceptation

- Tests Node : textures déterministes ; carte de métallicité présente ; couverture de rouille nulle à la livraison et totale à partir de 6 mois ; luminance moyenne et métallicité moyenne décroissantes avec le stade à partir d'un mois ; toutes les cartes libérées à la fermeture.
- Test de migration des préférences v1 → v2.
- Captures 1280 × 720 en clair et en sombre, par matière et par stade, dans `docs/verification/`.
- Cartes scientifiques, SVG, DXF, masse et résultats mécaniques **inchangés**.
- Pas de croissance du bloc `main` : le code reste dans le bloc `three`, chargé en différé.

## 5. Ordre recommandé

**M1 → M3 → M2 → M4 → M5.** M1 et M3 donnent à eux seuls la réponse à « à quoi ressemblera mon Corten dans 3 mois ? ». M6 seulement si nécessaire, après les captures.

## 6. Avancement

- **25 octobre** : M1 et M3 livrés ([compte rendu](../verification/materials-2026-10-25/README.md)).
- **1er novembre** : à la demande d'un rendu quasi photoréaliste, M6 est fait en premier plan et non en couche de détail : scans CC0 composés sous les masques de M1, HDRI photographiés en studio et au jardin (une partie de M4), répétition de tuile cassée dans le shader (une partie de M5) ([compte rendu](../verification/materials-2026-11-01/README.md)). Reste de M5 : composer dans un Web Worker (0,3 s sur le fil principal aujourd'hui).
- **3 novembre** : three r187 (r188 pas encore publiée) et diffusion rugueuse EON par pixel ; composition des scans dans un Web Worker (fin du figement de 0,3 s, reste de M5) ; rendu vérifié dans WebKitGTK sous la CSP native ([compte rendu](../verification/materials-2026-11-03/README.md)).
- **3 novembre, suite** : M2 livré : 19 finitions dans 6 matières, matière par défaut selon la nuance du projet, zinc à fleurs avec stade d'exposition ([compte rendu](../verification/materials-2026-11-03/README.md#m2--une-apparence-par-matière)). Restent le calage des teintes sur des échantillons Oxymax (§3) et la lumière réglable de M4.
