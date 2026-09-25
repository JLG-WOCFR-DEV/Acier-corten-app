# PRO-6.2 — Protocole du catalogue atelier

Protocole figé avant lancement dans `artifacts/pro62-atelier-2026-09-25/protocol.json`, empreinte et fichiers d’entrée dans `preparation.json`. Ce document décrit la campagne ; son état réel est dans les fichiers d’exécution.

## Question examinée

Le moteur existant peut-il traiter, dans les limites annoncées, une sélection des motifs originaux du catalogue aux dimensions de démonstration ? La campagne ne prétend pas qualifier tous les motifs, épaisseurs, charges ou montages réels.

| Cas | Fonction dans le lot | Source exacte |
|---|---|---|
| Plaque pleine | Témoin géométrique et contrôle de fonctionnement | `examples/01-solid.svg` |
| Frondes jumelles | Ajourages botaniques | `examples/atelier-frondes.svg` |
| Fentes décalées | Fentes arrondies et ligaments répétitifs | `examples/atelier-fentes.svg` |
| Ramures | Réseau de branches et ponts reliés au pourtour | `examples/atelier-ramures.svg` |

Les SVG sont copiés et contrôlés par SHA-256 ; aucun ajustement de géométrie n’est autorisé pendant le lot.

## Hypothèses et limites fixées

- Format : 900 × 1 800 mm ; épaisseur : 3 mm.
- Acier élastique isotrope générique expérimental : E = 210 000 MPa, ν = 0,3, masse volumique = 7 850 kg/m³. Aucune nuance Corten certifiée ou limite élastique inventée.
- Appuis : pourtour encastré idéal. Cadre, soudures et fixations réelles non modélisés.
- Charge statique unique : pression +0,00001 MPa = +10 Pa, suivant +Z mécanique sur le métal restant. Gravité nulle. Pression expérimentale, pas un vent réglementaire.
- Code_Aster local Linux x86. Image disponible vérifiée par `doctor`, empreinte conservée. Aucun téléchargement d’image, aucun remplacement silencieux par CalculiX.
- Quatre études séquentielles. Trois niveaux requis, quatrième autorisé si nécessaire ; au plus 16 exécutions solveur.
- Mailles globales 80 / 40 / 20 / 10 mm ; locales 20 / 10 / 5 / 2,5 mm ; distance de raffinement 20 mm ; algorithme 6 puis stratégie 5 uniquement selon le comportement existant du moteur.
- Maximum 200 000 triangles ; délai Gmsh 120 secondes ; solveur 2 CPU, 3 072 Mio, 360 secondes. Aucun relèvement automatique.

## Critères et interprétation

Les seuils du moteur restent fixés : résidus normalisés de forces et moments ≤ 1 % ; variation du déplacement maximal et du champ échantillonné entre les deux derniers maillages ≤ 1 %. Les positions physiques utilisent la grille 13 × 13 existante, restreinte au métal. Elle peut sous-échantillonner les branches étroites ; le maximum global des déplacements constitue un contrôle complémentaire, pas une garantie de résolution de chaque ligament.

Les maxima de contraintes, la masse, les temps et les appréciations du domaine linéaire sont enregistrés. Une convergence des déplacements ne certifie pas celle des contraintes locales. Aucune résistance métier ni déformation permanente n’est conclue. La plaque pleine encastrée sert de témoin ; elle n’est pas assimilée à la référence analytique simplement appuyée.

Une erreur de maillage, un dépassement de ressources, un résultat refusé ou une non-convergence est conservé. Il n’est pas remplacé par une ancienne sortie. Le script ne relance pas un dossier existant. Une nouvelle stratégie exigerait un nouveau protocole et un autre dossier, avec justification, avant lancement.

Cette première tranche ne compare pas les solveurs. Les références historiques indépendantes et une éventuelle comparaison ultérieure restent distinctes de ces quatre études.

## Reproduction

```bash
.venv/bin/python scripts/run_atelier_verification.py prepare --out artifacts/atelier-nouveau
.venv/bin/python scripts/run_atelier_verification.py run --out artifacts/atelier-nouveau
.venv/bin/python scripts/run_atelier_verification.py summarize --out artifacts/atelier-nouveau
```

Les synthèses JSON et HTML relisent les manifestes et vérifient que le cas de chaque étude correspond aux entrées figées. Les fichiers détaillés sont référencés depuis `index.html`. Le champ `engine_sha256` des calculs identifie l’ensemble des modules Python du moteur ; les versions des bibliothèques et du solveur sont également conservées.

Affectation prévue : Sol high pour protocole et interprétation ; orchestration et agrégation par script. Modèle et effort réellement exécutés non exposés. Aucune escalade Astra demandée.
