# PRO-6.3-D1 — isoler l’écart de résidu

Protocole fixé le 25 septembre 2026 avant les trois nouveaux calculs. Le résultat PRO71 de la bande de largeur 5 mm reste refusé ; aucun seuil ni donnée matière ne change. Le benchmark ne remplace pas la qualification d’un panneau.

## Questions testables

1. L’intégration dans l’épaisseur suffit-elle à expliquer l’écart de 15,94 % ? Intégrer indépendamment une section élastique/parfaitement plastique avec deux points de Gauss par couche, sur 4, 8, 16, 32 et 64 couches. Résoudre le moment imposé par dichotomie bornée. Cette intégration conserve l’hypothèse de contrainte uniaxiale : elle ne reproduit pas les champs tridimensionnels du solide.
2. La largeur est-elle suffisamment discrétisée ? À géométrie et appuis identiques, doubler seulement ny, de 2 à 4. nx=16 et nz=16 restent fixes : 1 024 éléments maximum.
3. L’immobilisation verticale de toute la ligne médiane à la racine influence-t-elle le résultat ? Remplacer seulement ce groupe par son point central. Le plan Ux=0 à la racine et le plan de symétrie Uy=0 restent identiques. Les six modes de corps rigide sont bloqués dans les deux configurations, vérifiés par le rang de leur matrice cinématique. Aucune conclusion de stabilité élastoplastique n’en découle automatiquement.
4. La référence de section représente-t-elle mieux une bande étroite ? Largeur ramenée de 5 à 1 mm, même longueur et épaisseur, mêmes nombres d’éléments (16,2,16), mêmes appuis. Le couple est réduit proportionnellement à la largeur pour garder M/My=1,25. **Ce n’est pas une comparaison à charge identique** ; c’est un contrôle de l’influence de la largeur à sollicitation de section identique.

Les points 2–4 sont trois essais indépendants, chacun comparé au calcul PRO71 `plastic-1mm-L3`, sans cumuler les changements. Le calcul historique n’est pas relancé : jeu d’entrée identique octet pour octet, état terminé, identité d’image, relecture stricte du `.dat` et égalité des phases sauvegardées obligatoires. Les empreintes des fichiers utilisés sont conservées.

## Exécution et décisions

Même matière fictive, même loi, C3D20R, moment signé, incréments et décharge que PRO71. Critères de référence et d’équilibre inchangés. Les essais isolés gardent `convergence_status=not_evaluated` et `qualification_status=not_evaluated`, même si leur accord analytique passe. Un résultat plus proche de la référence ne remplace pas le cas initial.

Deux points par direction de l’intégration réduite C3D20R sont décrits dans le [manuel CalculiX 2.20, §6.2.5](https://www.dhondt.de/ccx_2.20.pdf). Les liens multipoints gardent un degré dépendant distinct par équation ; la variante d’appui ne modifie pas ces liens.

Trois solveurs maximum, 2 CPU, 3 Gio et 360 s chacun. Une expiration ou annulation arrête les tâches restantes. Pas d’augmentation automatique de mémoire ou de délai. Le protocole JSON, l’intégration indépendante et les trois entrées sont écrits avant le lancement.

```sh
.venv/bin/python scripts/run_bending_diagnostics.py \
  --baseline artifacts/pro71-bending-v2-2026-09-25/plastic-1mm-L3 \
  --out artifacts/pro72-bending-diagnostics-2026-09-25 --run
```

Sans `--run`, seule la préparation s’exécute. Un nouveau dossier est obligatoire. La commande renvoie zéro si les diagnostics ont pu être extraits, **pas si le modèle est qualifié** : le résumé porte toujours `diagnostic_only`. Les différences mesurées servent à choisir le prochain test, pas à attribuer prématurément une cause unique. Affectation prévue : Sol `high`, aucune escalade Astra à ce stade.

## D2 — inspection des champs, fixé après D1 et avant deux nouveaux essais

Les trois essais D1 terminent mais gardent un écart résiduel de 9,70 à 18,47 %. Ils ne permettent pas d’attribuer une cause unique. D2 instrumente les deux colonnes centrales d’éléments dans X, sur toute la largeur et l’épaisseur : 64 éléments, 512 points d’intégration, composantes globales Sxx/Syy/Szz/Sxy/Sxz/Syz et PEEQ à chaque incrément. Pas d’extrapolation nodale. Les en-têtes, huit points par élément, instants, doublons, valeurs finies et PEEQ non négative sont contrôlés.

Deux cas indépendants : largeur originale de 5 mm (contrôle de non-perturbation par l’ajout des sorties) et largeur de 0,1 mm pour tester plus nettement la limite de bande étroite. Longueur, épaisseur, appuis et maillage (16,2,16) inchangés. Le couple suit encore M/My=1,25, **pas une charge absolue identique**. Le cas étroit est un diagnostic de formulation et ne remplace pas le panneau recherché.

Le [manuel 2.20, §7.51](https://www.dhondt.de/ccx_2.20.pdf) précise les sorties aux points d’intégration et la portée commune du réglage de fréquence : FREQUENCY=1 est conservé pour les sorties nodales et élémentaires, GLOBAL=YES est explicite. Les composantes sont en MPa ; PEEQ est sans unité. Les maxima reportés concernent uniquement cette zone centrale. La convergence des contraintes n’est pas démontrée.

Deux calculs maximum, mêmes ressources et arrêts que D1. Aucun seuil modifié ; pas de verdict favorable global produit par le diagnostic. Préparation et lancement par `scripts/run_bending_fields.py --out DOSSIER_NEUF --run`. Le protocole `PRO-6.3-D2-v1` est enregistré avant toute exécution. L’accord éventuel de la bande étroite sert à vérifier une hypothèse ; il ne qualifie pas la bande de 5 mm.
