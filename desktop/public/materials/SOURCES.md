# Textures et environnements photographiques

Toutes les sources sauf les personnages sont sous licence **CC0 1.0** (domaine public) : usage commercial libre, attribution non requise. Elles sont citées ici par traçabilité. Téléchargées le 1er novembre 2026, puis recompressées par `scripts/build_material_textures.py` ; `manifest.json` donne l'empreinte SHA-256 de chaque source et de chaque fichier publié.

| Fichiers | Rôle | Source |
|---|---|---|
| `millscale-*` | Calamine de livraison (Corten, acier brut) | ambientCG [Metal046B](https://ambientcg.com/view?id=Metal046B), `Metal046B_1K-JPG.zip` |
| `flashrust-*` | Rouille fraîche orange, coulures | ambientCG [Rust007](https://ambientcg.com/view?id=Rust007), `Rust007_1K-JPG.zip` |
| `rust-*` | Rouille orange et brune intermédiaire | ambientCG [Rust009](https://ambientcg.com/view?id=Rust009), `Rust009_1K-JPG.zip`, téléchargée le 23 décembre 2026 |
| `patina-*` | Patine stabilisée brun violacé | ambientCG [Rust004](https://ambientcg.com/view?id=Rust004), `Rust004_1K-JPG.zip` |
| `brushed-*` | Inox et aluminium brossés | ambientCG [Metal009](https://ambientcg.com/view?id=Metal009), `Metal009_1K-JPG.zip` |
| `studio.hdr` | Reflets en éclairage studio | Poly Haven [monochrome_studio_03](https://polyhaven.com/a/monochrome_studio_03), 1K HDR |

Par couche : `-color.webp` (albédo sRGB, 1024 px), `-normal.jpg` (normales OpenGL, 1024 px, JPEG 4:4:4), `-hrm.jpg` (hauteur, rugosité, métallicité, linéaires, 512 px). Les cartes ne sont pas des mesures de tôles Oxymax : elles donnent le grain et la matière, l'application en tire un aperçu indicatif.

Pour reconstruire : placer les fichiers ci-dessus dans un dossier selon les chemins de `LAYERS` et `HDRI` du script, puis `.venv/bin/python scripts/build_material_textures.py DOSSIER`. Ajouter des noms de couches (`rust patina`) ne reconstruit que celles-là.

## Lieux, personnages et socle

Téléchargés le 24 décembre 2026, préparés par `scripts/build_site_assets.py`.

| Fichiers | Rôle | Source | Licence |
|---|---|---|---|
| `place-garden.*` | « Jardin au soleil » de la mise en situation, ambiance « Jardin » | Poly Haven [suburban_garden](https://polyhaven.com/a/suburban_garden), 8K HDR | CC0 |
| `place-terrace.*` | « Terrasse pavée » | Poly Haven [lythwood_terrace](https://polyhaven.com/a/lythwood_terrace), 8K HDR | CC0 |
| `place-courtyard.*` | « Cour plantée » | Poly Haven [quadrangle_sunny](https://polyhaven.com/a/quadrangle_sunny), 8K HDR | CC0 |
| `plinth-*` | Socle en béton des petites pièces, ambiance « Jardin » | Poly Haven [plastered_wall_04](https://polyhaven.com/a/plastered_wall_04), JPG 8K, 600 mm sans marque | CC0 |
| `figure-seated*` (chaise et table) | Mobilier de la personne assise | Poly Haven [outdoor_table_chair_set_01](https://polyhaven.com/a/outdoor_table_chair_set_01), glTF 1K | CC0 |
| `figure-seated*`, `figure-standing*` | Personnes assise et debout | [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), `Female_Adult_08`, `Male_Adult_02` et deux poses (`f_sit_chair_idle_neutral_01`, `m_idle_neutral_01`) | MIT, © Microsoft : `LICENSE-Rocketbox.md` |

Par lieu : `.webp`, le panorama à 360° tel que la vue l'affiche (8192 × 4096) ; `.hdr`, sa lumière sans le soleil, dont la direction et l'énergie sont relevées dans la même image et recopiées dans `src/view3d/places.ts`. Ces lieux sont un décor : ils ne décrivent ni le site, ni son ensoleillement. Les personnages sont mis à 1 750 mm debout et 1 300 mm assis.

Pour reconstruire : `blender -b --factory-startup -P scripts/pose_site_figures.py -- DOSSIER_PERSONNAGES`, puis `.venv/bin/python scripts/build_site_assets.py DOSSIER_LIEUX DOSSIER_PERSONNAGES`.
