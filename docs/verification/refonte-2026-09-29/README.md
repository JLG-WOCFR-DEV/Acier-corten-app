# Preuves de l’audit du 29 septembre 2026

Sources : HEAD `4882e8b` avec le diff local R5 de Grok. Voir `source-fingerprints.json` pour les fichiers examinés, `checks.json` pour la portée et les tests. Aucun fichier de production modifié par cet audit.

Captures prises pendant ce bilan via le navigateur intégré, aperçu Vite sur `127.0.0.1:5211`. La prévisualisation navigateur ne réalise pas les opérations natives de fichier/calcul. WebGL 2 indisponible dans ce navigateur : aucune capture ici n’est une preuve nouvelle de rendu 3D natif.

| Fichier | Contexte |
|---|---|
| 01-bibliotheque.png | État initial observé : collection technique, fenêtre 1262 × 551 |
| 02-bibliotheque-complete.png | Collection atelier, capture de page complète ; archive de contexte |
| 03-apercu-motif.png | Ramures, fiche ouverte ; ensuite Échap et retour du focus vérifiés |
| 04-resultats-3d.png | Étude Ramures, état transitoire de chargement ; ne pas interpréter comme blocage |
| 05-repli-sans-webgl.png | Repli après absence de WebGL 2, valeurs consultables et retour 2D |
| 06-atelier-resultats.png | Démonstration de résultats, état transitoire de chargement |
| 07-resultats-2d.png | Dessin du calcul sélectionné, fenêtre basse |
| 08-configuration.png | Configuration mécanique, fenêtre basse ; formulaire sous le dessin |
| 09-configuration-1440.png | Même configuration à 1440 × 900 ; trois colonnes |
| proposition-clair-sombre.png | Image générée : proposition uniquement, pas capture de logiciel fonctionnel |

La maquette utilise le générateur d’images intégré et les captures 03/08 comme références fonctionnelles. Le prompt exact est dans `design-prompt.txt`. L’image est illustrative : la silhouette, le repère et les détails visuels ne remplacent ni les géométries ni les résultats du logiciel. Les chiffres présentés reprennent l’étude de démonstration Ramures ; aucun nouveau calcul n’a été fait.

Commandes de validation : `npm --prefix desktop test` et, depuis `desktop`, `./node_modules/.bin/tsc --noEmit`. Sorties conservées dans `frontend-tests.log` et `typescript.log` (vide en cas de réussite). Pas de nouvelle campagne Python, installation ou exécution solveur. Rapports natifs R1–R4 lus, non rejoués.

Le skill Impeccable demandé n’a pas été trouvé dans les emplacements accessibles ; skills Product Design et Imagegen employés. Le bilan ne revendique aucune certification d’accessibilité.
