# PRO108 — vérification globale et séparation des campagnes CI

Le 27 septembre 2026, passage global après PRO107 : **671 tests Python réussis, 1 ignoré, 12 exclus**, en 42,71 s. Commande : `.venv/bin/python -m pytest -q -m 'not docker and not campaign'`. Les tests Gmsh font partie de ce passage ; aucune nouvelle campagne solveur. [Journal complet](../verification/pro108-integration/python-tests.log).

Les 87 tests frontend et la construction de PRO106 restent la dernière vérification de l’interface, inchangée depuis. Version applicative installée inchangée : `release-d159e7583b1f481e`.

## CI automatique et campagnes manuelles

La CI ordinaire lançait encore la construction Docker et les trois calculs de bande CalculiX à chaque push, malgré le découpage prévu par M0.4. Ces étapes sont déplacées dans le workflow manuel **Docker and CalculiX integration**. Matrice Linux x86/ARM, limites de 15 minutes, commandes CalculiX, démonstration Docker, isolation réseau de ses tests et conservation des artefacts sont maintenues.

**Linux x86 and ARM** garde les tests Python/Gmsh, la démonstration géométrique, la bibliothèque installée et le frontend. Les tests Docker et campagnes sont explicitement exclus de son pytest. Les deux workflows mécaniques manuels préexistants restent inchangés. Aucun solveur n’est lancé par le workflow automatique.

Validation locale de configuration : YAML lu avec PyYAML 6.0.3, **23 blocs shell vérifiés avec `bash -n`**, étapes déplacées comparées à la version précédente, matrice et permissions conservées. [Vérification reproductible](../verification/pro108-integration/verify_workflows.py), [résultat](../verification/pro108-integration/workflows.json). Ce contrôle ne remplace pas l’exécution par GitHub Actions.

## État externe constaté avant push

Le dernier workflow distant consulté, [36139447807](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/36139447807), n’a démarré aucun des trois jobs : GitHub signale des paiements échoués ou un plafond de dépenses. Cette annotation décrit cette exécution ; une nouvelle exécution doit établir la disponibilité actuelle après le changement de workflow. Aucun réglage de facturation n’a été modifié.

Grok PRO87 : processus Ghostty toujours vivant lors du contrôle, dernier appel d’écriture `search_replace` encore sans résultat dans le journal. L’éventuelle permission dans Ghostty reste à vérifier côté utilisateur ; aucune nouvelle livraison complète revendiquée.
