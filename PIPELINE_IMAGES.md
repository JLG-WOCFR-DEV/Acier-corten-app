# Du motif généré au panneau Corten fabriqué en France

Cadrage du 19 septembre 2026. Complément à ROADMAP.md. Choix proposés, pas composants déjà intégrés ou performances mesurées.

## Références et direction du produit

Les collections [Yarra Outdoors](https://www.yarraoutdoors.com.au/collections/decorative-screens) et [Metal Decor](https://www.metaldecor.com.au/collections/australian-themed-corten-steel-garden-screens-decor) précisent le besoin : panneaux décoratifs figuratifs, végétaux et géométriques, compositions continues sur plusieurs panneaux. Retenir un maximum de trois panneaux pour notre produit.

Le [modèle Ivy de Yarra](https://www.yarraoutdoors.com.au/products/ivy-corten-steel-powder-coated-decorative-wall-panel) annonce du Corten 1,6 mm, avec notamment des formats 1 200 × 600 et 1 800 × 900 mm. Le [triptyque Kookaburra Windmill de Metal Decor](https://www.metaldecor.com.au/products/kookaburra-windmill-3-panels) annonce également du 1,6 mm, avec trois panneaux de 1,2 m de large. Ces épaisseurs complètent les références 2–3 mm déjà relevées ; elles ne justifient pas leur utilisation dans un montage français sans étude.

Proposition de collections originales adaptées au marché français : chêne et oiseaux de haie ; fougères et sous-bois ; pins et littoral ; olivier et végétation méditerranéenne ; graminées ; paysages de bocage. Les sites fournis servent de références de catégorie et de composition. Les motifs produits seront originaux.

La création d'image devient une entrée de premier rang. La valeur du logiciel est de transformer le motif sélectionné en géométrie manufacturable, puis de vérifier sa tenue dans une installation définie.

## 1. Parcours précis

### A. Définir le support avant la génération

Nombre de panneaux, dimensions, intervalles visibles, bordures réservées, zones de fixation et de pliage. Conserver des dimensions réglables : aucune photo de produit ne fixe automatiquement notre format ou notre montage.

Pour une composition continue, concevoir une image maîtresse avec les futures séparations visibles dans l'aperçu. La géométrie est ensuite répartie dans des fenêtres correspondant aux panneaux. Ne pas générer trois images indépendantes en espérant des raccords cohérents.

### B. Générer une silhouette exploitable

Demander une vue de face, fond uniforme, aplats noirs et blancs, contours francs, sans texture de rouille, éclairage, perspective ou décor de jardin. Convention explicite : **noir = métal conservé ; blanc = matière enlevée**. L'utilisateur confirme cette polarité avant conversion.

Un rendu commercial du panneau dans un jardin sera dérivé plus tard de la géométrie validée. Ne pas vectoriser les ombres et la patine d'un rendu photoréaliste.

Le prompt peut demander des formes raccordées, des branches épaisses et l'absence d'îlots. Ce sont des orientations visuelles : la présence de ponts et leur largeur en millimètres seront calculées après vectorisation.

Conserver image source, fournisseur, identifiant du modèle, prompt, paramètres disponibles, date et image sélectionnée. Les versions des fournisseurs restent configurables.

### C. Nettoyer puis vectoriser

Corriger cadrage et contraste ; choisir un seuil noir/blanc ; supprimer les poussières selon une taille physique réglable ; produire les contours ; superposer le résultat à l'image pour révision. VTracer est le candidat initial, Potrace un comparateur pour les silhouettes binaires.

Attention aux vectorisations par couches superposées : une forme blanche affichée au-dessus d'une forme noire doit devenir un vrai trou géométrique, pas un second contour ambigu. Reconstituer explicitement la région de métal et la région de vide.

La résolution de l'image ne constitue pas une précision de fabrication. Exemple : 1 800 mm représentés par 2 048 pixels donnent environ 0,88 mm par pixel dans cet axe. Un détail de deux pixels est donc trop peu défini pour imposer sa forme finale au laser. Redessiner les détails critiques en vecteur ; l'agrandissement IA ne crée pas de vérité dimensionnelle.

### D. Retoucher avec Illustrator ou Inkscape

Accepter les deux chemins : image → vectorisation Illustrator → SVG, ou image → VTracer → SVG → retouche. Inkscape fournit une alternative libre ; Illustrator reste facultatif et utile si l'utilisateur le maîtrise.

Définir un profil d'échange SVG : dimensions en mm, viewBox cohérent, transformations appliquées, textes et contours graphiques convertis en surfaces si nécessaires. Résoudre les masques et découpes visuelles ; rejeter avec explication les filtres ou images raster qui n'ont pas de contour de coupe. Des courbes SVG peuvent être conservées dans le document éditable ; leur approximation pour le moteur géométrique a une tolérance explicite.

Après chaque réimport, refaire les contrôles et invalider les calculs précédents. Conserver le fichier éditable séparément du SVG normalisé pour la fabrication.

### E. Transformer le dessin en pièce continue

Appliquer les dimensions réelles puis traiter chaque panneau :

- Région métallique connexe, sans îlot décoratif qui se détache.
- Largeurs minimales des ligaments et passages de coupe selon le profil atelier.
- Languettes longues, feuilles raccordées par un col étroit, angles fins et voisinage des fixations.
- Bordures continues et réservations nécessaires au cadre ou aux plis.
- Nombre d'amorçages et longueur de découpe, pour ne pas optimiser seulement l'apparence et la masse.

Le logiciel propose plusieurs corrections locales : raccord supplémentaire, épaississement, déplacement de la séparation entre panneaux, simplification d'un détail ou suppression d'un trou. Il affiche le changement visuel et ses effets sur masse, coupe et mécanique. L'utilisateur choisit ; les algorithmes recontrôlent.

Une composition maîtresse connexe peut devenir trois pièces fragiles une fois divisée. Toute séparation, modification d'écartement ou mise à l'échelle déclenche un nouveau contrôle par panneau. Les ponts relient le métal d'une pièce à son propre cadre ; ils ne traversent pas fictivement l'espace entre deux tôles.

### F. Calculer puis exporter et relire

Exécuter la chaîne mécanique décrite dans ROADMAP.md sur la géométrie normalisée. Exporter un DXF nominal par panneau, puis réimporter ces fichiers pour vérifier dimensions, topologie et écarts au modèle calculé. Une conversion qui déplace excessivement un contour interdit la réutilisation du calcul précédent.

Paquet cible : images de conception, source SVG éditable, SVG normalisé, panneau-01.dxf à panneau-03.dxf, plan d'ensemble, manifeste matière/épaisseur/quantité/versions et rapport. Le rapport distingue géométrie contrôlée, fabricabilité selon profil et mécanique vérifiée.

## 2. Briques existantes à réutiliser

| Besoin | Choix proposé | Licence / statut annoncé | Travail restant |
|---|---|---|---|
| Images via API | Fournisseur Google configurable ou Grok Imagine | Service propriétaire externe | Connecteur, suivi des versions, gestion des erreurs et coût |
| Génération locale | [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Logiciel GPL ; licence des modèles séparée | Choisir et mesurer le workflow adapté aux silhouettes |
| Modèle local de référence | [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | Poids publiés sous Apache 2.0 | Candidat de comparaison, pas choix définitif de qualité |
| Vectorisation principale | [VTracer](https://github.com/visioncortex/vtracer) | MIT dans le dépôt consulté | Réglages, normalisation des trous et tolérances |
| Vectorisation comparative | [Potrace](https://potrace.sourceforge.net/) | GPL-2.0 ou ultérieure | Benchmark sur les mêmes silhouettes |
| Retouche libre | [Inkscape](https://inkscape.org/en/about/license/) | GPL, version à fixer avec le paquet retenu | Profil d'échange SVG et réimport contrôlé |
| Régions géométriques | [Shapely / GEOS](https://github.com/shapely/shapely) | BSD-3 pour Shapely ; LGPL-2.1 pour GEOS | Sémantique métal/vide, tolérances, extraction des fragilités |
| Booléens et offsets natifs, si nécessaires | [Clipper2](https://github.com/AngusJohnson/Clipper2) | Boost Software License 1.0 | Benchmark face à GEOS ; ne pas dupliquer les noyaux inutilement |
| Lecture / écriture DXF | [ezdxf](https://github.com/mozman/ezdxf) | MIT | Conversion du modèle vers les entités DXF autorisées ; ezdxf n'est pas un convertisseur SVG universel |
| Maillage | [Gmsh](https://gmsh.info/#Licensing) | GPL ; option commerciale | Raffinement autour des détails ; revue du mode de distribution |
| Mécanique de référence | [Code_Aster](https://code-aster.org/en/product/main) | GPL | Modèles, automatisation et qualification mécanique |
| Accélération expérimentale | [NVIDIA Warp](https://github.com/NVIDIA/warp) | Apache 2.0 | Seulement après profilage ; formulation de coques à qualifier |

La licence du code de génération, celle des poids et les conditions d'une API sont trois sujets distincts. Les identifiants des dépendances et leurs licences transitives seront consignés pour la version réellement distribuée. Réutiliser le maximum de composants pertinents ne signifie pas installer toutes les bibliothèques candidates.

Clipper2 est ici proposé pour ses opérations booléennes et offsets. Son dépôt consulté signale un problème dans sa triangulation ; ne pas en faire notre mailleur FEM. Les versions retenues seront figées sur le corpus de référence.

## 3. Fournisseurs d'images interchangeables

Le nom « Imagen 2.5 » n'est pas confirmé dans la documentation officielle consultée. Ne pas en faire une dépendance figée : enregistrer le fournisseur et son identifiant de modèle exact au branchement. La [documentation Google de génération d'images](https://ai.google.dev/gemini-api/docs/image-generation) présente les modèles disponibles et leurs capacités ; les offres Imagen et Gemini doivent être distinguées.

[Grok Imagine](https://docs.x.ai/developers/model-capabilities/imagine) expose génération et retouche par API. Le connecteur doit conserver le résultat durablement et gérer les limites du service. Aucune clé n'est nécessaire pour importer une image déjà générée à l'extérieur.

Interface fonctionnelle proposée : générer une image depuis un brief ; retoucher une image si le fournisseur le permet ; retourner image, dimensions et provenance. L'absence d'une fonction de retouche chez un fournisseur ne doit pas bloquer la vectorisation ou Illustrator/Inkscape.

Le premier fournisseur intégré sera choisi par un petit benchmark : mêmes briefs, nombre de variantes fixé, comparaison de la qualité visuelle, du temps de nettoyage vectoriel et du nombre de défauts géométriques. Un très beau rendu qui demande une heure de reconstruction n'est pas forcément le meilleur choix industriel.

## 4. Mac et machine Linux avec GeForce

Lire « max » comme « Mac » dans ce cadrage ; aucun inventaire matériel n'a été effectué.

**Conserver le Mac comme poste de création.** Interface web, Illustrator/Inkscape, appels aux API, vectorisation et traitement géométrique n'imposent pas une GeForce. Les générations par API s'exécutent chez le fournisseur : changer de carte locale ne les accélère pas.

Prévoir un worker Linux accessible à travers la même API de tâches. Il peut d'abord tourner sur CPU pour le solveur et recevoir plus tard un GPU NVIDIA pour la génération locale ou une expérimentation Warp. L'interface et les projets ne doivent pas dépendre du matériel de calcul.

ComfyUI documente des installations NVIDIA et Apple Silicon. Warp documente CPU/CUDA sur les plateformes compatibles et CPU sans Metal sur macOS. La limitation Warp ne signifie donc pas que toute génération locale est impossible sur Mac.

Ordre de décision matériel :

1. Mesurer sur le matériel disponible 20 motifs représentatifs : temps de génération séparé du temps de conversion, géométrie, maillage et résolution.
2. Pour les modèles locaux, relever le pic de VRAM, la résolution, le nombre d'images simultanées et les éventuels transferts vers la RAM.
3. Pour Code_Aster, mesurer d'abord RAM, CPU, degrés de liberté et temps de résolution. La présence d'une GeForce ne rend pas automatiquement ce calcul GPU.
4. Tester le même workflow sur un GPU NVIDIA disponible ou loué avant d'acheter.
5. Choisir la VRAM à partir du modèle et du débit retenus. Aucun modèle précis de GeForce n'est prescrit à ce stade.

Si un solveur GPU devient utile, vérifier précision numérique et mémoire en plus du débit. La performance d'une GeForce pour la génération d'images ne prédit pas sa performance sur un calcul mécanique en double précision.

## 5. Effort additionnel et premier jalon

Le lot images ajoute **15–25 jours-personnes de développement assisté par IA** au cadrage précédent :

| Sous-lot | Charge proposée |
|---|---:|
| Import raster, provenance et un connecteur de génération | 3–5 j-p |
| Nettoyage, vectorisation, échelle et aperçu de comparaison | 4–6 j-p |
| Profil SVG Illustrator/Inkscape et réimport | 3–5 j-p |
| Composition 1–3 panneaux depuis l'image et corpus de vérification | 5–9 j-p |

Ces charges s'ajoutent aux contrôles géométriques et à l'éditeur déjà chiffrés ; elles ne chiffrent pas une nouvelle CAO complète. L'industrialisation d'un second fournisseur ou d'un workflow local ComfyUI est une extension de 5–15 j-p à confirmer après benchmark.

Premier jalon : prendre une silhouette végétale simple, une composition figurative en triptyque et un motif dense ; parcourir toute la chaîne jusqu'au DXF réimporté et au rapport géométrique. L'acceptation physique reste distincte. Critères : pas d'îlot involontaire non signalé dans le corpus, dimensions préservées à la tolérance définie, aucun changement silencieux des trous et ponts, round-trip Illustrator/Inkscape documenté et contrôle indépendant des trois panneaux.
