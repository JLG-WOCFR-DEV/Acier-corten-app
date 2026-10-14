# Roadmap IA et effort pour Acier Corten

> **14 octobre :** l’ordre et la conduite sont remplacés par la [roadmap du 14 octobre](ROADMAP_2026-10-14.md). Ce document reste la référence des contrats, garanties et affectations IA des tâches.

Version du 10 octobre 2026, mise à jour le 11 octobre avec le mode HDPI demandé, fondée sur le [bilan du 9 octobre](BILAN_APP_2026-10-09.md). La priorité est un parcours simple et fiable, soutenu par Effect TS : **Motif → Découpe → Dossier atelier**. La génération d’images rejoint ensuite ce parcours sans devenir un passage obligatoire.

Le socle comporte **52 tâches, estimées à 200–326 heures d’ingénierie assistée par IA**, soit **250–407,5 heures avec une réserve de 25 %**. Le [registre détaillé](ROADMAP_IA_EFFORT_2026-10-10.tasks.json) définit pour chaque tâche son modèle, son effort, ses dépendances, sa livraison et sa recette. Les lots R0/E1, U2.01–U2.05, U2.07, I3.01–I3.07 et A4.01 sont vérifiés : **28 tâches livrées, 24 encore planifiées**. Les estimations initiales sont conservées ; elles ne sont pas des durées mesurées. Voir les preuves et limites de [R0](../verification/implementation-r0-2026-10-10/README.md), du [socle Effect](../verification/implementation-e1-2026-10-10/README.md), des [contrats par opération](../verification/implementation-e102-2026-10-10/README.md) du [transport corrélé](../verification/implementation-e103-2026-10-10/README.md) des [aperçus coordonnés](../verification/implementation-e104-2026-10-10/README.md) des [autres services](../verification/implementation-e105-2026-10-10/README.md) des [contrôles de frontières](../verification/implementation-e106-2026-10-10/README.md) des [trois écrans](../verification/implementation-u2-2026-10-10/README.md) du [mode HDPI](../verification/implementation-hdpi-2026-10-11/README.md) des [outils du dessin](../verification/implementation-u203-2026-10-11/README.md) des [messages courts](../verification/implementation-u204-2026-10-11/README.md) de la [bibliothèque simplifiée](../verification/implementation-u205-2026-10-11/README.md) du [contrat d’import](../verification/implementation-i301-2026-10-11/README.md) de la [conversion raster bornée](../verification/implementation-i304-2026-10-11/README.md) du [cadrage visuel](../verification/implementation-i302-2026-10-11/README.md) du [nettoyage physique](../verification/implementation-i303-2026-10-11/README.md) des [comparaisons courantes](../verification/implementation-i305-2026-10-11/README.md) de l’[application et carte des observations](../verification/implementation-i306-2026-10-11/README.md) de l’[inspecteur et mesures](../verification/implementation-i307-2026-10-11/README.md) et des [contextes de revue](../verification/implementation-a401-2026-10-11/README.md).

Cette roadmap remplace la planification restante C1–C6 du 6 octobre. Les **11 tâches C0 vérifiées restent acquises**, avec leurs preuves conservées ; leur charge n’est pas recomptée. Les 56 tâches restantes de l’ancien registre sont toutes rapprochées des nouvelles tâches par le champ `replaces`. Les contrats de géométrie, d’invalidation et de paquets du [plan produit précédent](PLAN_CODEX_2026-10-06.md#3-cible--workflow-en-5-étapes-avec-2-portes) restent applicables, avec la navigation remplacée par les trois étapes ci-dessous.

## 1 Parcours utilisateur corrigé

### Motif

L’utilisateur choisit un motif, importe un fichier ou décrit une idée. La bibliothèque met l’image au premier plan, avec taille et masse indicatives. L’import et la création manuelle fonctionnent immédiatement ; la génération intégrée s’ajoute lorsqu’un fournisseur est disponible.

Pour une image importée, l’utilisateur choisit explicitement **Recadrer**, **Ajouter des marges** ou **Adapter le format**. Il voit le résultat à l’échelle demandée. Les détails de conversion sont disponibles dans Réglages avancés ; une ambiguïté d’unité ou de format reste visible et demande une décision.

### Découpe

Le panneau occupe la majorité de l’écran. Une barre courte propose sélection, déplacement, zoom, cadrage, mesure, pont et annuler/rétablir. Les observations sont localisées sur le dessin. Sélectionner « 2 îlots » montre les deux zones et propose **Relier les îlots**. Le panneau latéral présente seulement les réglages utiles à l’action en cours.

Une proposition affiche le métal ajouté/retiré avant **Appliquer**. L’application réanalyse la révision publiée. **Valider la découpe** enregistre ensuite une revue explicite des observations de cette révision ; ce bouton ne qualifie ni la résistance ni la fabrication. Une correction ultérieure rend cette revue périmée.

### Dossier atelier

L’utilisateur renseigne matière, épaisseur, quantité et atelier. Une checklist courte indique les informations manquantes et mène directement au champ concerné. La fiche de pliage apparaît seulement si un pli est déclaré. Les résultats mécaniques sont facultatifs ; un résultat ancien ne peut pas être joint comme actuel.

Les actions principales sont **Préparer le dossier** puis **Télécharger**. La décision de revue du dossier est explicite et liée à son contenu. L’export pour revue/devis reste disponible selon les contrôles géométriques actuels, sans obliger l’utilisateur à approuver la fabrication. La préparation, la transmission et l’acceptation fournisseur sont des états distincts.

### Affichage HDPI

Demande ajoutée le 11 octobre : un réglage de taille du texte et des contrôles, de 100 à 200 %, mémorisé via Effect et accessible dans l’interface. Les panneaux suivent l’agrandissement pour rester lisibles sur écran 4K. Les unités physiques et les fichiers exportés restent identiques. U2.07 est vérifiée : captures 4K à 100/150/200 %, menu avancé, tiroir, fenêtres réduites et préférence retrouvée après fermeture native. Les outils compacts U2.03 sont aussi vérifiés ; les messages U2.04 sont vérifiés, avec état courant et vérification explicite après erreur. La bibliothèque U2.05 est vérifiée. La recette U2.06 est préparée ; la session avec un utilisateur reste à réaliser. Le [contrat d’import I3.01](../verification/implementation-i301-2026-10-11/README.md) est vérifié ; I3.04 est vérifiée : conversion isolée et bornée, SVG relu, reçu décodé par Effect. L’utilisateur a différé la session U2.06 le 11 octobre (« Session à organiser plus tard ») ; elle reste nécessaire pour clore les jalons. I3.02 est vérifiée : recadrage, marges vides et adaptation du format PNG/JPEG, avec original conservé, échelle uniforme, déplacement visuel et contrôles des trois panneaux. I3.03 est vérifiée : poussières en mm², lissage et simplification en mm, réglages réversibles et pertes bornées. I3.05 est vérifiée : comparaison source/masque/contours, file Effect, contextes exacts et cache borné. I3.06 est vérifiée : candidat conservé, contrôles de chaque panneau, application par Effect, carte des observations et normalisation SVG explicite. I3.07 est vérifiée : inspecteur intégré dans Découpe, curseurs synchronisés, HDPI, 280 mesures et budgets locaux de non-régression. La cible p95 à froid sous 1,5 s reste dépassée pour arbre, dense et bruit. A4.01 est vérifiée : contextes de découpe/dossier et matrice d’invalidation versionnée, sans décision persistée ni nouvelle autorité d’export. Prochaine tâche : A4.02, journal et reprises des revues.

### Les garanties conservées avec moins de texte

Les deux revues métier se trouvent dans Découpe et Dossier atelier. Elles ne deviennent pas deux écrans supplémentaires ni des cases validées par la navigation. L’utilisateur peut revenir corriger ; le backend recontrôle toujours les préconditions sous verrou.

Mécanique, variantes d’épaisseur, hypothèses numériques et banc de pliage restent accessibles dans **Avancé**. Codes d’erreur, traces, empreintes et détails des contrôles vont dans **Détails** ou les rapports. Une réserve bloquante reste visible, avec son action de correction.

| Texte ou interaction actuel | Cible |
|---|---|
| Analyser la géométrie → | ScanLine + **Analyser** |
| Préparer les ponts pour tous les îlots | Icône de liaison + **Relier les îlots** |
| Prévisualiser la proposition | Eye + **Aperçu** |
| Appliquer et réanalyser | Check + **Appliquer**, puis état d’analyse actualisé |
| Exporter DXF, exporter SVG, exporter ZIP | Download + **Exporter**, choix de format |
| Zoom +, Zoom −, Pan, Cadrage | Outils usuels à icône, déplacement libre |
| SVG sans viewBox | **Dimensions du dessin manquantes**, avec action pour les renseigner ; détail technique replié |
| Plusieurs paragraphes de portée répétés | Une portée concise au bon endroit et un lien **Détails** |
| 3D · masse & contraintes dans tous les contextes | **Aperçu 3D** ou **Résultats 3D** selon les données disponibles |

### Critères de recette du parcours

- Une action principale dominante par étape ; libellés usuels de 1 à 3 mots, avec exceptions motivées pour une décision métier.
- Icônes seules pour les outils reconnus, nom accessible et infobulle au focus ; texte visible pour appliquer, approuver, supprimer ou transmettre.
- Toute observation localisable mène au bon panneau et propose une action pertinente ; une observation globale reste explicitement globale.
- Toute erreur principale explique le problème et l’action suivante ; codes bruts accessibles dans Détails.
- Retour, fermeture et changement d’étape préservent la saisie ; une réponse tardive ne remplace pas le contexte courant.
- Bibliothèque/import → correction → export pour revue réalisable sans campagne mécanique, fournisseur IA ou lecture de documentation technique.
- Clavier complet, focus visible et restauré, thèmes, zoom 200 %, fenêtres natives cibles et mesures de contraste vérifiés.
- Test utilisateur sur un motif simple, un motif avec îlots et un triptyque : blocages, hésitations et temps relevés sans guider les clics. Fixer une cible de temps après cette première mesure.

## 2 Effect TS obligatoire dans les services frontend

React continue de porter les composants et les états visuels. **Effect TS porte les effets applicatifs** : transport Tauri, événements worker, stockage, fichiers, diagnostics, aperçus, exports et génération. Le moteur Python et ses contrôles de géométrie restent l’autorité métier.

Le prototype E1.01 utilise **Effect 4.0.2**, verrouillé et recetté sur une lecture réelle de projet avec abonnement/fermeture. La [décision d’architecture](../implementation/EFFECT_SERVICES_2026-10-10.md) précise ce qui est livré et les migrations restantes. Les références consultées distinguent [Schema](https://effect.website/docs/v4/schema/introduction), [runtime et intégration aux frameworks](https://effect.website/docs/v4/runtime) et [gestion des ressources](https://effect.website/docs/v4/resource-management/scope). L’implémentation utilise la documentation correspondant exactement à sa version, sans mélanger les API des versions majeures.

| Frontière | Exigence |
|---|---|
| Requêtes et réponses | Schémas discriminés par opération ; décodage depuis `unknown`, types inférés, validation runtime |
| Services | Services typés et couches injectables pour transport, stockage, fichiers, diagnostics, aperçu et génération |
| Montage React | Runtime réutilisé pour la durée appropriée, scopes fermés au démontage et abonnements tardifs libérés |
| Concurrence | Verrou unique du worker conservé, file d’aperçus bornée, sélection et révision capturées par requête |
| Annulation | Interruption frontend coordonnée avec l’opération native ; état incertain si une écriture peut déjà avoir eu lieu |
| Délais et retry | Politique explicite ; retry uniquement pour lectures sûres ; aucun retry aveugle de mutation, export ou appel potentiellement facturé |
| Erreurs | Métier, schéma, transport, interruption et anomalie interne distincts ; traduction en messages utiles |
| CI | Appels `invoke`, `listen`, `fetch` et stockage applicatif confinés aux adaptateurs ou exceptions documentées et testées |

**Critère d’adoption réelle :** installer le paquet ne suffit pas. Tous les chemins applicatifs inventoriés passent par les services et leurs schémas ; `CorrectionOverlay` ne conserve pas de transport parallèle ; aucune réponse ne devient valide par une simple assertion TypeScript. Les `useEffect` utiles au cycle de vie React restent légitimes.

Les nouveaux lots étendent ces services. E1 chiffre leur migration initiale ; les tâches de génération et d’export chiffrent leurs nouveaux contrats métier, sans refacturer cette migration. Effect n’est pas une promesse de performances : mesurer son coût dans le bundle et le démarrage.

## 3 Affectation IA et effort

Les affectations ci-dessous sont des choix de projet, à calibrer sur les mêmes entrées et les mêmes critères. OpenAI recommande d’expérimenter puis de conserver le réglage le plus léger qui atteint la qualité requise. [Sélection de modèle](https://developers.openai.com/api/docs/guides/model-selection). Les slugs correspondent à l’environnement disponible ; les vérifier à la reprise.

| Code | Modèle prévu | Effort | Usage |
|---|---|---|---|
| LL | `gpt-6-luna` | low | Guide, liens et clôture depuis les preuves |
| LM | `gpt-6-luna` | medium | Libellés et composants dont le contrat est fixé |
| SM | `gpt-6.1-sol` | medium | Développement courant, branchements et intégration |
| SH | `gpt-6.1-sol` | high | Effect, géométrie, concurrence, intégrité et contrats |
| SX | `gpt-6.1-sol` | xhigh | Escalade locale après réduction du problème |
| AH | `gpt-6-astra` | high | Arbitrage transversal sur un blocage étayé |

GPT-6.1 Sol expose notamment medium/high/xhigh ; l’affectation n’implique aucun changement automatique du modèle de cette conversation. [Référence officielle](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.1-sol).

Commencer au niveau prévu. Après deux hypothèses distinctes testées sans progrès, produire un cas réduit et une question précise : SM vers SH pour un risque de concurrence/intégrité ; SH vers SX pour un diagnostic local ; AH seulement pour un conflit d’architecture persistant. Revenir au niveau ordinaire après résolution. Pas de max/ultra prévu.

**Un agent actif par défaut.** Les dépendances techniques ne donnent pas l’autorisation de déléguer. Une revue SH est une passe ciblée avec contre-exemples ; elle ne prétend pas être indépendante. Consigner le modèle et l’effort réels, les changements de périmètre et les preuves ; les affectations sont prévisionnelles.

## 4 Lots et charges

Les heures couvrent conception, implémentation, tests ciblés, revue indiquée et preuves. Ce sont des estimations d’ingénierie assistée, pas des heures de calcul IA ni un délai de livraison garanti. Les recettes finales portent sur l’intégration, sans recompter les tests de chaque tâche. La réserve de 25 % couvre les reprises, pas les fonctions optionnelles.

| Lot | Tâches | Livrable | Charge |
|---|---|---|---|
| R0 | 8 | Dépendances et cinq défauts confirmés ; risques reproduits et corrections recettées | 15–27 h |
| E1 | 6 | Effect, schémas, transport, scopes, file d’aperçus et contrôles CI | 28–46 h |
| U2 | 7 | Trois étapes, HDPI, outils compacts, messages courts et premier parcours utilisateur | 25–40 h |
| I3 | 7 | Import assisté, unités physiques, aperçu courant, corrections et contrôle multi-panneaux | 29–47 h |
| A4 | 7 | Deux revues persistées, journal/reprise, profil et pliage transportables | 32–51 h |
| D5 | 5 | Plan coté, pièces gelées, ZIP autonome, préparation et transmission déclarée | 20–32 h |
| G6 | 7 | Fournisseur factice/réel, candidats, provenance, budget et galerie intégrée | 30–48 h |
| Q7 | 5 | Performances mesurées, recette complète/native et livraison documentée | 21–35 h |
| **Socle** | **52** | **Parcours local et génération par un fournisseur** | **200–326 h** |
| **Avec réserve** | | | **250–407,5 h** |

À 7 heures productives par jour : **35,7–58,2 jours d’ingénierie**, sans convertir cela en dates calendaires. Prévoir séparément **4–8 heures de participation utilisateur/atelier** pour les séances de recette et d’échange. Attente fournisseur, matériel indisponible, budget API et compilation restent des contraintes relevées, sans coût token/euro inventé.

L’ancien reste à faire était de 190–318 h avant réserve. Les 196–320 h de la version initiale sont une estimation par livrable consolidé, intégrant bugs et Effect. La demande HDPI du 11 octobre ajoute 4–6 h explicites, pour un total de 200–326 h. La consolidation est vérifiable par les correspondances du registre ; elle ne prouve pas un gain de productivité. Réestimer à la fin de E1, I3 et A4 selon les écarts observés.

### Ordre et jalons

1. **R0 puis E1** : protéger les acquis, corriger les défauts et poser le socle d’effets avant d’étendre les écrans.
2. **U2 puis I3** : livrer **M1**, le parcours bibliothèque/import → correction → export pour revue, avec traitement d’image assisté. Les exports existants restent accessibles selon leur périmètre.
3. **A4 puis D5**, puis recette Q7 : livrer **M2**, le dossier atelier local avec ses deux revues, fiche de pliage, sauvegarde et ZIP. M2 ne dépend d’aucun fournisseur d’images.
4. **G6** : intégrer la génération dans Motif, puis livrer **M3** après appels réels et recette connectée. Le travail factice/galerie peut avancer lorsque ses prérequis sont satisfaits ; aucun parallélisme d’agents n’est supposé.

Q7.01–Q7.03 peuvent intervenir après I3 pour corriger les régressions mesurées. Q7.04 et Q7.05 terminent la recette et la documentation du jalon local. Le jalon connecté ajoute G6.07 ; fermer M2 ne signifie pas que toutes les tâches de cette roadmap sont achevées.

Les dépendances exactes se trouvent dans le registre. Le fournisseur réel est la décision **D1** : fournisseur/modèle, accès à la clé et plafond de dépenses. Son absence laisse G6.05/G6.07 en attente, tout en permettant M2. Les données atelier **D2** conditionnent la calibration des estimations de coût optionnelles ; les valeurs provisoires restent identifiées dans les dossiers de revue.

| Jalon | Charge cumulée depuis la reprise | Avec réserve de 25 % |
|---|---|---|
| M1 Parcours simple et import assisté | 97–160 h | 121,25–200 h |
| M2 Dossier atelier local livré | 170–278 h | 212,5–347,5 h |
| M3 Génération réelle livrée | 200–326 h | 250–407,5 h |

Ces charges sont cumulées : elles ne s’additionnent pas entre jalons. Les estimations de M1 et M2 incluent leurs tâches prérequises ; la génération complète s’ajoute dans M3.

## 5 Registre de travail

La table suivante donne l’ordre par lot. Les détails de livraison, recette, dépendances, portes externes et correspondances C1–C6 sont dans le [JSON](ROADMAP_IA_EFFORT_2026-10-10.tasks.json). Une tâche n’est vérifiée qu’après sa recette et un lien de preuve ; un écran compilé ou un test factice ne suffit pas à valider une interaction native ou un fournisseur réel.

| Tâche | Travail | IA | Revue | Charge |
|---|---|---|---|---|
| R0.01 | Conserver la baseline et le corpus de défauts | SM | SM | 1–2 h |
| R0.02 | Corriger les dépendances signalées | SM | SH | 2–4 h |
| R0.03 | Aligner aperçu raster et vectorisation | SM | SH | 2–4 h |
| R0.04 | Réarmer les corrections au clavier | SM | SH | 1–2 h |
| R0.05 | Fiabiliser la clé du cache 3D | SH | SH | 2–3 h |
| R0.06 | Corriger le repère du dessin | SM | SM | 1–2 h |
| R0.07 | Vérifier les observations et gestes interrompus | SH | SH | 3–5 h |
| R0.08 | Recetter le lot de fiabilisation | SM | SH | 3–5 h |
| E1.01 | Fixer le périmètre et la version Effect TS | SH | SH | 3–5 h |
| E1.02 | Typer les contrats et erreurs avec Schema | SH | SH | 5–8 h |
| E1.03 | Migrer le transport Tauri et son cycle de vie | SH | SH | 6–10 h |
| E1.04 | Coordonner les aperçus et les délais | SH | SH | 4–7 h |
| E1.05 | Migrer les services existants vers Effect | SH | SH | 6–10 h |
| E1.06 | Empêcher les contournements et recetter Effect | SH | SH | 4–6 h |
| U2.01 | Définir les trois écrans et leurs états | SM | SM | 3–5 h |
| U2.02 | Construire la navigation et préserver les saisies | SM | SH | 5–8 h |
| U2.07 | Ajouter un mode HDPI pour les écrans 4K | SM | SM | 4–6 h |
| U2.03 | Rendre les outils compacts et accessibles | LM | SM | 4–6 h |
| U2.04 | Raccourcir les statuts et messages | LM | SM | 3–5 h |
| U2.05 | Simplifier bibliothèque et création manuelle | SM | SM | 3–5 h |
| U2.06 | Recetter le premier parcours simplifié | SM | SM | 3–5 h |
| I3.01 | Figer source et transformation physique | SH | SH | 4–6 h |
| I3.02 | Ajouter recadrage marges et format assisté | SH | SH | 5–8 h |
| I3.03 | Exprimer le nettoyage en unités physiques | SH | SH | 4–7 h |
| I3.04 | Encapsuler VTracer et normaliser ses sorties | SM | SH | 3–5 h |
| I3.05 | Produire les aperçus courants avec Effect | SH | SH | 5–8 h |
| I3.06 | Appliquer et localiser les défauts de chaque panneau | SH | SH | 4–7 h |
| I3.07 | Livrer l’inspecteur et mesurer la conversion | SM | SH | 4–6 h |
| A4.01 | Définir les contextes des deux revues | SH | SH | 4–6 h |
| A4.02 | Persister le journal et les reprises | SH | SH | 7–11 h |
| A4.03 | Brancher la revue de découpe dans les corrections | SH | SH | 4–7 h |
| A4.04 | Persister matière profil et dossier de pliage | SH | SH | 5–8 h |
| A4.05 | Calculer la checklist du dossier atelier | SH | SH | 5–8 h |
| A4.06 | Ajouter auteurs relecteur et révocation | SM | SH | 3–5 h |
| A4.07 | Exposer et recetter les états de revue | SH | SH | 4–6 h |
| D5.01 | Geler les pièces et versionner les paquets | SH | SH | 5–8 h |
| D5.02 | Produire le plan coté imprimable | SM | SH | 4–6 h |
| D5.03 | Assembler et inspecter le ZIP autonome | SH | SH | 5–8 h |
| D5.04 | Journaliser préparation et reprise des exports | SH | SH | 3–5 h |
| D5.05 | Simplifier téléchargement et transmission | SM | SH | 3–5 h |
| G6.01 | Définir le générateur et un fournisseur factice | SH | SH | 4–6 h |
| G6.02 | Conserver candidats prompts et provenance | SH | SH | 4–6 h |
| G6.03 | Protéger secrets et sorties sensibles | SH | SH | 4–7 h |
| G6.04 | Gérer les tâches de génération avec Effect | SH | SH | 5–8 h |
| G6.05 | Brancher un fournisseur réel | SH | SH | 5–8 h |
| G6.06 | Intégrer la galerie dans Motif | SM | SH | 4–7 h |
| G6.07 | Recetter génération factice et réelle | SM | SH | 4–6 h |
| Q7.01 | Fixer les budgets de performance mesurés | SM | SM | 3–5 h |
| Q7.02 | Réduire les reconstructions 3D | SH | SH | 5–8 h |
| Q7.03 | Alléger snapshots chargement et stockage | SM | SH | 4–7 h |
| Q7.04 | Recetter le parcours complet et la version native | SH | SH | 6–10 h |
| Q7.05 | Documenter et fermer les jalons prouvés | LL | SM | 3–5 h |

## 6 Garanties métier et recette

Les contextes, auteurs locaux, matrice d’invalidation et limites d’intégrité du plan précédent sont conservés. La simplification des mots ne supprime pas les contrôles :

- Revue de découpe liée au projet, à la génération de contexte, à la révision, aux sources/réglages, au rapport et aux observations examinées.
- Revue du dossier liée à la première revue courante et aux bytes exacts de ses pièces, quantités, matière, profil, pliage et rapports sélectionnés.
- Préconditions recontrôlées côté Python sous verrou ; tous les formats inconnus/incomplets/périmés sont refusés comme actuels.
- Undo/redo, duplication et restauration ne réactivent aucun ancien accord. L’histoire reste consultable.
- Journal append-only avec protocole de publication/reprise ; empreintes locales et auteur déclaré sans signature cryptographique ni horodatage de confiance.
- SVG/DXF de coupe distincts des annotations. Compensation du trait de coupe et tolérance de discrétisation distinctes ; pont permanent et micro-attache machine distincts.
- `prepared`, transmission déclarée et reçu de connecteur distincts de réception et acceptation Oxymax. Envoi direct hors périmètre.

Q0 conserve les suites Python hors mesh/docker/campaign, Node et build frontend ; Ruff/Prettier dans leurs périmètres actuels, Rust lorsque concerné. Les changements de transport et la livraison finale exigent construction Tauri, reçu et parcours dans la WebView native. Tester formats historiques, fichiers corrompus, réponses tardives, doubles requêtes et interruptions sur dossiers temporaires. Les fixtures de génération ne valident pas les appels payants.

La baseline connue au 9 octobre est **950 tests Python, 252 frontend, 10 Rust**, build réussi et avis npm ouverts. Elle est une preuve datée sur `61b8fd2`, pas une promesse sur la prochaine version. Ne pas modifier les solveurs ou lancer de campagnes mécaniques pour cette refonte.

## 7 Extensions après le socle

Ces fonctions ne sont pas additionnées aux 200–326 h. Leurs fourchettes sont exploratoires ; reestimer après O8.01, les données atelier et le choix des contraintes. Elles ne promettent ni une FAO industrielle complète ni un postprocesseur machine.

| ID | Extension | IA | Charge exploratoire | Condition |
|---|---|---|---|---|
| O8.01 | Corpus et comparaison des moteurs de nesting/profils de coût | SH | 4–6 h | Dossier local livré |
| O8.02 | Estimation du coût et du temps de coupe | SM | 8–14 h | O8.01 et tarifs atelier pour calibration |
| O8.03 | Première imbrication des quantités, tôles et chutes | SH | 16–28 h | O8.01, contraintes et moteur/licence retenus |
| O8.04 | Motifs paramétriques et texte stencil | SM | 10–18 h | Familles initiales bornées et contrôles de découpe |
| O8.05 | Fixations, nomenclature et aperçu de pose | SM | 8–14 h | Cas d’assemblage et échelle connus |

Plusieurs fournisseurs, modèle image local complet, collaboration distante, signature de confiance, programmes NC, simulation thermique et qualification physique demandent leurs propres contrats, données et estimations.

## 8 Prochaine reprise

Les lots **R0/E1, U2.01–U2.05, U2.07, I3.01–I3.07 et A4.01–A4.02 sont vérifiés**. La [recette U2.06](../verification/implementation-u206-2026-10-11/README.md) est partielle : captures navigateur, scénario du vrai worker avec 11 assertions et protocole prêts. Le bandeau de Motif a été corrigé. La session humaine et les dialogues natifs restent à observer ; U2.06 demeure `planned`. Le [contrat I3.01](../verification/implementation-i301-2026-10-11/README.md) conserve sources, empreintes et échelle uniforme, avec matrices inverses et intervalles exacts. La [conversion I3.04](../verification/implementation-i304-2026-10-11/README.md) est vérifiée : processus isolé, limites de ressources, délai/annulation sans résultat accepté et contrat Effect. Le [cadrage I3.02](../verification/implementation-i302-2026-10-11/README.md) est vérifié : trois modes, souris/clavier, sauvegarde, contrat Effect et état périmé jusqu’au contrôle. Le [nettoyage I3.03](../verification/implementation-i303-2026-10-11/README.md) est vérifié : deux résolutions, ajours et bords conservés, retour à zéro, reçu Effect et dossier relu. Les [comparaisons I3.05](../verification/implementation-i305-2026-10-11/README.md) sont vérifiées : résultat temporaire, trois couches en mm, réponse tardive écartée, cache borné et zoom local. L’[application I3.06](../verification/implementation-i306-2026-10-11/README.md) est vérifiée : fichiers et états avant/après conservés, tous les panneaux recontrôlés, îlots localisés, application par Effect et normalisation SVG explicite. L’[inspecteur I3.07](../verification/implementation-i307-2026-10-11/README.md) est vérifié : outils dans Découpe, abandon/reprise et clavier, réglages synchronisés, 280 mesures et budgets locaux. Les mesures native/JS/GPU et objectifs UX restent dans Q7.01. Les [contextes A4.01](../verification/implementation-a401-2026-10-11/README.md) sont vérifiés : empreintes de tous les panneaux, quantité seule limitée au dossier, caméra/HDPI exclus et états incompatibles bloquants. La correspondance de contenu n’autorise jamais un export. Le [journal et les reprises A4.02](../verification/implementation-a402-2026-10-12/artifacts/README.md) sont vérifiés dans leur périmètre. Reprendre par **A4.03**, pour examiner les observations puis valider explicitement la découpe. L’utilisateur a demandé de différer la session U2.06 : elle reste obligatoire pour clore M1/M2/M3, tandis que I3.02 dépend désormais de I3.01 et du parcours U2.05 déjà livré. Ce changement d’ordre ne modifie ni les estimations ni les affectations IA. Les contrôles automatiques ne remplacent pas la session humaine. Les contrôles de frontières Effect sont exécutés par le build et configurés en CI ; le workflow distant n’a pas été lancé.

Les tâches R0/E1, U2.01–U2.05, U2.07, I3.01–I3.07 et A4.01–A4.02 ont le statut `verified` avec leurs preuves ; 23 tâches restent `planned`. Le statut acquis des anciennes C0 demeure dans l’historique ; une mise à jour de documentation seule ne compte pas comme une implémentation de l’application.

Le [contrôle initial du registre](../verification/roadmap-2026-10-10/checks.json), antérieur à l’implémentation, confirme les totaux, les dépendances, la couverture de l’ancien plan et la cohérence du tableau avec les tâches JSON.

### A4.02 en cours — 11 octobre

Le [noyau du journal](../verification/implementation-a402-2026-10-11/README.md) est intégré aux publications du fichier projet : événements immuables, intention/préparation/fin, reprise après interruption, contexte attendu et déduplication au niveau d’une publication. Les essais incluent quatre processus interrompus par SIGKILL ; 1 192 tests backend et 372 frontend passent. Les compteurs de revue avancent lors d’une restauration explicite d’une copie du projet. **A4.02 reste `planned`** : il faut encore transmettre les identifiants et contextes du transport, protéger la commande entière, intégrer les autres producteurs persistés, révoquer après restauration d’archive et fournir la reprise des journaux endommagés. Le registre conserve 28 tâches vérifiées et 24 planifiées ; aucune revue persistée ni autorité d’export n’est exposée.

La [seconde étape A4.02](../verification/implementation-a402-2026-10-11/producers/README.md) raccorde archives, profils atelier et briefs. La restauration conserve les octets remplacés et avance les deux compteurs ; le profil avance seulement celui du dossier, avec copie locale des dimensions conservée. 1 199 tests backend et 376 frontend passent. Recettes, requêtes natives/contextes attendus et réparation explicite restent nécessaires : **A4.02 demeure `planned`**.

La [troisième étape A4.02](../verification/implementation-a402-2026-10-11/recipes/README.md) raccorde les définitions des recettes et leurs copies au journal. L’aperçu ne réécrit plus ces fichiers ; la restauration est explicite, Annuler/Rétablir conserve des compteurs croissants et le panneau utilise des libellés courts avec icônes. 1 211 tests backend et 376 frontend passent ; 62 opérations sont couvertes, dont 56 exécutées hors solveur. **A4.02 reste `planned`**, avec requêtes/contextes natifs, commande entière, autres producteurs et réparation à terminer. U2.06 reste à organiser plus tard.

La [quatrième étape A4.02](../verification/implementation-a402-2026-10-11/transport/README.md) transmet les identifiants natifs au journal et le contexte du projet affiché avant 26 mutations. Les copies périmées sont refusées avant les artefacts ; le verrou reste conservé pendant la demande. 1 239 tests backend, 378 frontend et 21 Rust passent, avec échanges réels Rust/Python et Effect. Déduplication de commandes entières, autres producteurs et réparation restent nécessaires : **A4.02 reste `planned`**.

La [cinquième étape A4.02](../verification/implementation-a402-2026-10-11/commands/README.md) ajoute les reçus globaux des 26 mutations natives d’un projet existant : répétition d’une demande terminée sans nouvelle action, interruptions gardées pour résolution explicite et nouvelle révocation lors d’un arrêt conservant l’état. 1 255 tests backend, 379 frontend et 21 Rust passent ; 63 opérations sont couvertes, dont 57 exécutées hors solveur. Créations/restaurations de projets, autres producteurs et réparation restent nécessaires : **A4.02 demeure `planned`**.

La [sixième étape A4.02](../verification/implementation-a402-2026-10-11/repair/README.md) ajoute la récupération explicite des journaux endommagés ou détachés. Les octets originaux sont conservés, la nouvelle identité exige une nouvelle revue et les interruptions de récupération se reprennent sans relancer le domaine. La copie précédente est proposée si elle est valide ; les versions futures et les liens sont refusés. 1 276 tests backend, 380 frontend et 21 Rust passent ; 65 opérations sont typées, dont 59 exécutées hors solveur. Créations/restaurations de projets et autres producteurs restent nécessaires : **A4.02 demeure `planned`**. U2.06 reste à organiser plus tard.

La [septième étape A4.02](../verification/implementation-a402-2026-10-11/creations/README.md), vérifiée le 12 octobre, protège les cinq créations/restaurations natives avec destination explicite : préparation inventoriée, reçu de la commande entière, publication sans remplacement et reprise explicite sans relancer le domaine. Les inspections de récupération sont séquentielles et les choix sont courts avec icônes. 1 303 tests backend, 384 frontend et 21 Rust passent ; 67 opérations sont typées, dont 61 exécutées hors solveur. Les brouillons gérés, variantes indépendantes, autres producteurs et reçus parentaux détachés restent nécessaires : **A4.02 demeure `planned`**. U2.06 reste à organiser plus tard.

La [huitième étape A4.02](../verification/implementation-a402-2026-10-12/managed/README.md) raccorde les brouillons de motifs, les dessins SVG et les variantes indépendantes aux reçus durables. La duplication native conserve la source intacte ; le compteur de publication suit les déplacements de la préparation. La bibliothèque découvre les copies interrompues et propose des actions courtes avec icônes, en protégeant la saisie locale. 1 331 tests backend, 385 frontend et 21 Rust passent ; les 67 opérations restent typées et 61 sont exécutées hors solveur. Les autres producteurs et les reçus parentaux détachés/endommagements restent nécessaires : **A4.02 demeure `planned`**. La recette de composant utilise des métadonnées réelles mais capture les requêtes de boutons sans mutation backend ; elle ne remplace ni la recette native ni U2.06, toujours à organiser plus tard.

La [neuvième étape A4.02](../verification/implementation-a402-2026-10-12/auxiliary/README.md) journalise les copies de saisie et les noms des études sans modifier le fichier projet, son contexte physique ou les compteurs de revue. Les autosauvegardes successives et les répétitions passent par Effect ; sept arrêts SIGKILL contrôlent les reprises explicites sans relance. L’ouverture et la comparaison des études diagnostiquent les interruptions en lecture seule. 1 350 tests backend, 385 frontend et 21 Rust passent, avec 110 cas de producteurs après la dernière synchronisation des nouveaux dossiers. Les autres producteurs, les résultats d’études et les reçus parentaux endommagés restent à intégrer : **A4.02 demeure `planned`**. U2.06 reste à organiser plus tard ; le mode HDPI conserve sa recette antérieure.

La [dixième étape A4.02](../verification/implementation-a402-2026-10-12/studies/README.md) raccorde la création et la duplication des études, leurs tentatives et leurs références aux résultats. La reprise explicite conserve les résultats achevés et ne recalcule que les épaisseurs restantes ; une réponse complète préparée se termine par son reçu. Les entrées et artefacts sont vérifiés, les destinations occupées et les liens refusés, les copies et sorties synchronisées avant leur référence. 1 369 tests backend, 385 frontend et 21 Rust passent ; 19 nouveaux cas incluent onze arrêts SIGKILL et des valeurs numériques de fixtures, sans nouveau solveur réel ni qualification physique. Les derniers producteurs persistés restent à auditer et les reçus parentaux endommagés à réparer : **A4.02 demeure `planned`**. L’intégration de résultats sélectionnés dans une revue reste une extension de la matrice pour A4.04/A4.05. U2.06 reste à organiser plus tard.

La [onzième étape A4.02](../verification/implementation-a402-2026-10-12/receipt-repair/README.md) conserve les reçus parentaux endommagés ou détachés et récupère les projets validés dans une copie indépendante, aux revues révoquées. La bibliothèque expose les actions avec icônes, protège les saisies locales et corrige le chevauchement des noms longs à 200 %. Les créations incomplètes ne sont jamais relancées automatiquement. 1 390 tests backend, 386 frontend et 21 Rust passent ; 21 nouveaux cas incluent neuf arrêts SIGKILL. Les 69 opérations sont typées et 63 exécutées hors solveur. Les empreintes lisent les fichiers par blocs de 1 Mio ; une mesure Linux sur 1 Gio ajoute 2 248 Kio au maximum RSS du même programme, sans prétendre mesurer le parcours complet. Les derniers producteurs et artefacts restent à auditer : **A4.02 demeure `planned`**. U2.06 reste à organiser plus tard.

### A4.02 vérifiée — 12 octobre

La [douzième étape](../verification/implementation-a402-2026-10-12/artifacts/README.md) termine l’inventaire des 26 mutations natives et huit créations/restaurations. Les fichiers référencés sont vérifiés et synchronisés avant intention, publication et reprise. Les nouvelles entrées et sorties de calcul portent leurs empreintes ; les définitions de recettes historiques restent contrôlées après changement de branche. Les anciens historiques ne reçoivent pas d’empreintes inventées. Le dernier passage complet compte 1 412 tests backend réussis ; les 84 tests ciblés finaux couvrent aussi la dernière liaison historique de recette. Les 386 tests frontend et 21 Rust passent ; construction et sources sont vérifiées séparément. **29 tâches sont vérifiées, 23 planifiées ; prochaine tâche A4.03**. Les décisions de revue ne sont pas encore persistées. U2.06 reste à organiser plus tard et demeure obligatoire pour les jalons.

### A4.03 en cours — 12 octobre

La [revue de découpe](../verification/implementation-a403-2026-10-12/README.md) mémorise l’examen des panneaux et observations, puis une décision explicite liée au contexte, compteur, journal et à sa publication. Corrections, restauration et réparation ne réactivent pas l’ancienne revue. Le dialogue compact passe par Effect, protège les saisies et retrouve l’observation du panneau cible. Les tests couvrent une vraie correction suivie d’une seconde revue sur un projet temporaire. 1 431 tests backend, 389 frontend et 21 Rust passent ; 19 cas ciblés finaux et 32 cas Effect/session couvrent les nouveaux chemins. Le navigateur est recetté à 4K/200 % et 700 px/200 %, sans clic d’approbation. Le transport natif et la compilation sont vérifiés ; **le parcours dans la WebView native reste à observer avant de vérifier A4.03**. Le registre conserve 29 tâches vérifiées et 23 planifiées. U2.06 reste à organiser plus tard.

La [première étape A4.04](../verification/implementation-a404-2026-10-12/README.md) enregistre les quantités par panneau dans le projet, reprend explicitement les anciennes copies locales et utilise ces valeurs pour l’export de revue. Le stockage backend conserve aussi les déclarations de pliage liées à leur géométrie et les courbes matière contrôlées. A4.04 reste `planned` / `in_progress` : intégration et migration du pliage dans l’interface, profil chiffré et recette native restent à terminer. A4.03 attend toujours sa recette WebView ; U2.06 reste différée. Les 29 tâches vérifiées et 23 planifiées sont inchangées.

La [deuxième étape A4.04](../verification/implementation-a404-2026-10-12/bending/README.md) raccorde le formulaire de pliage au projet, reprend explicitement ses anciennes copies locales et conserve les versions antérieures. Le profil atelier accepte des valeurs chiffrées en mm avec origine déclarée et confirmations distinctes ; le passage depuis la version 2 est explicite. Les modifications de métadonnées ne ferment plus la vue 3D ni le pliage. Tests de stockage, Effect, conflits, restauration et HDPI réalisés ; A4.04 attend la recette WebView native. Le registre reste à 29 tâches vérifiées et 23 planifiées.

### A4.05 en cours — 12 octobre

La [checklist du dossier](../verification/implementation-a405-2026-10-12/README.md) enregistre les choix de plis et rapports par panneau et ouvre les corrections depuis des lignes courtes avec icônes. Les pièces doivent correspondre à la révision courante ; un pli déclaré exige sa fiche courante et un rapport sélectionné doit être actuel, complet et intact. Sans rapport, la mécanique reste facultative. La seconde revue locale est liée au contexte dossier, compteur, journal et publication, via les services Effect. Les règles fournisseur provisoires restent « À confirmer » et aucune autorisation de fabrication n’est déduite. Conflits, restauration, données modifiées, clavier et HDPI sont recettés séparément du parcours natif. A4.05 reste `planned` / `in_progress` en attendant la WebView native ; A4.03/A4.04 restent également en cours. U2.06 demeure à organiser plus tard, sans participant ni date inventés. Les affectations IA, efforts, heures, dépendances et 29 tâches vérifiées / 23 planifiées restent inchangés.

La [gestion des auteurs A4.06](../verification/implementation-a406-2026-10-12/README.md) ajoute une identité locale stable, les noms et dates des décisions, une seconde relecture par une autre identité et le retrait sans effacement. Renommer une personne conserve son identifiant ; l’ancien nom reste dans l’historique. Une règle de seconde relecture peut laisser le dossier en attente. Les actions passent par Effect et les reçus natifs ; restauration, concurrence et interruptions sont testées. 1 554 tests Python, 406 frontend et 21 Rust passent, avec 71 cas de revue ciblés et recette visuelle 4K/200 %. A4.06 reste `planned` / `in_progress` en attente de la WebView native ; les identités sont déclaratives, sans qualification ni autorisation d’export. U2.06 reste à organiser plus tard. Les 29 tâches vérifiées / 23 planifiées, modèles, efforts, heures et dépendances sont inchangés.

Les [états de revue A4.07](../verification/implementation-a407-2026-10-12/README.md) disposent de diagnostics backend versionnés : état, causes et publication vérifiés par Effect, sans dépendance à React. Les réponses incomplètes ou contradictoires sont refusées. Un projet reste consultable sous écriture concurrente, avec les deux revues fermées ; la répétition d’un reçu conserve sa réponse sans relancer l’action. Les blocages affichent une consigne courte et des détails repliés ; une collision de clés React est corrigée. 1 564 tests Python complets, 131 cas de revue ciblés, 410 frontend et 21 Rust passent, avec construction finale et HDPI contrôlés. A4.07 reste `planned` / `in_progress` en attente du parcours WebView natif, comme A4.03–A4.06. U2.06 reste à organiser plus tard ; les 29 tâches vérifiées / 23 planifiées, modèles, efforts, heures et dépendances sont inchangés.

Le [gel des pièces D5.01](../verification/implementation-d501-2026-10-12/README.md) conserve les octets SVG/DXF/WKT relus, les déclarations et les rapports sélectionnés après les deux revues courantes. Les décisions précèdent le manifeste ; sa référence ne crée aucune dépendance circulaire. Le composant `FrozenWorkshopPieces` schema 1 reste distinct des archives revue/devis v1/v2. Les usages futurs sont refusés, les inspections peuvent être liées à une empreinte connue et les interruptions conservent leurs préparations sans relance automatique. 1 595 tests Python, 412 frontend et 21 Rust passent, avec construction et sources vérifiées. D5.01 reste `planned` / `in_progress` en attente des portes natives ; le plan et l’assemblage du ZIP restent D5.02/D5.03. U2.06 reste différée, et les 29 tâches vérifiées / 23 planifiées ainsi que les affectations IA et efforts sont inchangés.


Le [plan coté D5.02](../verification/implementation-d502-2026-10-12/README.md) produit un PDF vectoriel depuis les pièces gelées vérifiées : repère, révision, dimensions nominales en mm, épaisseur, quantité et vues face/verso explicites. Les annotations restent hors des contours de coupe. Le dossier propose des commandes courtes avec icônes via Effect ; annulation et modification pendant le dialogue sont contrôlées. Trois pages ont été inspectées, et le composant reste lisible en 4K/700 px à 200 %. Le passage complet final compte 1 604 tests Python, 414 frontend et 21 Rust ; construction et sources sont vérifiées. D5.02 reste `planned` / `in_progress` pour la recette native du parcours ; l’assemblage du ZIP suit dans D5.03. U2.06 reste à organiser plus tard, avec 29 tâches vérifiées / 23 planifiées et affectations IA/efforts inchangées.


Le [ZIP autonome D5.03](../verification/implementation-d503-2026-10-13/README.md) assemble les pièces gelées relues, profil, provenance, décisions, PDF et fiches de pliage. L’inspection fonctionne après déplacement sans projet source et compare également les artefacts reconstruits aux pièces approuvées. Les paquets revue/devis historiques restent disponibles. La liaison des fiches au contexte approuvé et leurs libellés français sont contrôlés. 1 633 tests Python, 416 frontend et 21 Rust passent avant la correction isolée de présentation ; 29 tests paquet et 17 contrats repassent ensuite. Construction et empreintes finales sont vérifiées. D5.03 reste `planned` / `in_progress` pour les portes natives ; préparation/reprise et téléchargement suivent dans D5.04/D5.05. U2.06 reste à organiser plus tard, avec 29 tâches vérifiées / 23 planifiées et affectations IA/efforts conservées.


La [reprise des exports D5.04](../verification/implementation-d504-2026-10-13/README.md) conserve des préparations liées aux pièces et aux deux accords, publie les ZIP exclusivement et peut terminer explicitement les copies après interruption, sans reconstruire le paquet. Un résultat incertain ou créé par une autre action n’est pas présenté comme courant. Annulation, conflits, deux écrivains et restauration sont contrôlés ; 1 651 tests Python, 418 frontend et 21 Rust passent, avec 18 cas export issus de la suite complète. Construction finale et sources sont vérifiées. D5.04 reste `planned` / `in_progress` pour la recette native du parcours ; téléchargement/transmission suit dans D5.05. U2.06 reste à organiser plus tard ; 29 tâches vérifiées / 23 planifiées et affectations IA/efforts conservées.
