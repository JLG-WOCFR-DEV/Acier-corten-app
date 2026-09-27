# PRO105 — étude homogène Ramures, contours canoniques

Protocole du 27 septembre 2026, fixé avant exécution. Suite de PRO102–104 : vérifier la convergence du cas expérimental avec la même préparation à tous les niveaux. Ne pas assembler des niveaux provenant des études historiques.

Cas physique inchangé par rapport à PRO103 : Ramures 900 × 1 800 × 3 mm, E 210 000 MPa, ν 0,3, densité 7 850 kg/m³, encastrement périphérique idéal, pression +10 Pa sur le métal restant, gravité nulle. Reprendre la source de l’étude projet PRO63 après vérification de son empreinte ; contrôler l’identité physique avec PRO103.

Contrôle préalable : PRO63 sérialise la densité comme entier `7850`, PRO103 comme flottant `7850.0`. Leurs empreintes physiques actuelles diffèrent pour cette seule différence de représentation. Comparer explicitement les données physiques et la géométrie normalisée ; reprendre les paramètres sérialisés de PRO103 avec la source PRO63 inchangée, puis vérifier l’empreinte physique du cas ainsi préparé contre PRO103. Enregistrer les deux empreintes historiques. Ne pas réécrire les anciens cas et ne pas présenter cette préparation comme une correction générale des identités numériques.

Préparation : `contour_order=canonical_v1`, `size_source_policy=background_field`, algorithme initial 6, distance de raffinement 20 mm, limite de 200 000 triangles et délai de 120 s par tentative de maillage. Reprendre les deux stratégies bornées existantes, sans changement de géométrie ni de seuil de qualité.

Tailles globale/locale : **80/20, 40/10, 20/5 mm**. Un seul quatrième niveau **10/2,5 mm** est autorisé uniquement si les critères existants ne permettent pas de conclure après trois niveaux. Aucun cinquième niveau, aucune relance d’un niveau échoué.

Code_Aster seul, image épinglée identique à PRO103, MUMPS, POSTTRAITEMENTS=FORCE, RESI_RELA=1e-6. Chaque exécution est limitée à 2 CPU, 3 Gio et 360 s. Aucun téléchargement, changement de solveur, augmentation de ressources ou modification de tolérance. Au plus quatre exécutions solveur ; arrêt au premier échec.

Critères fixés : champs complets/finis, déplacements imposés respectés, forces et moments équilibrés à 1 % ; variation du déplacement maximal et différence maximale du vecteur déplacement aux positions physiques communes, normalisées selon le moteur actuel, ≤ 1 % entre les deux derniers niveaux. Les positions proviennent de la grille 13 × 13 intersectée avec le métal ; cela ne vérifie pas tous les points du champ. Les maxima de contraintes ne sont pas des critères de convergence dans cette étude. Aucune référence analytique de plaque pleine n’est appliquée au panneau ajouré.

Exécuter la commande `mechanical-study` existante dans un dossier neuf. Figer les empreintes des entrées, du protocole et des sources avant lancement, vérifier l’image locale, écrire un marqueur de tentative exclusif. Après exécution, relire les manifestes, extraire à nouveau les champs sans solveur, recalculer les variations depuis les échantillons et vérifier la politique à chaque niveau. Garder les résultats refusés avec leurs causes.

Une conclusion numérique satisfaisante reste limitée au protocole linéaire ci-dessus. Qualification physique, pli permanent, fatigue, instabilité, grandes rotations, cadre et fixations réels restent non évalués. Le rapport flèche/épaisseur et l’absence de limite élastique doivent rester visibles. Le projet historique et la version installée ne sont pas modifiés par cette étude.
