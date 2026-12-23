# Textures et environnements photographiques

Toutes les sources sont sous licence **CC0 1.0** (domaine public) : usage commercial libre, attribution non requise. Elles sont citées ici par traçabilité. Téléchargées le 1er novembre 2026, puis recompressées par `scripts/build_material_textures.py` ; `manifest.json` donne l'empreinte SHA-256 de chaque source et de chaque fichier publié.

| Fichiers | Rôle | Source |
|---|---|---|
| `millscale-*` | Calamine de livraison (Corten, acier brut) | ambientCG [Metal046B](https://ambientcg.com/view?id=Metal046B), `Metal046B_1K-JPG.zip` |
| `flashrust-*` | Rouille fraîche orange, coulures | ambientCG [Rust007](https://ambientcg.com/view?id=Rust007), `Rust007_1K-JPG.zip` |
| `rust-*` | Rouille orange et brune intermédiaire | ambientCG [Rust009](https://ambientcg.com/view?id=Rust009), `Rust009_1K-JPG.zip`, téléchargée le 23 décembre 2026 |
| `patina-*` | Patine stabilisée brun violacé | ambientCG [Rust004](https://ambientcg.com/view?id=Rust004), `Rust004_1K-JPG.zip` |
| `brushed-*` | Inox et aluminium brossés | ambientCG [Metal009](https://ambientcg.com/view?id=Metal009), `Metal009_1K-JPG.zip` |
| `studio.hdr` | Reflets en éclairage studio | Poly Haven [monochrome_studio_03](https://polyhaven.com/a/monochrome_studio_03), 1K HDR |
| `overcast.hdr` | Reflets en ambiance jardin | Poly Haven [farmland_overcast](https://polyhaven.com/a/farmland_overcast), 1K HDR |

Par couche : `-color.webp` (albédo sRGB, 1024 px), `-normal.jpg` (normales OpenGL, 1024 px, JPEG 4:4:4), `-hrm.jpg` (hauteur, rugosité, métallicité, linéaires, 512 px). Les cartes ne sont pas des mesures de tôles Oxymax : elles donnent le grain et la matière, l'application en tire un aperçu indicatif.

Pour reconstruire : placer les fichiers ci-dessus dans un dossier selon les chemins de `LAYERS` et `HDRI` du script, puis `.venv/bin/python scripts/build_material_textures.py DOSSIER`. Ajouter des noms de couches (`rust patina`) ne reconstruit que celles-là.
