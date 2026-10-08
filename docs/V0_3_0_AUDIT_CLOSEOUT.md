# NHR-RT v0.3.0 — clôture de l'audit

**Date :** 8 octobre 2026 (America/Toronto).  
**Conclusion :** audit clos pour le périmètre de release défini ci-dessous ; passage au cleanup et à la préparation de v0.3.0. Aucune publication effectuée.

## Version et périmètre examinés

- Code candidat : `dev`, commit `eb824d798082210eaeb07ec5f7890f1573803ba6`, dans le worktree `nhr-rt-dev`.
- Production conservée : `main`, `bac14f76d305bd91a9e0d693b6a246bd5120ea1a`, dans `nhr-rt`. Les modifications documentaires préexistantes de ce checkout sont conservées.
- Les corrections de l'audit ont été consolidées à `a90d3d7`, puis complétées à `eb824d7` : réception des snapshots indépendante du verrou de la façade, notification des observateurs différée, validation et latch synchrones conservés. Cette correction a été relue pour la clôture.
- M1–M6 constituent le périmètre fonctionnel. M6.5 reste exclue de cette phase. M7 est accepté pour ses volets audit, régression et campagne physique minimale ; son volet publication reste ouvert.
- La revue finale ne modifie aucun code de production, profil approuvé, seuil, runner ou preuve physique. Elle ne lance ni service physique, ni IVI, ni CAN.

## Bilan logiciel

Les 18 observations F01–F18 du [rapport initial](V0_3_0_DEEP_AUDIT.md) ont une correction ou une disposition explicite, détaillée dans le [registre des corrections](V0_3_0_AUDIT_CORRECTIONS.md).

| Observations | Disposition de clôture |
|---|---|
| F01, F02, F03, F07, F10 | Arrêt prioritaire sur les erreurs de preuve, état actif incertain conservateur, supervision du passage SoP au repos, admission fermée pendant shutdown et réservation transactionnelle. Régressions logicielles plus arrêts/repos physiques ciblés. |
| F04, F05, F08, F09 | Latch atomique des fautes, validation des quantités finies et booléens stricts. Injection physique False puis True acceptée ; cas numériques malformés couverts par tests logiciels. |
| F06 | Attente backend bornée, commandes actives ultérieures interdites et commandes obsolètes filtrées. Arrêt physique indépendant observé après perte du service ; impossibilité d'interrompre un appel COM déjà engagé conservée comme limite du contrat. |
| F11, F12, F18 | Configuration dérivée des octets figés, admission HTTP Host/Origin/JSON, IPv6 non supporté refusé explicitement. Couverture logicielle adaptée, sans campagne physique supplémentaire nécessaire. |
| F13, F14, F15, F16, F17 | Santé d'acquisition, cohérence des modes CSV, fermeture SSE, interlocks incomplets, statistiques et extraction en mémoire bornée. Régressions logicielles et acquisition physique nominale ; aucune qualification générale de cadence ou de durée maximale. |
| Duplication et cohérence | CLI et service partagent le moteur de workflow ; validation commune et responsabilités documentées. Pas de suppression spéculative de fonctions publiques ou de généralisation supplémentaire nécessaire à la clôture. |

Le fichier `tests/test_audit_regressions.py` comporte **41 cas** : les 39 cas des corrections initiales et deux cas HTTP/verrou ajoutés à `eb824d7`. Les probes du rapport initial restent des reproductions historiques des défauts sur `main` ; elles ne doivent pas être exécutées comme des assertions de bon fonctionnement du candidat corrigé.

**Revalidation finale :** **279 tests réussis, 2 ignorés en 156,73 s** le 8 octobre 2026 sur ce candidat. `compileall` et `git diff --check` réussis.
Les deux tests matériels restent désactivés ; la campagne physique est justifiée par les preuves distinctes ci-dessous. Les tests existants incluent l'intégration client 64 bits / service logiciel 32 bits.

## Campagne physique retenue

Preuves locales : `nhr-rt/approved/v030-validation/`, en particulier `ACCEPTANCE.md` et les revues `evidence/*/validation.json` / `validation.md`. Les neuf runs retenus déclarent le même candidat `eb824d7`, sur NHR `DC PM 1`, série `79503`, DUT déclaré `Module P32B613`.

| Scénario | Run-id | Acceptation retenue |
|---|---|---|
| Nominal intégré | `8a30f2d2-0a52-4628-b8ec-65e009b8229c` | Huit étapes CC/CCCV/CP/CSV, réduction/restauration SoP, repos final et état sûr après reconnexion. CCCV terminé volontairement, pas par cutoff naturel. |
| Arrêt opérateur | `efa19bb1-dadf-43ca-ad08-54c65d8852b7` | Arrêt coopératif, répétition idempotente, état sûr et cause conservée. |
| Interlock | `7f0c2eb9-2e1f-4f07-90ed-b51b250fc620` | Refus de démarrage unsafe puis impulsion synthétique False→True mémorisée et arrêt. |
| Perte de source | `ff163369-ddf8-4ebb-ac03-a9960570c375` | Gate synthétique périmé, détection à 2,018 s pour max age 2 s, arrêt et état sûr. |
| SoP charge faible | `3fcd33e8-f631-4a53-bf74-4eaba14580c9` | 25 W sous minimum 50 W pendant deux cycles ; repos terminal 10,345 s, sortie OFF. |
| SoP décharge faible | `4e949f7a-edbc-4501-a915-631385cc3527` | Même règle en décharge ; repos terminal 10,573 s, état sûr. |
| SoP décharge zéro | `b3448052-5b3d-478a-9808-cca06af0cc03` | Cause zéro, repos terminal 10,387 s et état sûr. |
| SoP décharge périmé | `a3b397ae-e378-4a83-9d35-9be7fd787589` | Gate toujours vivant, SoP périmé à 2,032 s ; repos terminal 10,289 s et état sûr. |
| Perte service/watchdog et récupération | `92278e75-052c-4060-b8a9-ea2049715e8d` | Arrêt observé, confirmation opérateur <10 s, CAN proche de zéro à 7,233 s après demande de coupure ; récupération interrupted sans reprise automatique. |

La récupération watchdog est une seconde revue du même run, pas un dixième run. Les essais nominaux antérieurs à la correction et les tentatives de récupération incomplètes restent historiques ; ils ne sont pas utilisés pour remplacer les neuf acceptations ci-dessus.

La revue finale a recalculé les SHA-256 des copies run/preflight et des inputs couverts par les approbations figées : **aucune divergence**. Les huit runs finalisés totalisent **52 entrées de manifeste** vérifiées en taille et hash. Les dix dossiers de revue (neuf runs plus récupération) totalisent 116 hashes de copies et 270 vérifications d'inputs ; ces totaux incluent des fichiers répétés, pas autant de fichiers uniques. Résultats et hashes des revues : [contrôle d'intégrité](audits/V0_3_0_CLOSEOUT_EVIDENCE.json).

Les champs originaux `PENDING_REVIEW` des formulaires opérateur/checks restent inchangés. La décision d'acceptation est celle des revues `validation.json` / `validation.md`, consolidées dans `ACCEPTANCE.md`, et de la confirmation de l'opérateur dans cette conversation. La revue finale ne réécrit pas ces données originales.

## Réserves conservées et décision

| Réserve | Conséquence pour la release |
|---|---|
| Sources de qualification gate/SoP synthétiques | Acceptation de la réaction NHR à ces entrées ; pas qualification d'une isolation physique, d'une déconnexion CAN réelle ou de toute la chaîne DBC/BMS. Les preuves BMS historiques restent complémentaires dans leur propre périmètre. |
| Timeout COM / protection indépendante | F06 clos avec contrat borné logiciel et protection watchdog/procédure de banc indépendante. La perte du service ne qualifie pas tous les blocages possibles du driver ; aucune garantie d'arrêt physique par le timeout Python seul. |
| Délais électriques et SoP | Mesures et confirmation opérateur conservées, sans garantie générale de 1 Hz, de suivi instantané des chutes ou de borne électrique pour tout scénario. La courte transition à 25 W ne prouve pas un plafonnement électrique établi à 25 W. |
| Canal température NHR non raccordé/non qualifié | Exclu comme interlock thermique qualifié ; températures BMS et limites du banc selon configuration revue. Aucun changement automatique de seuil. |
| Gate synthétique stale pendant cleanup | Latch tardif après arrêt/repos/arm revoke, sans reprise active ni remplacement de la cause. Réserve de chronologie des métadonnées conservée ; pas défaut actif confirmé par les revues. |
| Consignes mémorisées pendant repos | Sortie OFF vérifiée, valeurs conservées pendant l'attente puis annulées au cleanup ; ne pas confondre consigne mémorisée et sortie active. |
| Watchdog : fichiers interrompus | Pas de rapport terminal ni manifeste final attendu après mort du service. `final_safe_state.verified=false` reste exact ; runtime déconnecté OFF n'est pas un readback matériel. Acceptation physique fondée sur CAN/opérateur et reprise interdite. |
| Jitter acquisition / pertes de snapshots CAN | Pas de cadence déterministe ni de transport sans perte revendiqués. Campagne nominale sans erreur CSV ; réserves chiffrées conservées dans sa revue. |
| Cutoff CCCV naturel, SoP négatif/charge zéro, durées 8/12 h | Non qualifiés physiquement par cette campagne. Couverture logicielle/historique applicable conservée ; durées maximales présentées comme plafonds logiciels. Pas de nouvelle campagne requise pour publier dans ce périmètre limité. |

Ces réserves définissent les limites à publier. Elles ne constituent pas de nouvelles fonctionnalités à implémenter pour cette phase. Aucun nouveau défaut bloquant n'a été confirmé par cette revue finale. L'audit n'est pas une preuve formelle d'absence de tout défaut, ni une certification générale du banc.

## Travail restant et ordre proposé

1. **Cleanup ciblé sur dev.** Corriger les incohérences documentaires restantes, supprimer uniquement les éléments temporaires effectivement identifiés et vérifier les références. Garder les preuves approuvées et les APIs/compatibilités utilisées. Les preuves locales sont ignorées par Git : décider d'une archive durable et portable, avec hashes, avant toute suppression.
2. **Préparer la release.** Notes v0.3.0 et limites ci-dessus ; versions package/banner cohérentes ; revue visuelle finale du Monitor et smoke test du wheel installé dans les environnements 32/64 bits. Le wheel antérieurement vérifié à `a90d3d7` n'est pas l'artefact publié de `eb824d7`.
3. **Valider les éventuelles modifications.** Toute modification comportementale après `eb824d7` demande des tests ciblés et une décision sur les preuves physiques affectées. Un cleanup documentaire seul ne change pas le code physiquement accepté ; documenter cette relation de provenance.
4. **Intégrer et publier.** Intégration contrôlée de dev vers main, sans perdre les modifications documentaires préexistantes de main ; vérification du candidat final, version 0.3.0, tag/push/release sous autorisation de publication.

À cette clôture, la version package reste 0.2.0 ; aucune fusion, aucun tag, aucun push ni aucune publication n'ont été effectués. Le cleanup et la publication sont les prochaines étapes, séparées de cette décision d'audit.


## Suivi — cleanup et archivage du 8 octobre

Le [cleanup documentaire et l’archivage local](V0_3_0_CLEANUP.md) sont terminés.
L’[archive vérifiée](../archives/v030-audit-validation-20261008/README.md) conserve
les preuves originales, leurs réserves, les captures CAN et le code exact
`eb824d7`. Aucun comportement logiciel accepté physiquement n’a changé.
La préparation de release, les vérifications finales et la publication restent
les prochaines étapes.
