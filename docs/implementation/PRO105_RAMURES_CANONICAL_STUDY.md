# PRO105 — étude Ramures canonique terminée

Le 27 septembre 2026, les **trois niveaux de l’étude homogène ont terminé**. Les critères du [protocole fixé avant lancement](../mechanics/PRO105_RAMURES_CANONICAL_STUDY.md) sont satisfaits ; le quatrième niveau conditionnel n’a pas été exécuté. Les fichiers bruts ont été relus, les champs extraits à nouveau et les écarts recalculés sans solveur.

## Résultats

Même panneau Ramures 900 × 1 800 × 3 mm, acier élastique générique expérimental, pourtour encastré idéal, pression +10 Pa sur le métal restant et gravité nulle. Même option `canonical_v1` et même champ de taille à chaque niveau ; Code_Aster 18.01.00, MUMPS renforcé, tolérance 1e-6 inchangée.

| Niveau | Taille globale / locale | Nœuds | Triangles | Flèche maximale | Durée solveur avec conteneur |
|---|---|---:|---:|---:|---:|
| 1 | 80 / 20 mm | 2 633 | 3 351 | 0,876250 mm | 5,679 s |
| 2 | 40 / 10 mm | 4 330 | 5 875 | 0,878887 mm | 8,122 s |
| 3 | 20 / 5 mm | 10 421 | 16 200 | 0,881712 mm | 23,380 s |

Entre les niveaux 2 et 3 : **0,320399 %** sur le déplacement maximal et **0,348959 %** pour la différence du vecteur déplacement aux **69 positions physiques communes**, normalisée par le pic échantillonné. Seuil fixé : 1 %. Les champs complets et finis, les déplacements imposés et les bilans de forces/moments passent à tous les niveaux. L’erreur relative de force maximale vaut 4,32903 × 10⁻⁷ ; celle des moments 3,27450 × 10⁻⁷.

La conclusion `satisfactory` porte sur ce protocole numérique linéaire et ses positions échantillonnées. Elle ne démontre pas la convergence de tous les points ni des pics de contraintes. Le rapport flèche/épaisseur reste 0,293904, au-dessus du seuil indicatif de 0,2 demandant un examen de l’hypothèse géométrique linéaire. La nuance et sa limite élastique ne sont pas qualifiées. Aucun pli permanent, durée de vie, effet de fatigue ou montage réel n’est validé.

## Preuves et limites de reproduction

- [Vérification détaillée](../verification/pro105-ramures-canonical-study/verification.json) et [journal](../verification/pro105-ramures-canonical-study/verification.log) : entrées figées, références, manifestes, image, budgets, politiques de maillage, champs et échantillons contrôlés. Courbes recalculées identiques. Zéro nouvelle exécution solveur pendant la vérification.
- Exécuteur borné : `scripts/run_pro105_study.py`. Il vérifie les empreintes et l’image locale puis refuse un dossier déjà tenté ; il lance la commande normale `mechanical-study`. Marqueur exclusif conservé.
- Relecture reproductible : `.venv/bin/python scripts/verify_pro105_study.py`. Elle exige les bruts locaux et les sources figées de cette étude ; une modification ultérieure de ces sources doit être traitée comme un changement de version, pas comme une autorisation de relance.
- Bruts et rapport HTML : `artifacts/pro105-ramures-canonical-study-2026-09-27/study/`. Ils ne sont pas remplacés par les seules preuves légères suivies dans Git.
- Les 76 tests ciblés de PRO104 vérifient le changement moteur utilisé ici. PRO105 n’a pas modifié ce moteur et n’a pas relancé cette suite sans motif.

## Écart découvert avant lancement

Les identités physiques historiques diffèrent pour une densité sérialisée `7850` dans PRO63 et `7850.0` dans PRO103. Géométries normalisées et valeurs physiques sont identiques ; le cas de cette étude reprend explicitement les paramètres sérialisés de PRO103 et la source intacte de PRO63. Les empreintes sont consignées dans le protocole. **L’équivalence générale des nombres JSON pour les identités reste un défaut à corriger avec compatibilité des historiques** ; cette préparation ne le masque pas dans les anciens projets.

## Conséquence produit

Le parcours mécanique canonique dispose désormais d’une étude Ramures complète satisfaisant ses critères. L’étude projet historique échouée reste inchangée et lisible. L’option peut ensuite être proposée explicitement dans la configuration, avec recalcul et vérification du parcours projet ; elle n’est pas devenue le défaut global. L’installation reste `release-6a59cb4ef75c45d7` et la recette native/GPU est toujours ouverte.
