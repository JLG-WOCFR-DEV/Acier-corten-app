# PRO90 — versions réellement utilisées

27 septembre 2026. Partie de PRO-5.3, distribution Linux identifiable.

## Résultat

Le panneau Capacités affiche la version de l’interface, celle du moteur et l’identifiant de son installation. Les chemins réellement utilisés sont consultables dans les détails. Le processus natif fournit son propre chemin et sa version compilée, indépendamment du démarrage de Python. Le moteur fournit son environnement, le module chargé et la version du paquet.

La vérification du moteur réutilise le manifeste et les empreintes de l’installation : paquet Python, composants suivis et interpréteur. Elle contrôle aussi que le module importé appartient effectivement au paquet vérifié. Une installation en préparation, sans manifeste, reste non vérifiée ; un paquet modifié ou incohérent est signalé sans empêcher les autres diagnostics.

L’association interface/moteur n’est annoncée que si le binaire en cours correspond au chemin de l’interface suivi dans le manifeste vérifié et si les versions concordent. Deux versions `0.1.0` ne suffisent pas : des installations différentes déclenchent une alerte. Le sélecteur `current` ne sert pas à déduire l’identité d’un processus déjà lancé. Une panne du worker laisse l’identité de l’interface disponible et les capacités non interrogées restent inconnues.

## Validation conservée

- 27 tests Python ciblés réussis, 1 test d’intégration ignoré : identité, changement de sélecteur, module importé incorrect, métadonnées différentes, fichiers altérés, manifeste absent ou tronqué, diagnostic, versions et distribution.
- 80 tests frontend réussis, dont association incohérente et conservation de l’identité native après panne du worker.
- 5 tests Rust existants réussis ; TypeScript, Vite et binaire Tauri reconstruits.
- Composant réel dans une fixture navigateur, réponses explicitement simulées : installation concordante, installations différentes et moteur arrêté. Détails défilables à 320 px ; largeur de document 305 px, section 257/257 px sans débordement horizontal. Taille de texte corrigée à 13 px dans les données du diagnostic.
- Worker installé interrogé réellement par le protocole NDJSON en mode isolé : diagnostic réussi, installation `release-d9cb19e584754f02`, 85 fichiers worker et reçu de construction vérifiés. Précédente installation conservée : `release-c0e23d6c43164cba` (première construction PRO90, avant ajustement typographique).

Preuves : [dossier de vérification](../verification/pro90-runtime/installation.json). Recette reproductible : `.venv/bin/python docs/verification/pro90-runtime/verify_installed.py /home/legoussejerome/.local/opt/acier-corten`.

## Limites et suite

Les empreintes contrôlent les fichiers sur disque au moment du diagnostic ; ce n’est ni une signature d’éditeur, ni une attestation du contenu en mémoire, ni une qualification mécanique. Aucun solveur lancé et aucun projet modifié. La commande native est compilée ; son invocation depuis la fenêtre Tauri installée et le parcours graphique complet restent à recetter. La fixture navigateur ne les remplace pas. Les anciennes installations sans ce diagnostic restent lisibles mais ne fournissent pas cette identité.

Grok n’a pas exécuté ce lot. Sa reprise PRO87 reste en attente de l’accord demandé pour la transmission ciblée à xAI et les modifications de tests ; les fiches de délégation ont été synchronisées avec ce statut. Aucun effort de modèle ni nombre de tokens non observé n’est revendiqué.
