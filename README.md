<!-- readme-explicatif-fr -->

# Acier Corten · De l’image au panneau ajouré

Concevoir un panneau décoratif, importer un motif, contrôler sa découpe et préparer les fichiers à transmettre à l’atelier.

*Version documentée sur la branche `main`, révision `6af46ed6`.*

![Aperçu de la vue native dans l’audit](docs/readme/01-apercu.webp)

*Aperçu de la vue native dans l’audit* [Source](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/blob/6af46ed6185dc65abb2c9f01d727e09ee16cea1e/docs/verification/native-audit-2026-10/study-preview-native.png)

## L’idée centrale

Un motif ajouré est un domaine de matière avec des vides. Les contours décrivent où couper. Les ponts maintiennent les îlots solidaires et la largeur des passages conditionne ce qui peut rester en tôle.

## Suivre le code

- [`src/oxypanel/geometry.py`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/blob/6af46ed6185dc65abb2c9f01d727e09ee16cea1e/src/oxypanel/geometry.py)
- [`src/oxypanel/panel_export.py`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/blob/6af46ed6185dc65abb2c9f01d727e09ee16cea1e/src/oxypanel/panel_export.py)
- [`src/oxypanel/solver_runner.py`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/blob/6af46ed6185dc65abb2c9f01d727e09ee16cea1e/src/oxypanel/solver_runner.py)
- [`docs/guide/UTILISATION.md`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/blob/6af46ed6185dc65abb2c9f01d727e09ee16cea1e/docs/guide/UTILISATION.md)

## Stack technique

Python, Tauri et Rust, interface web TypeScript, géométrie vectorielle, SVG/DXF, maillage Gmsh et solveurs expérimentaux.

## Du contour à la pièce

1. **Import.** Le raster passe par une étape de nettoyage et de vectorisation. Un SVG ou un DXF apporte déjà une description de contours, que l’application doit interpréter dans son propre repère.
2. **Contrôle de la matière.** Un îlot isolé dans une ouverture serait détaché à la découpe. Un pont le rattache à la matière voisine. Examiner aussi la marge d’un contour par rapport au bord et les petits passages entre deux découpes.
3. **Export.** La géométrie contrôlée alimente le dessin de sortie. Relire le DXF permet de vérifier que ce qui a été sérialisé correspond à ce que l’on attend dans le fichier atelier.
4. **Calcul expérimental.** Gmsh discrétise le domaine en éléments. Les conditions aux limites, les charges et les propriétés de plaque déterminent la réponse numérique. Le dossier distingue ce calcul expérimental de la qualification de fabrication.

## Essayer

Ouvrir un exemple, afficher les ponts et les anomalies, puis comparer le résultat avant et après export DXF. Démarrer avec l’aperçu web pour la découverte ou avec Tauri pour les opérations fichiers et calculs.

Démarrer l’aperçu web depuis la racine.

```sh
npm --prefix desktop ci
npm --prefix desktop run dev
```

## Pour aller plus loin

- [Guide d’origine](README-GUIDE.md)
- [Tutoriel Nodevember de yapitw, modèle éditorial](https://github.com/yapitw/nodevember/blob/main/2026/day02-furniture-v3-corner/tutorial/README.md)
