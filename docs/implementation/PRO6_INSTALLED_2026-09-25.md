# PRO-6.2-DIAG — Installation vérifiée

25 septembre 2026. La correction des diagnostics est maintenant installée dans le préfixe de test `/tmp/acier-pro52-releases-bdmg56jm/prefix`, sous `release-0181d83da8b5401a`. La précédente `release-ebd06cdbc2284590` reste disponible. Ce préfixe temporaire sert à la recette ; il ne constitue pas une distribution permanente chez l’utilisateur.

Construction complète par `scripts/build-desktop.sh` : dépendances npm depuis le cache local, TypeScript/Vite puis binaire Rust avec `custom-protocol`. Reçu de construction généré et vérifié par l’installateur. Version applicative 0.1.0 ; nouvelle identité et nouvelles empreintes de contenu.

Depuis `/tmp`, avec Python installé en mode `-I` :

- 71 fichiers du worker et de ses ressources vérifiés ; module de diagnostic chargé depuis l’installation.
- Échec réel FACTOR_57 relu et classé `solver_precision_refused` ; dépassement Gmsh reconnu distinctement.
- 27 entrées du catalogue ouvertes puis relues depuis le paquet ; anciens alias et création de brouillons par protocole worker vérifiés.
- Analyse géométrique et conservation des options d’épaisseur/densité vérifiées par le script de recette existant.
- Les 157 fichiers du projet de contrôle ont les mêmes empreintes avant et après installation.

[Preuves](../../artifacts/pro62-installed-2026-09-25/verification.json), [recette bibliothèque](../../artifacts/pro62-installed-2026-09-25/library.json), journaux `build.log` et `install.log` dans le même dossier. Binaire SHA-256 : `19aab188eb75c4bd40cde8d708e718a43b27b9db793933589ea48a4ea8dad4fb`.

Aucun nouveau calcul mécanique. Aucun parcours graphique natif testé : les capacités d’interaction disponibles ne permettent pas de piloter la fenêtre Tauri. Mac ARM, SSH réel, migrations de schéma et qualification physique restent ouverts. Les avertissements de taille du chunk 3D n’empêchent pas la construction.

Affectation prévue : Sol medium, pour la recette d’un mécanisme d’installation déjà établi. Modèle/effort réels et coût non exposés. Aucune escalade Astra.
