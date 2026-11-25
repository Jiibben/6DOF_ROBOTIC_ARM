# À faire : bras 6DOF

Dernière mise à jour : 2026-11-25, séance PCB (carte v0.5, commande PCBWay déposée), puis rangement du dépôt, nouveaux skills et contrôle final : tout est commité, fusionné dans `main` et poussé sur GitHub.

C'est la seule liste de ce qui reste à faire. Claude la lit quand Jibs demande où on en est, et la met à jour dès qu'un point est fait, abandonné ou ajouté (skill `reste-a-faire`). Le détail des mesures est dans les journaux (`JOURNAL_2026-11-24_25.md`) et dans `GUIDE_UTILISATION.md`.

## En priorité, à la prochaine séance

1. [ ] **Sens de J4** : Jibs joue `j4_plus45` et `j4_moins45` depuis la webapp et dit si le poignet tourne comme dans la 3D (état actuel : firmware +1, modèle −1). Ensuite rejouer le cœur.
2. [ ] **Oscillation de J1** (6,5 à 7 Hz, bras tendu, 3 à 6,5°/s) : c'est l'hésitation visible. La mécanique visible est écartée (contrôle de Jibs le 25). Suite :
   - [ ] un flash de la carte principale qui rend réglables par commande le gain de suivi de J1, sa correction lente et le réglage interne de la carte 42D (CAN 96H) ; bras soutenu ;
   - [ ] essais un par un avec `tools/diagnostic_flux/essai_j1.py` et `analyse_j1_diag.py` (référence bras tendu : moteur 0,033 à 0,065°, encodeur 0,062 à 0,125°) ;
   - [ ] `FLUX_ACCELERATION` = 0, jamais essayé ;
   - [ ] en dernier recours : éviter cette plage de vitesse ou filtrer la consigne de J1.

## Matériel

- [ ] Reculer les aimants de J1 (gain 5) et J2 (gain 7) de 0,5 à 1 mm (plage correcte 40 à 90), puis refaire le zéro de chaque axe et le balayage des encodeurs.
- [ ] J2 : il a glissé de 9,6° sous la charge le 24, et il saute à l'inversion à pleine allure (jusqu'à 1,4°, outil 13,5 mm plus bas une fois). Contrôler sa courroie et ses poulies.
- [ ] J1 : 1,73° d'écart moteur / sortie selon le sens (balayage du 24). Ni la courroie ni les poulies d'après Jibs : regarder le réducteur 10:1.
- [ ] Lire le courant nominal sur l'étiquette du NEMA17 de J1.
- [ ] Compter les dents de toutes les poulies et relever le rapport marqué sur chaque réducteur, bras hors tension (attendu : J1 40 et 145, J2 30 et 53, J3 20 et 72).
- [ ] Tourner chaque articulation à la main en regardant l'aimant : il ne doit ni décrire un cercle ni pencher.
- [ ] Monter la poulie de J1 rallongée de 4 mm (puis `HAUTEUR_EPAULE` = 246,68) et les cales de 35 mm (puis `Z_TABLE_MM` = −84).

## PCB (carte porteuse, `electronics/pcb/`)

État, décisions et résultat des revues : `electronics/PCB_HANDOFF_2026-11-20.md`. Carte v0.5 (85,1 × 64,8 mm) : trois positions pour la rangée de droite de l'ESP32 (22,86, 25,4 et 27,94 mm), deux pour le TCA9548A, bornier des servos X3 à 4 pôles (4e borne libre, NC), R9 entre l'ESP32 et le TCA9548A. La v0.4 a été revue par cinq agents le 25 (connexions, brochages, mécanique, électrique, fabrication) : aucun défaut bloquant. La v0.5 ne change que le sens de R9 et le routage (CAN TX passe de 187 mm et 6 vias à 37 mm sans via ; 18 vias au lieu de 32) ; elle a repassé le DRC (0 défaut) et le contrôle des liaisons depuis le cuivre (`electronics/pcb/controle_liaisons.py`, conforme), sans nouvelle revue par agents. Jibs a posé les pièces sur la feuille imprimée : dimensions et broches conformes.

- [x] 2026-11-25, Jibs : feuille imprimée (v0.3), pièces posées dessus, dimensions et broches conformes. L'imprimante de l'uni réduit à 96 % : y imprimer `electronics/pcb/carte_porteuse_echelle_1_imprimante_uni.pdf`, agrandi de 100/96.
- [x] 2026-11-25, Jibs : `SC7` est bien en face de `VIN` sur le module TCA9548A, comme sur la carte.
- [x] 2026-11-25, Jibs : l'emplacement sur la plaque n'est pas un problème, la carte y passe sans gêne ; les 4 trous M3 seront percés à la pose.
- [ ] Jibs : mesurer SDA–VIN sur le module TCA9548A hors tension. Si 10 kΩ, ne pas monter R1 et R2, ou y mettre 4,7 kΩ.
- [ ] Jibs, USB seul : mesurer la broche VIN de l'ESP32. De 4,6 à 4,75 V, la carte a sa diode USB ; environ 5,0 V, elle n'en a pas (D1 protège le buck dans les deux cas).
- [ ] Jibs, avant de câbler : lire les noms gravés sur le module CAN réel (attendu : 3V3, GND, CTX, CRX, CANH, CANL) et sur l'adaptateur Waveshare quand il arrive. Ils n'ont jamais été lus (question Q2 de la passation, restée ouverte) ; le bornier X2 de la carte porte 3V3, GND, TX, RX.
- [ ] Acheter ce qui manque : 1 diode 1N5819, 1 résistance 10 kΩ, des borniers verts d'une pièce au pas de 2,54 mm (1 × 2 pôles, 5 × 4 pôles ; plus de 3 pôles depuis la v0.4), 2 barrettes femelles de 15 et 2 de 12.
- [ ] Jibs, avant de commander : mesurer la broche d'un bornier du campus. Les trous font 1,2 mm ; la broche (diagonale comprise) doit rester sous 1,1 mm environ. Sinon le dire à Claude, qui agrandira les trous.
- [ ] Commande PCBWay déposée le 2026-11-25 (produit W1130578AS1K1 : v0.5, 5 pièces, vernis vert, 5,00 $ + 6,80 $ de port Global Direct), en attente de la vérification des fichiers par PCBWay. Reste à payer dès que le statut passe à « Awaiting Payment », et à répondre à leurs questions s'il y en a.
- [ ] Au montage : ouvertures des borniers vers le bord de la carte ; régler le buck entre 5,0 et 5,2 V mesurés sur X1 avant d'enficher l'ESP32 ; tête de vis côté composants au trou voisin du bornier J1.
- [ ] Au câblage des servos : la borne GND de X3 met la masse de l'adaptateur Waveshare en parallèle avec son fil vers l'étoile (`WIRING.md` 2.5 et 2.7). Bien serrer le fil de puissance vers l'étoile, sinon le retour des servos passerait par la carte.
- [ ] Au passage des servos sur la carte : `firmware_servos/include/config.h` utilise GPIO 18/19, la carte câble GPIO 17 (TX) et 16 (RX).
- [ ] Essai possible sans la carte : bouton EN de l'ESP32 maintenu, mesurer CANH − CANL. De 1,5 à 3 V, le bus est tenu actif pendant le reset, ce qui expliquerait le mouvement au flash du 24 ; R9 le corrige sur la carte.

## Réglages et vérifications sur le bras

- [ ] Limites de J2 : à revérifier en bout de course (son zéro a changé de 25° le 24). Limites de J3 : à revérifier après le nouveau zéro (3711).
- [ ] Revérifier les poses de `poses/poses.json` à faible vitesse ; `sequences/demo.seq` a encore J5 dans l'ancien sens.
- [ ] Sens de J6 (−1 « à l'essai » depuis le 24) et sens de X du modèle (hypothèse de Cowork) : à confirmer.
- [ ] Relire `limites` sur la carte des servos : le plafond de J5 doit être passé de 170 à 93 avec les flashes du 24 et du 25 (la carte principale affiche bien ±95 pour J2).

## Logiciel et firmware

- [ ] Remettre `FLUX_DIAGNOSTIC` à `false` sur les deux cartes quand l'enquête sur J1 est finie.
- [ ] Décider du sort de deux bouts de code laissés inactifs : la mise à l'échelle des vitesses par microsteps (`firmware/src/mks_can.cpp`, jamais validée) et les constantes anti stick-slip des servos (neutralisées).
- [ ] Cœur (`sequences/coeur_z.seq`) : remplacer l'approche articulaire par une approche en ligne droite depuis une pose de dégagement.
- [ ] Dessin sur tableau blanc : à faire comme une fonction à part (demande de Jibs le 24). À discuter d'abord : distance et orientation du plan, hauteur et pression du stylo.
- [ ] Relire `zeros` sur la carte principale à la prochaine séance et comparer à `GUIDE_UTILISATION.md` section 6 : le zéro de J3 (3711) y a été reporté le 25 d'après le journal, pas relu sur la carte.
- [ ] Journaux : choisir entre `logs/` (dossier Drive, qui fabrique des copies `.conflict`) et `~/bras6dof_journaux` ; `logs/telemetrie_2026-11-24.csv` contient des lignes de simulation entre 15 h 37 et 15 h 46. Depuis le 2026-11-25, git ignore les journaux bruts (`logs/telemetrie_*.csv`, `logs/cycles_*.csv`, `logs/webapp_*.log` : la télémétrie du 24 pèse 123 Mo, GitHub refuse au-delà de 100) et les copies `.conflict` ; ils restent sur le Drive.
- [ ] Jibs : jeter `~/bras6dof_conflits_2026-11-25/` quand il veut. Ce sont les 20 anciennes copies `.conflict` de fichiers source (toutes plus vieilles que le fichier courant) et un ancien `index-rf8Cb_af.js`, sortis du dépôt le 25.
- [ ] Peu prioritaire, le PC étant hors de cause pour les saccades : sortir `trace_outil()` du verrou, test de collision du jog un cycle sur trois, limite d'accélération articulaire du jog.

## Fait récemment

- [x] 2026-11-25 : contrôle final du dépôt avant de pousser. Les règles de `LLM_HANDOFF_firmware/CLAUDE.md` n'étaient chargées par aucune séance lancée à la racine : ajout d'un `CLAUDE.md` à la racine qui les importe. Passages périmés corrigés : `GUIDE_UTILISATION.md` (zéro de J3 3711, commandes `kp`, `courant`, `microstep`, journaux de la webapp, réglages en vigueur, mode flux « utilisé sur le bras »), `NOTES_RAPPORT.md` et `webapp/LISEZ_MOI.md` (retard 100 ms, firmwares flashés), points ouverts du fichier de règles, questions de la passation du PCB (seule Q2 reste ouverte).
- [x] 2026-11-25 : cinq skills ajoutés dans `.claude/skills/` à la demande de Jibs : `flasher-carte`, `essai-flux`, `zeros-et-limites`, `pcb-carte-porteuse`, `fin-de-seance`. Écrits d'après les journaux, le guide et les incidents du 24 ; pas essayés par des agents (un essai ferait bouger le vrai bras). `README.md` complété : mesures réelles (jeu, justesse, flux, ce qui n'est pas mesuré) et tableau des méthodes de travail avec l'IA.
- [x] 2026-11-25 : l'ESP32 principal est un DevKit à 30 broches (confirmé par Jibs), « 38 broches » corrigé dans `FIRMWARE_PLAN.md`, `CLAUDE.md`, `00_LIRE_EN_PREMIER.md`, `WIRING.md`, `PCB_HANDOFF` et le schéma de câblage (régénéré). Laissés tels quels : le journal du 17-18 et l'archive de conception d'octobre.
- [x] 2026-11-25 : dépôt rangé à la demande de Jibs. PCB (`electronics/pcb/`) et passation commités, branche `flux-diagnostic-anti-stick-slip` fusionnée dans `main` ; 58 copies `.conflict` enlevées (celles des journaux étaient des débuts exacts des fichiers courants) ; section « Carrier board » et images de la carte dans le `README.md`.
- [x] 2026-11-25 : PCB, besoin clarifié (CAN, buck et 12 V hors de la carte), schéma et carte générés par scripts dans `electronics/pcb/` ; revue par cinq agents, corrections reportées dans la v0.2 ; ERC et DRC à 0 défaut, Gerber exportés. Puis v0.3 et v0.4 à la demande de Jibs : rangée de droite de l'ESP32 en trois positions, R9 déplacée, bornier des servos à 4 pôles ; contrôle final (DRC à 0 défaut, liaisons recalculées depuis le cuivre conformes à `WIRING.md`), revue de la v0.4 par cinq agents sans défaut bloquant, puis v0.5 (R9 retournée, CAN TX raccourcie), Gerber refaits.
- [x] 2026-11-25 : poignets sans arrêts (loi d'origine, Kp des servos J5 64 et J6 96).
- [x] 2026-11-25 : retard de lecture des consignes à 100 ms sur les deux cartes.
- [x] 2026-11-25 : diagnostic `D;` par cycle sur les deux cartes, journaux `diag_*.csv`.
- [x] 2026-11-25 : cause de l'hésitation identifiée (J1) ; courant de J1 à 3000 mA essayé, sans effet.
- [x] 2026-11-25 : mécanique visible de J1 contrôlée par Jibs (courroie tendue, pas de saut, pas de frottement, pas de jeu sensible).
- [x] 2026-11-24 : aimant de J3 déplacé (gain 72) et zéro de J3 repris.
- [x] 2026-11-24 : les recentrages des servos (zéros à 2048) survivent à une coupure du 12 V.
- [x] 2026-11-24 : les tests n'écrivent plus dans le vrai `logs/`.
