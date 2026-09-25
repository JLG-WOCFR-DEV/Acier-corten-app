# Affectation IA et effort — roadmap professionnelle

Date : 25 septembre 2026. Statut : **plan d’exécution, fonctions non implémentées par ce document**.

Objectif : exécuter les 38 tâches de la [roadmap professionnelle](ROADMAP_PRO_2026-09-25.md) en limitant le coût des tâches acceptées, reprises comprises. Astra intervient uniquement lorsqu’un problème justifie sa capacité supplémentaire.

## 1. Réglages retenus

| Code | Modèle exact | Effort initial | Usage dans ce projet |
|---|---|---|---|
| LL | `gpt-6-luna` | `low` | Texte, inventaire, catalogage, modification très localisée selon un contrat déjà fixé |
| LM | `gpt-6-luna` | `medium` | Composants simples, styles, branchements et états déjà spécifiés |
| SM | `gpt-6-sol` | `medium` | **Réglage de travail par défaut** : développement, intégration, recette et coordination d’une tâche |
| SH | `gpt-6-sol` | `high` | Géométrie, conventions mécaniques, cohérence des résultats, récupération de données et problèmes de plateforme complexes |
| SX | `gpt-6-sol` | `xhigh` | Escalade ponctuelle d’un problème local dont les hypothèses et le cas réduit sont déjà établis |
| AH | `gpt-6-astra` | `high` | Diagnostic transversal ou divergence scientifique persistante ; mission bornée avec question précise |
| AX | `gpt-6-astra` | `xhigh` | Dernier recours après un diagnostic AH ayant réduit le problème mais laissé une question difficile identifiable |

LL/LM sont des choix ciblés à calibrer, pas une affirmation que Luna à faible effort convient à tout développement. Les réglages sont compatibles avec le catalogue de modèles exposé dans cette session ; vérifier leur disponibilité dans l’environnement qui exécutera les tâches.

La documentation officielle positionne Luna sur le travail circonscrit, Sol sur le développement courant et complexe, et Astra sur les problèmes les plus exigeants. Elle recommande de comparer les résultats et de conserver le réglage le plus léger satisfaisant le besoin. Les affectations précises ci-dessous sont nos choix de planification. [Sélection de modèle](https://learn.chatgpt.com/docs/model-selection), [modèles et efforts](https://learn.chatgpt.com/docs/models).

Pas de `max` ou `ultra` dans le plan courant. Pas de revue Astra systématique en fin de tâche ou de lot. Un seul agent actif par défaut ; cette roadmap n’autorise pas à lancer automatiquement des agents parallèles.

Répartition des **38 démarrages** : 2 LL, 6 LM, 15 SM, 15 SH, **0 Astra**. Ce comptage ne prédit pas la part des tokens : la durée, les sous-étapes et les reprises diffèrent selon les tâches.

Ce plan ne prétend pas modifier le modèle de la conversation en cours. Aucun routage automatique, abonnement, exécuteur ou configuration globale n’est installé. L’environnement d’exécution doit sélectionner le modèle et l’effort prévus ; enregistrer séparément les valeurs réellement utilisées. Si le réglage n’est pas modifiable, le signaler plutôt que déclarer un changement fictif.

L’ancienne reprise Grok reste une référence historique. Cette affectation concerne Luna/Sol/Astra ; ne pas inventer une correspondance entre leurs efforts et les réglages de Grok 4.7. Les critères métier restent réutilisables dans un autre environnement.

## 2. Lecture de la matrice

Chaque ligne garde les critères d’acceptation et les dépendances de la roadmap. « Revue » désigne une vérification ciblée déclenchée par le risque nommé, pas la répétition de toute l’implémentation. Elle peut être un passage séquentiel, sans second agent. Les tests et la recette restent obligatoires au niveau approprié.

Codes d’escalade :

- **E1** : travail circonscrit ; une correction ciblée au même réglage, puis SM si deux tentatives n’améliorent pas le résultat. Une incertitude physique passe directement à SH.
- **E2** : intégration courante ; une correction ciblée, puis SH après deux tentatives sans progrès ou découverte d’un risque d’intégrité des données.
- **E3** : tâche sensible ; réduire le cas avant de dépenser davantage. SX pour une difficulté locale bien bornée, AH uniquement selon les conditions de la section 4. Ni SX ni AH ne sont des étapes obligatoires si SH réussit.

### PRO-0 — Bibliothèque et ouverture immédiate

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-0.1 Contrat catalogue | SM | Définir schéma versionné, identifiants, ressources et validation commune Python/TypeScript | Revoir les collisions, sources absentes et valeurs non finies ; E2 |
| PRO-0.2 Ressources embarquées | SM | Installer les ressources avec le worker et remplacer la résolution dépendante du dépôt | Recette hors checkout, catalogue complet ; E2 |
| PRO-0.3 Brouillons/projets | SH | Écriture atomique, identifiants uniques, stockage par OS, données existantes et récupération | Revue des interruptions, doubles clics et collisions ; E3 |
| PRO-0.4 Galerie miniature | SM | Construire le parcours visuel et les filtres ; appliquer le contrat catalogue | LM pour les finitions après stabilisation ; recette visuelle/clavier ; E2 |
| PRO-0.5 Ouverture en un clic | SM | Relier sélection, création de copie et atelier ; protéger l’état en cours | SH uniquement si conflit de sauvegarde/récupération non couvert par PRO-0.3 ; E2 |
| PRO-0.6 Import/tests séparés | LL | Déplacer les fixtures techniques et clarifier les actions selon les catégories définies | Tests du classement et du branchement ; toute refonte d’état sort du périmètre LL ; E1 |
| PRO-0.7 Démonstration navigateur | LM | Consultation de galerie et aperçus sans dépendance aux dialogues natifs | SM si le mode lecture seule exige un nouveau contrat de données ; E1 |

### PRO-1 — Interface et lisibilité

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-1.1 Direction visuelle | SM | Traduire l’audit en structure et composants ; préciser l’écart avec les schémas proposés | Impeccable ciblé, captures ; pas d’Astra pour décider d’une couleur ; E2 |
| PRO-1.2 Tokens | LM | Appliquer palette, type, espacements et états une fois le contrat visuel fixé | Mesures de contraste et lisibilité ; E1 |
| PRO-1.3 Navigation | LM | Regrouper les outils et supprimer les actions redondantes selon la structure retenue | Parcours clavier et destinations ; E1 |
| PRO-1.4 Panneau visible | SM | Recomposer viewport et inspecteurs pour les fenêtres desktop cibles | Captures à dimensions fixes, contrôles de débordement ; E2 |
| PRO-1.5 Paramètres contextuels | LM | Afficher les contrôles selon format, mode et état déjà définis | Vérifier SVG/raster/résultats et absence de modification cachée ; E1 |
| PRO-1.6 Accessibilité | SM | Focus, dialogues, clavier, redimensionnement, zoom et erreurs | Une recette groupée et correction ; E2 |

### PRO-2 — Douze motifs décoratifs

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-2.1 Brief des familles | LL | Inventorier les douze modèles, les différences et la provenance à partir du brief existant | SM seulement pour arbitrer une incohérence visuelle ou un besoin insuffisamment défini ; E1 |
| PRO-2.2 Sources canoniques | SH | Fixer topologie, bordures, paramètres et contraintes des générateurs | Production répétitive LM une fois une famille éprouvée ; SH pour chaque nouveau problème de topologie ; E3 |
| PRO-2.3 Images/géométrie | SM | Générer les vignettes depuis les sources, relier versions et empreintes | Test d’une source modifiée et d’une miniature périmée ; E2 |
| PRO-2.4 Corpus géométrique | SH | Choisir cas positifs/négatifs et interpréter continuité, proximités et DXF relu | Campagne scriptée, synthèse LL des données ; pas de nouvelle inférence mécanique par LL ; E3 |
| PRO-2.5 Propriétés affichées | SM | Réutiliser les métriques du worker, unités et statuts ; provenance explicite | SH si une nouvelle formule de masse/ouverture est introduite ; E2 |

### PRO-3 — Résultats et 3D

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-3.1 Résumé mécanique | SM | Associer valeurs, unités, révision et états déjà définis | Tests de résultat absent/périmé ; E2 |
| PRO-3.2 Appuis et charges | SH | Valider repères, signes, groupes et résultantes avant leur affichage | SM pour le dessin des flèches après contrat ; charge inversée et gravité distincte ; E3 |
| PRO-3.3 Déformée/couleurs | SH | Contrat déplacement ×1/amplifié, interpolation, échelles et provenance des sondes | SM pour les contrôles d’interface après validation ; E3 |
| PRO-3.4 Verdict numérique | SH | Vérifier les relations entre exécution, convergence, hypothèses et qualification | LL pour appliquer une formulation validée, SM pour les composants ; E3 |
| PRO-3.5 Comparateur | SH | Définir compatibilité des cas, normalisation et invalidation | SM pour tables et filtres ; cas incompatibles refusés ; E3 |

### PRO-4 — Projets et atelier

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-4.1 Autosauvegarde | SH | Séparer brouillon, révision calculée et résultat ; interruptions et récupération | Tests de panne, réouverture et configuration modifiée ; E3 |
| PRO-4.2 Variantes | SM | Nommage, duplication, provenance et historique selon le contrat de projet | SH en cas de conflit d’intégrité non résolu ; E2 |
| PRO-4.3 Erreurs actionnables | LM | Traduire les erreurs structurées et ajouter les actions prévues | Nouveau mécanisme de reprise à confier à SM, annulation risquée à SH ; E1 |
| PRO-4.4 Export autonome | SM | Assembler les sorties existantes, manifeste et fichiers d’une même révision | SH si modification du contrat de provenance/intégrité ; recette après déplacement du paquet ; E2 |
| PRO-4.5 Profil atelier | SM | Schéma versionné et interface de données confirmées/provisoires | Ingénieur/atelier pour les règles métier ; LL pour transcrire les données confirmées ; E2 |

### PRO-5 — Installation et plateformes

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-5.1 Paquet Linux | SM | Recette du paquet et correction d’intégration depuis installation isolée | SH si panne native/worker traverse plusieurs couches ; E2 |
| PRO-5.2 Mises à jour | SH | Compatibilité de format, migration non destructive et retour arrière | Épreuve sur copies de projets et sauvegardes restaurées ; E3 |
| PRO-5.3 Distribution identifiable | LM | Versions, inventaire, notices et branchement d’un mécanisme de distribution existant | SM pour une nouvelle chaîne de signature/distribution ; accès manquant ≠ besoin d’Astra ; E1 |
| PRO-5.4 Mac ARM | SH | Diagnostiquer les différences de plateforme et valider les frontières de processus | SM pour exécuter une recette désormais stable ; absence de matériel = non testé ; E3 |
| PRO-5.5 SSH réel | SH | Identité de cible, reprise, paquets de résultats et interruptions | SM pour le parcours nominal stabilisé ; absence d’hôte = blocage externe ; E3 |

### PRO-6 — Vérification mécanique

| Tâche | Démarrage | Périmètre de ce niveau | Revue ciblée / escalade |
|---|---|---|---|
| PRO-6.1 Références | SH | Réduire et expliquer les cas non convergés ; fixer le protocole | AH seulement si divergence persistante et dossier complet ; E3 |
| PRO-6.2 Nouveau corpus | SH | Choisir cas représentatifs et lire les preuves de convergence/équilibre | Exécution par script, extraction LL selon schéma ; SH garde la conclusion scientifique ; E3 |
| PRO-6.3 Panneau non linéaire | SH | Choisir formulation, référence et protocole charge/décharge | Revue humaine du domaine ; AH si incompatibilité scientifique transversale non résolue ; E3 |
| PRO-6.4 Résidu permanent | SH | Adapter solveur et extraction aux phases réellement calculées | SM pour affichage une fois le contrat éprouvé ; AH si résidu diverge de la référence sans cause localisée ; E3 |
| PRO-6.5 Qualification métier | SM | Rassembler sources, inconnues, moyens d’essai et traçabilité | SH pour méthode et interprétation numérique ; ingénieur/atelier pour qualification ; pas d’Astra pour inventer les données absentes ; E2 |

## 3. Découper les tâches mixtes sans dépenser au niveau fort partout

Les sous-étapes suivantes précisent la répartition du travail ; elles ne créent pas de nouveaux engagements de fonctionnalités.

| Parent | Contrat / décision | Réalisation bornée | Vérification de sortie |
|---|---|---|---|
| PRO-0.4 Galerie | SM : route, états et interactions | LM : cartes, filtres et libellés une fois spécifiés | SM : exemple → copie → atelier ; revue visuelle |
| PRO-2.2 Motifs | SH : générateur d’une famille et invariants géométriques | LM : variantes de cette famille, catalogue et miniatures | SH : topologie ; script pour les douze contrôles |
| PRO-3.2 Charges | SH : signe, repère et données | SM : glyphes, légende et sélection | SH : comparaison aux entrées du cas |
| PRO-3.3 3D | SH : unité, échelle et déformation | SM : commandes et présentation | SH : sondes et provenance ; captures automatisables |
| PRO-3.4 Statuts | SH : table des états et conclusions permises | LL : texte validé ; SM : branchement d’interface | SH : cas terminé/non convergé/hors hypothèses |
| PRO-4.1 Sauvegarde | SH : états, atomicité et invalidation | SM : branchement de l’autosauvegarde selon contrat | Tests de panne ; SH seulement pour écarts d’intégrité |
| PRO-6.2 Campagne | SH : protocole et tolérances | Scripts : calculs ; LL : tableau des valeurs extraites | SH : interprétation et limites |
| PRO-6.4 Résidu | SH : calcul et extraction | SM : affichage des phases validées | SH : référence et résidu après décharge |

Ne pas changer de modèle pour chaque petite opération : terminer un sous-ensemble cohérent et transmettre un résumé court. Le coût du transfert de contexte fait partie de la mesure. Les niveaux forts conçoivent ou diagnostiquent ; ils ne restent pas mobilisés à attendre les solveurs ou à reformater les rapports.

## 4. Quand Astra est réellement justifié

**Aucune tâche ne démarre sur Astra dans cette version du plan.** L’escalade AH exige une décision motivée conservée dans le journal et l’un des cas suivants :

1. Un cas mécanique réduit diverge toujours entre référence et solveur, ou entre solveurs compatibles, après vérification par SH des unités, signes, appuis, chargements, complétude des sorties et convergence.
2. Un défaut d’intégrité implique plusieurs couches — état React, pont Tauri, worker, système de fichiers — et deux tentatives SH fondées sur des hypothèses distinctes n’ont pas progressé.
3. Deux architectures incompatibles ont un effet démontré sur la récupération ou la fiabilité numérique ; une décision transversale reste impossible avec les preuves disponibles.

Un bug ponctuel, un rendu jugé laid, une erreur de syntaxe ou une absence de Docker ne justifient pas Astra. L’absence de certificat matière, de Mac ARM ou d’hôte SSH appelle une donnée ou un moyen d’essai, pas un modèle plus fort.

### Dossier d’escalade

Avant AH, préparer avec le modèle courant :

- une question unique et le résultat attendu ;
- le cas réduit et la commande reproductible ;
- le résultat observé, la référence attendue et les tolérances ;
- les fichiers/symboles concernés et les versions ;
- les hypothèses essayées, les tests qui les éliminent et les inconnues restantes.

Mission AH : rendre un diagnostic ou une décision testable avec une correction bornée. Revenir à SM/SH dès que la cause est localisée. AX n’est admissible que si AH a produit de nouvelles preuves sans résoudre une difficulté précise ; aucune répétition du même prompt à effort supérieur. Une incertitude physique ou une qualification conserve sa revue humaine, quel que soit le modèle.

## 5. Prochaine séquence, révisée après la campagne réelle

La première séquence ci-dessous reste l’historique du démarrage. L’état courant est dans la roadmap et le [bilan de campagne](../implementation/PRO6_ATELIER_PROGRESS_2026-09-25.md). La campagne initiale est terminée : plaque pleine satisfaisante selon le protocole, trois motifs ajourés insuffisamment vérifiés. Les causes observées sont localisées ; **elles ne justifient pas une escalade Astra à ce stade**.

| Ordre / ID | Travail borné | Modèle / effort initial | Acceptation et limites de coût |
|---|---|---|---|
| 1 — PRO-6.2-DIAG | Exposer les causes Gmsh et Aster déjà présentes dans les journaux, avec code et lien vers la preuve | Sol `medium` | Ressources dépassées, qualité refusée, précision du solveur et erreur inconnue distinguées ; tests sur extraits conservés ; aucun nouveau calcul |
| 2 — PRO-6.2-MESH | Définir une politique explicite de champ de taille ; comparer plaque pleine et Frondes dans un protocole distinct | Sol `high` | Entrées, options et scripts empreintés ; mêmes charges, limites et tolérances ; trois niveaux, quatrième seulement si nécessaire, au plus huit calculs séquentiels ; aucune adoption sur le seul nombre de triangles |
| 3 — PRO-6.2-FENTES | Réduire le cas `FACTOR_57` et isoler l’effet du maillage sur la précision du système linéaire | Sol `high` | Cas reproductible et cause étayée ; conserver `RESI_RELA=1e-6` ; fixer une borne de calcul avant une nouvelle exécution ; SX/AH seulement selon le dossier d’escalade |
| 4 — PRO-6.2-RAMURES | Localiser les triangles sous 1° et leurs contours, puis proposer une correction distincte du dessin | Sol `high` | Coordonnées et aperçu du défaut ; original conservé ; deux stratégies déjà essayées ne sont pas rejouées sans nouvelle hypothèse ; maillage acceptable ≠ convergence mécanique |
| 4a — PRO-6.2-ASTER-REFINEMENT | Intégrer le raffinement MUMPS renforcé comme option explicite, après diagnostic positif sur le niveau Ramures refusé | Sol `high` | Sérialisation historique et empreinte physique préservées ; empreinte d’exécution différente ; pas de relaxation de tolérance ni de reprise automatique ; contrat et jeux de commandes testés |
| 4b — PRO-6.2-RAMURES-CONVERGENCE | Étudier la variante simplifiée à 0,05 mm, géométrie distincte, sur trois niveaux puis un quatrième au maximum | Sol `high` | Protocole figé, empreintes et ressources conservées ; forces, moments, champs comparés ; ne pas qualifier l’original ni les contraintes sur la seule convergence du déplacement |
| 5 — PRO-6.2-BILAN | Mettre en forme les résultats vérifiés et les limites, sans nouvelle conclusion scientifique | Luna `low` | Valeurs extraites par script, unités et liens vérifiés ; conserver les refus et les résultats partiels comme tels |
| 6 — PRO-1.6 / PRO-5.1-RECETTE | Essayer le parcours natif installé : motif → paramètres → calcul → sauvegarde → réouverture | Sol `medium` | Captures et actions natives réellement exécutées ; absence de moyen d’interaction = recette restante, aucune assimilation au navigateur |
| 7 — PRO-6.3-PROTOCOLE | [Benchmark charge/décharge](../implementation/PRO71_BENDING_2026-09-25.md), puis [D1/D2 : écart de référence et champs transversaux](../implementation/PRO72_BENDING_DIAGNOSTICS_2026-09-25.md). Compléter les bilans de section avant la référence de plaque D3 et la 3D D4 | Sol `high` ; extraction et 3D Sol `medium` selon les fiches | Le cas large reste refusé ; ne pas le remplacer par le cas étroit favorable. Référence de plaque compatible et grandes rotations à traiter avant extrapolation aux panneaux ; revue humaine du domaine |

Ces affectations sont des réglages à sélectionner dans l’exécuteur, pas la déclaration d’un changement du modèle de cette conversation. Ne pas déléguer ni paralléliser automatiquement. Une synthèse Luna peut reprendre des conclusions déjà vérifiées par SH ; elle ne décide pas seule de la convergence, de la plasticité ou de la qualification.

### Séquence initiale conservée pour traçabilité

| Ordre | Livrable | Réglage | Preuve de fin |
|---|---|---|---|
| 1 | PRO-0.1 : catalogue commun | SM | Cas valides/incomplets/refusés et contrat stable |
| 2 | PRO-0.2 : exemples installables | SM | Chaque exemple trouvé et ouvert hors dépôt |
| 3 | PRO-0.3 : copie locale récupérable | SH | Collision et interruption sans perte de projet |
| 4 | PRO-1.1 : structure bibliothèque/atelier | SM | Direction concrète fondée sur l’audit, contraintes conservées |
| 5 | PRO-0.4 puis PRO-0.5 : galerie et clic | SM, finitions LM | Exemple visible puis copie modifiable sans dialogue de fichier/dossier |
| 6 | PRO-0.6 : import et tests distincts | LL | Aucun test négatif dans la collection normale |
| 7 | PRO-0.7 : consultation navigateur | LM | Aperçus utilisables et limites des actions explicites |
| 8 | Porte L1 et correctifs nécessaires | SM | Recette native et installation hors checkout |

Ensuite PRO-1.2–1.6, puis PRO-2/PRO-3 suivant leurs dépendances. PRO-5.1 apporte la recette de distribution complète. Les tâches Mac/SSH et de qualification ne bloquent pas la bibliothèque.

La calibration initiale couvre PRO-0.1, PRO-0.2, PRO-0.3, PRO-0.4 et PRO-0.6 : contrats, packaging, données sensibles, interface et petit changement. Elle permet de vérifier que les réglages légers économisent réellement après reprises. Une tâche coûteuse n’est pas rejouée uniquement pour comparer les modèles.

## 6. Discipline de coût et journal

- Charger l’identifiant, ses critères et les fichiers utiles ; chercher les symboles avant de charger des fichiers entiers.
- Conserver les journaux complets dans les artefacts ; transmettre le diagnostic et les quelques lignes déterminantes.
- Scripts pour métriques, contrôles du catalogue et agrégation ; aucune boucle manuelle d’appels IA par motif ou résultat.
- Tester les comportements modifiés. Pas de nouvelle campagne solveur pour une modification de texte ou de disposition.
- Revue ciblée sur le risque ; pas de revue générale Astra après chaque commit.
- Une tentative signifie une hypothèse/correction suivie d’une vérification. Ne pas compter chaque appel outil comme une tentative.
- Tokens, crédits/coût et durée sont des mesures distinctes. Un modèle plus économique par token ne garantit pas moins de tokens ; un effort réduit peut augmenter les reprises. Comparer le coût total par tâche acceptée.
- Valeurs inconnues à `null`. Pas de pourcentage d’économie ni de budget global annoncé sans observations.
- Conserver temps de développement et temps de calcul séparés ; inclure les revues et reprises dans le bilan.

Exemple de journal à remplir **après exécution**, pas de mesure inventée :

```json
{
  "task_id": "PRO-0.1",
  "phase": "implementation",
  "planned_model": "gpt-6-sol",
  "planned_effort": "medium",
  "actual_model": null,
  "actual_effort": null,
  "status": "planned",
  "attempts": 0,
  "escalation_reason": null,
  "development_seconds": null,
  "compute_seconds": null,
  "input_tokens": null,
  "cached_input_tokens": null,
  "output_tokens": null,
  "reasoning_tokens": null,
  "cost_or_credits": null,
  "commands": [],
  "evidence": [],
  "acceptance": null
}
```

Les catégories de tokens peuvent se recouvrir selon le fournisseur : ne pas additionner les tokens de raisonnement aux tokens de sortie si ceux-ci les incluent déjà. Conserver la source et les définitions des métriques lors du bilan.

## 7. Consigne de reprise courte

État après diagnostic Ramures : deux essais d’appuis terminés et refusés, documentés dans `PRO6_RAMURES_SUPPORT_DIAGNOSTICS_2026-09-25.md`. Ne pas les relancer. Sol `medium` pour la stabilisation/distribution et la recette des parcours ; Sol `high` seulement pour préparer un cas réduit ou une comparaison indépendante avant toute nouvelle campagne. Aucun passage à Astra ni nouveau calcul justifié par la seule proximité au seuil de précision.

```text
Exécute [ID] dans Acier-corten-app avec [modèle exact] / [effort].
Lis les instructions locales applicables, l’état Git, la ligne [ID] de
ROADMAP_PRO_2026-09-25.md et l’affectation correspondante de PLAN_IA_EFFORT_2026-09-25.md.
Préserve les modifications locales. Charge seulement les fichiers utiles.
Réalise le comportement, vérifie les critères, conserve les preuves et mets à jour l’état.
Ne lance pas de solveur pour une simple retouche d’interface.
N’escalade vers Astra que selon les conditions documentées, avec un cas réduit.
Note le modèle/effort réellement utilisés et les mesures réellement accessibles.
Réponse finale : changement, validation, limites, prochaine tâche.
```

Si les tâches sont exécutées dans une seule conversation, l’exécutant doit annoncer tout écart entre réglage prévu et réglage réel. Le tableau n’est jamais une preuve d’utilisation d’un modèle.
