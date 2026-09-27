# PRO88 — sensibilité des cellules de bord au pas 0,025

Protocole fixé avant exécution, 27 septembre 2026. Suite de PRO77–PRO79 ; aucun affichage de pli permanent qualifié avant les preuves nécessaires.

Référence relue : PRO79, plaque fictive 20 × 20 × 1 mm, pression 4 MPa puis zéro, E 210 000 MPa, ν = 0, plasticité parfaite à 250 MPa, faces latérales encastrées, C3D20. Empreintes des bruts vérifiées. Pas initial/maximal 0,025 conservé. Aucun changement physique ni seuil ajusté après résultats.

Deux seuls calculs séquentiels : niveau de bord 2 (1 536 éléments), puis niveau 3 (1 944). Le second subdivise uniquement les cellules extérieures du premier : largeur 0,125 → 0,0625 mm. Maillage intérieur et six couches dans l’épaisseur inchangés. Les 17 positions médianes communes restent des nœuds exacts.

Budget décidé avant lancement : 2 CPU, 3 Gio ; délai externe 480 s puis 600 s, total maximal 1 080 s. Ce budget explicite remplace, pour ces deux travaux uniquement, les 360 s historiques : PRO79 demandait déjà 233 s pour 1 176 éléments et le même pas. Aucun accroissement automatique ni nouvelle tentative après échec. La construction par défaut reste limitée à 1 024 éléments ; le plafond explicite expérimental passe à 1 944. Image locale identique à la référence, aucun téléchargement Docker.

Conserver aux fins réelles de charge et décharge les sondes, réactions, contraintes et PEEQ aux 27 points de chaque élément, ainsi que les déplacements XYZ de tous les nœuds. L’impression de fréquence 200 conserve ces fins de pas ; elle ne constitue pas un historique de 80 instants. Les champs complets permettent une surface de diagnostic sans reconstruire les déformations à partir de quelques sondes.

Acceptation : provenance identique ; champs finis et complets ; appuis immobiles ; concordance sondes/champ nodal ; équilibre forces et moments ≤ 1 %. Comparaison des trois niveaux 1 176 / 1 536 / 1 944 au même pas configuré : variation du champ chargé ET résiduel entre les deux derniers ≤ 1 %, normalisée par le maximum d’amplitude des deux champs avec plancher 10⁻⁶ mm.

Un succès reçoit seulement `edge_displacement_criterion_met`. Il ne démontre pas la convergence du maillage intérieur, dans l’épaisseur, des contraintes locales ou de PEEQ, ni le contrôle temporel sur tous les maillages. Si incomplet : `not_evaluated` ; si critère dépassé : `not_converged`. Qualification physique toujours `not_evaluated`. Pas de fatigue, de grandes rotations ni de résistance d’un panneau de jardin extrapolée.

Préparation : `python scripts/run_spatial_followup.py --out DOSSIER_NEUF`.
Exécution après vérification du protocole et des tests : même commande avec `--run-prepared`.
Une tentative existe déjà : aucune relance ; `--read-existing` permet uniquement l’extraction des sorties si aucun study.json n’a encore été publié. Les échecs restent conservés.

Allocation prévue : Sol high pour ce lot scientifique. Les paramètres effectifs du modèle et les tokens ne sont pas exposés par l’environnement ; aucune bascule fictive ni appel Astra ou Grok revendiqué.
