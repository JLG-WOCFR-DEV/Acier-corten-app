# GPT Site — flambement global et décharge élastoplastique

Demande utilisateur du 16 novembre 2026 : « Ajoute aussi le flambement et les déformations permanentes dans la version GPT Site pour rendre la simulation sous le poids propre plus réaliste. » Ce travail répond à cette demande explicite ; aucun moteur mécanique natif gelé n’a été modifié.

Site publié : https://acier-corten-apercu.jewoc.chatgpt.site/ (audience publique conservée), **version 3**, commit `8c1c3afed2721fc148ec6393bdf3a4db50842126`. Le déploiement a réussi le 16 novembre 2026 à 12:59:35 UTC. Voir `publication.json` pour les identifiants exacts, l’archive et sa provenance.

Le parcours a également passé **sur l’URL publique après publication** : cycle élastique, comparaison linéaire, paramètres matériau, annulation/reprise, déformation plastique résiduelle visible en 3D et écran mobile, sans exception JavaScript. Les empreintes des ressources compressées, après décompression, correspondent aux données vérifiées. `checks.json`, `live-assets.json` et les captures WebGL jointes consignent cette vérification en production.

## Comportement livré

- Le mode non linéaire devient le choix initial. Le mode linéaire précédent reste sélectionnable pour comparaison.
- Les 38 motifs restent accessibles en 3D. Les 44 panneaux métalliques connexes disposent chacun des trois conditions d’appui. Les deux panneaux contenant des morceaux détachés restent sans calcul statique fictif.
- Épaisseur, densité, inclinaison, appuis, limite élastique, écrouissage et défaut initial sont modifiables. Les valeurs 355 MPa et H = 1 000 MPa sont des **hypothèses saisies**, pas une caractérisation certifiée du Corten. Le défaut initial vaut hauteur/1 000 par défaut, avec signe modifiable.
- Le navigateur réalise une montée progressive du poids de 0 à 100 %, puis une décharge à 0, avec conservation des appuis. Les variables plastiques sont conservées entre incréments convergés. La vue « Après décharge · permanente » affiche le véritable champ résiduel de ce modèle, pas une fraction arbitraire de la déformée chargée.
- Le défaut initial fait partie de la géométrie de référence ; il est exclu de la mesure du déplacement résiduel. L’amplification 3D ne modifie ni la physique ni l’épaisseur.
- Si un changement d’équilibre laisse une forme résiduelle sans variable plastique non nulle, l’interface l’identifie comme un autre équilibre élastique, et non comme un pli plastique.
- Le calcul se déroule dans un Web Worker annulable ; l’interface reste disponible. Un changement de motif, panneau ou calcul interrompt le travail devenu obsolète.

## Modèle et limites — à transmettre à Claude

Il s’agit d’un **modèle réduit expérimental à un mode transverse**, et non d’un solveur complet de coque non linéaire. Il enrichit réellement la physique du Site mais ne qualifie pas une pièce pour fabrication.

Pour chaque géométrie et appui, la flexion est représentée par la réponse DKT à une charge normale uniforme, normalisée en déplacement. Deux champs membranaires complètent l’espace : la réponse au poids vertical et une relaxation calculée avec la matrice membrane CST. Cette dernière résout `K χ = −∫ Bᵀ C H`, où `H = (φ,x²/2, φ,y²/2, φ,x φ,y)`. Elle évite le durcissement artificiel d’une flexion dont les déplacements dans le plan seraient bloqués.

Les trois amplitudes sont indépendantes. Avec une imperfection `b0 φ`, les déformations sont `a Bψ + c Bχ + (b² + 2 b0 b) H + z b κφ`. Le travail du poids est intégré sur **les deux champs membranaires**, ainsi que sur la flexion. La gravité est une force de direction fixe ; aucune pression suiveuse n’est ajoutée.

La flexion utilise les moments **non lissés aux trois points de Gauss DKT**, extraits par Code_Aster 18.1.0, image épinglée identique à la version linéaire. Les contraintes nodales lissées destinées à l’affichage ont été écartées après un écart d’énergie pouvant atteindre 14,6 % sur un motif. Aucune correction multiplicative cachée de rigidité n’a été appliquée. Les données retenues reproduisent le travail linéaire avec un écart maximal de **6,83 × 10⁻⁶** sur les 132 bases.

La loi est J2 associative, contraintes planes, écrouissage isotrope linéaire `σy + H p`, avec sept points de Gauss dans l’épaisseur. Le retour plastique résout la condition de contraintes planes et la consistance simultanément. Il ne supprime pas simplement `σzz` après un retour radial 3D. La tangente est cohérente avec ce retour. Chaque essai Newton repart des variables internes du dernier incrément convergé.

Le seuil de flambement affiché est le quotient de Rayleigh de ce **seul mode global**, sur l’état idéal élastique initial. C’est une borne supérieure dans cet espace : une valeur supérieure à un poids propre **n’exclut pas** un mode local plus défavorable. Aucun verdict de stabilité globale ou locale n’est tiré de cette valeur seule.

Un incrément est accepté après contrôle du résidu des trois équations réduites et de la positivité de la tangente. Ce contrôle n’est pas un contrôle d’équilibre de chaque degré de liberté du modèle complet. En cas de non-convergence, de perte de stabilité ou de pente hors du plan supérieure à 0,35, le calcul s’arrête. Le dernier palier est identifié ; un résultat permanent non déterminé n’est jamais remplacé par zéro.

Limites restantes, explicites dans l’interface : flambement local des ligaments/découpes, enrichissement multimodal, rotations finies, rupture, contact, jeu et résistance des fixations, fatigue et qualification d’une nuance réelle. En particulier, une console libre de se raccourcir peut perdre son équilibre dans le modèle de von Kármán sans fournir une branche post-flambée stable. Aucun terme stabilisant artificiel n’a été ajouté. Les futurs développements doivent comparer ce modèle à une coque complète avec rotations finies et étude de convergence ; les seules références ci-dessous ne constituent pas cette qualification.

## Vérifications effectuées

- 132 ressources, empreinte exacte de leur modèle linéaire, identité du motif, dimensions des tables, conditions d’appui et résidus de relaxation vérifiés. Résidu membrane maximal : **2,17 × 10⁻¹³**. Les ressources sont séparées par panneau et appui ; maximum **10,21 Mio**, chargées à la demande.
- 44 cycles réels sur l’ensemble des panneaux calculables, à 3 mm, 7 850 kg/m³, verticaux, encastrés en bas, σy = 355 MPa, H = 1 000 MPa, défaut hauteur/1 000 : **37 cycles complets, 7 arrêts explicitement signalés**. Les deux panneaux détachés sont exclus. Résidu relatif réduit maximal des paliers acceptés : **8,36 × 10⁻⁹**. Voir `catalogue.json` pour les paramètres, cas, seuils, empreintes et limites exacts.
- Référence indépendante de Greenhill, console sous poids axial distribué : valeur exacte `qcrit L³/EI = 7,8373474389`. La forme de flexion retenue donne un quotient théorique de **8**, soit une surestimation de **2,075 %** ; le test numérique retrouve ce quotient. Cette différence illustre la limite du mode unique.
- Loi J2 : élasticité, consistance, plasticité parfaite, cisaillement pur, décharge, irréversibilité et tangente vérifiée par différences finies.
- Section rectangulaire en courbure de torsion uniforme : comparaison à l’intégration analytique bilinéaire, moment et courbure résiduelle. À deux fois la courbure de première plastification, les sept couches donnent moins de 0,6 % d’écart de moment et 1,2 % sur la courbure résiduelle. Ce test ne promet pas cette précision pour tout front plastique ou motif.
- Cycle plastifié sur `preset-bridge`, appui simple au pourtour, 1 mm, horizontal, défaut 0,1 mm et **limite synthétique volontairement faible de 50 MPa** : résiduel 0,01818423 mm (20 incréments par branche), 0,01818074 mm (40), 0,01817905 mm (80). Les contraintes résiduelles subsistent ; le bilan des trois équations est contrôlé.
- Tests Node : **631 réussis**, aucun échec. Construction TypeScript/Vite, frontières de services, formatage, contrôle Python du script et budget JS réussis. Le total JS est voisin de 1 915 Kio, budget 1 920 ; le calculateur et son Worker sont chargés avec la fonction 3D.
- Navigateur réel : ouverture de Ramures, cycle élastique, décharge nulle, changement de modèle, épaisseur et appuis, annulation/reprise, puis cycle plastifié à limite synthétique 50 MPa (12 mm, horizontal), résiduel ≈ **15,197 mm**. Rotation/rendu WebGL et interface mobile vérifiés. Le même parcours est aussi vérifié sans WebGL ; les captures et résultats de publication sont joints après leur réussite.

Les 2 218 tests Python du projet avaient passé avant cet ajout, lors de la livraison linéaire ; ils n’ont pas été présentés comme une nouvelle exécution ici. Les moteurs natifs existants restent inchangés. La préparation additionnelle a réellement exécuté les 132 cas DKT d’extraction et conserve leurs journaux sous `output/nonlinear-weight/native/`.

## Conditionnement pour l’hébergement

L’hébergement limite chaque envoi Git à 64 Mio et l’archive publiée à 256 Mio après extraction. Les sources numériques ont été transférées en quatre commits successifs, sans publication intermédiaire. Les 170 fichiers de calcul sont conservés en JSON lisible dans les sources et livrés en `.json.gz` dans le build : **548 902 479 octets avant, 185 990 739 après compression**. Un aller-retour gzip est vérifié octet par octet pour chaque fichier avant suppression de sa copie JSON dans `dist`. Il n’y a ni arrondi supplémentaire ni modification des champs.

Le navigateur décompresse ces fichiers avec `DecompressionStream`, en détectant le cas où l’hébergeur a déjà appliqué `Content-Encoding`. Les empreintes des modèles sont calculées sur les octets décompressés, identiques aux originaux. Le serveur de développement peut servir directement les JSON. Un test dédié vérifie les deux représentations et le rejet d’un gzip tronqué ; les 18 tests ciblés mécanique/ressources passent après ce changement. Le serveur statique de production est testé séparément avec les seuls fichiers compressés.

## Sources primaires et reproduction

- [Code_Aster : éléments de coque, efforts EFGE_ELGA et repères](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u2/u2.02.01/M_canique.html).
- [Simo et Taylor, retour plastique en contraintes planes, 1986](https://onlinelibrary.wiley.com/doi/10.1002/nme.1620220310) ; [rapport libre](https://escholarship.org/uc/item/9919000n).
- [Greenhill, référence reprise par Davidson et al., Royal Society/Cambridge](https://www3.eng.cam.ac.uk/~hemh1/SPICE/papers/PhilTransRoySoc_LiftingOptions_Davidson_Burgoyne_Hunt_Causier.pdf).
- [MIT, moment plastique et courbure après décharge, §4.6](https://ocw.mit.edu/courses/2-002-mechanics-and-materials-ii-spring-2004/00cf4c30d2a4c4573f78f2950809e765_2002_lab_sheet.pdf). Les formules bilinéaires de torsion employées dans le test sont obtenues par intégration analytique de la loi J2 en cisaillement pur.

Préparation : `.venv/bin/python scripts/build_browser_nonlinear.py --jobs 2`. Vérification catalogue : `node scripts/verify_browser_nonlinear.mjs 0 1`. Tests ciblés : `node --test desktop/tests/nonlinearWeight.test.mjs`. Tests navigateur : `ACIER_WEIGHT_WEBGL=1 node --test desktop/tests/browserMechanics.test.mjs` ; omettre la variable pour le rendu CPU. Export du Site : `node scripts/prepare-gpt-site.mjs`, puis workflow Sites officiel.

Sources principales : `desktop/src/nonlinearWeight.ts`, `nonlinearWeight.worker.ts`, `services/nonlinearWeightService.ts`, `BrowserMechanics.tsx`. Les hypothèses, critères d’arrêt et tests doivent être conservés lors de toute reprise par Claude.

## Actifs hors Git

Les champs de `desktop/public/browser-nonlinear/` (environ 330 Mo) ne sont pas versionnés. Ils se reconstruisent après les bases linéaires : `.venv/bin/python scripts/build_browser_nonlinear.py --jobs 2`, puis `node scripts/verify_browser_nonlinear.mjs`.
