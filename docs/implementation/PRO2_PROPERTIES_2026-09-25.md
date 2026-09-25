# PRO-2.5 — Masse selon épaisseur et densité dans la bibliothèque

État : réglages et transmission au projet implémentés ; tests worker et recette navigateur effectués. Parcours complet dans l’application native encore à recetter.

La bibliothèque propose désormais une épaisseur et une masse volumique communes aux motifs consultés. Les valeurs initiales restent 3 mm et 7 850 kg/m³, avec une commande de réinitialisation. La masse affichée est calculée depuis la surface métallique de référence, aux dimensions du catalogue : surface en mm² × épaisseur en mm × densité en kg/m³ × 10⁻⁹. La surface inclut déjà tous les panneaux ; un triptyque n’est pas multiplié une seconde fois par trois.

L’ajourage et les contrôles géométriques restent attachés à la source et aux dimensions de référence. Ils ne changent pas avec l’épaisseur ou la densité. Un motif sans surface de référence ne reçoit pas une estimation inventée. Une saisie non finie, vide ou hors des bornes positives du contrat mécanique masque la masse et empêche la création native. La densité ne sélectionne pas une nuance : le matériau du projet demeure expérimental, sans limite élastique qualifiée.

« Utiliser ce motif » transmet les deux valeurs au worker. Celui-ci valide les champs avant de créer un dossier, puis enregistre l’épaisseur, la densité géométrique et la densité mécanique concordantes. Le projet s’ouvre sans analyse ni calcul automatique, et conserve ces valeurs à la réouverture. Les anciens appels sans options gardent les valeurs par défaut.

## Validation

- **34 tests Python réussis** : catalogue, brouillons, protocole worker, options conservées à la réouverture, compatibilité des valeurs par défaut, refus des champs incomplets/inconnus, booléens, zéros, texte et valeurs non finies avant toute création de fichier.
- **59 tests frontend réussis**, dont deux nouveaux tests de propriétés : les douze motifs retrouvent leur masse de référence, variation linéaire en épaisseur/densité, triptyques, références absentes/périmées et paramètres invalides.
- Build et `git diff --check` réussis. L’avertissement existant sur la taille du chunk Three.js demeure.
- Vérification géométrique réelle : brouillon Canopée, 1,5 mm, 8 000 kg/m³, trois panneaux. Masse estimée 13,116727555306442 kg ; masse totale après analyse 13,11672755530644 kg. Aucun calcul solveur.
- Recette navigateur : variation des douze masses à 1 mm / 8 000 kg/m³, puis 1,5 mm ; saisie vide et message d’erreur ; fiche du triptyque concordante avec ses cartes.

[Capture du triptyque](../product/gallery-properties-2026-09-25/01-triptych-mass.png) · [Relevé JSON](PRO2_PROPERTIES_2026-09-25.json).

La masse concerne le métal du motif, hors cadre et fixations. Une modification des dimensions ou du dessin exige une nouvelle analyse géométrique. La précision du poids réel dépend également de l’épaisseur et de la densité réelles du matériau. Cette fonctionnalité n’ajoute aucune preuve de résistance.

IA prévue : Sol medium pour l’interface et la transmission ; contrat de masse et d’unités vérifié dans le périmètre sensible prévu par PRO-2.5. Aucune escalade Astra. Modèle/effort réels et consommation non observables laissés nuls dans le journal.
