# Images ChatGPT à mettre en conformité laser

Déposez ici les PNG créés dans ChatGPT (un fichier par essai, nommé d'après le brief : `feuillage-1.png`, `bambou-2.png`…).
Les sous-dossiers d’essais restent locaux (`.gitignore` de ce dossier) : seuls les rapports, comparaisons et prompts cités ci-dessous sont versionnés, ajoutés avec `git add -f`. Les PNG d’origine ne le sont pas.

## Prompt à donner à ChatGPT

> Dessin de claustra pour découpe laser, vue de face, carré. Aplats noir pur sur fond blanc pur, aucun dégradé, aucune ombre,
> aucune texture, aucun trait fin. Une seule pièce de métal noir connectée par de larges liaisons au cadre noir épais qui
> entoure l'image. Formes arrondies et épaisses, ouvertures larges. Motif : *votre brief*.

L'application ne se fie pas à ce prompt : elle vérifie et corrige elle-même (`oxypanel.conformance`).
Il sert seulement à réduire le nombre de corrections.

## Lancer le banc d'essai

```bash
PYTHONPATH=src .venv/bin/python scripts/benchmark_conformance.py /chemin/nouveau-dossier --images benchmarks/claustras-oxymax/raster
```

Le dossier de sortie (qui ne doit pas exister) reçoit `rapport.json`, un SVG par image analysée et `comparaison.png`
(dessin vectorisé d'origine · version corrigée, métal ajouté en rouge · constats géométriques restants cerclés).
Une seule image, avec son rapport en JSON :

```bash
PYTHONPATH=src .venv/bin/python -m oxypanel.conformance image.png sortie.svg --width-mm 400 --height-mm 400 --bridge-mm 8
```

## Lire le rapport

- `before_codes` et `remaining_codes` listent les types de constats géométriques avant et après correction. `all_remaining_codes` inclut aussi les autres alertes, comme la densité de coupe.
- `changed_area_percent_of_panel` donne la surface modifiée en pourcentage du panneau entier et inclut le cadre ajouté. `changed_area_percent` et `max_deviation_mm` prennent pour référence le dessin vectorisé avec son cadre complété.
- `targeted_repair_percent_of_panel` mesure les retouches supplémentaires après la première passe géométrique. Le moteur limite ces retouches à 2,5 % du panneau, en plus de l’aire de métal nécessaire pour atteindre le repère d’ajour.
- `bridges_added`, `stems_widened` et `rounds` décrivent les corrections tentées. Le rapport conserve le message des retouches que le lecteur SVG refuse.
- `vectorization` indique le tracé employé. Si VTracer produit un dessin refusé, le banc reconstruit les contours des pixels noirs du masque et relit le SVG obtenu. Le rapport donne alors le motif du refus initial et l’écart entre le masque et ce tracé de secours, avant les corrections laser.

Les seuils sont ceux du brief de l'application (pont 8 mm, ouverture 3 mm, bordure 20 mm), provisoires tant qu'Oxymax ne les a pas confirmés.

## Recherche automatique de renforts · 16 décembre 2026

L’application cherche des ponts, des congés et des épaississements locaux à partir du point le plus mobile. Elle crible les candidats avec CalculiX et vérifie la géométrie retenue sur des mailles de 3 et 2 mm. Sur le bambou, un seul pont vers le cadre fait passer la flèche de 0,404 à 0,173 mm, mieux que la nervure manuelle (0,279 mm). Sur 02-ramures, un pont placé à l’endroit du premier raccord manuel suffit à passer sous la limite comparative : 0,190 → 0,128 mm. Une seconde phase corrige ensuite les quatre avertissements de découpe du dessin : col étroit, érosion, densité de coupe et ajour. Le SVG final passe le contrôle sans constat, à 0,127 mm. En visant 0,0955 mm, la valeur de la variante manuelle, trois ponts et quatre corrections atteignent 0,101 mm, également sans constat. [Méthode, résultats et limites](recherche-renforts-2026-12-16/README.md) Sur les six dessins en échec du comparatif hybride, la recherche en fait accepter cinq, contre un pour ChatGPT Image et trois pour ComfyUI : elle ferme désormais les cols d’ouverture par un pont. Seul 03-bambou reste refusé, pour sa densité de coupe. Elle fonctionne aussi sur un panneau de 900 × 1 800 mm du catalogue, avec des mailles adaptées à la mémoire du calcul.

## Réinsertion vectorielle des retouches IA · 15 décembre 2026

Les retouches ChatGPT et ComfyUI du 25 novembre ont été rejouées sans nouvelle génération, en réinsérant les contours vectoriels d’origine hors du masque au lieu de recomposer les pixels. Après correction du contact au bord du masque des ramures, les 22 SVG sont lisibles. La médiane du changement hors masque par tour passe de 0,579 % à 0,033 % du panneau. Les reprises acceptées passent de 4 à 3 sur 12. Le banc contrôle aussi la dérive cumulée depuis l’original. [Méthode, résultats et limites](reinsertion-vectorielle-2026-12-15/bilan.md)

## Gabarit et retouche ciblée du bambou · 2 décembre 2026

Sur une paire de tirages avec le même prompt, le gabarit réduit de 60 % le métal manquant dans le cadre. Les deux variantes restent refusées. Les deux essais de retouche aggravent le manque de métal dans la réserve visée, y compris avec une consigne cotée. Le banc isole aussi l’effet du passage par le PNG de retouche à 533 px. [Méthode, résultats et fichiers](bambou-gabarit-2026-12-02/README.md)

## Essai sur cinq PNG ChatGPT du 25 novembre 2026

Les vagues passent sans alerte. Le treillis passe les contrôles géométriques et garde une alerte de densité de coupe. Le feuillage garde un constat de coupes rapprochées et une alerte de densité. La vectorisation refuse le bambou et les ramures. La surface retouchée vaut 7,19 % du panneau pour les vagues, 11,53 % pour le feuillage et 26,77 % pour le treillis.

[Prompts et dossier des PNG d’origine](chatgpt-2026-11-25/prompts.md) · [Premier passage](resultats-chatgpt-2026-11-25/rapport.json) · [Rapport après correction](reprise-chatgpt-2026-11-25/rapport.json) · [Comparaison des trois SVG analysés](reprise-chatgpt-2026-11-25/comparaison.png)

Après correction de la vectorisation, les cinq PNG produisent un SVG relu. Le tracé de secours modifie 0,462 % de la surface du masque du bambou et 0,403 % pour les ramures. Après les corrections laser, le bambou conserve des coupes rapprochées et une alerte de densité. Les ramures conservent des coupes rapprochées, du métal mince, une séparation à l’érosion et des alertes de densité et d’ajour. Les SVG des trois autres motifs sont identiques au passage précédent.

[Rapport des cinq motifs](reprise-vectorisation-2026-11-25/rapport.json) · [Comparaison avant et après correction](reprise-vectorisation-2026-11-25/comparaison.png)

Lors de la reprise du bambou et des ramures, les cinq SVG passent les contrôles géométriques. Le bambou, les ramures, le feuillage et les vagues sortent sans alerte. Le treillis garde une alerte de densité de coupe. Les retouches supplémentaires touchent 1,77 % du panneau pour le bambou et 8,20 % pour les ramures. L’ajour des ramures passe de 57,96 % à 49,77 %. Par rapport au tracé d’origine, cadre compris, les surfaces modifiées atteignent 25,55 % pour le bambou et 29,25 % pour les ramures.

[Rapport des retouches](retouches-finales-2026-11-25/rapport.json) · [Comparaison des dessins avant et après correction](retouches-finales-2026-11-25/comparaison.png)

## Treillis et flexion sous poids propre · 25 novembre 2026

Les cinq PNG ont été vectorisés à nouveau et les cinq SVG écrits sur disque relus par le contrôle de découpe. Les quatre autres SVG ont la même empreinte SHA-256 que lors du passage précédent. Pour le treillis, le maximum local sur fenêtre de 150 mm descend de 73,57 à 56,94 m/m². Le seuil expérimental est de 60 m/m². Sa calibration thermique reste à réaliser avec l’atelier.

La relecture de la feuille de route par Fable 5.2 a conduit à conserver le pas et les 84 ouvertures, à viser une marge de 5 % sous le seuil, à comparer les empreintes des témoins et à vérifier l’équilibre et la sensibilité au maillage avant d’afficher la flèche. En arrondissant les angles et en élargissant les barres, le dessin corrigé conserve ses diagonales. L’ajour descend de 41,97 à 28,76 %. Le déplacement maximal du centre d’une ouverture est de 0,63 mm après arrondi au centième supérieur. La retouche porte sur 13,22 % du panneau par rapport au SVG précédent.

[Rapport du banc](treillis-physique-2026-11-25/rapport.json) · [Comparaison et empreintes des cinq SVG](treillis-physique-2026-11-25/physique/controle-svg.json)

### Étude mécanique

Le panneau de 400 × 400 × 3 mm repose à plat sur un appui simple bilatéral périphérique. La coque linéaire élastique reçoit une gravité de 9,80665 m/s² suivant −Z. La simulation utilise E = 210 GPa, ν = 0,30 et ρ = 7 850 kg/m³. Ce montage idéal retient les coins. Un montage réel permettant leur soulèvement peut donner une autre flèche.

| Dessin | Maille nominale | Masse | Flèche normale extrême |
| --- | ---: | ---: | ---: |
| Précédent | 3 mm | 2,187 kg | −0,06683 mm |
| Corrigé | 6 mm | 2,685 kg | −0,06174 mm |
| Corrigé | 3 mm | 2,685 kg | −0,06186 mm |

Sur la maille fine, le maximum se trouve à X = 194,68 mm et Y = 195,13 mm dans le repère mécanique. La réaction verticale de +26,32603 N équilibre le poids appliqué de −26,32603 N. L’écart sur la flèche entre les maillages est de 0,19 %. Les contraintes, un éventuel pli permanent et le voile de découpe restent à qualifier. Aucune mesure sur pièce n’a été fournie.

La bibliothèque de l’application donne accès au cas CalculiX sous **Démonstrations et exemples techniques → Treillis · flexion sous son poids**. Les couleurs indiquent |Uz| en millimètres réels. L’amplification agit sur la forme affichée. Les relevés détaillés contiennent les empreintes des dessins, de l’image solveur et des manifestes.

[Résultats mécaniques](treillis-physique-2026-11-25/physique/poids-propre.json) · [Échelle réelle](treillis-physique-2026-11-25/physique/reelle.png) · [Déformée amplifiée](treillis-physique-2026-11-25/physique/amplifiee.png)

Pour rejouer le banc depuis la racine du dépôt, choisir un nouveau répertoire de sortie.

```sh
PYTHONPATH=src .venv/bin/python scripts/benchmark_conformance.py /tmp/claustras-relecture \
  --images benchmarks/claustras-oxymax/raster/chatgpt-2026-11-25 \
  --reference benchmarks/claustras-oxymax/raster/retouches-finales-2026-11-25
```

Les trois entrées du solveur sont conservées avec leur géométrie. Exemple pour rejouer le treillis corrigé sur la maille fine avec l’image Docker `oxypanel-calculix:2.20` et un nouveau répertoire de résultats.

```sh
.venv/bin/oxypanel mechanical-run --solver calculix \
  --case benchmarks/claustras-oxymax/raster/treillis-physique-2026-11-25/physique/cas/corrige/maille-3.json \
  --out /tmp/treillis-corrige-3mm
```

### Bambou et ramures sous leur poids propre

Les deux SVG corrigés ont été simulés avec les mêmes paramètres que le treillis. Le panneau de 400 × 400 × 3 mm est à plat sur quatre appuis périphériques bilatéraux. La seule charge appliquée est la gravité selon −Z. La matière du banc est un acier élastique de masse volumique 7 850 kg/m³, de module 210 GPa et de coefficient de Poisson 0,30.

| Motif | Masse | Poids | Descente maximale, maille 6 mm | Descente maximale, maille 3 mm | Centre du maximum (X, Y) | Part du métal au-delà de 0,10 mm |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Bambou | 2,115 kg | 20,74 N | 0,40375 mm | 0,40441 mm | 327,8 et 142,6 mm | 21,98 % |
| Ramures | 1,893 kg | 18,56 N | 0,13086 mm | 0,13128 mm | 242,2 et 223,6 mm | 2,19 % |

L’origine est le coin inférieur gauche vu de face. Le bambou descend le plus à la pointe de la grappe de feuilles inférieure droite. Les deux zones de contrainte moyenne la plus élevée se suivent à son attache, entre X = 175 et 200 mm et Y = 125 et 175 mm. Sur les ramures, le maximum de déplacement se trouve sur un rameau libre, juste à droite et au-dessus du centre. Deux zones plus sollicitées ressortent au coin supérieur gauche du cadre et au raccord de la branche à droite du tronc (X = 225 à 250 mm, Y = 150 à 175 mm). Le résultat du coin dépend directement des conditions d’appui.

Pour les surfaces, le seuil de 0,10 mm sert à comparer les dessins. Le champ de déplacement normal est interpolé linéairement entre les sommets de chaque triangle et la fraction de surface au-dessus du seuil est pondérée par l’aire du triangle. Pour les zones sollicitées, les éléments sont regroupés par leur centre dans des cases de 25 × 25 mm. On compare la moyenne, pondérée par l’aire, de l’enveloppe de von Mises des éléments dans chaque case contenant au moins 80 mm² de métal. Les deux premiers emplacements de chaque motif sont les mêmes sur les deux maillages. La comparaison porte sur la flexion élastique dans le montage simulé. Le voile thermique, le pli permanent et la résistance des attaches réelles restent à qualifier.

[Vue 3D des deux motifs](treillis-physique-2026-11-25/physique/bambou-ramures/flexion-3d.png) · [Cartes de déplacement](treillis-physique-2026-11-25/physique/bambou-ramures/zones-flexion.png) · [Cartes de contrainte](treillis-physique-2026-11-25/physique/bambou-ramures/sollicitations.png) · [Résultats et empreintes](treillis-physique-2026-11-25/physique/bambou-ramures/resultats.json)

Dans la bibliothèque de l’application, ouvrir **Démonstrations et exemples techniques → Bambou et ramures · comparer la flexion**. Le sélecteur change le motif en conservant l’amplification et l’échelle des couleurs de la carte de flèche. Les figures utilisent une amplification ×100 et une échelle commune de 0 à 0,41 mm. Pour rejouer les quatre cas, la commande `mechanical-run` ci-dessus accepte les entrées de [bambou](treillis-physique-2026-11-25/physique/bambou-ramures/cas/bambou) et de [ramures](treillis-physique-2026-11-25/physique/bambou-ramures/cas/ramures).

### Bambou renforcé · comparaison avant et après

Une nervure d’environ 10 à 14 mm de largeur relie le feuillage inférieur droit à la grappe au-dessus. Son axe suit les points (270, 156), (269, 167), (264, 180) et (262, 198) mm dans le repère mécanique du panneau. Les raccords sont arrondis. Cette liaison partage une ouverture existante en deux. La différence symétrique représente 0,195 % du panneau par rapport au SVG du bambou initial. La masse supplémentaire est de 7,28 g.

Sur la maille de 6 mm, un élargissement de la seule attache donne une descente maximale de 0,336 mm. Le renfort élargissant aussi la tige donne 0,288 mm. La liaison retenue donne 0,279 mm et concentre la retouche entre les deux grappes. Les candidats dont le maillage a été refusé sont identifiés dans les résultats.

| Maille de 3 mm | Bambou initial | Bambou renforcé |
| --- | ---: | ---: |
| Masse | 2,1146 kg | 2,1219 kg |
| Descente maximale | 0,4044 mm | 0,2791 mm |
| Position du maximum depuis le coin inférieur gauche | (327,8 ; 142,6) mm | (324,6 ; 99,2) mm |
| Métal dont la descente dépasse 0,20 mm | 7,57 % | 4,77 % |
| Contrainte moyenne dans la case de l’ancienne attache, X 175–200, Y 125–150 mm | 4,68 MPa | 3,65 MPa |
| Pic de von Mises extrait | 11,43 MPa | 6,57 MPa |
| Ajour | 43,88 % | 43,69 % |

Les deux variantes reprennent la plaque de 400 × 400 × 3 mm à plat sous son seul poids, avec appuis bilatéraux sur les quatre côtés. Le poids du bambou renforcé vaut 20,8088 N. Le calcul fin retrouve cette valeur en réaction verticale. La flèche renforcée varie de 0,19 % entre les mailles de 6 et 3 mm. Le pic de contrainte varie de 6,14 à 6,57 MPa et dépend du maillage. La zone de 25 mm présentant la plus forte contrainte moyenne s’est déplacée plus bas sur la tige (X 150–175, Y 100–125 mm). Le contrôle du SVG final ne signale aucun défaut. Le maximum local de densité de coupe est de 59,45 m/m² pour le seuil provisoire de 60 m/m².

Dans **Bibliothèque → Démonstrations et exemples techniques → Bambou renforcé · matière et debug 3D**, le panneau s’ouvre sur le rendu texturé. **Debug mécanique** donne accès aux appuis, au poids, au champ de contraintes ou de déplacement et à l’amplification. Les deux variantes partagent les échelles de couleur dans cette étude. Les vues de diagnostic conservées utilisent une amplification ×100. L’aspect Corten est illustratif. La simulation élastique et le contrôle de dessin précèdent la qualification atelier sur pièce.

[SVG renforcé](treillis-physique-2026-11-25/physique/bambou-renforce/bambou-renforce.svg) · [Détail du renfort](treillis-physique-2026-11-25/physique/bambou-renforce/detail-renfort.png) · [Jeux de résultats](treillis-physique-2026-11-25/physique/bambou-renforce/resultats.json) · [Entrée CalculiX, maille de 3 mm](treillis-physique-2026-11-25/physique/bambou-renforce/cas/maille-3.json)

### Comparer les retouches de masques IA

Depuis **Décrire une idée → Préparer le prompt → Créer un masque PNG**, le prompt reprend les dimensions, la cible de métal noir, le cadre, les ponts et les zones à préserver. Dans l’application installée, **Importer le PNG avec ce brief** conserve le PNG original, son empreinte, le texte, les seuils et la cible. L’analyse compare l’occultation du panneau vectorisé à cette cible. Les captures 3D servent ensuite à examiner les charges et les déplacements.

Pour décider d’un essai hybride, figer les cinq briefs du corpus puis générer trois images indépendantes par brief. À partir de chacun de ces quinze PNG, comparer les mêmes interventions :

1. Mesurer le premier jet avec la vectorisation et le contrôle laser.
2. Appliquer la mise en conformité déterministe existante au premier jet.
3. Sur les images encore en défaut, comparer une retouche ChatGPT et une retouche ComfyUI. Partir du même masque local issu des constats, conserver le dessin original hors masque et appliquer ensuite la même mise en conformité dans les deux cas.

Limiter les retouches à deux tours. Archiver pour chaque essai le prompt, le PNG source et son empreinte, le masque de retouche, les seuils et le SVG final. Pour ComfyUI, enregistrer aussi le workflow, les modèles avec leurs empreintes et la graine. Déclencher le chrono au premier constat et l’arrêter au premier SVG qui passe les contrôles. Fixer un plafond de 15 minutes par reprise. Pour un abandon, consigner le temps réellement passé, compter un échec et affecter les 15 minutes au calcul du temps médian. Comparer par paire le nombre de zones encore en défaut, la surface de métal changée hors de la zone demandée et la flèche avec mêmes matière, épaisseur, appuis et charge.

Critère proposé avant campagne : retenir le parcours hybride s’il réduit d’au moins 25 % le temps médian des reprises, avec au moins autant de dessins acceptés, au plus 1 % du panneau modifié hors masque et une flèche dans la limite fixée avant tirage. Pour ce comparatif logiciel, prendre la flèche du SVG de référence de chaque motif dans le même montage, augmentée de max(0,02 mm ; 5 % de sa valeur absolue). Consigner ces cinq limites avant les essais. Publier les quinze résultats avec les échecs. Ces seuils de décision concernent le processus logiciel.

Résultat de cette campagne (25 novembre 2026) : [bilan du comparatif ChatGPT et ComfyUI](comparatif-hybride/bilan.md). Sur dix nouveaux tirages ChatGPT, sept passent la géométrie et quatre la simulation après la mise en conformité automatique ; sur les six dessins encore en défaut, la retouche par masque en a fait accepter 1 avec ChatGPT et 3 avec ComfyUI (deux tours au plus). Les champs bruts de simulation (`.npz`) restent hors Git et se régénèrent avec les scripts du banc.
