# PRO88 — le résidu reste sensible au raffinement des bords

27 septembre 2026. Deux calculs terminés, sans avertissement enregistré. La variation résiduelle entre les deux maillages les plus fins descend à **1,649 %**, mais dépasse encore le seuil préalable de **1 %**. Statut local : `not_converged`. Ce résultat ne permet pas d’annoncer une vue de pli permanent validée dans le produit.

![Déplacements centraux et critère sur le champ commun](../verification/pro88-spatial-followup/convergence.png)

## Cas, comparaison et résultat

Même plaque fictive 20 × 20 × 1 mm, pression 4 MPa puis zéro, E 210 000 MPa, ν = 0, plasticité parfaite à 250 MPa et faces latérales encastrées. Le pas initial/maximal est 0,025 pour les trois niveaux ; la référence PRO79 est relue, sans nouveau calcul. Les bruts, l’image et les entrées sont vérifiés par empreintes.

| Éléments C3D20 | Largeur de cellule extérieure | UZ central sous charge | UZ central après décharge |
|---|---:|---:|---:|
| 1 176, PRO79 relu | 0,25 mm | −50,93638 µm | −3,440848 µm |
| 1 536, nouveau | 0,125 mm | −51,03566 µm | −3,534214 µm |
| 1 944, nouveau | 0,0625 mm | −51,09889 µm | −3,593471 µm |

Les cellules extérieures X/Y sont seules subdivisées ; le maillage intérieur et les six couches dans l’épaisseur restent identiques. Comparaison sans interpolation sur 17 positions physiques communes : première variation chargé/résiduel **0,1945 % / 2,6418 %**, puis **0,1237 % / 1,6490 %**. La normalisation et le seuil n’ont pas été modifiés après observation.

Le contrôle de `.sta` confirme **80 incréments acceptés** par nouveau calcul, pas maximal réellement suivi **0,025**, charge et décharge complètes. Les champs imprimés restent limités aux deux fins de phase ; aucun historique nodal à 80 instants n’est revendiqué pour PRO88. Les défauts normalisés maximaux des bilans valent **4,215 × 10⁻⁸** pour les forces et **3,303 × 10⁻¹⁷** pour les moments.

## Surface calculée conservée

![États réellement calculés, sous charge puis déchargé](../verification/pro88-spatial-followup/loaded-unloaded.png)

Le niveau le plus fin fournit une surface facettisée de **3 242 nœuds et 6 480 triangles**. Tous les déplacements XYZ proviennent des nœuds réellement calculés ; sondes, appuis et complétude sont contrôlés. Les amplifications du graphique sont explicitement différentes : ×20 sous charge, ×200 après décharge. Les couleurs représentent UZ, pas les contraintes. Les champs numériques non amplifiés et les bruts restent dans `artifacts/pro88-spatial-followup-2026-09-27/`.

Ces surfaces restent des diagnostics expérimentaux distincts des résultats de coque et des projets utilisateur. Aucune intégration à la galerie vérifiée, aucune qualification de matériau Corten, de cadre, de fixation ou de panneau réel. Aucune fatigue ni grande rotation simulée.

## Vérification complémentaire du pas à maillage fixe

Relecture après calcul du niveau 1 536 de PRO77 (pas 0,05) contre PRO88 (pas 0,025), topologies identiques et référence empreintée. La variation normalisée vaut **0,0334 %** sous charge et **0,4916 %** sur le résidu. Sur les **41 472 points d’intégration** communs, la variation de PEEQ vaut 0,6796 % à charge maximale et 0,6153 % après décharge ; le plus grand écart de composante de contrainte vaut 0,9015 % de l’échelle 250 MPa.

Il s’agit d’un diagnostic complémentaire a posteriori, pas d’une nouvelle porte d’acceptation ni d’un contrôle temporel du niveau 1 944. Les erreurs ne sont ni soustraites ni cumulées pour faire passer le seuil spatial. [Données et empreintes](../verification/pro88-spatial-followup/temporal-level2-diagnostic.json).

## Code, tests et coût borné

- Constructeur expérimental : plafond explicite étendu à 1 944 ; défaut toujours 1 024. Niveaux historiques inchangés. Nouveau module limité aux deux niveaux prévus.
- Lanceur : préparation séparée, sources et références empreintées, mêmes images, arrêt au premier échec, aucune relance d’une tentative existante. Étude incomplète jamais convergée.
- **93 tests ciblés réussis** sur l’hôte : imbrication, volume de 400 mm³, travail virtuel de la pression, positions communes, cas refusés, extraction, bilans et arrêt sans relance. Tests Docker/Python 3.12 non répétés dans ce lot.
- Temps solveur conteneurs compris : **340,52 s + 488,45 s = 828,97 s**, sous les budgets préalables 480/600 s, 2 CPU et 3 Gio. Aucun troisième calcul. La première lecture du vérificateur a rencontré un chemin relatif ; corrigé en résolution absolue, sans recalcul mécanique.
- Figures Matplotlib inspectées visuellement. Dépendance de tracé installée dans un environnement isolé sous `artifacts/`, sans modification des dépendances du worker.
- Pas de modification de l’interface ou du paquet Linux installé PRO87. Pas d’escalade Astra ; Grok non lancé, accord d’envoi à xAI toujours en attente.

[Protocole préalable](../mechanics/PRO88_SPATIAL_FOLLOWUP_PROTOCOL.md), [vérification et empreintes brutes](../verification/pro88-spatial-followup/verification.json), [étude complète légère](../verification/pro88-spatial-followup/study.json), [tests](../verification/pro88-spatial-followup/tests.log).

## Reproduction et suite

Préparer avec `scripts/run_spatial_followup.py --out DOSSIER_NEUF`, puis `--run-prepared`. Les limites et empreintes sont conservées avant exécution. `scripts/verify_spatial_followup.py --study DOSSIER/study.json --out VERIFICATION.json` relit sans solveur. `scripts/compare_spatial_followup_time.py` reproduit le diagnostic de pas sur les chemins de référence documentés. Les scripts `plot_spatial_followup.py` et `plot_plate_surface.py` tracent uniquement les données disponibles.

La porte PRO-6.4 reste ouverte : poursuivre un diagnostic borné du résidu et examiner séparément le maillage intérieur et l’épaisseur avant une conclusion globale. Ne pas augmenter automatiquement les ressources ou enchaîner les raffinements jusqu’à obtenir un seuil favorable. Les captures de diagnostic sont disponibles ; l’affichage produit chargé/déchargé reste conditionné aux preuves mécaniques prévues. La recette native Linux et l’accessibilité peuvent avancer indépendamment. Mac exclu.
