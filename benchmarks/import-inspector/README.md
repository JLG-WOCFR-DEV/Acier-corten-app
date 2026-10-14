# Corpus de l’inspecteur d’import

Version 1, génération déterministe (graine `20261011`) par [benchmark_import_inspector.py](../../scripts/benchmark_import_inspector.py). Le [manifeste](corpus.json) conserve dimensions, réglages, taille et empreinte de chaque PNG : silhouette, arbre, motif dense, bruit, transparence, portrait et triptyque, avec grande dimension de 1 024 ou 2 048 pixels. Ce sont des motifs synthétiques de régression ; ils ne représentent pas toute la diversité des fichiers utilisateurs.

```sh
.venv/bin/python scripts/benchmark_import_inspector.py --quality-only --destination /tmp/acier-quality
.venv/bin/python scripts/benchmark_import_inspector.py --samples 20 --sizes 2048 --destination /tmp/acier-benchmark
```

La qualité compare indépendamment la couverture noire du masque et sa topologie numérique au candidat vectorisé. L’erreur de surface est bornée par une enveloppe d’un pixel sur les bords ; ce test n’affirme pas une conversion sans perte des images. Les matrices uniformes, leurs inverses et les offsets des panneaux sont également contrôlés. Le triptyque vérifie la séparation d’un îlot après suppression des intervalles.

Chaque mesure démarre le vrai worker JSON dans un processus neuf. **Froid** : source importée, aucune géométrie analysée, conversion complète puis aperçu. **Chaud** : géométrie contrôlée déjà enregistrée, réutilisée à contexte exact ; démarrage, lecture et vérification des empreintes restent inclus. Le chronométrage couvre le lancement du processus jusqu’à sa fin observée, avec émission JSON incluse ; la lecture et le décodage côté client sont exclus. Le cache du système n’est pas vidé. Le délai de saisie, le cache JavaScript et la fenêtre native ne sont pas chronométrés.

Le p50/p95 utilise le rang supérieur dans les valeurs triées. La mémoire est le maximum observé de la somme des RSS du worker et de ses descendants, échantillonnée toutes les 10 ms. Cette somme peut compter des pages partagées ; elle ne mesure ni la mémoire privée exacte, ni le renderer JavaScript ou Tauri. Les demandes sont séquentielles. La machine, sa charge, les limites de conteneur et les versions sont enregistrées.

Le protocole exige les mêmes couches et mesures géométriques pour chaque répétition, avec source et fichier projet inchangés. Les chiffres et budgets associés sont propres à la machine et aux versions consignées ; ils ne sont pas une promesse sur tous les postes.

La [baseline du 11 octobre](../../docs/verification/implementation-i307-2026-10-11/README.md) contient 280 demandes et des [alertes locales de non-régression](../../docs/verification/implementation-i307-2026-10-11/local-regression-budgets.json), issues du p95 et du RSS maximum avec une marge d’ingénierie de 25 %. La cible de p95 à froid sous 1,5 s n’est pas atteinte pour arbre, dense et bruit. Les budgets native/JavaScript/GPU et de parcours restent à établir dans Q7.01.
