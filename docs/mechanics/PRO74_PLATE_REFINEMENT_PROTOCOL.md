# PRO-6.3-D3.1 — troisième niveau de plaque, protocole préalable

Décision du 25 septembre 2026, après PRO73 et avant toute nouvelle exécution. PRO73 constate un accord entre solveurs mais environ 23 % de variation au raffinement. Ce lot mesure cette dépendance ; il ne vise pas à faire passer le pilote par changement de charge, matière ou seuil.

## Calculs autorisés et budget

Même plaque 20 × 20 × 1 mm, faces latérales encastrées, E=210 000 MPa, ν=0, plasticité parfaite fy=250 MPa, petites déformations. Même pression 0,2 ou 4 MPa et même chargement/déchargement 0→1→2. Même C3D20 à intégration complète / HEXA20 3D, conventions et adaptateurs PRO73.

Un niveau supplémentaire **12 × 12 × 6 = 864 éléments**, pour chaque pression et chacun des deux solveurs : **4 nouvelles exécutions maximum**, 2 CPU, 3 Gio, 360 s par exécution, arrêt au premier échec. Les incréments et tolérances solveur sont inchangés. Aucun quatrième niveau ni augmentation automatique de ressources dans ce lot. Une expiration est un résultat documenté.

Les niveaux (4,4,2) et (8,8,4) sont relus depuis leurs sorties réelles, après validation des empreintes des entrées et des sorties enregistrées dans les preuves PRO73. Les entrées régénérées par les adaptateurs courants doivent être identiques. Aucun nouveau calcul historique. Le protocole de cette campagne conserve les empreintes des sources et des références avant son lancement.

## Comparaison et conclusion

Dix-sept positions physiques communes : Z=0, sur X=0 ou Y=0, coordonnées de −10 à +10 mm espacées de 2,5 mm, centre unique. Ces sondes sont des nœuds des trois maillages ; aucune interpolation ni correspondance par numéro de nœud. Chargement maximal et fin de décharge comparés séparément.

Variation entre niveaux = maximum des différences absolues sur les 17 positions, divisé par le maximum des amplitudes des deux champs et de 10⁻⁶ mm. Critère préfixé **≤1 % pour charge ET résidu entre les niveaux 2 et 3**. Les différences L1→L2 sont aussi conservées. Le retour élastique doit rester ≤10⁻⁶ mm au centre. Le cas à forte charge doit avoir un résidu central vers −Z supérieur à 10⁻⁵ mm en amplitude sur les niveaux fins. Bilans ≤1 %, accord entre solveurs ≤5 %, comme PRO73.

Si un calcul manque ou échoue, statut de convergence `not_evaluated`. Si un des critères de raffinement manque, `not_converged`. Si tous passent, uniquement `displacement_criterion_met` : les contraintes, la convergence de la plasticité locale, les grandes rotations et les montages réels restent hors de cette conclusion. Qualification toujours `not_evaluated` ; aucune publication automatique du pli dans l’application.

Prévu : Sol `high` pour conventions et analyse, sans escalade Astra pour un défaut localisé. Les champs de contraintes/plasticité et les hypothèses de grandes rotations seront traités dans une étape distincte, avec leur propre protocole. Le budget global de PRO73 reste inchangé dans ses preuves historiques.

## Commande du lot

```sh
.venv/bin/python scripts/run_plate_refinement.py \
  --baseline artifacts/pro73-plate-pilot-export-2026-09-25 \
  --out artifacts/pro74-plate-refinement-2026-09-25 --run
```

Sans `--run`, prépare uniquement les entrées et leurs empreintes. Une reprise explicite utilise `--out DOSSIER --resume` et conserve les résumés précédents. Elle ne relance pas un résultat déjà présent, même échoué. Le lot requiert les sorties brutes locales PRO73 enregistrées : les phases seules du dépôt ne sont pas substituées à ces fichiers. Un autre historique doit disposer de ses propres preuves vérifiées avant réutilisation ; ce script reste un outil de campagne expérimentale.
