# PRO-6.3 — flexion puis décharge d’une bande fictive

Protocole v1, fixé le 25 septembre 2026 avant les calculs. Étape préparatoire à la plaque puis aux panneaux ajourés ; aucune modification des adaptateurs de coques de production. Ce document ne qualifie aucune nuance Corten.

## Référence indépendante

Bande de longueur X = 20 mm, largeur Y = 5 mm, épaisseur Z = 1 ou 3 mm. Z et Y sont centrés. Matière fictive : E = 210 000 MPa, ν = 0, limite = 250 MPa, plasticité parfaite sans écrouissage. Petites déformations et rotations ; aucun `NLGEOM`, contact, fatigue ou flambement. Une répétition élastique ne constitue pas une prédiction d’accumulation de pli.

Un couple positif autour de Y à l’extrémité X=L fléchit vers Z négatif. La référence est une section de poutre en flexion pure, chargée de façon monotone depuis un état vierge, puis déchargée à moment nul. Ce n’est pas une plaque maintenue sur son pourtour. L’absence de cisaillement en flexion pure ne supprime pas les effets tridimensionnels des extrémités.

Par intégration de σxx sur une section rectangulaire : I=bt³/12, My=fy·bt²/6, Mp=1,5My, κy=2fy/(Et). Pour m=|M|/My, la courbure en valeur absolue vaut κy·m si m≤1, sinon κy/√(3−2m). La formule est refusée pour m≥1,5. Avec κ=w'', le signe est opposé à M. La décharge élastique donne κrés=κ+M/(EI), nulle avant plastification ; w(L)=κL²/2. Le profil de contrainte résiduelle est σchargée−Mz/I. Son effort normal et son moment sont nuls. Le modèle ne suppose pas une décharge inverse au-delà de la limite.

La limite |κ|L≤0,1 rad borne **ce protocole** ; ce n’est pas un seuil de qualification universel. Tests indépendants par quadrature des contraintes : effort axial nul, moment appliqué retrouvé, contraintes résiduelles autoéquilibrées et bornées par la limite. La flèche élastique change d’un facteur 27 entre 1 et 3 mm à moment identique. Les signes sont testés.

## Formulation et appuis

Choix : solides quadratiques C3D20R, intégration réduite, maillage structuré, plasticité incrémentale J2 par `*PLASTIC`. Le [manuel officiel CalculiX 2.20](https://www.dhondt.de/ccx_2.20.pdf), sections 6.2.4–6.2.5 et figure 60, décrit C3D20 et C3D20R ; l’intégration complète peut rigidifier la flexion et le comportement plastique. L’intégration réduite demande de surveiller le champ, pas seulement une valeur terminale.

À X=0, Ux=0 ; Uz=0 seulement sur la ligne Z=0. Uy=0 sur le plan de symétrie Y=0. La contraction des autres points reste libre. À X=L, des équations linéaires imposent Ux=z·θ via un nœud auxiliaire : son déplacement Ux représente θ multiplié par un bras de 1 mm. La force conjuguée vaut M/(1 mm). Les points Z=0 ont Ux=0. La translation Uz à l’extrémité n’est pas imposée. Les réactions du nœud auxiliaire ne servent pas au bilan ; celui-ci utilise ΣR et Σ(r×R) des nœuds de la racine.

Chargement par `*CLOAD`, montée de 0 à M en une unité de pseudo-temps ; seconde étape, retour à zéro en une unité. Pas initial/maximal 0,05, minimal 10⁻⁵, 200 incréments maximum par étape. Les groupes PROBES (déplacements de l’axe médian) et ROOT (réactions) sont imprimés à chaque incrément. Temps global final 2 obligatoire. Nœuds manquants/dupliqués, bloc inconnu, valeurs non finies et fin de décharge absente sont refusés.

## Matrice bornée et critères

Quatre cas, chacun sur trois maillages (nx,ny,nz) : (8,2,4), (16,4,8), (32,8,16), soit 64, 512 et 4 096 éléments. Aucun quatrième niveau ni modification automatique de tolérance.

| Cas | Épaisseur | Moment Y maximal |
|---|---:|---:|
| Contrôle élastique | 1 mm | 0,5 My(1 mm) = 104,1666667 N·mm |
| Plastification partielle | 1 mm | 1,25 My(1 mm) = 260,4166667 N·mm |
| Charge inversée | 1 mm | −260,4166667 N·mm |
| Même couple, tôle plus épaisse | 3 mm | 260,4166667 N·mm |

Échelle de déplacement non nulle : wy=κyL²/2, propre à l’épaisseur. Erreur maximale du champ médian, à charge maximale et après décharge, ≤5 % de wy. Équilibre sur chaque incrément : norme du résidu des moments ≤1 % de My ; norme de la résultante des forces ≤1 % de My/t. Variation des flèches chargée et résiduelle entre les deux maillages fins ≤1 % de wy. Inversion de signe sur le maillage fin : somme des déplacements opposés ≤1 % de wy. Ces critères sont relatifs à une échelle fixe, **pas au petit résidu lui-même** ; les erreurs brutes sont conservées.

Toute référence ou convergence refusée garde son état insuffisant. La conformité de ce seul axe ne prouve pas l’absence de tous les modes parasites hors de l’axe ; les résultats restent un benchmark limité. Une campagne réussie n’autorise ni le panneau ajouré ni l’affichage d’un pli permanent dans l’application.

12 exécutions maximum, chacune 2 CPU, 3 Gio, 360 s. Lanceur isolé existant : pas de réseau, pas de montage du projet, dossier neuf, nettoyage après arrêt, identité de l’image et empreinte des entrées. Le protocole JSON et les jeux d’entrée sont écrits avant toute exécution. Chaque dossier de campagne est exclusif et n’est jamais réutilisé.

```sh
.venv/bin/python scripts/run_bending_reference.py --out artifacts/pro71-bending-prepared
.venv/bin/python scripts/run_bending_reference.py --out artifacts/pro71-bending-run --run
```

La première commande ne lance aucun solveur ; la seconde prépare un nouveau dossier et lance la matrice. Un échec renvoie un code non nul et conserve les résultats partiels. Étapes suivantes : revue des résultats, champs hors axe/contraintes aux points d’intégration, plaque rectangulaire, puis ajourages et données matière réelles. Les grandes rotations couplées à la plasticité demandent leur propre protocole.

## Révision v2, fixée avant la seconde campagne

Le premier cas de 4 096 éléments dépasse 360 s. La campagne v1 est arrêtée explicitement pendant le second maillage de cette taille ; ses entrées, ses sources exactes, son expiration et son interruption sont conservées dans `artifacts/pro71-bending-2026-09-25/`. Les résultats terminés ne sont pas supprimés. La première paire de calculs plastiques signale également qu’une faible erreur rapportée à wy peut représenter une erreur importante sur le résidu : ce point demande un critère supplémentaire.

La v2 conserve géométrie, matière, charges, solveur, incréments, ressources et les seuils v1. Elle utilise (4,2,4), (8,2,8), (16,2,16), soit 32, 128 et 512 éléments : raffinement dans la longueur et l’épaisseur, deux éléments dans la largeur. **Ce n’est pas une étude de convergence dans les trois directions.** La v2 ajoute une erreur relative ≤5 % sur la flèche résiduelle lorsque sa référence n’est pas nulle. Il s’agit d’un durcissement, pas d’un assouplissement. Une bonne stabilité de maillage ne peut pas masquer un désaccord de référence.

Le lanceur arrête désormais les tâches restantes après une expiration ou une annulation ; elles apparaissent `not_started`. Aucun ancien calcul ne remplit une ligne non exécutée. Le document JSON `PRO-6.3-BENDING-v2` est figé dans le nouveau dossier avant l’exécution. Le script courant prépare la v2 ; les sources v1 sont archivées avec sa campagne.
