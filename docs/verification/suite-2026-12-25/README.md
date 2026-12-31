# Lot I · Constats nommés, dessin retracé et petits restes · 25 décembre 2026

Travail des lignes I1, I2 et I4 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite).

## I1 · Un nom français pour chaque constat

23 constats s’imprimaient sous leur code, par exemple `SHEET_FORMAT` ou `WIND_YIELD`, dans la première page du dossier et dans la demande de devis. Ils ont maintenant le même nom que dans l’application. Le rapport géométrique HTML suit la même règle.

- L’application montrait un texte générique pour `SHEET_FORMAT` et `CUT_DENSITY_OUTSIDE_DOMAIN`. Ces deux constats ont leur propre message.
- Ce changement de texte ouvre l’édition 4 du dossier. Les archives des éditions 1 à 3 restent reconnues, y compris celles qui contiennent un code brut.
- Un test relève les codes écrits par le moteur et refuse un code sans nom, ou un nom différent entre le dossier et l’application.

## I2 · Retracer depuis l’image d’origine

Un projet créé à partir d’un masque PNG et d’un brief garde le contour tracé à l’import. Une réanalyse ne profite donc pas des corrections du tracé. L’outil « Retracer depuis l’image d’origine » reprend l’image conservée dans le projet et prépare une proposition ordinaire : comparaison avant et après, zones protégées contrôlées, « Annuler » disponible.

Les corrections faites depuis l’import quittent le dessin. L’outil et la barre de proposition en donnent le nombre avant l’application.

### Essai sur cinq images du pilote

Chaque projet a été créé par la version du 17 décembre installée pour le pilote, puis retracé par le code actuel. Panneau de 900 × 900 mm, image de 900 mm de côté, cadre de 20 mm.

| Image | Aire qui change | Constats avant | Après | Écart avec un import neuf | Préparation |
|---|---:|---:|---:|---:|---:|
| Bambou | 5 054 mm² | 267 | 236 | 0 mm² | 6,5 s |
| Feuillage | 4 686 mm² | 24 | 29 | 0 mm² | 1,8 s |
| Ramures | 4 101 mm² | 184 | 88 | 0 mm² | 4,5 s |
| Treillis | 6 480 mm² | 2 | 2 | 0 mm² | 2,3 s |
| Vagues | 2 723 mm² | 2 | 2 | 0 mm² | 1,3 s |

Dans les cinq cas, l’annulation rend exactement l’ancien dessin. Le feuillage gagne cinq constats : ce sont ceux d’un import neuf. Les temps viennent d’un seul passage, cinq essais en parallèle.

### Dans l’application installée

Essai sur un affichage caché, dans un préfixe distinct de celui du pilote. Un projet « Ramures » créé par l’ancienne version, avec une correction ajoutée ensuite :

- l’outil annonce qu’une correction quittera le dessin, la barre de proposition aussi ;
- la comparaison montre l’avant et l’après à la même échelle ;
- l’application fait passer le projet de 180 à 88 constats ;
- « Annuler » ramène les 180 constats et la correction.

Deux aides sans rapport avec cet outil s’affichaient à côté. Elles ont été retirées après l’essai, sans nouvelle installation.

### Limites

- Réservé aux projets d’un panneau créés avec un brief et un masque PNG. Un projet d’image ordinaire se retrace déjà à la réanalyse. S’il a été corrigé, il faut annuler jusqu’à l’image.
- Un projet importé en SVG n’a pas d’image de départ. L’outil n’y est pas proposé.

## I4 · Petits restes

- **« Pièces approuvées »** : les écrans, les refus et les documents disent maintenant pièces approuvées et version, plus « pièces gelées ». Les phrases des éditions 1 et 2 du dossier restent mot pour mot, pour que les anciennes archives soient reconnues. Un test refuse le retour de l’ancien mot.
- **Saisie abandonnée** : « Abandonner », dans les réglages, écarte aussi sa copie de secours, et la copie dont elle avait été restaurée. « Réglages à récupérer » ne la propose plus, même après réouverture. La copie laissée par une autre session reste proposée.
- **Autres renforts corrigés** : pendant la recherche, chaque solution reçoit les mêmes corrections de découpe que la principale, dans la limite de flèche admise. Une solution qui deviendrait identique à une autre garde son dessin d’origine.
- **Code mort** : `MotifMenu.tsx`, `PrivacyTrials.tsx` avec `TrialDialog`, leur modèle, leurs fonctions de catalogue et leurs styles sont retirés. Aucun écran ne les appelait.

### Coût de la correction des autres renforts

Même recherche avec l’ancien et le nouveau code, lancés en même temps, un seul passage par cas.

| Panneau | Constats de la solution 2, avant | Après | Flèche de la solution 2 | Masse ajoutée | Durée avant | Après |
|---|---:|---:|---:|---:|---:|---:|
| Feuillage | 0 | 0 | 0,142 mm | 4,8 g | 263 s | 263 s |
| Ramures | 4 | 1 | 0,151 → 0,146 mm | 3,1 → 7,8 g | 263 s | 360 s |

La solution principale est la même dans les deux versions. Le constat restant de « Ramures » porte sur la part ouverte du panneau. Au quatrième tour, aucune correction essayée ne le levait : la carte l’affiche.

### Dans l’application installée

Essai sur un affichage caché, avec le projet « Ramures » de 400 × 400 mm.

- **Saisie abandonnée** : une hauteur modifiée puis abandonnée n’est plus proposée, ni après réouverture du projet.
- **Après un arrêt brutal** : la copie est proposée, restaurée, puis abandonnée. Les deux copies sont écartées et rien ne revient à la réouverture.
- **Renforts** : avec les trois tours par défaut, les deux solutions affichent « Constats de découpe : aucun ». La recherche a duré environ 11 minutes, pendant que les suites de tests occupaient la machine. Cette durée n’est pas une mesure.

### Limites

- Les libellés « approuvées » et le cas de la copie d’une autre session sont couverts par les tests, sans revue dans l’application.
- Écran réel, macOS et Windows non essayés.
