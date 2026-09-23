# Corpus mécanique expérimental

Les JSON sont des cas complets : mm, N, MPa, gravité en m/s², masse affichée en kg. Le métal est la région remplie des SVG. Les pressions sont des entrées synthétiques, pas des charges de vent réglementaires. Les dessins de panneaux sont réduits à 300 × 600 mm pour cette campagne ; ils ne constituent pas une qualification à l'échelle réelle.

| Cas | Appui | Intention et résultat attendu |
|---|---|---|
| beam | Bas encastré | Bande historique 30 × 300 × 3 ; convergence et comparaison |
| square | Pourtour simplement appuyé | Plaque 300 × 300 × 3 ; référence analytique de Navier |
| perforated | Pourtour encastré | Trous réguliers ; convergence à mesurer |
| slots | Pourtour encastré | Fentes ; convergence à mesurer |
| bridge | Pourtour encastré | Pont étroit ; conserver le diagnostic si refus ou non-convergence |
| botanical | Pourtour encastré | Contours courbes ; qualité et coût à mesurer, refus explicite admis |
| dense | Pourtour encastré | Profilage et limites de ressources ; refus explicite admis |

Les résultats réels, y compris les refus, sont consignés dans les campagnes. Une attente favorable ne modifie jamais les seuils.

```sh
acier-corten doctor
acier-corten mechanical-run --case examples/mechanical/perforated.json --solver aster --out artifacts/perforated-run
acier-corten mechanical-study --case examples/mechanical/beam.json --solver aster --out artifacts/beam-aster
acier-corten mechanical-study --case examples/mechanical/beam.json --solver calculix --out artifacts/beam-calculix
acier-corten mechanical-compare --study-a artifacts/beam-aster --study-b artifacts/beam-calculix --out artifacts/beam-comparison
python scripts/run_mechanical_campaign.py --out artifacts/mechanical-campaign --panels
```

Chaque dossier de sortie doit être nouveau. Les résultats sont consultables dans `report.html`. Les manifests permettent de détecter une modification des fichiers conservés. Aucune réutilisation automatique de résultats n'est active.
