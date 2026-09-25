# PRO-6.2-ASTER-REFINEMENT — option intégrée et Ramures vérifié numériquement

Le cas mécanique accepte désormais `aster_postprocessing: "force"`. L’interface propose **Raffinement Code_Aster : Standard / Renforcé · expérimental**. Le mode renforcé ajoute uniquement `SOLVEUR=_F(METHODE='MUMPS', POSTTRAITEMENTS='FORCE', RESI_RELA=1e-6)` au calcul statique.

## Contrat et comportement

- Défaut `auto`, omis à la sérialisation pour conserver exactement les anciens cas JSON, jeux de commandes et signatures de variantes.
- Modes autorisés : `auto` et `force` ; aucune désactivation du contrôle ni modification de tolérance exposée.
- Option conservée dans le projet, validée à l’enregistrement et à la lecture, transmise à chaque niveau. Elle modifie les empreintes d’exécution et de variantes, mais pas l’identité physique.
- Mode renforcé refusé avec CalculiX avant création des sorties dans les commandes de calcul et d’étude ; avertissement explicite dans l’interface. Aucun changement automatique de solveur ni nouvelle tentative automatique.
- Le sélecteur ne répare pas un dessin et ne garantit pas la convergence. Les résultats restent associés aux réglages utilisés.

## Étude homogène Ramures

Nouvelle étude séparée ; l’étude précédente refusée et le diagnostic restent conservés. Géométrie identique à la proposition simplifiée de 0,05 mm, sans modification du catalogue original. Dimensions 900 × 1 800 × 3 mm, acier expérimental, encastrement périphérique idéal, pression +10 Pa sur le métal restant, gravité nulle. Ressources et seuils inchangés : 2 CPU, 3 072 Mio, 360 s par solveur, 120 s par maillage, 200 000 triangles maximum.

| Niveau | Taille globale / locale | Triangles | Déplacement maximal |
|---|---|---:|---:|
| 1 | 80 / 20 mm | 3 351 | 0,876183 mm |
| 2 | 40 / 10 mm | 5 875 | 0,878887 mm |
| 3 | 20 / 5 mm | 16 204 | 0,881712 mm |

**Étude terminée, vérification numérique satisfaisante.** Variation finale du maximum : **0,320399 %** ; du champ : **0,348959 %** sur 69 positions physiques communes. Les bilans de forces et moments satisfont le seuil de 1 %. Masse : **12,042326 kg**. Von Mises maximal extrait : **3,50896 MPa**, sans preuve de convergence de ce maximum.

Trois calculs, pas de quatrième nécessaire ; **41,34 s** de solveur et **50,91 s** pour les trois niveaux. Empreintes des sources et du moteur, manifeste de l’étude et de chaque niveau, identité physique, jeux d’entrée, limites de ressources et journaux `FORCE / RESI_RELA=1e-6 / OK` contrôlés. La source et la physique correspondent à la précédente étude, le paramétrage de résolution est explicitement différent.

## Vérification logicielle et interface

`pytest -q tests/test_aster_refinement.py tests/test_mesh_size_policy.py tests/test_mechanics.py tests/test_projects.py tests/test_variant_study.py -m 'not docker'` : **75 réussis, 3 désélectionnés**. Ces tests vérifient notamment l’ancien JSON exact, la séparation identité physique/exécution, la différence limitée au jeu de commandes Aster, la persistance projet, les valeurs refusées et le refus CalculiX avant création des sorties.

`npm --prefix desktop run build` : réussi, avertissement connu de taille du module 3D. Aperçu navigateur : Standard par défaut, choix Renforcé, avertissement visible lors du choix CalculiX, retour aux valeurs Standard/Code_Aster. L’essai navigateur ne vaut pas recette native Tauri. Paquet installé non mis à jour dans cette étape.

## Portée et suite

Cette conclusion concerne uniquement la variante simplifiée, le chargement et les mesures ci-dessus. La grille régulière peut manquer certains détails des ramifications. La flèche de 0,881712 mm dépasse le seuil indicatif de 0,2 épaisseur : alerte de petites déformations maintenue. Limite élastique matière absente ; pli permanent, fatigue, flambement, cadre/fixations et qualification physique non évalués. Pas de validation générale de cette option sur tous les motifs.

Suite : mettre à jour le paquet Linux et vérifier ses ressources et le worker isolé, puis réaliser la recette native ; poursuivre la comparaison indépendante et l’échantillonnage des branches avant d’étendre les conclusions mécaniques. Le modèle non linéaire reste un chantier distinct.

[Preuves de campagne](../../artifacts/pro62-ramures-force-2026-09-25/index.html), [vérification finale](../../artifacts/pro62-ramures-force-2026-09-25/verification-final.json), [tests](../../artifacts/pro62-ramures-force-2026-09-25/tests.log), [interface](../../artifacts/pro62-ramures-force-2026-09-25/interface-check.txt).

Plan IA : Sol `high` pour le contrat et la vérification numérique, Sol `medium` pour l’interface ; aucune escalade Astra. Modèle/effort réels et tokens non exposés, non mesurés.
