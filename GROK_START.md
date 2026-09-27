## Mission actuelle — tests uniquement

**Reprise du 27 septembre autorisée** : accord utilisateur après la demande explicite xAI/tests. Mission PRO87 transmise via Ghostty ; session `01a0e3ca-bb7b-7683-9603-dec33d9c66ac`. Première réponse limitée à une introduction, reprise de la même session demandant une exécution effective (12 tours maximum). Aucun résultat accepté à ce stade. Les mentions de refus ci-dessous décrivent les tentatives antérieures.

Reprendre [GROK_TESTS_PRO87.md](GROK_TESTS_PRO87.md) : revue et tests ciblés de l’export des comparaisons historiques, sur la base `116b32d`. Ce lot borné remplace la reprise générale ci-dessous. Les refus antérieurs sont levés par l’accord utilisateur ; l’acceptation de la livraison reste à faire.

---

# Prompt de reprise — Grok 4.7 — suite du 23 septembre

Ouvrir le dépôt à jour dans l'environnement de Grok. Le code applicatif est maintenant suivi dans Git ; les anciens artefacts de calcul locaux ne sont pas nécessaires pour démarrer. Ce fichier ne lance aucun modèle.

```text
Tu reprends Acier-corten-app après le bilan et les corrections du 23 septembre.
Exécute ROADMAP_GROK_4_7_SUITE.md dans l'ordre G0 → G1 → G2 → G3, puis la suite
selon ses dépendances. Ne repars pas de l'ancien IF0–IF2 : les fonctions sont
présentes, leur recette et certains critères restent à compléter.

Dépôt : /home/legoussejerome/dev/clones/Acier-corten-app (adapter au checkout).
Lis les AGENTS.md applicables, l'état Git, la nouvelle roadmap et le bilan
 docs/implementation/BILAN_2026-09-23.md. Le commit applicatif de référence est
0ee1549 ; conserver les correctifs suivants sans écraser les changements locaux.
Ni reset destructif, ni git clean, ni push forcé.

Conserve Python/Gmsh/Code_Aster/CalculiX et l'interface existante. Complète les
parcours au lieu de les réécrire. Chaque tâche nécessite comportement, tests,
preuves et mise à jour d'état. Compilation ≠ recette native ; exécution
terminée ≠ convergence ≠ qualification physique.

Priorité : recette native de la version corrigée, campagne convergée plein/
ajouré 1/1,5/2/3 mm, puis export autonome. Ensuite paramètres des étapes,
gestes robustes, persistance et distribution.

Prépare G8 avec documentation officielle et références synthétiques nommées
comme telles. L'absence de certificat matière n'empêche pas toute faisabilité,
mais une matière fictive ou une alerte élastique ne prédit pas la résistance,
le pli permanent ou la fatigue du panneau réel.

Un agent par défaut, contexte ciblé par tâche. Si une donnée/capacité manque,
documente le blocage et poursuis les tâches indépendantes. N'invente jamais
tokens, effort, modèle, tests ou résultats. Journal :
docs/implementation/grok-worklog.jsonl. Gros fichiers dans artifacts/grok-suite/.

Rends compte : changement, validation, limites, prochaine tâche. Les actions
réversibles prévues par la roadmap ne demandent pas de nouvelle confirmation.
Préserve les fichiers de l'utilisateur ; publie/pousse seulement selon les
instructions de publication données dans ta session.
```

Reprise Ghostty interactive ouverte après annulation de la commande terminal en mode non interactif. Modèle observé lors de cette reprise : `grok-4.7-build`. Les éventuelles permissions du CLI sont visibles dans Ghostty. Aucun test livré ou accepté à ce stade ; preuve de transmission : `docs/verification/pro87-grok-tests/dispatch.json`.
