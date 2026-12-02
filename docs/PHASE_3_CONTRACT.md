# Contrat de la Phase 3 — NHR-RT et CAN-PY

L’objectif de la v0.4.0 est de préparer, suivre et terminer un essai sur un seul cycler depuis une interface web locale, avec les données CAN et NHR prêtes pour le post-traitement.

L’interface orchestre la session opérateur. CAN-PY reste responsable de l’acquisition CAN et de ses fichiers. NHR-RT reste responsable du cycler, des workflows, des protections et de la vérification de l’état final.

## Périmètre de la v0.4.0

| Fonction | Contrat |
| --- | --- |
| Accès au banc | Un point d’entrée ouvre l’interface web locale. CAN-PY et NHR-RT peuvent être utilisés seuls ou ensemble. L’opérateur peut sélectionner un cycler à la fois, accéder aux configurations et aux informations déjà disponibles, et consulter la configuration et les capacités du NHR sélectionné. |
| Suivi en direct | Le NHR affiche au minimum la tension, le courant et la puissance. Le volet CAN affiche la dernière valeur reçue et la fraîcheur de chaque signal diffusé par CAN-PY. L’opérateur choisit les signaux à tracer. Il peut zoomer, naviguer dans le temps et lire les valeurs au curseur. Les deux sources utilisent une référence temporelle commune lorsqu’elles sont actives ensemble. |
| Visibilité du SoP | Lorsque le SoP est actif, l’interface affiche la limite BMS dans la direction active, la consigne demandée par le workflow, la consigne appliquée au NHR et la mesure réelle. Elle indique quand le SoP est la limite qui contraint le cycler. |
| Captures CAN et NHR | L’opérateur peut observer chaque source sans capture manuelle, puis démarrer et arrêter les captures indépendamment ou les démarrer ensemble. Si une seule capture démarre lors d’une demande groupée, l’orchestrateur demande l’arrêt de la capture qu’il vient de lancer, affiche l’erreur et vérifie le résultat de l’arrêt. Une capture indépendante déjà en cours reste sous le contrôle de l’opérateur. Chaque capture conserve ses fichiers sources, ses horodatages et son manifeste. Les preuves d’un workflow NHR suivent leur propre cycle de vie. |
| Exécution du workflow | L’opérateur choisit un profil approuvé, consulte le préflight et ses blocages, confirme le lancement et suit l’étape en cours. L’arrêt d’un workflow ou d’une séquence en cours est obligatoire. L’interface affiche distinctement la demande d’arrêt, le résultat terminal et la vérification finale du cycler. Après réouverture de l’interface, l’opérateur retrouve le run en cours. La fin anticipée de l’étape active est souhaitée si l’interface peut reprendre la commande NHR-RT existante avec les mêmes règles et la même trace opérateur. |
| Dossier de session et CSV fusionné | La fiche identifie le DUT, le cycler, le profil exact, le résultat et les fichiers disponibles. Si l’option de fusion est sélectionnée au lancement, le CSV fusionné est généré automatiquement dès que les sources requises sont finalisées. La fusion peut aussi être lancée après l’essai. Elle reprend les conventions actuelles de CAN-PY. Son état et ses erreurs sont visibles, et les fichiers originaux restent disponibles. |
| Aperçu des profils | Avant le lancement, l’opérateur peut lire la séquence, les consignes, les unités, les conditions de fin, les seuils et la courbe d’un profil CSV. La duplication et l’édition graphique relèvent de la direction v1.0.0. |

## Critères d’acceptation de la v0.4.0

- **Utilisation indépendante.** Depuis le même point d’entrée, une session CAN seule et une session NHR seule permettent chacune le suivi en direct et la récupération des fichiers de la source.
- **Essai combiné.** Sur un seul cycler, l’opérateur sélectionne un workflow existant, démarre la capture CAN avant le préflight, puis lance et suit l’essai. Avec le SoP actif, il peut lire à l’écran la consigne demandée, la consigne appliquée et la mesure réelle.
- **Capture groupée partielle.** Si une source échoue au démarrage, l’interface signale laquelle, demande l’arrêt de la capture qu’elle vient de lancer et indique son état final. Une capture préexistante et les preuves du workflow suivent leur propre cycle de vie.
- **Reprise et arrêt.** Après fermeture et réouverture de l’interface pendant un run, l’opérateur retrouve le même run et peut en demander l’arrêt. Le résultat terminal et l’état de la vérification du cycler sont consultables.
- **Post-traitement.** Les originaux et les manifestes sont accessibles depuis la session. Le CSV fusionné est produit automatiquement lorsque l’option est activée et peut être généré à la demande après une session lorsque l’option est désactivée.

## Direction v1.0.0 à revalider

Ces objectifs orientent l’architecture. Le périmètre sera revalidé au début du développement de la v1.0.0.

| Objectif | Direction retenue |
| --- | --- |
| Transfert de l’environnement | Transférer l’environnement du PC de travail vers un PC de banc et le répliquer sur plusieurs postes. Chaque banc dispose de sa configuration. Une procédure de mise en service permet de remettre l’ensemble à un ingénieur formé. |
| Création et approbation des workflows | Créer ou dupliquer une séquence dans une vue lisible, vérifier les paramètres et lancer une simulation. La même personne peut créer et approuver. Un bouton calcule ou vérifie l’empreinte SHA-256 du profil et de ses CSV. L’approbation est une action explicite associée à cette empreinte. Une modification du contenu appelle une nouvelle revue. |
| Historique et traçabilité | Retrouver les essais par DUT, essai ou campagne et accéder aux logs et fichiers sources. Quelques métadonnées permettent une comparaison rapide. La relecture avancée et la comparaison détaillée de courbes restent des options ultérieures. |
| Essais ponctuels | Privilégier un workflow court, borné et rapide à vérifier pour démontrer un comportement ou explorer une limite. Un mode manuel complet et la modification de consignes à la volée restent hors du périmètre proposé si ce parcours couvre le besoin. |

## Organisation des dépôts

La v0.4.0 conserve deux dépôts et livre un point d’entrée commun. Une version de CAN-PY et une version de NHR-RT sont testées ensemble. L’orchestrateur s’appuie sur les interfaces des deux moteurs.

Le monorepo reste une option si les tests croisés, les mises à jour ou le transfert sur un autre poste restent difficiles. Les deux moteurs s’exécutent dans des processus distincts, quelle que soit l’organisation du code. La portabilité se mesure à la capacité de reproduire l’environnement du banc avec ses versions et sa configuration.
