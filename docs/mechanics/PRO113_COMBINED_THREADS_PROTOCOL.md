# PRO113 — essai combiné avec quatre threads

Protocole établi avant lancement. Un seul calcul dans un nouveau dossier ; aucune relance automatique ni modification de PRO111.

## Motif et entrées

PRO111 a expiré à 1 800 s avant la décharge complète. PRO112 a terminé à quatre threads avec des écarts inférieurs à sa tolérance de reproductibilité sur une référence plus petite. Cela justifie cet essai, sans garantir sa durée ou sa précision spatiale.

Copier **octet pour octet** `panel.inp` et `topology.json` de PRO111 après contrôle de son étude contre la preuve archivée et de tous ses artefacts. Vérifier aussi l'étude complète PRO112 contre sa preuve et ses artefacts. Geler leurs empreintes dans le nouveau protocole. Les anciens résultats et protocoles restent inchangés ; les sources de leur époque ne sont pas remplacées par les sources actuelles.

Même plaque fictive 20 × 20 × 1 mm, E 210 000 MPa, ν 0, plasticité parfaite à 250 MPa, pression 4 MPa puis zéro, quatre faces latérales encastrées. Même maillage de 5 408 C3D20 (26 × 26 × 8), mêmes charges et pas maximal 0,025. Comparaison avec les 2 592 éléments `z8` de PRO92 sur toutes les positions nodales communes.

## Ressources et threads

Une exécution, 4 CPU, 6 Gio, délai externe 1 800 s, image CalculiX identique aux références. `OMP_NUM_THREADS`, `CCX_NPROC_STIFFNESS`, `CCX_NPROC_EQUATION_SOLVER`, `CCX_NPROC_RESULTS` à 4, `OPENBLAS_NUM_THREADS` à 1. Enregistrer la demande et l'environnement réel du lanceur ; aucun téléchargement ni augmentation des limites. Le défaut produit reste à un thread.

## Critères inchangés

Extraction complète et finie aux temps 1 et 2, tous les nœuds et points d'intégration, appuis fixes, bilans des forces et moments ≤ 1 %, pas accepté ≤ 0,025. Comparer le vecteur déplacement sur toutes les positions communes : seuil descriptif 1 %, normalisation par l'amplitude commune maximale avec plancher 10⁻⁶ mm. Conserver champs, surface, CSV, maxima et régions. Recalculer indépendamment les extrema du CSV et contrôler sa provenance après exécution. Les points d'intégration de maillages différents ne sont pas déclarés identiques.

Un arrêt ou résultat tronqué reste un échec explicite. Aucune capture partielle PRO111 n'est une référence déchargée. Même si la paire passe, convergence spatiale globale et qualification restent `not_evaluated` : raffinement Z sur le maillage combiné et sensibilité temporelle finale restent ouverts. Aucun changement de seuil, aucun affichage produit du pli permanent, aucune qualification Corten, grandes rotations, assemblages ou fatigue déduite de cet essai.
