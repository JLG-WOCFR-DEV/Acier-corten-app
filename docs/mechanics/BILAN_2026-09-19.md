# Bilan du premier incrément exécuté

19 septembre 2026 — environnement macOS ARM64, Python 3.14.6, Linux via Docker/Colima. Les mesures ci-dessous proviennent des fichiers conservés dans `artifacts/`. Elles concernent des fixtures synthétiques, sans acceptation atelier ni qualification mécanique.

## Résultat livré

Le worker fonctionne en ligne de commande : PNG/JPEG → silhouette SVG → géométrie en mm → découpage en 1 à 3 panneaux → contrôles → DXF exporté puis relu → rapport HTML/JSON. Il calcule la masse et la longueur de coupe, bloque les îlots détachés, signale des détails fins et peut produire un maillage Gmsh.

**37 tests automatisés passent** sur les unités, masses, topologie, courbes, remplissages, entrées refusées, triptyques, DXF et PNG. Le rapport botanique a également été ouvert dans Chromium avec Playwright et contrôlé visuellement. Capture conservée localement dans `output/playwright/botanical-report.png`.

[Ouvrir la démonstration](artifacts/demo-02/index.html) · [Mesures brutes](artifacts/demo-02/summary.json) · [Installer et reproduire](README.md).

## Géométrie, DXF et performance

Neuf entrées produisent onze panneaux. Dix DXF de revue ont été exportés, relus et comparés avec succès dans la tolérance de 0,15 mm. Le cas contenant un îlot détaché ne reçoit aucun DXF. Huit des dix maillages exécutés passent les contrôles élémentaires ; deux sont refusés pour angles très petits.

| Cas | Temps total observé, maillage inclus | Résultat notable |
|---|---:|---|
| Plaque pleine | 0,28 s | Masse analytique 38,151 kg à 900 × 1 800 × 3 mm ; maillage accepté |
| Trous ronds | 0,98 s | 20 960 triangles ; DXF relu |
| Botanique | 0,27 s | DXF relu ; maillage refusé, angle minimal 0,177° |
| Îlot détaché | < 0,01 s | Géométrie rejetée ; aucun DXF |
| Pont fin | 0,21 s | Avertissement géométrique ; maillage accepté ne levant pas cet avertissement |
| Fentes longues | 0,25 s | 3 520 triangles ; DXF relu |
| Motif dense | 12,18 s | 120 348 triangles ; point de performance à améliorer |
| Triptyque | 1,96 s | Trois DXF relus ; troisième maillage refusé, angle minimal 0,060° |
| Image PNG | 0,53 s | Vectorisation, neuf évidements conservés, DXF relu et maillage |

Il s'agit d'une exécution par cas, pas d'un benchmark statistique ni d'un engagement de latence. Le temps comprend imports, contrôles, export/relecture et maillage ; les données du maillage sont détaillées séparément dans chaque rapport. Aucune conclusion GPU ne peut être tirée de ces seules mesures.

Le seuil d'angle de 1° est un filtre expérimental, pas un critère suffisant de qualité éléments finis. Les deux refus sont conservés pour guider le travail sur le maillage ; le logiciel ne lisse pas automatiquement le dessin pour les masquer. Les règles de finesse restent provisoires et les SVG complexes provenant d'Illustrator ne sont pas encore couverts.

## Première expérience mécanique : CalculiX

CalculiX 2.20, paquet Debian ARM64, a réellement exécuté trois calculs élastiques statiques. Bande pleine de **30 × 300 × 3 mm**, bord inférieur encastré, pression normale uniforme de **0,00001 MPa**, E = 210 000 MPa, ν = 0,3. Éléments coques S6 avec nœuds intermédiaires partagés. Poids propre, vent réel, assemblages, plasticité et procédé de découpe exclus de ce cas.

| Taille de maille cible | Flèche maximale absolue | Écart à l'approximation poutre | Défaut de bilan des forces |
|---|---:|---:|---:|
| 15 mm | 0,02099873 mm | 2,01 % | 0,516 % |
| 7,5 mm | 0,02108434 mm | 1,61 % | 0,328 % |
| 3,75 mm | 0,02112752 mm | 1,40 % | 0,175 % |

La variation entre les deux derniers maillages est de **0,204 %**. La formule de poutre d'Euler–Bernoulli sous charge répartie donne ici 0,02142857 mm (`δ = 1,5 p L⁴ / E t³`). C'est une approximation de bande élancée, **pas la solution exacte du problème de coque de largeur finie avec effet de Poisson et encastrement**. Ces résultats sont encourageants pour l'intégration, mais ne qualifient ni le modèle ni un panneau Corten. Aucun seuil d'acceptation d'ingénierie n'a été approuvé avant ces essais ; les chiffres sont donc présentés comme observations.

[Résultats numériques extraits](artifacts/solver-study/calculix-summary.json). Jeux d'entrée, maillages, journaux, déplacements et réactions sont conservés sous `artifacts/solver-study/beam-*/`.

## Comparaison Code_Aster : non achevée

Deux difficultés de plateforme ont été observées :

1. L'image historique `codeastersolver/codeaster-seq`, épinglée au digest `55632a…24646`, possède une configuration pointant vers des fichiers absents. Journal conservé dans `artifacts/solver-study/beam-15/solver/aster/`.
2. L'image Simvia 18.1.0, digest `4629a2…e4435`, trouve `run_aster` mais son Python plante avec un code 139 sous émulation x86 sur ce Mac ARM. Le conteneur d'essai a été arrêté après constat ; [diagnostic conservé](artifacts/solver-study/aster-platform-failure.json).

**Aucun résultat mécanique Code_Aster n'a été obtenu.** Le jeu DKT est préparé, mais son exécution complète et la comparaison intersolveurs restent à vérifier sur Linux x86 natif. Cela ne démontre pas une limitation intrinsèque de Code_Aster. Ne pas choisir définitivement CalculiX sur la seule facilité de lancement locale.

## Incidents résolus et limites

- VTracer 0.6.15 a planté avec les arguments nommés sous Python 3.14 ; l'appel positionnel fonctionne et le cas PNG est maintenant couvert par un test. La conversion native est isolée dans un processus avec délai maximal.
- Les montages de dossiers `/Volumes/…` n'étaient pas visibles dans la VM Docker. Le runner utilise un flux d'archive contenant uniquement les fichiers d'essai, sans accès au projet complet ni au réseau.
- Une sortie CalculiX sans fichier d'entrée peut retourner un code processus trompeur. Le runner exige aussi le marqueur de fin et l'absence d'erreur, puis le script de synthèse exige les tables de déplacement et de réaction.
- Les versions principales Python sont épinglées ; `requirements.lock` décrit l'environnement exécuté. La chaîne de construction des conteneurs doit encore être figée et qualifiée pour une distribution professionnelle.

## Décision de suite

Continuer le prototype sur Mac. Prévoir Linux x86 CPU pour achever la comparaison Code_Aster avant toute décision GeForce. Les priorités sont désormais les **vrais motifs, les deux cas de maillage refusés, le profil atelier Oxymax et un montage mécanique défini**.

Tauri, la génération d'image par API, les corrections automatiques, les calculs sur panneaux perforés et les essais physiques restent dans la [roadmap IA / effort](PLAN_EXECUTION.md). Ce premier incrément est une preuve d'intégration partielle, pas la fin du jalon de faisabilité et encore moins une V1 commercialisable.

## Publication du 20 septembre 2026

L’application se nomme désormais **Acier-corten-app**. Le guide [Linux / ARM](docs/LINUX_ARM.md) et les workflows GitHub complètent ce bilan historique. Les rapports du 19 septembre conservent leur ancien libellé OXYPANEL. Les maillages volumineux et certains fichiers temporaires restent locaux ; les scripts permettent de les régénérer.

Mise à jour : 43 tests, les neuf cas de démonstration et CalculiX passent désormais sur les runners Linux x86 et ARM. Code_Aster a exécuté et exporté un premier calcul sur Linux x86 natif ; son intégration ARM reste bloquée par l'image scientifique x86 sous émulation. Résultats et liens des vérifications dans le guide Linux / ARM ci-dessus.
