# PRO-6.3-D3 — pilote de plaque commune aux deux solveurs

Protocole initial fixé le 25 septembre 2026 avant les calculs. Il prépare la vérification d’une vraie géométrie de plaque, sans assimiler une bande étroite au panneau demandé. Aucun solveur de production ni résultat historique n’est remplacé.

## Cas physique commun

Plaque carrée pleine de 20 × 20 × 1 mm, repère centré X/Y/Z, faces latérales encastrées sur toute l’épaisseur (Ux=Uy=Uz=0). Matière fictive commune : E=210 000 MPa, ν=0, fy=250 MPa, plasticité parfaite. Petites déformations et rotations, aucun `NLGEOM` ou équivalent. Les panneaux grandeur réelle pourront nécessiter la géométrie non linéaire ; ce pilote ne la valide pas.

Deux pressions sur la face supérieure Z=+0,5 mm, dirigées vers −Z : 0,2 MPa pour le contrôle élastique et 4 MPa pour rechercher une réponse plastique. Ces charges de laboratoire ne sont pas des charges de vent. Rampe 0→maximum de t=0 à 1, puis retour à zéro de t=1 à 2 ; 40 incréments visés, pas maximal 0,05. Code_Aster utilise une liste fixe, CalculiX peut subdiviser en cas de difficulté. Les sorties effectivement calculées sont conservées.

Le chargement nodal est identique entre solveurs : intégration cohérente des faces quadratiques Q8, poids −A/12 aux quatre coins et A/3 aux quatre milieux. Cette représentation comporte des forces nodales de signes différents tout en représentant une pression uniforme ; leur somme est −pA et leur moment global nul. Les poids sont vérifiés par quadrature indépendante. Les charges aux nœuds encastrés sont conservées.

Maillages pilotes : (4,4,2), soit 32 éléments, et (8,8,4), soit 256 éléments. Solides quadratiques à intégration complète : C3D20 dans CalculiX, HEXA20/modélisation 3D dans Code_Aster. Les formulations et conventions restent distinctes malgré le maillage physique commun. L’intégration complète peut rigidifier le comportement plastique ; deux niveaux ne suffisent pas à qualifier la convergence.

La loi Code_Aster est `VMIS_ISOT_LINE`, avec `ELAS` et `ECRO_LINE`, pente nulle et `DEFORMATION='PETIT'`. Ces options ont été vérifiées dans le catalogue de l’image 18.1.0 installée. La loi et ses paramètres sont décrits dans [R5.03.02](https://code-aster.org/V2/doc/v12/en/man_r/r5/r5.03.02.pdf). Les adaptateurs de coques DKT/S6 existants ne sont pas utilisés. MUMPS conserve RESI_RELA=10⁻⁶ ; convergence non linéaire relative 10⁻⁶, 30 itérations maximum par incrément Aster.

## Lecture et critères préalables

Déplacements sur deux lignes médianes physiques croisées, centre compris ; réactions sur tous les nœuds des faces encastrées. La sortie RF de CalculiX contient les forces extérieures nodales : les charges appliquées aux nœuds d’appui sont soustraites pour retrouver la réaction physique. Les réactions Aster sont extraites avec `REAC_NODA`. Les bilans utilisent ensuite toute la pression et les bras de levier en coordonnées initiales, conformément au modèle en petites déformations.

- Force globale : norme du défaut ≤1 % de pmax·A, y compris après décharge.
- Moment global : norme du défaut ≤1 % de pmax·A·20 mm, échelle non nulle même pour une résultante théorique nulle.
- Accord entre solveurs sur les champs médians, chargé et déchargé : erreur maximale normalisée ≤5 %, avec plancher de déplacement de 10⁻⁶ mm près de zéro.
- Contrôle élastique : résidu central absolu ≤10⁻⁶ mm.
- Cas à 4 MPa : résidu central attendu vers −Z, d’amplitude supérieure à 10⁻⁵ mm. Si le cas ne plastifie pas suffisamment, le signaler ; aucun changement automatique de pression pour obtenir le résultat souhaité.
- Entrées complètes, valeurs finies, instants 1 et 2 présents ; aucune extraction depuis une exécution échouée.

Ces seuils caractérisent **un accord pilote**, pas une qualification. Les états de convergence et de qualification restent `not_evaluated`. Il faudra au moins un troisième niveau et une étude du champ de contraintes, des appuis et de la géométrie non linéaire avant d’étendre la conclusion.

## Ressources et reproduction

Huit exécutions maximum : deux pressions × deux maillages × deux solveurs. 2 CPU, 3 Gio, 360 s par solveur ; pas d’émulation Aster, pas de réseau. Au premier échec d’exécution ou d’extraction, la suite s’arrête pour diagnostic. Les entrées et le protocole sont empreintés avant lancement ; dossier neuf exclusivement.

```sh
.venv/bin/python scripts/run_solid_plate_reference.py --out artifacts/pro73-plate-pilot-2026-09-25 --run
```

Sans `--run`, aucune exécution. L’export Aster de ce pilote écrit des tables JSON explicites dans les fichiers de sortie attendus par le runner ; elles sont lues par un lecteur propre au pilote et ne passent pas par le parseur des rapports linéaires existants.

Affectation prévue : Sol `high` pour conventions et comparaison ; pas d’escalade Astra avant un échec transversal reproduit et réduit. Données matière certifiées, cadre, fixations et qualification humaine restent hors de ce cas fictif.

Correction de préparation après le premier essai : le lecteur de maillage ASTER refuse une connectivité HEXA20 dépassant 80 colonnes. Les 20 identifiants sont désormais répartis sur deux lignes ; aucune modification de géométrie, charge, loi, ordre des nœuds ou seuil. Le premier dossier et son échec avant calcul Aster sont conservés, avec les sources exactes. L’essai suivant utilise un nouveau dossier.

Le deuxième essai révèle ensuite la différence d’ordre des nœuds médians : dans HEXA20 Aster, les positions 13–16 sont verticales et les positions 17–20 sur la face supérieure ; CalculiX place ces deux groupes dans l’ordre inverse. La permutation est définie explicitement d’après [R3.01.01, page 21](https://code-aster.org/doc/v12/en/man_r/r3/r3.01.01.pdf), puis testée sur les coordonnées de chaque milieu d’arête. Les vérifications de maillage Aster restent actives. Les deux échecs de préparation sont archivés ; la troisième tentative conserve le même cas physique et les mêmes critères.

La troisième tentative Aster termine avec diagnostic OK, mais les tables JSON restent dans le répertoire de travail temporaire de `run_aster`. L’export est corrigé : écriture sur `fort.80`/`fort.81` et déclaration des fichiers de résultat correspondants. Le refus pour sorties manquantes est conservé. Aucune modification mécanique n’accompagne cette correction de récupération.

La lecture réelle des tables fournit des numéros de nœuds sous forme de chaînes numériques. Le lecteur accepte ces numéros ou les noms préfixés N, puis vérifie leurs coordonnées contre le maillage transmis. Deux refus d’extraction sont conservés ; les sorties disponibles sont relues sans recalcul. La reprise explicite `--resume` contrôle les empreintes et archive chaque résumé antérieur dans un fichier distinct.

Résultat final : huit calculs terminés, accord entre solveurs, mais résidu attendu absent sur le maillage grossier et forte sensibilité au raffinement. Statut global `insufficient`, convergence et qualification `not_evaluated`. Aucun seuil ni pression n’a été modifié après observation. Voir le [bilan D3](../implementation/PRO73_PLATE_PILOT_2026-09-25.md).
