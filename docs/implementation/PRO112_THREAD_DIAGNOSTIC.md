# PRO112 — reproductibilité avec quatre threads

**Un seul essai terminé en 170,621 s**, contre 340,518 s pour la référence historique à un thread. Le ratio de durée observé est 0,5011. Il est indicatif : pas de répétitions ni de charge système identique démontrée, donc aucun gain général garanti.

## Changement livré

Le lanceur `solver_runner.execute` accepte un argument explicite `solver_threads`, réservé au parallélisme expérimental CalculiX. Il refuse les valeurs non entières, les booléens, un nombre dépassant le quota CPU entier disponible et les demandes multithread Code_Aster. Le défaut reste **un thread**, y compris pour un quota CPU fractionnaire. Les projets et cas JSON ne reçoivent aucun champ nouveau.

L’environnement demandé et le nombre de threads sont conservés dans `run.json`, même en cas d’échec. OpenMP et les trois réglages CalculiX sont explicitement fixés ; OpenBLAS reste à un thread. Les défauts historiques de l’image sont ainsi explicités. Aucun basculement automatique à quatre threads dans l’interface.

## Essai et résultat

Le [protocole préalable](../mechanics/PRO112_THREAD_PROTOCOL.md) conserve exactement le fichier d’entrée et la topologie `edge-2` de PRO88 : 1 536 éléments C3D20. Une exécution, même image, 4 CPU, 3 Gio, délai 600 s. Le journal du solveur annonce jusqu’à quatre CPU pour l’assemblage, les contraintes et SPOOLES. Les fichiers sources de référence sont vérifiés avant et après.

| Comparaison | Charge | Décharge |
|---|---:|---:|
| Écart vectoriel maximal / amplitude commune | 2,771 × 10⁻¹⁰ | 2,829 × 10⁻⁷ |
| Écart maximal d’une composante de contrainte / 250 MPa | 4,000 × 10⁻⁷ | 4,000 × 10⁻⁷ |
| Écart maximal de PEEQ / échelle de phase | 3,943 × 10⁻⁷ | 3,891 × 10⁻⁷ |

Ces rapports sans dimension sont inférieurs au seuil de **10⁻⁴** fixé avant calcul. La comparaison couvre **tous les 7 565 nœuds** et **les 41 472 points d’intégration de chaque fin de phase**, à positions identiques, sans interpolation. Champs complets et finis, appuis et équilibres contrôlés ; **80 incréments**, pas maximal 0,025. Aucun avertissement enregistré.

La reproductibilité satisfait ce protocole. Cela ne démontre ni la convergence du maillage, ni l’équivalence du parallélisme sur toutes les géométries, ni la qualification physique. PRO111 reste expiré et inchangé ; aucune relance de ce dossier.

## Vérification et installation

- **73 tests ciblés réussis** : limites et traçabilité des threads, délai/nettoyage, impossibilité de relance, correspondance des points, comparaisons et contrats mécaniques. Avant ajout du lanceur expérimental, une première passe de 59 tests du runner avait également réussi.
- Réextraction des déplacements et champs depuis les sorties brutes, recomparaison à la référence et égalité avec le résumé enregistré, **sans nouveau solveur**. Il s’agit d’une relecture par les mêmes fonctions de comparaison, complétées par leurs tests numériques ; pas d’un troisième solveur indépendant.
- Installation **`release-a815ed6fceb140f7`**, précédente `release-506cc00163844ed2` conservée. Intégrité de **89 fichiers worker** vérifiée. Python installé exécuté avec `-I` hors dépôt : source identique, défaut à un thread, budget invalide refusé avant toute sortie ou appel Docker. Frontend inchangé.

Preuves légères : [dossier PRO112](../verification/pro112-thread-diagnostic/). Sorties complètes : `artifacts/pro112-thread-diagnostic-2026-09-27/`.

Relecture à sources identiques :

```sh
.venv/bin/python scripts/run_thread_diagnostic.py --out artifacts/pro112-thread-diagnostic-2026-09-27 --verify
```

## Suite

Un nouvel essai combiné pourra utiliser ce parallélisme explicite, avec un nouveau dossier et un protocole borné. Garder l’entrée et les critères, préserver l’échec PRO111, comparer les champs et conserver les statuts distincts. Le résultat présent ne suffit pas à activer une vue produit du pli permanent.
