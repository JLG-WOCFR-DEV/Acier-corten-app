# F04 — Coquille de l’atelier

Date : 2026-09-30. Départ : `6226a8e`. L’atelier consomme le volet et le menu officiels. La bibliothèque et les formulaires ne sont pas refaits.

## Ce qui est livré

L’en-tête montre le projet, l’état d’enregistrement et l’action principale. Cette action est Enregistrer tant qu’une copie n’est pas enregistrée, Analyser la géométrie sur le contexte géométrie, Lancer le calcul en mécanique et en résultats. Sur les variantes, le bouton reste visible et désactivé : le comparatif se règle dans la vue, l’en-tête ne lance pas de calcul. En aperçu, la raison affichée est « Aperçu en lecture seule. »

La navigation sépare Projets et Bibliothèque du contexte Géométrie, Mécanique, Résultats, Variantes. Projets ramène au projet ouvert sans effacer la copie. Bibliothèque ouvre la même galerie qu’avant. Outils regroupe le diagnostic : Capacités de la machine, Journal de débogage, puis les actions d’atelier. Une action indisponible reste dans le menu avec sa raison.

L’historique des résultats se replie sans changer le calcul choisi. Sous 600 px de haut, et à partir de 900 px de large, la page reste dans la fenêtre : le dessin et l’inspecteur restent côte à côte, les paramètres s’ouvrent dans le volet officiel. Échap ferme ce volet et rend le focus à Paramètres. Le même Échap ferme le menu Outils et le diagnostic lorsqu’il est lui-même dans un volet. Au-dessus de 600 px, les trois colonnes restent en place.

Le volet et le menu sont les composants Sheet et DropdownMenu déjà copiés en F03. Les onglets de contexte et l’action principale restent les boutons de l’atelier : les panneaux ne sont pas réécrits dans un composant Tabs. Aucun composant nouveau n’est ajouté. `components.json` n’est pas retouché.

Changer de contexte, passer par la bibliothèque, changer le thème ou redimensionner laisse l’épaisseur saisie à 7,5 mm et l’état non enregistré. La clé de scène ne bouge pas avec le thème ni avec la taille. Elle change seulement quand le contexte change, comme avant : en géométrie elle se termine par `geometry`. Aucune requête calculate, analyze, configure ou view_3d n’est partie.

Les colonnes latérales prennent le fond et la bordure neutres. Les palettes de contraintes, le métal et la scène en situation ne sont pas recolorés.

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4176`. 36 contrôles, 0 échec : `checks.json`.

Tailles sans défilement horizontal de page : 1440×900, 1280×720, 1280×560, 1024×768. Le projet et Enregistrer restent dans l’en-tête. À 1280×560 la colonne de paramètres n’est plus dans la grille ; Entrée ouvre le volet, Échap le ferme. L’historique replié le reste après le changement de taille. Échap sur l’aperçu Ramures rend le focus à « Voir Ramures » et laisse la bibliothèque ouverte.

Tests frontend : 98 réussis, 0 échec. TypeScript réussi. Construction Vite réussie. La feuille `main` compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties`, la réserve Tailwind des utilitaires du volet, et le nom `--primary` comme alias du jeton d’action déjà présent. La feuille sonde est inchangée (`probe-Dd5wU4aY.css`).

Captures : `atelier-1440x900.png`, `atelier-1280x720.png`, `atelier-1280x560.png`, `atelier-1024x768.png`, `volet-parametres-1280x560.png`, `outils-1280x720.png`.

## Limites

Effort, jetons et durées non mesurés. Fenêtre installée non rouverte. Binaire debug non reconstruit. Release `release-58ba79ab89a0432c` non remplacé. Le bouton Close du volet officiel reste le texte anglais masqué. Les formulaires, la bibliothèque de motifs et les projets locaux ne sont pas réorganisés. Le bandeau de récupération et certains fonds de résultat gardent leur crème. Sous 900 px de large, les colonnes s’empilent encore. Aucun solveur. F05 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
