# PRO-6.2-RAMURES — étude conservée insuffisante, piste solveur vérifiée

L’étude sur la variante simplifiée à 0,05 mm s’arrête au troisième niveau : **FACTOR_57**, erreur estimée 1,7674 × 10⁻⁶ > tolérance 10⁻⁶. La qualité géométrique du maillage est acceptable mais le solveur refuse sa solution. Le quatrième niveau n’est pas lancé après cet échec. L’étude reste `failed / insufficient`.

## Protocole et résultats

Cas distinct du Ramures original, source WKT identifiée par empreinte ; 900 × 1 800 × 3 mm, acier élastique expérimental, encastrement périphérique idéal, pression +10 Pa sur le métal restant, gravité nulle. Politique de maillage `background_field`, tailles globales 80 / 40 / 20 mm, locales 20 / 10 / 5 mm ; 200 000 triangles maximum, 120 s par maillage, 2 CPU, 3 072 Mio et 360 s par solveur. Protocole, entrées et moteur figés avant lancement.

| Niveau | Triangles | Déplacement maximal | Exécution |
|---|---:|---:|---|
| 1 | 3 351 | 0,876183 mm | terminée |
| 2 | 5 875 | 0,878887 mm | terminée |
| 3 | 16 204 | — | précision solveur insuffisante |

Le premier intervalle varie de 0,307662 % sur le maximum et 0,293811 % sur le champ. Deux niveaux ne satisfont pas le protocole qui en exige au moins trois. Les manifestes de l’étude et de chacun des trois niveaux ont été vérifiés. La masse vaut 12,042326 kg. La grille de comparaison ne couvre que 69 positions dans le métal ; les branches étroites peuvent être insuffisamment échantillonnées.

## Diagnostic isolé, sans remplacer le niveau refusé

Un unique essai séparé reprend exactement les fichiers de maillage et d’exécution du niveau 3. Le jeu de commandes diffère uniquement par `INFO=2` et `SOLVEUR=_F(METHODE='MUMPS', POSTTRAITEMENTS='FORCE', RESI_RELA=1e-6)`. Géométrie, charges, appuis, matériau, ressources et critère d’acceptation sont inchangés ; aucun changement du code de production.

La [documentation officielle Code_Aster, U4.50.01 §3.5.3](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u4/u4.50.01/Op_randes.html) décrit `FORCE` comme un raffinement itératif avec contrôle complet de l’erreur, borné à dix itérations. L’essai termine avec `DIAGNOSTIC JOB : OK` ; le journal rapporte **une itération**, une borne d’erreur **8,62 × 10⁻⁷** et une estimation de conditionnement de **2,35 × 10⁹** (première mesure). Cela montre ici une sensibilité à la résolution du système linéaire ; cela ne démontre pas une robustesse générale.

L’extraction stricte des champs et les bilans passent : erreur relative de force 1,5482 × 10⁻⁷ et de moment 5,1966 × 10⁻⁸. Déplacement maximal **0,881712 mm**, von Mises maximal extrait **3,50896 MPa**. Rapprochement exploratoire avec le niveau 2 : maximum 0,320399 %, champ 0,348959 % sur les mêmes 69 positions. Ce rapprochement ne remplace pas une étude homogène avec le paramètre explicite à tous les niveaux. Aucun maximum de contrainte n’est déclaré convergé.

## Limites physiques visibles

La flèche vaut environ 0,294 fois l’épaisseur et déclenche l’alerte indicative de petits déplacements de l’application (seuil 0,2, non normatif). La limite élastique matière n’est pas renseignée. La réponse linéaire, même numériquement convergée ultérieurement, ne prédit ni le pli permanent ni une durée de vie en fatigue. Le poids propre n’est pas appliqué dans cet essai ; la masse reste calculée. Original du catalogue inchangé et non qualifié.

## Preuves et suite

[Étude et niveaux](../../artifacts/pro62-ramures-convergence-2026-09-25/index.html), [vérification finale](../../artifacts/pro62-ramures-convergence-2026-09-25/verification-final.json), [différence exacte du jeu de commandes](../../artifacts/pro62-ramures-convergence-2026-09-25/diagnostic-force/deck.diff), [diagnostic extrait](../../artifacts/pro62-ramures-convergence-2026-09-25/diagnostic-force/results.json). Protocoles et manifestes conservés dans les mêmes dossiers.

Suite : intégrer le raffinement comme paramètre explicite, versionné et empreinté, sans reprise automatique ni seuil relâché ; préserver la sérialisation historique par défaut. Tester le contrat et les jeux de commandes, puis exécuter une nouvelle étude homogène bornée. Prévoir ensuite une comparaison indépendante et un échantillonnage adapté aux ramifications. Recette native et installation de la simplification restent ouvertes.

Affectation prévue : Sol `high`. Modèle/effort et tokens réels non exposés ; aucune escalade Astra. Trois calculs de campagne, puis un diagnostic séparé. Pas de relance de tests unitaires ou de construction d’interface dans cette étape sans modification de production.
