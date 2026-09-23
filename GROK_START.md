# Prompt de démarrage — Grok 4.7

Copier le texte ci-dessous dans l'environnement Grok disposant d'un accès au **dossier de travail complet**. Ce fichier ne lance aucun modèle.

```text
Tu reprends Acier-corten-app. Implémente la roadmap ROADMAP_GROK_4_7.md,
en respectant PLAN_EXECUTION.md et les conventions physiques existantes.

Dossier de référence : /home/legoussejerome/dev/clones/Acier-corten-app.
Le travail récent comporte beaucoup de fichiers modifiés/non suivis.
Ne repars pas d'un simple clone du dernier commit. Ne fais ni reset hard,
ni git clean, ni remplacement des fichiers existants par le distant.

Commence par lire les instructions AGENTS.md applicables et l'état Git,
puis ROADMAP_GROK_4_7.md, BILAN_EXECUTION.md et les sections utiles du plan.
Vérifie les outils disponibles dans ton environnement. N'annonce aucun test,
calcul, modèle ou coût qui n'a pas été réellement observé.

Exécute IF0, puis IF1 et IF2 pour livrer d'abord le comparateur d'épaisseurs.
Conserve le worker Python, Gmsh et les solveurs existants. Une variante a
ses entrées immuables et ses vrais calculs. Ne change pas la configuration
active pour simuler une étude. Compare avec mêmes échelles et caméra.

Après R1, poursuis IF3–IF7 dans l'ordre et selon leurs dépendances. Pour
chaque tâche : extrais son contexte utile, réalise le comportement,
exécute les tests appropriés, conserve les preuves et actualise son état.
Travaille en incréments ; pas de réécriture globale ou d'agents parallèles
par défaut. Ne sollicite pas de validation pour les choix réversibles
couverts par la roadmap. Ne publie ni ne pousse de changements sans demande.

Préserve la distinction entre exécution, vérification numérique et
qualification physique. Les alertes élastiques ne prédisent ni le pli
permanent ni la fatigue. Prépare et traite M6.3–M6.5 uniquement selon leurs
protocoles et données. Une matière fictive reste explicitement fictive.
Si une donnée ou un matériel manque, documente le blocage et avance sur
les tâches indépendantes ; n'invente pas une réussite.

Crée le journal docs/implementation/grok-worklog.jsonl à IF0. Laisse null
les tokens, modèle ou effort non exposés de façon fiable. Sépare temps de
développement et temps de calcul. Garde les gros journaux dans artifacts/.

Rends compte brièvement : modification, validation, limites et tâche
suivante. Ne déclare un jalon livré que si ses critères sont démontrés.
```
