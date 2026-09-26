# Lot confié à Grok — PRO81 : tests du diagnostic de démarrage

**Statut : tests livrés par Grok, recette navigateur terminée par Codex le 26 septembre, Linux installé ; recette graphique native en attente.** Demande utilisateur : déléguer une partie des tests à Grok pour économiser les tokens. Bilan : `docs/implementation/PRO81_GROK_TESTS.md`.

## Prompt à copier

```text
Tu prends uniquement le lot de tests PRO81 dans Acier-corten-app.
Branche à récupérer : codex/professional-workbench.
Lis les AGENTS.md applicables et git status, puis ce fichier. Ne charge pas
les anciennes roadmaps complètes et ne lance pas les campagnes mécaniques.

Objectif : vérifier le diagnostic accessible dès l’accueil, ses réponses
partielles, son chargement et l’échec après un succès. L’implémentation existe ;
ne la réécris pas. Les tests déjà présents doivent être conservés.

Fichiers à lire :
- desktop/src/machineCapabilities.ts
- desktop/src/MachineCapabilities.tsx
- desktop/tests/machineCapabilities.test.mjs
- desktop/tests/machineCapabilities.fixture.html et .tsx
- desktop/src/main.tsx : seulement createDiagnosticRefresh,
  refreshCapabilities, machine-capabilities et machine-diagnostic.

Fichiers que tu peux modifier :
- desktop/tests/machineCapabilities.test.mjs
- desktop/tests/machineCapabilities.fixture.html et .tsx
- docs/verification/pro81-grok-tests/ (preuves)
- docs/implementation/PRO81_GROK_TESTS.md (bilan)
Signale toute correction nécessaire dans src/ avec un cas reproduisant le
problème ; laisse l’intégration applicative au responsable de la tâche.
Pas de nouvelle dépendance de test sans nécessité démontrée.

Recette à effectuer :
1. Application, sans projet : le bouton « Capacités » est accessible dès
   l’accueil et dans la palette « Outils & commandes » ; ouvrir/fermer ne crée
   aucun projet, ne lance aucun calcul et ne perd aucun réglage.
2. Dans le navigateur normal : aucun Docker/Gmsh local n’est déclaré absent
   sans diagnostic ; la limitation navigateur est expliquée.
3. Fixture du composant réel, worker simulé : déclencher l’actualisation,
   constater le chargement et le bouton désactivé, terminer par un succès.
4. Depuis ce succès, relancer : les anciennes disponibilités disparaissent
   immédiatement. Terminer par l’échec : elles ne reviennent pas. Réessayer.
5. Réponse partielle : seul Gmsh vérifié est disponible ; les autres outils
   restent non vérifiés, jamais faussement indisponibles.
6. Réponse ARM/image absente : Code_Aster indique Linux x86 nécessaire,
   CalculiX indique image indisponible ; causes et actions restent distinctes.
7. Vérifier les appels simultanés, les exceptions et les réponses invalides
   avec des tests déterministes. Ne duplique pas les assertions déjà couvertes
   sans apporter un risque supplémentaire. Ne teste pas la vitesse de machine.
8. Parcours clavier : activation du bouton, état aria-expanded, contrôle du
   panneau par aria-controls, accès aux détails et focus conservé.

Commandes :
- npm --prefix desktop test
- npm --prefix desktop run build
- Pour la fixture : npm --prefix desktop run dev -- --port PORT_LIBRE
  puis /tests/machineCapabilities.fixture.html sur ce serveur local.

Livrable : tests utiles, captures réelles de la recette, commandes exécutées,
résultats et limites. Le worker de la fixture est simulé : ne prétends pas
avoir recetté Tauri, Mac ARM, Docker ou les solveurs réels. Ne modifie aucun
projet utilisateur ; aucun nouveau calcul ni installation native nécessaire.

Budget de travail : une passe ciblée et une correction de tests si nécessaire.
Commence avec le réglage économique disponible dans ton environnement ; ne
prétends pas qu’un niveau d’effort OpenAI est un réglage Grok. Note modèle et
réglages réels seulement s’ils sont accessibles. Pas d’Astra ni d’agents
supplémentaires. Si une capacité manque, livre les tests possibles et le
blocage exact ; n’invente aucune capture ni réussite.

Retour attendu, concis : fichiers modifiés, tests exécutés, défauts reproduits,
preuves, limites. Un patch ou commit est suffisant ; pas de push forcé.
```

## Point de départ connu

Avant transmission : **77 tests frontend réussis**, compilation TypeScript/Vite réussie. Les deux nouveaux tests couvrent le regroupement des requêtes simultanées et la suppression d’un ancien diagnostic lors d’un échec. La fixture et le nouveau point d’entrée de l’accueil ne sont **pas encore recettés visuellement**. L’installation locale reste celle de PRO80 ; ne la confondre ni avec le code en attente de recette ni avec une livraison PRO81 terminée.

La coordination `createDiagnosticRefresh` est partagée entre l’application et la fixture. La fixture permet de terminer explicitement une réponse afin d’observer l’état intermédiaire sans délais arbitraires. Grok a finalement été lancé via le CLI local après autorisation explicite de transmission du code nécessaire à xAI.
