# PRO-6.2-MESH — Politique de taille explicite, vérification mécanique préparée

25 septembre 2026. Option expérimentale implémentée et vérifiée en géométrie. La comparaison mécanique reste à exécuter ; aucune adoption par défaut.

Mise à jour après exécution : [campagne terminée sur six calculs](PRO6_FIELD_CAMPAIGN_2026-09-25.md), deux études satisfaisantes. Les sections ci-dessous conservent l’état de préparation et les règles fixées avant lancement.

## Contrat

Le cas JSON accepte `mesh.size_source_policy: "background_field"`, uniquement avec `local_size_mm` explicite. Cette politique met à zéro `Mesh.MeshSizeExtendFromBoundary`, `Mesh.MeshSizeFromPoints` et `Mesh.MeshSizeFromCurvature` ; le champ de distance/seuil conserve les tailles globale et locale configurées. Aucun seuil de qualité, limite de ressources, contour ou groupe d’appui ne change. Le processus Gmsh consigne la politique et les valeurs effectives des trois options dans `quality.json`.

Sans option, `legacy` garde le comportement historique. Sa sérialisation omet le nouveau champ afin de conserver les anciens JSON et signatures de variantes. L’option explicite change l’empreinte des entrées et du contexte de variantes, mais pas l’identité physique. Le raffinement des niveaux suivants conserve la politique choisie. Un ancien worker qui ne connaît pas ce champ le refuse avec son contrôle strict, au lieu d’appliquer silencieusement une autre politique.

Le réglage est réservé aux cas JSON/CLI de vérification pour l’instant. Aucun bouton de l’interface ne le propose avant sa comparaison mécanique ; aucun projet existant n’est migré. La dernière installation de test conserve le moteur antérieur.

## Vérifications effectuées

- 76 tests ciblés réussis : mécanique, cas, variantes, copies de saisie et script de campagne ; un test Docker exclu. Cela inclut un vrai maillage en processus séparé avec chaque politique, maintien des trous/groupes, couverture et qualité.
- Après ajout du contrôle d’empreinte du moteur, 5 tests du script de campagne réussis, dont le refus d’un moteur modifié avant calcul et la relecture autorisée d’une ancienne synthèse.
- Les quatre JSON de la campagne initiale restent strictement identiques après chargement/sérialisation avec le nouveau contrat.
- Frondes, taille globale 20 mm et locale 5 mm : **26 560 triangles**, angle minimal **20,6526°**, contrôles géométriques réussis. Le maillage historique à ces tailles produisait 217 556 triangles, au-delà du plafond 200 000. Ce gain ne prouve pas une précision mécanique équivalente.
- Anciennes entrées, manifestes et résultats conservés. Aucun calcul solveur lancé dans cette étape.

[Preuve géométrique et compatibilité](../../artifacts/pro62-field-policy-2026-09-25/compatibility.json). Journaux `tests.log` et `protocol-tests.log` dans le même dossier.

## Protocole prêt, non exécuté

Dossier : `artifacts/pro62-field-policy-2026-09-25/`. Protocole, deux cas, SVG exacts et moteur Python sont empreintés. Le script courant est conservé dans `script-at-preparation.py`. Le lanceur refuse de démarrer si les entrées, les tolérances ou le moteur ont changé.

Deux études séquentielles : plaque pleine et Frondes, mêmes données physiques que la campagne initiale (900 × 1 800 × 3 mm, acier expérimental, pourtour encastré, +10 Pa sur le métal, gravité nulle). Seule la politique de taille change. Trois niveaux, un quatrième éventuel, soit **huit calculs maximum**, chacun limité à 2 CPU, 3 072 Mio, 360 s ; maillage limité à 120 s et 200 000 triangles. Seuils de convergence et d’équilibre inchangés.

Comparer la plaque pleine au troisième niveau convergé historique : déplacement maximal et champ aux mêmes positions, objectif ≤5 %. Pour Frondes, la comparaison aux deux niveaux historiques disponibles reste exploratoire : la référence initiale n’a pas convergé selon le protocole. La nouvelle étude doit satisfaire ses propres trois niveaux. Aucun verdict sur la convergence des contraintes, le pli permanent ou la qualification physique.

Commande de lancement depuis le dépôt :

```sh
.venv/bin/python scripts/run_atelier_verification.py run --out artifacts/pro62-field-policy-2026-09-25
```

Cette commande conserve tout dossier de résultat existant et n’effectue pas de relance implicite. En cas de changement du moteur, préparer une nouvelle campagne distincte ; ne pas réécrire le protocole pour contourner le contrôle.

Affectation prévue : Sol high pour le contrat et l’analyse numérique, synthèse Luna low après conclusions vérifiées. Modèle/effort réels non exposés. Aucune escalade Astra.
