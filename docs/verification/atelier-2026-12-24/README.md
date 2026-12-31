# Lot F — Relier chaque décision de coupe à une donnée vérifiable

Vérification du 24 décembre 2026, sous Linux. F1 à F6 sont faits, avec deux réserves : l'essai facultatif de camlib n'a pas été mené, et aucun devis réel n'a encore été reçu.

Aucune valeur d'Oxymax n'a été confirmée pendant ce lot. Tous les seuils de l'application restent provisoires. Les réponses, devis et relevés utilisés ici sont fictifs et n'existent que dans des projets d'essai.

## Ce qui change

| ID | Dans l'application | Ce qui est garanti |
|---|---|---|
| F1 | « Questions à l'atelier » : 26 points pour un dossier neuf, message à copier | Chaque valeur porte son unité, la tôle concernée, son statut, sa source datée et la personne qui confirme. Rien n'est envoyé par l'application. |
| F2 | « Coupon d'essai » : quatre pièces, tailles de part et d'autre de chaque repère, ZIP, puis saisie du relevé | Aucun texte dans les contours. Un relevé demande la mesure et son incertitude ensemble, et ne change aucune règle. Les relevés s'ajoutent, ils ne se remplacent pas. |
| F3 | Inspection laser par zones, avec « Localiser » | Largeur mesurée, longueur libre, densité et provenance du seuil. Sans règle d'amorçage : « dégagement inconnu ». |
| F4 | Contrôles du DXF relu, dans « Détails de l'export » | Unité, calques, fermeture, doublons, croisements, topologie, boîte, sens et écart de contour. Un échec nomme la pièce et empêche le statut « relu ». Aucune compensation du trait. |
| F5 | « Tôles et devis » : compte des tôles, avec ou sans coupon, et devis reçus | Un champ absent reste inconnu. Un devis dont le lot a changé devient « ancien lot ». Seuls les postes chiffrés dans tous les devis sont comparés. |
| F6 | Profil atelier et réponse fournisseur | Changer d'atelier rouvre toutes les confirmations. Une réponse ne vaut que pour l'atelier, les pièces et la tôle du dossier envoyé. |

## Combien de tôles ? (F5.2)

Tôle de 1 250 × 2 500 mm, lots synthétiques. Banc rejouable : [f5-banc.py](f5-banc.py), résultats complets : [f5-mesures.json](f5-mesures.json).

| Lot | Un type de pièce par tôle | Pièces mélangées |
|---|---|---|
| Un panneau | 1 | 1 |
| Un panneau et un coupon de 200 × 300 mm, à 50 mm | 2 | 1 |
| Deux types de panneaux | 2 | 2 |
| Trois panneaux et le coupon complet | 7 | 3 |
| Vingt panneaux et le coupon | 24 | 20 |
| Rotation interdite, format trop petit, marge insuffisante | — | pièces manquantes listées, lot exclu du total |

Chaque placement est vérifié par un second calcul indépendant : aucune faute relevée, 14 ms au plus. Le placement est une illustration : ni ordre de coupe, ni minimum démontré, ni accord de l'atelier. Sans distances données par l'atelier, il n'est pas calculé.

## Défauts trouvés en ouvrant l'application installée

Les tests ne les avaient pas vus. Tous sont corrigés.

- **Fenêtre blanche** après « Préparer les questions » : la réponse contenait un champ `project` avec le seul nom du projet, et l'application le prenait pour le projet ouvert. Le champ est renommé et l'application n'adopte plus qu'un vrai projet.
- **Compte périmé** : après l'enregistrement de nouvelles quantités, l'ancien nombre de tôles restait affiché comme actuel. Il disparaît et l'écran demande de recompter.
- **Boutons grisés** pour les questions, le coupon et les tôles tant que les quantités n'étaient pas enregistrées.
- **Confirmations rouvertes en silence** au changement d'atelier : l'écran annonce maintenant combien sont à refaire, dès la saisie du nom et après l'enregistrement.
- Dates de source écrites deux fois, montants à une décimale, contour de tôle trop pâle.

## Contrôles

| Contrôle | Résultat |
|---|---|
| Suite Python | 2 837 réussis, 1 ignoré |
| Tests d'interface | 834 réussis |
| Contrats Rust | 4 tests, 117 opérations |
| Recettes navigateur | format 18 points, série 14, intimité 28, accessibilité 17, espace de travail 12, parcours 11 ; saisie des mesures et fenêtres de projet réussies |
| Coût des contrôles DXF, dessin de 6 633 trous | 8,4 → 8,8 s pour la relecture |

Un test d'interface qui pilote le navigateur a dépassé ses 40 s quand toute la suite tournait d'un seul bloc. Lancé seul, il réussit en 27 s.

**Revu dans l'application installée**, sur un écran invisible et un projet de deux panneaux : questions et message, tableau et planche du coupon, relevé refusé sans incertitude puis enregistré, compte des tôles avec et sans distances d'atelier, trois devis fictifs dont un périmé, changement d'atelier (22 confirmations ramenées à 0), inspection par zones, contrôles du DXF. Questions, coupon et tôles aussi vus en thème sombre et en fenêtre de 760 px.

## Réserves

- **Enregistrement du ZIP du coupon** : la fenêtre système s'ouvre avec le bon nom, mais l'écran de test ne transmet pas la touche de validation (une fenêtre GTK sans l'application se comporte de même). Le ZIP a été produit par le même moteur, hors de l'application. Le dernier clic reste à essayer sur un vrai écran. **Levé le 25 décembre** sur l’écran invisible, avec un pointeur virtuel : [relevé](../photos-coupon-2026-12-25/README.md).
- **Réponse fournisseur** (acceptation, réserves, refus) : couverte par les tests, pas rejouée dans l'application.
- **Photos du relevé** : pas d'import le 24 décembre. **Fait le 25** : [relevé](../photos-coupon-2026-12-25/README.md).
- **camlib (F5.3)** : essai facultatif non mené. La grille mixte suffit aux lots essayés.
- **Devis réel (F5.4)** : la saisie et la comparaison sont prêtes, elles attendent un vrai devis.
- Le rayon intérieur minimal sert au coupon, mais l'analyse du panneau ne l'utilise pas encore.
- L'application n'a pas d'écran de secours général : une erreur d'affichage imprévue laisserait encore une fenêtre blanche.
- Le relevé des capacités publiées par Oxymax garde sa date du 23 novembre 2026.
- Pas d'essai au lecteur d'écran, ni sous macOS ou Windows.
