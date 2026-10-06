# Déchargement progressif du coupon plein

Le banc de section permet maintenant de parcourir une décharge élastique progressive, depuis le chargement maximal jusqu’à l’état libre ou au premier seuil de plastification inverse. Le curseur conserve les déformations plastiques acquises au chargement ; consulter une étape précédente ne calcule pas de rechargement. Un moment encore appliqué et un état résiduel libre sont explicitement distingués.

Dans **Pliage atelier → Dossier matière et outillage**, joindre une courbe, ouvrir le banc puis **Parcourir la décharge du coupon**. Le moment restant, la courbure, la rotation, la déformation totale de surface et le diagramme des contraintes suivent l’étape sélectionnée. Les boutons donnent accès au chargement initial et à la dernière décharge calculable. Le tableau contient 21 états, tous dans le domaine admis.

## Calcul et arrêt du parcours

Le modèle reste celui du [banc de section](../section-bending-2026-10-04/README.md) : coupon plein, flexion pure, petites déformations et rotations, écrouissage isotrope et traction/compression symétriques supposés. Il ne représente ni outils de presse, ni ajours, ni loi cyclique calibrée, ni rupture.

Avec f la fraction de moment retiré, les états élastiques de décharge suivent M(f) = (1−f)M₀, κ(f) = κ₀−fM₀/(EI) et σ(f,z) = σ₀(z)−fM₀z/I. Les déformations plastiques sont celles du chargement initial. Pour un coupon resté élastique, l’état libre donne exactement des contraintes et une courbure nulles. Ces relations prolongent la récupération élastique du modèle uniaxial de poutre présenté par [COMSOL](https://www.comsol.com/blogs/model-residual-stresses-using-comsol-multiphysics), avec nos hypothèses et bornes propres.

Dans chaque demi-section, le seuil inverse isotrope supposé est Y(z) = max(seuil initial, σ₀(z)). La première limite élastique de décharge est le minimum de (σ₀+Y)/(M₀z/I), pour les fibres dont le dénominateur est positif, plafonné à 1. Ce rapport de fonctions affines n’a pas d’extrémum intérieur sur un intervalle de loi ; toutes les interfaces sont vérifiées, même celles absentes des 81 points du graphique. La décharge s’arrête au seuil, sans calculer de plasticité supplémentaire.

Si f maximal est inférieur à 1, le parcours conserve un moment appliqué. Les résultats résiduels complets du banc restent `null` et aucune étape au-delà du seuil n’est produite. Un appel de calcul demandant une fraction supérieure est refusé. Les réglages géométriques du panneau et son mode de répétition n’interviennent pas dans cette décharge. Les fractions ne représentent pas une durée ni une course d’outil.

Une courbe bien formée dont les nœuds de déformation totale se confondent numériquement est également refusée pour le calcul. Ce refus ne fait plus échouer l’initialisation du composant React : le dialogue reste ouvert, avec erreur et export désactivé.

## Export du rapport

Le JSON `SectionBendingLabReport` passe en version **2**. Il conserve `curve` et `result`, et ajoute :

- `units` : longueur en mm, moment en N.mm, contrainte en MPa, courbure en mm^-1, rotation en rad, déformation sans unité ;
- `unloadingPath` : statut `complete_elastic_unload` ou `stopped_at_reverse_yield`, fraction maximale admissible, puis 21 états avec leurs profils ;
- `selectedUnloadState` : l’étape affichée, qui peut différer du dernier état du parcours.

Les résultats portent toujours `qualification: not_evaluated`. Le banc ne persiste pas cet historique dans le projet et ne lit aucun ancien rapport. Le lecteur d’une version 1 doit être adapté avant de consommer la version 2. Aucun SVG/DXF ni résultat du solveur du panneau n’est modifié.

## Vérifications réalisées

| Contrôle | Résultat |
| --- | --- |
| Suite frontend complète | 207 tests réussis, zéro échec ; [journal](frontend-tests.log) |
| Calcul de section et décharge | 21 tests, dont sept ajoutés pour le parcours ; [tests](../../../desktop/tests/sectionBending.test.mjs) |
| Référence analytique | Courbure, moment et contraintes à cinq fractions de décharge, huit chargements élastiques/plastiques signés |
| Équilibre indépendant | Cinq étapes, 100 000 fibres chacune : moment intégré égal au moment restant, effort axial nul |
| Écrouissage linéaire | 32 cas de E, seuil, pente et signe ; 11 états par parcours comparés à la référence analytique |
| État plastique | Déformations plastiques de toutes les fibres conservées aux étapes intermédiaires ; état final identique au calcul résiduel existant |
| Seuil inverse | Contre-exemple à changement de pente rapide ; limite détectée entre les points affichés, parcours arrêté exactement au seuil, dépassements refusés |
| Interface React du banc | 18 scénarios réussis, dont sélection initiale/intermédiaire/finale, rapport v2, arrêt partiel et courbe numériquement inexploitable ; [recette](../../../desktop/tests/sectionBending.browser.mjs) |
| Régression des imports | Huit scénarios toujours réussis ; le comptage des points cible désormais la table matière, séparée de la table de décharge |
| Contraste | 228 textes/champs par thème sans échec ; table ouverte : 295 contrôles en clair ; saisie invalide : 184 contrôles en clair |
| Mobile | 390 × 844 px ; dialogue et banc sans débordement horizontal ; libellés SVG rendus à 12,34 px, sans texte hors de la zone du graphique |
| Construction native | TypeScript, Vite, Cargo et reçu vérifiés ; app redémarrée ; [construction](native-build.log), [démarrage](native-start.log) |

[Résultats détaillés](checks.json). Les données sont fictives. Les tests d’interface interceptent uniquement le téléchargement du rapport de recette et restaurent le stockage de leur révision ainsi que les méthodes interceptées. Le test d’import conserve sa protection contre les lectures tardives ou concurrentes.

Les interactions et mesures de styles/dimensions utilisent le navigateur T3 avec Chromium. L’outil de capture T3 a échoué dans les onglets de recette ; aucune nouvelle capture ni vérification visuelle par image n’est revendiquée. Le natif est construit et lancé, sans recette graphique complète WebKit/Tauri (`native_ui_tested: false`). Le stockage synthétique et le dialogue ont été restaurés avant la déconnexion du navigateur T3 ; le retour final à l’app principale et la remise du viewport à 1280 × 800 px n’ont pas pu être confirmés.

## Reproduire la recette

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175
```

Ouvrir `/tests/workshopBending.fixture.html`, puis exécuter dans son contexte navigateur :

```js
const {exerciseSectionBendingBench} = await import('/tests/sectionBending.browser.mjs');
await exerciseSectionBendingBench();
```

La recette accepte seulement cette page synthétique. Le calcul reste indépendant des capacités réelles d’Oxymax et de tout avis de fabrication. [Prochaines étapes du pliage atelier](../../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md).
