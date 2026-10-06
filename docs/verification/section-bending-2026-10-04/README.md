# Banc de section en flexion pure — 4 octobre 2026

Dans **Pliage atelier → Dossier matière et outillage**, joindre une courbe puis ouvrir **Banc mécanique expérimental · section pleine indépendante**. Le banc calcule un coupon rectangulaire vierge, sa première plastification, le moment sous charge et, si admissible, la courbure et les contraintes résiduelles après déchargement élastique. Le coupon reste indépendant du panneau ajouré et de son pli prescrit.

Les dimensions et la courbure sont réglables, avec diagramme des contraintes dans l’épaisseur et export JSON complet : courbe, source, hypothèses, dimensions, valeurs précises et statut `not_evaluated`. Aucun historique mécanique n’est enregistré dans le projet. Chaque réglage repart d’un état vierge ; le mode géométrique pli-dépli-repli ne calcule pas de cycle dans ce banc. Le rapport ne devient pas un fichier de fabrication et ne modifie aucun calcul du panneau.

## Modèle et bornes

Sections planes d’une bande pleine, flexion pure sans effort axial, loi uniaxiale symétrique avec écrouissage isotrope supposé. La contrainte de chaque fibre suit la courbe monotone : ε ≈ εp + σ/E, approximation en petites déformations des mesures vraie/logarithmique importées. Ce n’est pas un traitement en déformation finie : le [manuel CalculiX 2.22, sections 6.8.8 et 7.105](https://www.dhondt.de/ccx_2.22.pdf) distingue les mesures et leur utilisation dans la formulation du matériau.

Le domaine logiciel exige une déformation de surface ≤ 1 %, une rotation ≤ 0,1 rad, L/t ≥ 10 et une épaisseur dans l’intervalle de la courbe. Ces bornes délimitent le laboratoire numérique ; elles ne prouvent ni l’exactitude d’un essai réel ni une capacité atelier. Les conventions, valeurs non finies et nœuds numériques non exploitables sont refusés. Aucune extrapolation de la courbe n’est effectuée.

La contrainte axiale dépend de ε = κz. Le moment vaut b∫σz dz et I = bt³/12. L’intégration à deux points de Gauss est séparée à chaque changement de pente de la loi, rendant le moment exact pour cette loi linéaire par morceaux, à l’arrondi près. La décharge candidate soustrait EΔκz avec Δκ = M/(EI). Le seuil inverse isotrope supposé est contrôlé à toutes les interfaces de loi, et pas seulement aux points du graphique. Si une fibre plastifierait en sens inverse, seules les valeurs sous charge restent disponibles ; courbure, contraintes et résultantes résiduelles sont `null` dans le rapport.

Pour une décharge admise, la courbure résiduelle est κ − M/(EI). Le moment résiduel est intégré indépendamment et contrôlé à 10⁻⁹ du maximum du moment sous charge et du moment de première plastification. L’effort axial nul découle de la symétrie du modèle. Le graphique conserve les contraintes internes résiduelles ; un moment libre nul ne signifie pas une absence de contraintes. L’interface affiche « ≈ 0 » pour le moment résiduel numérique, tandis que le rapport conserve sa précision.

## Vérifications

| Contrôle | Résultat / preuve |
| --- | --- |
| Suite frontend | 200 tests réussis, zéro échec, dont 14 nouveaux [tests de section](../../../desktop/tests/sectionBending.test.mjs) ; [journal](frontend-tests.log) |
| Références analytiques | Élastique, première plastification, élastique parfaitement plastique, écrouissage linéaire avec Et = EH/(E+H), signes et lois d’échelle |
| Tests de la référence Python | 16 réussis, un scénario Docker désélectionné ; [journal](python-reference-tests.log) |
| Référence Python existante | Neuf cas de moment signés et profils de contraintes, conversion de signe de courbure explicite ; [fixture](../../../desktop/tests/fixtures/section-bending-reference.json) |
| Intégration indépendante | 100 000 fibres par règle du point milieu, courbe à plusieurs changements de pente ; moment et résultantes après décharge comparés |
| Refus | Rotation, déformation, dimensions, épaisseur déclarée, longueur, extrapolation, non-finis, débordements et nœuds confondus |
| Plastification inverse | Contre-exemple à changement de pente rapide, dans les deux sens ; aucune prédiction résiduelle publiée |
| Interface React | 11 scénarios réussis : zéro, inversion, champ vide, dépassement, épaisseur, remise à zéro, répétition géométrique, export, changement/retrait de courbe ; [recette](../../../desktop/tests/sectionBending.browser.mjs) |
| Régression import matière | Huit scénarios d’import, lecture concurrente et fermeture toujours réussis |
| Contraste | 205 textes/champs par thème, zéro échec après correction des cartes claires ; texte SVG ≥ 14,49 et tracés ≥ 12,01 |
| Mobile | 390 × 844 px ; largeur du dialogue et du banc sans débordement ; libellés SVG à 12,34 px rendus, sans texte tronqué ; [capture](bench-mobile-light.png) |
| Bureau | Résultats et contraintes chargées/résiduelles ; [capture](bench-desktop-dark.png) |

[Détails de recette](checks.json). Données exclusivement fictives. Les interceptions de téléchargement et le stockage synthétique ont été restaurés ; le navigateur est revenu à l’app principale, 1280 × 800 px.

La construction native et son reçu sont vérifiés, puis l’application est démarrée : [construction](native-build.log), [démarrage](native-start.log). Les interactions graphiques sont vérifiées dans Chromium via T3 ; aucune recette graphique complète WebKit/Tauri n’est revendiquée (`native_ui_tested: false`).

## Reproduction et limites

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175
```

Sur `/tests/workshopBending.fixture.html`, dans le contexte navigateur :

```js
const {exerciseSectionBendingBench} = await import('/tests/sectionBending.browser.mjs');
await exerciseSectionBendingBench();
```

La fixture Python provient de `oxypanel.bending_reference.Strip(length_mm=10)`, `reference` et `section_stress`, pour les rapports M/My −1,45, −1,25, −1, −0,5, 0, 0,5, 1, 1,25 et 1,45 ; largeur 5 mm, épaisseur 1 mm, E = 210 000 MPa, seuil 250 MPa. La courbure du banc est l’opposé de w″ dans cette référence.

Ni contact de presse, ni grande rotation, ni ajours, ni effets d’extrémité, ni anisotropie complète, ni comportement de largeur de plaque, ni effet Bauschinger identifié, ni cycle, ni endommagement ne sont représentés. ν est conservé avec la courbe, sans intervenir dans cette loi uniaxiale. Les contrôles d’identité du dossier restent séparés ; un coupon avec une courbe jointe ne qualifie pas la matière du panneau. Aucun matériau réel, repliage, effort de presse ou absence de rupture n’est validé.

[Étapes suivantes pour le pliage atelier](../../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md).
