# PRO-6 — Installation Linux durable des dernières corrections

Version `release-a82764c081fa4d83`, installée le 25 septembre 2026 dans `/home/legoussejerome/.local/opt/acier-corten`. Le préfixe historique de recette sous `/tmp` était absent lors du contrôle initial : il ne s’agit pas d’une migration ni d’un rollback vérifié. Le nouveau préfixe n’a pas de version précédente.

## Contenu livré et vérifié

Construction complète par `npm_config_offline=true bash scripts/build-desktop.sh` : dépendances npm en cache, TypeScript/Vite, Rust avec `custom-protocol`, reçu de construction. Installation par `scripts/install-pilot.sh`, dépendances Python verrouillées, worker non éditable dans son environnement indépendant. Aucun téléchargement d’image Docker.

72 fichiers Python/ressources installés correspondent exactement aux sources actuelles. Binaire SHA-256 : `1d7ff9298653a15b639a41a30bc6a1d2e79f894e2bffc1c1f9641df85de49ff6`. Le manifeste de version et ses composants sont vérifiés.

Avec le Python installé en mode `-I` :

- 27 motifs du paquet ouverts et relus, provenance et empreintes contrôlées ; ouverture sans calcul automatique.
- Anciens alias, catalogue via protocole worker, brouillons et options d’épaisseur/densité conservés ; masse et analyse vérifiées.
- Ramures : proposition de simplification à 0,05 mm sans changement de source avant application ; application puis DXF relu, 14 évidements conservés.
- Réglages `aster_postprocessing=force` et champ de taille explicite enregistrés, relus et transmis au cas mécanique.
- Annulation et rétablissement de la correction par le protocole worker ; source initiale toujours intacte. Aucun calcul mécanique relancé.

La recette de correction est reproductible avec `scripts/check_installed_corrections.py`, exécuté par le Python installé, et une destination neuve. Les projets utilisés pour ces vérifications sont des copies dédiées dans les artefacts.

## Lancement

```sh
/home/legoussejerome/.local/opt/acier-corten/bin/acier-corten-desktop
```

Le lanceur résout la version active et utilise le worker installé. Aucun raccourci de bureau, changement de PATH ou lancement automatique ajouté.

## Limites et suite

Le contrôle du worker ne prouve pas le fonctionnement de la fenêtre native : interaction avec la bibliothèque, création de projet, aperçu de correction, application, annulation et lecture des résultats restent à vérifier dans Tauri. Les outils d’interaction natifs ne sont pas disponibles dans cette session. L’interface navigateur a été vérifiée séparément avant l’installation.

La nouvelle version inclut la simplification, les diagnostics localisés de maillage, le champ de taille explicite et le raffinement Code_Aster. Les études mécaniques restent dans leurs artefacts ; cette installation ne les a pas injectées dans l’historique d’un projet. La qualification physique et le pli permanent restent ouverts.

[Preuves de version](../../artifacts/pro62-refinement-install-2026-09-25/verification.json), [bibliothèque](../../artifacts/pro62-refinement-install-2026-09-25/library.json), [corrections et réglages](../../artifacts/pro62-refinement-install-2026-09-25/corrections.json), journaux de construction et installation dans le même dossier.

Affectation prévue Sol `medium` ; modèle/effort et tokens réels non exposés. Aucune escalade Astra.
