# Ramures 02 · variante à raccords locaux

Cette proposition reprend le SVG initial de 02-ramures, avant les deux retouches IA. Elle reste séparée du comparatif ChatGPT Image / ComfyUI. Elle utilise le même masque pour mesurer les écarts. La dérive du premier tour ComfyUI venait de la mise en conformité globale, appliquée après la réinsertion. Ici les raccords sont placés directement sur le dessin initial, sans dilatation générale.

Le point le plus mobile du dessin initial est vers (246, 123) mm, hors masque. Un pont rejoint la branche du dessus. Quatre autres raccords renforcent les fourches et le col en haut à droite. Une petite ouverture de 14,11 mm² contre le bord gauche est comblée. La géométrie comporte maintenant 17 ouvertures au lieu de 14. Les coordonnées sont mesurées depuis le coin supérieur gauche.

- Ajout de 2 005,36 mm² de métal, soit 47,23 g. Surface modifiée hors du masque initial de 0,542 % du panneau, sous la limite comparative de 1 %. Cette intervention hors masque est volontaire et propre à cette variante.
- Aucun constat au contrôle du SVG. Ajour de 49,918 % et densité locale maximale de 59,908 m/m². Les marges sont faibles devant les repères provisoires de 50 % et 60 m/m². Le DXF nominal relu conserve une pièce et 17 ouvertures.
- Panneau de 400 × 400 × 3 mm à plat, sous son poids propre, appui simple sur le pourtour. CalculiX 2.20 donne 0,095526 mm à la maille de 3 mm et 0,095565 mm à 2 mm. Les deux calculs satisfont le contrôle d’équilibre et localisent le pic vers (189,5, 206,3) mm. L’écart de flèche entre maillages vaut 0,041 %. La limite de 0,151277 mm sert à la comparaison du banc.

La première tentative sur les raccords bruts a dépassé le délai de maillage. Le tracé retenu élimine les sommets quasi confondus à 0,000001 mm avant l’écriture du SVG. Les deux maillages sont calculés sur la même géométrie relue. Cette vérification ne porte ni sur la résistance en pose sous vent ni sur le voile de découpe. L’accord Oxymax reste à obtenir.

[SVG pour l’application](ramures.svg) · [DXF pour revue](ramures.dxf) · [Contrôles et calculs](resultats.json)

## Rejouer depuis la racine du dépôt

La commande requiert l’environnement de calcul du banc et un répertoire de sortie neuf. Elle vérifie la découpe et lance les deux calculs.

```sh
D=benchmarks/claustras-oxymax/raster/reinsertion-vectorielle-2026-12-15/ramures-locales
PYTHONPATH=src:scripts .venv/bin/python "$D/rejouer.py" "$(mktemp -d "$HOME/.cache/ramures-XXXXXX")/resultats"
```
