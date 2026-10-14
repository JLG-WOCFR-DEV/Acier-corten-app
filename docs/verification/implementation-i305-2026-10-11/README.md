# I3.05 — Comparaison source / masque / contours

Livraison du 11 octobre 2026, sur l’arbre de travail issu de `61b8fd2`. Le bouton **Comparer le motif** ouvre une comparaison dans Motif. Source, masque et contours utilisent le même repère physique, avec choix du panneau et zoom. Les réglages raster peuvent être ajustés dans cette fenêtre ; l’aperçu ne crée aucune révision et ne remplace pas les fichiers du projet.

## Contrat et réutilisation

`preview_import` lie la demande à l’empreinte de l’entrée, au timestamp du projet, à la révision active, aux réglages et au panneau. Le worker vérifie le contexte avant et après la préparation. Une géométrie analysée est réutilisée lorsque son contrat d’import correspond exactement aux entrées ; autrement, la chaîne existante prépare un résultat dans un dossier temporaire supprimé avant le retour.

L’image source est normalisée pour l’affichage ; le masque est celui réellement produit par la conversion. Les miniatures sont bornées à 512 × 512 pixels et placées avec la matrice physique du contrat, puis translatées de l’intervalle exact du panneau. Les contours proviennent du SVG contrôlé du panneau, avec vérification de son empreinte. Le masque et la source normalisée sont également relus avec leur empreinte. Le SVG/DXF conserve une comparaison source/contours, sans masque inventé.

Les couches renvoyées sont des représentations d’affichage. Elles ne deviennent pas des fichiers d’export. Les réglages restent dans la saisie courante et suivent son parcours existant d’enregistrement et d’analyse. La publication et la localisation des défauts sont poursuivies par I3.06.

## File Effect et états courants

- La nouvelle opération rejoint les contrats Effect et la file partagée, soit **58 opérations**, dont **52 exécutées dans le corpus hors solveur**. Une action reste prioritaire sur les aperçus en attente.
- La session conserve une demande active et la dernière demande en attente. Une réponse tardive ne remplace jamais le contexte courant ; les champs renvoyés doivent aussi correspondre exactement à la demande.
- Un changement de version, de source, de profil ou d’action invalide le cache. Pause, réponse pendant la pause, démontage et fermeture sont couverts. Un résultat ou une erreur ancienne est masqué dès le changement des entrées.
- Le cache local conserve au plus huit entrées et **8 Mio de JSON UTF-8, clés de contexte comprises**. Chaque entrée est limitée à 2 Mio ; les couches sont bornées à un million de caractères et la réponse complète à 2 Mio. Ces quotas ne sont pas une mesure de mémoire du moteur JavaScript ; celle-ci reste dans I3.07.
- Effect permet une seule nouvelle tentative pour les erreurs de transport transitoires de cette lecture, avec un délai total de 10 secondes et annulation. Les actions qui enregistrent des données ne sont pas réessayées par cette règle.
- Le zoom et le changement de couche restent locaux. Ils ne demandent pas de conversion. Les contrôles restent en mm/mm² et suivent le réglage HDPI.

## Preuves

- [Suite Python](python-tests.log) : **1 079 réussis, 1 ignoré, 16 désélectionnés**. Les 11 cas d’import couvrent l’absence de révision, la réutilisation sans reconversion, le brouillon non enregistré, trois panneaux et leurs intervalles, le profil changé avant/pendant la préparation, les fichiers altérés, les vecteurs sans masque et les quotas. Aucun solveur, Docker ni campagne longue.
- [Suite React/Effect finale](node-tests.log) : **362 réussis**. Les neuf cas spécifiques couvrent les réponses du vrai dispatcher, les contrats refusés, la réponse tardive, profil/pause/démontage, demande identique pendant une pause, cache exact et quotas avec longues clés, incohérence de contexte, nouvelle tentative et délai dépassé. Le corpus par opération conserve ses vérifications générales.
- [Vrai worker JSON](backend-checks.json) : **8 assertions**. Aucun fichier du projet n’est modifié par la comparaison, avant ou après analyse. La polarité des pixels du masque est vérifiée ; trois matrices de panneaux conservent l’échelle 0,8 et les offsets 80, −30 et −140 mm. L’ancien contexte de profil est refusé et le nouveau possède une empreinte distincte. [Scénario rejouable](run-worker.py), [journal](backend-worker.log), [requêtes](backend-requests.json), [réponse courante](checked-preview.json).
- [Recette navigateur](browser-checks.json) : **9 contrôles** et neuf captures. Les vrais composants React passent par Effect et la file avec des réponses du vrai dispatcher ; le transport, l’application et les préférences sont simulés dans cette page de recette. Saisie incomplète : ancienne image retirée immédiatement, aucune demande au driver ; restauration des mêmes valeurs depuis le cache ; inversion avec nouveau masque ; focus retrouvé et Échap ; fenêtre 4K et fenêtre étroite à 200 %, police racine de 26 px sans débordement horizontal.
- [Compilation native](native-build.log), `npm ci`, TypeScript, Vite et Cargo verrouillé ; [reçu vérifié](native-receipt.json). **Aucune recette de l’interface native ici.** L’avertissement existant sur le chunk 3D supérieur à 500 Ko reste dans Q7.
- [Frontières](boundary-checks.json), [opérations](operation-checks.json), [lint Python](ci-lint-scope.log), [format](format-check.log), `git diff --check`, [empreintes des sources](implementation-sources.json) et [cohérence de livraison](completion-checks.json).

## Captures

1. [Contours contrôlés](01-contours.jpg).
2. [Source](02-source.jpg).
3. [Masque](03-mask.jpg).
4. [Zoom local](04-zoom.jpg).
5. [Saisie incomplète](05-incomplete.jpg).
6. [Masque inversé](06-inverted-mask.jpg).
7. [4K à 200 %](07-4k-hdpi-200.jpg).
8. [Fenêtre étroite à 200 %](08-compact-hdpi-200.jpg).
9. [Contrôles et retour au motif à 200 %](09-compact-controls.jpg).

## Suite et limites

I3.05 est vérifiée ; **25 tâches sur 52** sont livrées. I3.06 poursuit l’application du candidat et la localisation des défauts. I3.07 mesurera les latences froide/chaude p50/p95 et la mémoire sur le corpus prévu ; aucun gain de latence mesuré n’est revendiqué ici. U2.06 reste différée à la demande de l’utilisateur et nécessaire aux jalons. Aucun fournisseur, workflow distant, publication, commit ou revue par un agent indépendant.
