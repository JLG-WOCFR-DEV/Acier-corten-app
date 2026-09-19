# Roadmap IA / effort — exécution

19 septembre 2026. Les jours-personnes ci-dessous représentent du travail humain avec assistance IA ; ils ne sont ni du temps de calcul ni une conversion du nombre de lignes écrites. Les résultats exécutés sont consignés dans BILAN_EXECUTION.md.

## Priorité : une preuve de faisabilité reproductible

Lancer simultanément deux parcours logiques sur un corpus commun : image → géométrie → DXF relu, et géométrie → maillage → solveurs. Aucun atelier contacté ni commande de fabrication engagée. Les fixtures sont synthétiques ; les dimensions et montages réels restent à obtenir.

| Étape | Contribution IA / logiciel | Contribution humaine spécialisée | Effort prévu | État au lancement |
|---|---|---|---|---|
| A — Contrat géométrique | Écrire le worker, unités, sous-ensemble SVG/DXF, provenance | Valider conventions de coupe avec l'atelier | 3–5 j-p logiciel ; 0,5–1 j-p métier | Premier incrément exécuté |
| B — Corpus et conversion | Préparer 5–10 motifs, PNG → SVG, tests des îlots, export/relecture | Juger fidélité du motif et défauts pertinents | 4–6 j-p logiciel ; 1–2 j-p métier | Fixtures et chaîne initiale exécutées |
| C — Faisabilité mécanique | Mailler, exporter les jeux de données CalculiX/Aster, mesurer erreurs et temps | Choisir éléments, appuis, références et critères de convergence | 5–8 j-p logiciel ; 2–4 j-p ingénieur | Expériences numériques engagées |
| D — Décision de passage | Synthétiser les résultats et refus, définir le périmètre du pilote | Confirmer montage, matière, procédé et critères | 1–2 j-p logiciel ; 1–2 j-p métier | Dépend des données atelier/ingénieur |

Cette enveloppe de **13–21 j-p logiciel et 4,5–9 j-p métier** fait partie des lots 0, 1 et 3 ci-dessous ; elle ne s'ajoute pas une seconde fois au budget global. Le code exécuté aujourd'hui n'épuise pas ce travail : corpus réel, robustesse et validation indépendante restent nécessaires. Le calendrier cible du jalon est de 2–3 semaines avec disponibilité des intervenants.

## Après le jalon

| Lot | Travail livré | IA / développement | Ingénieur et atelier | Passage au lot suivant |
|---|---|---:|---:|---|
| 0 — Périmètre et architecture | Montages retenus, profil atelier, ADR, critères | 5–8 j-p | 4–6 j-p | Données explicites et inconnues identifiées |
| 1 — Géométrie industrielle | Imports, contrôles, topologie, DXF relu, pilote atelier anticipé | 15–25 j-p | 2–4 j-p | Corpus réel accepté sans modification silencieuse |
| 2 — Application de création | Tauri, images, un connecteur, retouches SVG, 1–3 panneaux, corrections | 35–55 j-p | 4–6 j-p | Parcours complet utilisable par un opérateur |
| 3 — Mécanique restreinte | Solveur retenu, maillage robuste, charges, appuis, réactions et refus hors domaine | 45–70 j-p | 18–30 j-p | Cas de référence et convergence approuvés |
| 4 — Qualification physique | Coupons, prototypes, comparaison calcul/mesure | 15–25 j-p | 10–18 j-p | Domaine d'utilisation justifié |
| 5 — Pilote professionnel | Traitement par lots, gestion des versions, distribution et offre commerciale | 20–35 j-p | 5–8 j-p | Valeur mesurée et responsabilités explicites |
| **Total** | | **135–218 j-p** | **43–72 j-p** | **178–290 j-p avant réserve** |

Avec 25 % de réserve : **222,5–362,5 j-p**, arrondis à **225–365 j-p** pour le cadrage. Cette révision ajoute de la marge sur le maillage et l'intégration mécanique ; elle reste provisoire tant que les essais réalistes et physiques n'ont pas été réalisés. Deux développeurs et un ingénieur disponible : ordre de grandeur 7–10 mois pour une V1 mécanique qualifiée sur domaine limité, pas pour la seule démonstration.

L'IA peut produire du code, des tests et des propositions de correction ; elle ne remplace pas l'établissement des cas de charge, l'acceptation atelier ou la qualification des modèles. La génération d'image via API reste interchangeable (Gemini image / Grok Imagine) ; aucun entraînement de modèle spécifique n'est prévu dans ce budget.

## Prochaines actions concrètes

1. Importer 5–10 vrais motifs originaux et mesurer le travail de nettoyage manuel.
2. Transformer les cas de maillage refusés en régressions explicites et comparer des réparations géométriques proposées, sans changement silencieux du motif.
3. Compléter le comparatif mécanique sur panneaux perforés et assemblages, avant de désigner un solveur de production.
4. Obtenir d'Oxymax nuance, stock, conventions DXF, règles de détail, planéité et pliage. Liste préparée dans ROADMAP.md ; l'envoi à l'atelier n'est pas autorisé par le simple lancement du développement.
5. Faire fixer par l'ingénieur les montages, critères de déformation, méthode vent et protocole d'essais.
6. Construire l'enveloppe Tauri sur le worker stabilisé, puis le connecteur d'images avec le compte fournisseur choisi.

Le matériel GPU reste une décision de mesure. Le traitement géométrique et les premiers calculs s'exécutent sur le Mac et sa VM Linux existante.
