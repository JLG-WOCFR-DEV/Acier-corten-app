# PRO103 — un calcul Ramures sur le maillage canonique PRO102

Protocole avant lancement, 27 septembre 2026. Réutiliser exactement le maillage `historical` de PRO102 : 10 421 nœuds, 16 200 triangles. Aucun nouveau maillage, aucun ajout à l’historique du projet.

Cas : géométrie normalisée PRO102, physiquement identique aux deux variantes historiques, 900 × 1 800 × 3 mm, E = 210 000 MPa, ν = 0,3, densité 7 850 kg/m³, maintien périphérique idéal, pression +10 Pa sur le métal restant, gravité nulle. Matériau expérimental sans limite d’élasticité certifiée. La nouvelle empreinte de source est propre à ce calcul ; ne pas réattribuer les résultats historiques.

Avant calcul : vérifier les empreintes PRO102 et historiques, les contrôles de qualité, le même cas physique normalisé et l’intégrale indépendante des forces/moments. Générer les commandes avec l’adaptateur de production inchangé. Vérifier `MUMPS`, `POSTTRAITEMENTS='FORCE'`, `RESI_RELA=1e-6`. Conserver les empreintes des commandes, du maillage, du cas et du moteur avant exécution.

Une seule exécution Code_Aster sur Linux x86 natif, même image épinglée que les références, 2 CPU, 3 Gio, délai externe 360 s. Pas de téléchargement, relance, augmentation de ressources, changement de solveur, d’appuis ou de tolérance. Refuser tout dossier déjà tenté.

Si le solveur termine correctement, utiliser l’extraction stricte existante : champs complets et finis, déplacements imposés, forces et moments équilibrés dans 1 %. Conserver déplacements, efforts, contraintes avec leur méthode et avertissements du modèle linéaire. Si le solveur ou l’extraction refuse, garder la cause et les bruts ; aucune extraction favorable à partir d’anciens fichiers.

Le résultat est un diagnostic isolé. `satisfactory` dans le résumé ne concerne que les contrôles élémentaires ; convergence globale et qualification restent `not_evaluated`. Ne pas substituer ce calcul au troisième niveau de l’étude projet échouée et ne pas conclure à une campagne convergée. Une réussite justifierait ensuite une étude homogène et un contrat explicite de normalisation ; un échec arrêterait cette piste de résolution dans ce lot. Aucun second essai autorisé par ce protocole.
