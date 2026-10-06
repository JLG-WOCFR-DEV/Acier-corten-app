# R4 — sonde et coupe 3D, 29 septembre 2026

Fenêtre installée de `release-58ba79ab89a0432c`, `GDK_BACKEND=x11`. Projet `plein-20260928-053206-mtq12ubh`, révision `revision-82ec2eaa9b2a`, panneau 450×900×2 mm. Le calcul affiché est `calculation-c02d458484d4`, déjà terminé : déplacement maximal 0,0067887 mm, von Mises maximal 0,2159 MPa, masse 6,359 kg. Aucun solveur n’a été relancé. Le journal worker de cette fenêtre ne contient aucune ligne `calculate`.

La sonde de cette version répond lorsqu’un clic atteint le métal visible. Le « aucune face » de la session G3 n’a pas été reproduit comme un défaut du produit : les clics de G3 étaient à côté de la tôle. Aucun fichier source n’est modifié, et aucun test de régression n’est ajouté.

Toutes les lectures ci-dessous sont préfixées « Sonde mémorisée ». Ux et Uy valent 0 mm. Les déplacements lus restent inférieurs ou égaux à 0,0067887 mm, les von Mises inférieurs ou égaux à 0,2159 MPa. Une position en z = 1 mm est la face +Z, z = −1 mm la face −Z.

| Vue | Lecture |
|---|---|
| Face +Z, non déformée | Élément 292, face +Z, Uz 0,00519 mm, σVM 0,07238 MPa, position 299,7 ; 367,4 ; 1 mm. |
| Face +Z, déformée réelle ×1 | Élément 182, face +Z, Uz 0,006555 mm, σVM 0,106 MPa, position 207,4 ; 400,5 ; 1 mm. |
| Face +Z, amplifier pour examiner | Légende « Déformée élastique ×1 000 · épaisseur réelle ». Élément 191, face +Z, Uz 0,006601 mm, σVM 0,1067 MPa, position 207,5 ; 427,1 ; 1 mm. Le facteur d’affichage ne multiplie pas le déplacement rapporté. |
| Iso, échelle encore ×1 | Élément 282, face +Z, Uz 0,006658 mm, σVM 0,108 MPa, position 215,2 ; 472,6 ; 1 mm. |
| Face −Z, échelle ×1 | Élément 81, face −Z, Uz 0,003365 mm, σVM 0,0225 MPa, position 104,4 ; 541,5 ; −1 mm. |
| Dessus +Y, échelle ×1 | La surface visible est le chant. « Chant : aucune contrainte calculée. Les valeurs sont limitées aux faces +Z et −Z. » |
| Côté +X, échelle ×1 | Même phrase de chant. |

Le vide, à côté de la face −Z, la caméra restée en place, donne « Aucune face de métal visible à cet endroit. »

La coupe est ouverte dans « Maillage, coupe, capture et méthode de lecture ». Axe X, curseur à mi-course : « Plan X = 0 mm. La face coupée n’est pas une contrainte calculée. » Sur la moitié encore colorée, Face −Z : élément 68, face −Z, Uz 0,004425 mm, σVM 0,04952 MPa, position 128,3 ; 510,2 ; −1 mm. Cette abscisse est du côté conservé du plan. Sur la moitié retirée, à l’intérieur du cadre dessiné, la sonde donne « Aucune face de métal visible à cet endroit. » Le vide et la face retirée utilisent donc la même phrase.

Le journal ouvert par Alt+D contient, après les deux `view_3d terminé`, les lignes `00:20:38 Rendu Apple GPU` et `00:20:55 Rendu Apple GPU`. C’est le nom renvoyé par le rendu WebGL. Ce n’est pas un inventaire du matériel.

`project.json` garde l’empreinte `dc16821828a29d865af4893a878e13ce25eec3700181a5cba01049228ade4ed2`, horodatée 01:55:07 +0200. Les `result/run.json` du 28 septembre sont inchangés : `calculation-5a1c6f3c2771` `356a7fda557e8306f9f8bd146b790d2bb48ebe03573cf20fd1ea304b98971473`, `calculation-460bd96cbd8d` `f80afc06a5d5a3170de587222ae711b9f5285c5fc957f7da06b900f683d0667b`.

## Limites

La qualification physique reste non évaluée. Mac exclu. `ETAT_LIVRAISON.md` n’est pas modifié. Les captures sont celles de la fenêtre installée, avec l’accessibilité activée pour conduire les boutons. Le nom « Apple GPU » est celui du journal, pas une carte graphique identifiée à part.
