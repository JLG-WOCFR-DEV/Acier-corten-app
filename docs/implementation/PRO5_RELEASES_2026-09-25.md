# PRO-5.2 / PRO-5.3 — Installations versionnées et retour explicite

25 septembre 2026. Deux installations Linux réelles, bascule et retour vérifiés. Recette graphique Tauri, migrations entre schémas et plateformes supplémentaires ouvertes.

## Changement

L’ancien installateur pouvait modifier en place l’environnement Python actif. Cette réinstallation directe est maintenant refusée dès qu’un manifeste existe. Le script `scripts/install-pilot.sh` prépare un nouveau dossier permanent `releases/release-…`, installe ses dépendances, vérifie le paquet et l’interface puis active ce dossier par un sélecteur `current`. L’environnement virtuel n’est pas déplacé après création. Le sélecteur est résolu une seule fois par le lanceur : un changement concurrent ne mélange pas deux versions.

Un verrou sérialise installation et activation. Les préparations échouées et anciennes versions restent sur disque ; il n’y a ni nettoyage automatique ni modification des projets. Les anciens préfixes directs restent utilisables à leur emplacement et exigent un nouveau préfixe pour adopter ce système. Une interface graphique active n’est pas remplacée silencieusement par un worker seul si le binaire de remplacement manque.

Chaque version conserve sa version applicative, son identifiant, les empreintes du worker et des ressources, de l’interpréteur Python utilisé, des lanceurs, du binaire, du manifeste d’installation et de l’inventaire des licences. Les versions Python, Cargo et frontend doivent concorder. Les sources Python et le paquet réellement installé sont comparés. La preuve de construction de l’interface reste vérifiée avant et après installation.

`installation-list --prefix …` indique les versions vérifiables et les préparations refusées. `installation-activate --prefix …` revient à la précédente ; `--release IDENTIFIANT` choisit une version explicitement. Une cible altérée est refusée. Une version courante altérée ne bloque pas le retour explicite à une autre version vérifiée.

Le lanceur CLI utilise Python `-I`. Les lanceurs et le worker Tauri retirent `PYTHONPATH` et `PYTHONHOME` hérités ; les variables ne peuvent plus sélectionner par accident un worker du dépôt à la place du paquet installé.

## Validation réelle

- Préfixe : `/tmp/acier-pro52-releases-bdmg56jm/prefix`.
- Premier essai `release-6dc486ba603447e9` refusé avant activation : le contrôle initial n’autorisait pas le lien normal du Python virtuel vers l’interpréteur hôte. Correction ciblée : chemin Python imposé et empreinte des octets de l’interpréteur suivie. Préparation conservée et listée non prête.
- Première version valide : `release-914269b85e9d42a2`. Seconde version valide : `release-ebd06cdbc2284590`, avec lanceurs/worker isolés. Les deux contiennent un binaire graphique attesté et un runtime Python indépendant.
- Bascule vers la seconde, retour à la première, puis réactivation explicite de la seconde. Le diagnostic résout bien le Python de chaque version sélectionnée.
- Projet restauré dans `prefix/projects/restored-proof` : 157 fichiers inchangés après les deux bascules.
- Environnement de test contenant un faux paquet `oxypanel`, `PYTHONPATH` pointant dessus et un `PYTHONHOME` inexistant : le nouveau lanceur exécute le worker attendu.
- 70 fichiers du worker et de ses ressources vérifiés. Catalogue installé : 27 entrées ouvertes et relues ; alias historiques et protocole de brouillon vérifiés. Triptyque à 1,5 mm / 8 000 kg/m³ : masse calculée 13,11672755530644 kg concordante avec la galerie.
- 35 tests Python réussis, 1 ancien test d’installation directe facultatif ignoré ; 5 tests Rust réussis. Construction complète frontend et binaire avec `custom-protocol` réussie. Aucun nouveau calcul solveur.
- Preuves : `artifacts/pro52-releases-2026-09-25/`.

## Portée et limites

Les deux constructions testées annoncent 0.1.0 ; leurs contenus et identifiants sont différents. Cet essai prouve le retour entre ces constructions, pas une migration entre futurs schémas de projet. Un projet plus récent doit rester une copie sauvegardée et être ouvert par une version compatible ; l’activation ne le réécrit pas.

Le préfixe contient maintenant une interface reconstruite et son worker cohérent, mais aucun parcours graphique natif n’est attesté. Linux x86 observé ; Mac ARM, SSH réel, signature de distribution et certification mécanique non validés. Les versions des dépendances/licences sont inventoriées ; les empreintes locales ne constituent pas une signature de l’éditeur ni un audit complet de tous les fichiers des bibliothèques tierces. Une modification de l’interpréteur hôte invalide sa preuve et exige une installation compatible fraîche. Les versions s’accumulent jusqu’à une gestion explicite ultérieure de leur espace disque.

## IA

Sol high prévu pour l’installation, l’intégrité et le retour de version. Aucune escalade Astra demandée. Modèle/effort réels, tokens et durée inconnus, sans attribution ni économie chiffrée inventée.
