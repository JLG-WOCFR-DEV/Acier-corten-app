# PRO-6.3-D3.3 — distribution locale du maillage à budget constant

Protocole préalable du 25 septembre 2026. PRO75 localise les points plastifiés dans les bandes encastrées, vers les faces. Trois variantes diagnostiques à **864 éléments C3D20**, comparées au maillage uniforme (12,12,6) PRO75, séparent les effets de la distribution dans le plan et dans l’épaisseur. Aucun résultat de ce lot ne sera qualifié de convergé sur la seule proximité entre variantes.

## Choix fixés avant calcul

Cas identique : plaque 20 × 20 × 1 mm, faces latérales encastrées, pression 4 MPa puis décharge, E=210 000 MPa, ν=0, plasticité parfaite fy=250 MPa, petites déformations et mêmes incréments. Solveur CalculiX 2.20, même image que PRO75. Sorties S/PEEQ/COORD et U/RF uniquement aux fins de pas, comme PRO75.

Coordonnées de sommets de cellules, en mm :

- X/Y uniformes : 12 intervalles sur [−10,+10].
- X/Y gradués : −10, −9,5, −8,5, −7,5, −5, −2,5, 0, 2,5, 5, 7,5, 8,5, 9,5, 10.
- Z uniforme : 6 intervalles sur [−0,5,+0,5].
- Z gradué : −0,5, −0,46, −0,35, 0, +0,35, +0,46, +0,5.

Les nœuds médians restent aux milieux exacts des arêtes. Variante **xy** : X/Y gradués et Z uniforme. Variante **z** : X/Y uniformes et Z gradué. Variante **xyz** : les deux graduations. La variante combinée sert à examiner leur interaction, pas à isoler un facteur supplémentaire. La zone centrale est plus grossière à nombre constant d’éléments : ce compromis est explicitement mesuré, pas assimilé à un raffinement uniforme imbriqué.

Les forces cohérentes de pression sont recalculées avec l’aire réelle de chaque face Q8 ; aucune conservation accidentelle des forces du maillage uniforme. Tests indépendants de la résultante, des moments, du travail virtuel en X²/Y² et du volume intégré. Même centre, même périmètre et mêmes 17 sondes physiques à pas de 2,5 mm. Les longueurs extrêmes de cellule et rapports d’aspect sont conservés.

## Budget et lecture

**Trois nouvelles exécutions maximum**, chacune 2 CPU, 3 Gio, 360 s. Arrêt au premier échec ; aucune augmentation automatique ni quatrième essai. La référence PRO75 est relue depuis les sorties brutes vérifiées ; son jeu d’entrée doit correspondre à la variante uniforme.

Comparer charge/décharge : champs aux 17 sondes, centre, bilans de force et de moment (objectif ≤1 %), maxima de PEEQ/von Mises et volume plastifié estimé dans les mêmes régions physiques. Conserver les écarts aux champs uniformes, normalisés par l’amplitude maximale des deux champs avec plancher de 10⁻⁶ mm. Les intégrales et volumes de plasticité sont des estimations par quadrature, pas des volumes géométriques exacts.

Statut final **diagnostic_only**, convergence **not_evaluated** et qualification **not_evaluated**. Le refus de convergence PRO74 reste inchangé. Une variante proche d’une autre n’établit pas une précision absolue ; une série de raffinement comparable et un contrôle indépendant restent nécessaires avant le pli permanent en production.

Prévu : Sol high pour conventions et interprétation ; aucune escalade Astra pour une correction localisée. Le bilan doit choisir une suite bornée selon les résultats, sans sélection opportuniste du plus petit résidu.

## Reproduction et résultat

```sh
.venv/bin/python scripts/run_local_plate_mesh.py --out artifacts/pro76-local-mesh-2026-09-25 --run
```

Sans `--run`, prépare uniquement les entrées. `--read-existing` relit les sorties présentes sans aucun solveur, archive le résumé antérieur et laisse les variantes absentes non démarrées. Les sorties brutes PRO75 enregistrées localement sont requises pour la référence.

Trois exécutions terminées. L’effet X/Y domine l’effet Z testé seul sur le résidu ; des points continuent à plastifier pendant le déchargement dans deux variantes. Les résultats détaillés figurent dans le [bilan PRO76](../implementation/PRO76_LOCAL_MESH_2026-09-25.md). Aucun nouveau maillage uniforme ni changement de seuil n’a été ajouté au lot.
