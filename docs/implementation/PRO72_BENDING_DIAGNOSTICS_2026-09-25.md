# PRO-6.3-D1/D2 — diagnostic du résidu et lecture des contraintes internes

Les nouveaux résultats mettent en cause la comparaison directe de la bande large au modèle de poutre uniaxiale. Le solide développe des contraintes transversales que cette référence ne représente pas. Le cas initial reste refusé ; il n’est remplacé ni par une bande étroite ni par un seuil plus permissif.

## Ce qui est implémenté

- Intégration indépendante de section à deux points de Gauss par couche : 4, 8, 16, 32 et 64 couches, recherche du moment imposé bornée. Elle isole la quadrature dans l’hypothèse uniaxiale, sans prétendre simuler un solide 3D.
- Variante d’appui vertical explicite, conservant les six blocages de corps rigide. Le jeu d’entrée par défaut reste **identique octet pour octet** à PRO71 ; les adaptateurs du panneau de production ne changent pas.
- Trois diagnostics à une variation chacun, réutilisant le résultat historique seulement après vérification de ses entrées et relecture de ses sorties.
- Sortie et lecture stricte de Sxx, Syy, Szz, Sxy, Sxz, Syz et PEEQ aux huit points d’intégration des C3D20R. Composantes globales, MPa et déformation plastique sans unité, sans extrapolation aux nœuds.
- Relecture des fichiers existants après correction du lecteur, sans nouvelle exécution solveur et avec conservation de l’échec d’extraction initial.

Sources : `src/oxypanel/bending_reference.py`, `src/oxypanel/bending_fields.py`, `scripts/run_bending_diagnostics.py`, `scripts/run_bending_fields.py`. Le [protocole D1/D2](../mechanics/PRO72_BENDING_DIAGNOSTICS_PROTOCOL.md) distingue les décisions prises avant chaque série.

## Écart au modèle de section

Même matière fictive que PRO71 ; longueur 20 mm, épaisseur 1 mm. Pour les changements de largeur, le couple est adapté à **M/My=1,25** : les cas ne reçoivent pas tous le même couple absolu. La référence analytique de résidu vaut alors −0,0781969 mm dans chaque cas.

| Diagnostic | Résidu calculé | Écart relatif à la référence | Observation |
|---|---:|---:|---|
| PRO71, largeur 5 mm, ny=2 | −0,0657323 mm | 15,94 % | Cas historique maintenu refusé |
| Largeur 5 mm, ny=4 | −0,0637554 mm | 18,47 % | La largeur n’était pas convergée indépendamment |
| Largeur 5 mm, appui vertical central | −0,0676402 mm | 13,50 % | L’appui influe, sans supprimer l’écart |
| Largeur 1 mm, appuis historiques | −0,0706113 mm | 9,70 % | Le rapprochement se poursuit, seuil encore manqué |
| Largeur 0,1 mm, appuis historiques | −0,0787532 mm | 0,71 % | Accord sur cet essai isolé ; convergence non étudiée |

Avec 16 couches, l’intégration uniaxiale indépendante prédit −0,0786238 mm, soit environ **0,55 %** d’écart à la formule continue. Elle ne reproduit donc pas à elle seule les 15,94 % du solide. Il reste incorrect d’exiger automatiquement l’égalité entre deux modèles dont les états de contrainte diffèrent.

## Champs calculés au centre de la bande

Deux colonnes centrales d’éléments seulement : 64 éléments, **512 points d’intégration par incrément**, 40 incréments par essai. Les maxima ne décrivent pas tout le solide et ne sont pas des contraintes convergées.

| Grandeur à charge maximale | Largeur 5 mm | Largeur 0,1 mm |
|---|---:|---:|
| Maximum absolu de Sxx | 260,714 MPa | 250,558 MPa |
| Maximum absolu de Syy | 23,027 MPa | 0,960 MPa |
| Maximum absolu de Szz | 0,776 MPa | 1,303 MPa |
| Maximum de von Mises | ≈250 MPa | ≈250 MPa |
| Maximum de PEEQ | 0,0004012 | 0,0004500 |

Ces composantes n’ont pas nécessairement leurs maxima au même point. La loi de plasticité de ce calcul porte sur von Mises ; une composante Sxx supérieure à 250 MPa n’est pas à elle seule un dépassement du critère de plasticité. Après décharge, le maximum de von Mises central vaut respectivement 58,55 et 54,25 MPa ; le maximum de PEEQ est conservé. Une déformation résiduelle peut ainsi coexister avec des contraintes internes après retrait de la charge.

**Interprétation limitée :** la réduction de Syy, accompagnée d’un meilleur accord au modèle uniaxial lorsque la largeur diminue, soutient fortement l’hypothèse d’une référence trop simplifiée pour la bande large. Ces variations simultanées ne constituent pas une décomposition exhaustive de l’erreur. Elles ne prouvent ni la convergence 3D de la bande large ni la validité d’un panneau ajouré. Il faut maintenant une référence de plaque compatible, des contrôles de section et une vérification indépendante du comportement non linéaire.

## Validation et traçabilité

Les **5 calculs** terminent, avec la même image CalculiX 2.20 que le cas historique, en **168,27 s** cumulées conteneurs compris. Aucun avertissement solveur enregistré. L’instrumentation des champs ne modifie **aucun incrément nodal** du cas historique : tous ses déplacements et bilans restent identiques aux valeurs PRO71 sauvegardées.

Le format réel imprime PEEQ sous un en-tête `pe`, sans espace avant `for set`. L’extraction initiale est refusée ; le lecteur est corrigé à partir du fichier réel, puis les mêmes résultats sont relus. **Aucun calcul supplémentaire** pour cette correction. Le premier résumé d’échec, les sources d’exécution initiales et l’empreinte du lecteur corrigé sont conservés. Le [manuel officiel 2.20, §7.51](https://www.dhondt.de/ccx_2.20.pdf) fournit la signification des variables et leur repère ; une fixture extraite du véritable fichier protège désormais la lecture de son en-tête exact.

**60 tests ciblés réussis, 2 intégrations explicitement sautées**, sur l’hôte et sous Python 3.12 dans le conteneur de test existant, sans réseau et avec sources en lecture seule. Les tests couvrent aussi les sorties tronquées, doublons, composantes permutées, valeurs non finies, PEEQ négative, interruption, entrée modifiée et interdiction de relancer un solveur pendant une relecture.

[Vérification](../verification/pro72-bending-diagnostics-2026-09-25/verification.json), [diagnostics](../verification/pro72-bending-diagnostics-2026-09-25/diagnostics-summary.json), [champs](../verification/pro72-bending-diagnostics-2026-09-25/fields-summary.json). Sorties complètes locales : `artifacts/pro72-bending-diagnostics-2026-09-25/` et `artifacts/pro72-bending-fields-2026-09-25/`. Les preuves versionnées incluent les champs centraux des deux instants extrêmes ; les incréments complets restent dans les artefacts locaux.

Pour relire une campagne D2 dont la première extraction a échoué :

```sh
.venv/bin/python scripts/run_bending_fields.py --out DOSSIER_EXISTANT --read-existing
```

La commande vérifie les empreintes, conserve le premier résumé et n’appelle aucun solveur. Elle refuse d’écraser une archive de relecture déjà présente. Ce diagnostic reste séparé de l’interface et de l’installation utilisateur. CI distante, ARM et recette native restent ouverts ; aucun changement de compte GitHub.

## Suite IA / effort

| Suite | Modèle / effort prévu | Acceptation |
|---|---|---|
| Compléter D2 : moments de section et autoéquilibre résiduel | Sol `high` pour conventions, Sol `medium` pour lecteur | Coordonnées et poids d’intégration vérifiés ; pas d’intégration de maxima |
| D3 : référence non linéaire de plaque compatible | Sol `high` | Géométrie, appuis, loi et hypothèses concordants ; comparaison indépendante ; grandes rotations traitées avant usage sur les grands panneaux concernés |
| D4 : états charge/décharge dans la 3D | Sol `medium`, après le contrat scientifique | Champs issus du calcul sélectionné, statut et amplification visibles ; aucun résidu extrapolé depuis le linéaire |

Le diagnostic a progressé ; aucune escalade Astra n’est justifiée. Aucun réglage automatique de modèle n’est installé. Le modèle/effort réellement utilisé par la session reste non renseigné dans le journal, plutôt que supposé.
