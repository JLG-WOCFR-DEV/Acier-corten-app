# PRO112 — reproductibilité et durée avec quatre threads

Protocole fixé avant exécution. Un seul calcul de référence, pas de relance.

Référence : PRO88 `edge-2`, 1 536 éléments C3D20, plaque fictive 20 × 20 × 1 mm, pression 4 MPa puis zéro, encastrements et matériau historiques inchangés. Copier octet pour octet `panel.inp` et `topology.json` après vérification de leurs empreintes ainsi que des sorties de référence. Même image CalculiX, aucun téléchargement.

Budget du candidat : 4 CPU, 3 Gio, 600 secondes. Une seule exécution, quatre threads demandés explicitement pour OpenMP, assemblage, résolution et résultats CalculiX ; OpenBLAS reste à un thread pour éviter une seconde parallélisation imbriquée. Le défaut applicatif demeure un thread. Le manuel officiel [CalculiX 2.20, chapitre 2](https://www.dhondt.de/ccx_2.20.pdf#page=12) décrit ces réglages. La version Debian installée 2.20-1 est construite avec `USE_MT=1` dans ses [règles officielles](https://sources.debian.org/src/calculix-ccx/2.20-1/debian/rules/).

Avant lancement : mêmes empreintes, sources et protocole gelés ; aucune sortie préexistante. Après lancement : même image, entrée inchangée, ressources/environnement tracés, extraction complète aux temps 1 et 2, appuis fixes, équilibre forces/moments ≤ 1 %, 80 incréments acceptés de pas maximal 0,025.

Critère de reproductibilité fixé avant calcul :
- Écart vectoriel maximal des déplacements sur toutes les positions communes, divisé par la plus grande amplitude commune (plancher 10⁻⁶ mm), ≤ 10⁻⁴ à chaque fin de phase.
- Sur les mêmes éléments et points d’intégration, écart maximal d’une composante de contrainte / 250 MPa ≤ 10⁻⁴.
- Écart maximal de PEEQ / plus grande PEEQ de la phase (plancher 10⁻¹⁰) ≤ 10⁻⁴.

Ce seuil, 0,01 %, teste la reproductibilité de l’exécution avec un fichier identique ; il ne remplace pas le critère spatial de 1 %. Il laisse une marge au dernier chiffre des sorties imprimées sans accepter une différence physique importante. Les positions et temps doivent correspondre exactement. Aucune moyenne ne masque un maximum.

La durée du candidat sera comparée à la durée historique, avec versions et limites. Ce ratio d’une seule paire n’est qu’indicatif : ni charge système identique démontrée, ni répétitions, ni promesse de gain général. Un échec ou dépassement est conservé et ne déclenche pas de second essai.

Convergence spatiale globale et qualification restent `not_evaluated`, y compris si le critère de reproductibilité est satisfait. Aucun redémarrage de PRO111 et aucune activation automatique de quatre threads dans l’application.
