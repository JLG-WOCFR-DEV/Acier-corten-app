# PRO111 — raffinement combiné des bords et de l’intérieur

Protocole établi avant préparation et lancement. Une seule exécution, pas de relance automatique.

## Question

La sensibilité aux bords PRO88 reste au-dessus de 1 %. Le diagnostic intérieur PRO100 a été effectué sur des bords plus grossiers. Vérifier maintenant l’effet combiné d’un raffinement des bords et de tout l’intérieur, sur les huit couches Z de PRO92. Les écarts des anciennes paires ne sont pas additionnés pour fabriquer une erreur globale.

## Cas et référence

Référence vérifiée `z8` de PRO92 : 18 × 18 × 8, soit 2 592 C3D20. Même plaque fictive 20 × 20 × 1 mm, E 210 000 MPa, ν 0, plasticité parfaite à 250 MPa, pression 4 MPa puis zéro, quatre faces latérales encastrées. Conserver les coordonnées, unités, loi, chargement, formulation et pas maximal 0,025. Empreintes des entrées/sorties et image de référence vérifiées avant usage.

Candidat : subdiviser chacune des six cellules centrales de 2,5 mm en deux (1,25 mm), en X et Y ; subdiviser également la cellule extérieure de chaque côté, de 0,0625 à 0,03125 mm. Autres intervalles inchangés. Huit couches Z identiques. Total 26 × 26 × 8 = **5 408 éléments**. Toutes les positions nodales de référence doivent être présentes ; 17 sondes conservées.

## Budget décidé pour cet essai

4 CPU, 6 Gio, délai externe 1 800 s. Le candidat comporte 2,09 fois le nombre d’éléments PRO92, qui avait pris environ 854 s avec 2 CPU/3 Gio. Le budget supérieur est explicite pour cet essai ; il ne garantit pas son achèvement. Aucun téléchargement d’image, aucun élargissement pendant l’exécution, aucun autre candidat. Le plafond expérimental maximal est porté à 5 408 par argument explicite ; le défaut de 1 024 et les plafonds des anciens lanceurs restent inchangés.

## Contrôles et décisions

Avant calcul : symétrie, imbrication nodale, appuis, volume 400 mm³, jacobiens positifs, résultante -1 600 N, moments nuls et travail virtuel exact pour X²/Y². Refuser toute modification du protocole, des sources gelées ou des entrées.

Après calcul : extraction complète et finie aux vrais temps 1 et 2 ; appuis fixes ; forces et moments ≤ 1 % ; pas accepté ≤ 0,025 ; provenance et ressources conformes. Comparer le vecteur déplacement sur toutes les positions communes et conserver CSV, couvertures, maxima, régions et 17 sondes selon PRO97. Seuil descriptif inchangé de 1 %, normalisation par la plus grande amplitude commune avec plancher 10⁻⁶ mm. La PEEQ et les contraintes sont descriptives, sans égalité supposée des points de Gauss.

Un dépassement ou échec garde sa cause. Même si la paire passe, convergence spatiale globale et qualification restent `not_evaluated` : le raffinement Z sur ce maillage combiné et la sensibilité temporelle finale ne sont pas établis. Le refus historique des bords reste conservé. Aucun déploiement produit du pli permanent, aucune conclusion sur Corten, fixations, grandes rotations ou fatigue. Choisir la suite à partir des résultats de cet essai, pas par une boucle de raffinements jusqu’à succès.
