# I3.01 — Sources et transformations physiques figées

Livraison du 11 octobre 2026. Chaque analyse produit un **SourceImportContract** : original conservé, entrée sélectionnée, normalisation et candidat, empreintes SHA-256 et tailles, provenance, dimensions d’origine et du projet, unités, mapping physique, inverse et fenêtres des panneaux. `source-import.json` et le SVG maître sont des artefacts de la révision, couverts par son inventaire et son rapport. Le snapshot transmis à React contient ce contrat, décodé par Effect.

Le lecteur SVG utilise maintenant une seule échelle pour X et Y. L’ancienne tolérance de 0,5 % pouvait étirer légèrement un dessin : les ratios différents sont désormais refusés, avec une consigne de recadrage explicite. La tolérance numérique de comparaison est 10⁻⁹ ; elle ne permet aucune échelle indépendante sur Y. Un changement de fichier pendant la lecture empêche la publication d’un rapport figé.

Pour les images, le contrat garde dimensions brutes et orientées, orientation EXIF, matrices et inverses des huit orientations, PNG RGB normalisé et empreinte des pixels. Le mm/pixel est uniforme ; les DPI ne donnent aucune dimension physique implicite. Composition sur fond blanc et vectorisation sont des opérations avec perte : elles sont déclarées comme telles, avec reprise depuis le fichier original conservé. Les déclarations SVG en mm restent distinctes des dimensions choisies pour le projet. Le DXF doit déclarer les mm et conserve ses coordonnées sans rééchelonnement, avec inversion réversible de Y.

Les fenêtres de panneaux et leurs translations inverses utilisent exactement `index × (largeur + intervalle)`. Le SVG maître reste disponible pour retrouver le métal retiré des intervalles : une découpe de fenêtre ne prétend pas être une transformation géométrique bijective. Pour SVG/DXF, normalisation et candidat peuvent désigner le même SVG canonique ; pour une image, le PNG normalisé et le SVG candidat sont distincts.

L’origine d’import est persistée et vérifiée même après correction. Une correction garde cette origine et sélectionne une nouvelle entrée ; undo/redo et sauvegarde/restauration la conservent. Un changement de réglages laisse le contrat de la révision en état `stale` jusqu’à une nouvelle analyse. Une pièce normalisée ou candidate altérée est refusée. Les projets anciens restent lisibles sans réécriture : leur prochaine analyse annonce une provenance inconnue. Les dimensions indisponibles restent explicitement nulles et n’approuvent aucun dessin ; une image illisible ne reçoit pas de faux aperçu. Le copier-coller ChatGPT est enregistré comme génération manuelle, sans fournisseur connecté.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite Python hors solveurs/campagnes/maillage | 988 réussis, 1 ignoré, 16 désélectionnés | [Journal](python-tests.log) |
| Contrat d’import Python | 33 cas dans la suite : échelle/inverse, pixels des 8 orientations réelles, intervalles, provenance, ancien projet, reprise, altérations et mutation pendant lecture | [Tests](../../../tests/test_source_import.py) |
| Suite frontend | 342 réussis | [Journal](node-tests.log) |
| Contrats Effect d’import | 10 snapshots du vrai dispatcher SVG/image/DXF et image illisible, états courant/périmé, 20 réponses incohérentes refusées | [Extrait](source-import-effect-tests.log), [fixture](../../../desktop/tests/sourceImport.fixture.py), [tests](../../../desktop/tests/sourceImport.test.mjs) |
| Worker JSON et fichiers réels | 15 assertions : import, pont explicite, undo/redo, sauvegarde restaurée et ZIP relu | [Résultats](backend-checks.json), [recette](run-worker.py), [journal](backend-run.log), [requêtes](backend-requests.json) |
| Transport Effect et processus Python | 3 lectures directes et 3 via Effect identiques, abonnement libéré | [Résultats](effect-real-worker.json), [journal](effect-real-worker.log) |
| Frontières et opérations | 139 sources, 56 opérations | [Frontières](boundary-checks.json), [opérations](operation-checks.json) |
| Build natif | Installation propre, TypeScript/Vite/Rust réussis, reçu cohérent | [Journal](native-build.log), [reçu](native-receipt.json) |
| Format, lint du module/nouveaux tests et diff | Réussite | [Format](format-check.log), [test](test-format-check.log), [lint](new-source-lint.log), [périmètre CI](ci-lint-scope.log) |

Les [contrats avant](original-source-import.json) et [après correction](corrected-source-import.json) viennent du vrai worker. La [sauvegarde de preuve](exports/project-trace.zip) conserve leurs pièces et est restaurée/reouverte dans un autre dossier pendant la recette. L’[export pour revue](exports/dossier-exercice.zip) est relu indépendamment ; il ne devient pas une autorisation de fabrication. Les [empreintes d’implémentation](implementation-sources.json) identifient les sources finales.

La recette travaille dans des dossiers temporaires et des données d’application isolées. Aucun solveur, fournisseur, CI distante, interaction native ou agent indépendant lancé. Le reçu confirme la compilation native et garde `native_ui_tested: false`. Les mesures de trois lancements de processus sont descriptives ; aucun gain de performance n’en est déduit. Les documents d’origine/normaux de ce contrat sont des références de projet/révision ; le dossier atelier autonome avec sources gelées reste D5.

Le recadrage/marges/format assistés restent I3.02, les unités physiques du nettoyage I3.03, les aperçus Effect I3.05 et l’inspecteur visible I3.07. Cette livraison ne clôt pas la session humaine U2.06.

Ordre de reprise vérifié dans le registre : I3.04 est indépendante après I3.01. I3.02 attend aussi U2.06 ; son recadrage ne peut pas être déclaré livré avant cette dépendance.
