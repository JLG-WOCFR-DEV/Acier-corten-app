# PRO-6.2-RAMURES — Défauts localisés et rapport visuel

25 septembre 2026. Diagnostic spatial implémenté ; **Ramures reste refusé**, sans modification du dessin ni du seuil d’angle minimal.

## Preuves sur le motif original

Les deux anciens maillages refusés ont été relus après vérification du manifeste de leur tentative. La géométrie est convertie une seule fois du repère SVG au repère mécanique pour ce diagnostic.

| Stratégie | Triangles localisés | Angle minimal | Plage des arêtes les plus courtes | Arêtes courtes sur le contour source |
|---|---:|---:|---|---:|
| Gmsh 6 | 90 | 0,136259° | 0,016040 à 0,128435 mm | 90 / 90 |
| Gmsh 5 | 89 | 0,145234° | 0,016040 à 0,124073 mm | 89 / 89 |

Les angles minimaux et décisions de refus recalculés sont identiques à ceux des rapports historiques. Toutes les arêtes courtes des triangles signalés appartiennent au contour initial (vérification géométrique avec une tolérance de 10⁻⁷ mm). Les très petits segments du contour sont donc une piste concrète pour une variante de simplification ; ce constat n’autorise pas à modifier silencieusement le motif ni à abaisser le seuil de qualité.

[Rapport visuel de la stratégie 6](../../artifacts/pro62-ramures-diagnostics-2026-09-25/attempt-1/defects.html) · [stratégie 5](../../artifacts/pro62-ramures-diagnostics-2026-09-25/attempt-2/defects.html) · [données et empreintes](../../artifacts/pro62-ramures-diagnostics-2026-09-25/summary.json) · [capture vérifiée](../../artifacts/pro62-ramures-diagnostics-2026-09-25/zoom.png).

## Fonction ajoutée

`quality.json` conserve désormais le nombre de défauts locaux et jusqu’à 100 éléments : rang du triangle dans le fichier, nœuds, coordonnées exactes des sommets et du centre, angle et raisons du refus. La limite évite de charger un tableau volumineux dans le résumé. Le nombre total et une éventuelle troncature restent explicites.

Les contrôles et seuils de qualité n’ont pas changé. Les triangles dégénérés/inversés, les angles ≤1° et les centres hors du métal sont localisés. Une erreur globale de couverture peut rester sans localisation individuelle, ce que le rapport explique.

Pour un nouveau maillage refusé, le worker produit `defects.html`, lié depuis le diagnostic mécanique. Ce rapport autonome affiche les contours et marqueurs, puis un zoom dépliable par triangle avec angle, arête courte et coordonnées en mm. Les libellés sont français ; le repère Y vers le haut est respecté. Le contour SVG est partagé entre les zooms pour éviter de répéter toute sa géométrie.

Les anciens manifestes restent intacts. Leur diagnostic visuel a été produit dans un dossier séparé ; les anciens rapports ne sont pas réécrits.

## Vérification

**51 tests réussis** : coordonnées, cumul des raisons, ordre/priorité des défauts, limite de 100, sérialisation d’un angle non fini, orientation et zoom HTML, plus régressions mécaniques et de maillage. Un cas Gmsh synthétique réellement refusé vérifie la production du rapport et le lien du diagnostic. Aucun solveur mécanique lancé.

Vue d’ensemble et ouverture du pire défaut vérifiées dans le navigateur : triangle de rang 11 127, angle 0,136259°, arête courte 0,0160397 mm. Capture conservée. Le rapport a été laissé ouvert pour consultation. Installation et parcours Tauri avec cette évolution restent à vérifier.

## Suite

Préparer une variante séparée avec simplification bornée des contours, accompagnée de ses différences géométriques et de sa provenance. Vérifier topologie, couverture, DXF et qualité du maillage avant tout nouveau solveur. L’original reste récupérable et aucune nouvelle variante n’est déclarée mécaniquement équivalente sans étude.

Affectation prévue Sol high pour la localisation géométrique, Sol medium pour la restitution. Modèle/effort réels non exposés ; aucune escalade Astra.
