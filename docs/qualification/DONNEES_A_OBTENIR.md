# Entrées nécessaires à la qualification et aux prochains essais

Le moteur livré est expérimental. Les informations suivantes restent absentes ; aucune valeur de démonstration ne les remplace.

| Entrée | Format proposé | Responsable / utilisation |
|---|---|---|
| 5–10 motifs réellement utilisés | SVG/DXF originaux, image de référence, dimensions, défauts attendus, provenance | Opérateur ; recette Illustrator/Inkscape et gain de nettoyage |
| Nuance réelle | Désignation, certificat matière, module, limite élastique, épaisseur/tolérance, source et date | Fournisseur / ingénieur |
| Cadre et assemblages | Plans cotés, sections, soudures, fixations, jeu, souplesse, supports partagés | Atelier / ingénieur |
| Charges réelles | Implantation, exposition, manutention, pose, combinaisons et sources | Ingénieur |
| Profil atelier | Format DXF, épaisseurs disponibles, amorçages, kerf, entraxes/ligaments, tolérances, règle confirmée/provisoire | Atelier ; dossier de revue puis préparation industrielle |
| Prototypes / coupons | Géométrie, instrumentation, chargement, mesures, incertitudes, critères avant essai | Atelier / essais |
| Accès Mac ARM | Machine réelle, versions macOS/Python/Gmsh/Docker, résultat d'installation | Recette P4.1–P4.2 |
| Linux distant | Alias SSH déjà configuré, Python du worker installé, images Docker | Recette P4.4–P4.5, sans service public |
| Fournisseurs d'images | Accès autorisé et corpus identique, coût et provenance disponibles | Benchmark avant choix du connecteur |

Aucun mot de passe ni clé privée ne doit être copié dans les fichiers du projet. SSH utilise la configuration et les clés déjà gérées par l'utilisateur. Les données métier doivent garder source, date, auteur, unité, statut et domaine d'application.

## Recette fournisseur d'images, à exécuter quand l'accès existe

Pour chaque fournisseur envisagé, utiliser les mêmes cinq briefs, dimensions, nombre de panneaux et polarités. Conserver : image originale, requête, paramètres, date, fournisseur/version, coût observé et délai. Vectoriser avec les mêmes paramètres ; compter îlots, pertes de trous, détails fins, temps de nettoyage manuel et taux d'export DXF relu. Choisir sur le temps jusqu'à une géométrie contrôlable, avec une décision écrite. Sans accès, l'import PNG/JPEG continue à fonctionner.

## Brief de silhouette réutilisable

```text
Projet / provenance :
Panneaux : 1 à 3 ; largeur unitaire, hauteur, intervalles en mm :
Composition / motif demandé :
Noir = métal continu conservé ; blanc = vide à découper.
Préserver un pourtour métallique continu correspondant à l'appui idéal prévu.
Éviter les éléments flottants et les détails minuscules.
Rendre une silhouette plane sans perspective, texture, ombrage, texte ni cadre photographique.
Épaisseur envisagée : entrée du projet, sans affirmation de résistance.
Après génération : contrôler le dessin, vectoriser, comparer avant/après, vérifier topologie et DXF.
```

Ce brief ne garantit ni la fabricabilité ni le comportement mécanique. Les suggestions générées passent les mêmes contrôles que les modifications manuelles.

## Qualification Q1

1. Faire approuver le domaine de montages et les critères par le responsable méthode avant les essais.
2. Comparer le cadre réel au maintien périphérique idéal ; documenter la sensibilité aux assemblages.
3. Fixer charges, combinaisons et incertitudes avec leurs sources.
4. Préparer un protocole d'essai et ses critères avant acquisition des mesures.
5. Comparer calculs/mesures sans masquer les écarts ni ajuster sans traçabilité.
6. Publier les configurations couvertes et exclusions dans le produit.
7. Avant distribution : revue des licences Python/Gmsh/solveurs, paquet signé si nécessaire, sauvegarde/restauration et recette opérateur.
