# Bras robot 6DOF de Jibs

Contexte pour Claude Code. Le detail du cablage et du plan firmware est dans `FIRMWARE_PLAN.md` : le lire avant toute tache sur l'electronique ou le code.

## Le projet

- Bras robot 6 axes concu dans Autodesk Fusion (projet "6DOF ARM"), pieces imprimees en PETG, plaques decoupees au laser.
- Le dossier du projet sur le Drive (`6DOF_ROBOTIC_ARM`) fait foi. Mecanique dans `mechanics/` : STL (`3dprint/petg`, `3dprint/tpu`, suivi dans `3dprint/TO_PRINT.md`), DXF (`lasercut`), guide de montage.
- Electronique : ESP32 DevKit 30 broches, 3 moteurs pas a pas avec cartes Makerbase MKS SERVO en CAN (J1 a J3), 3 servos ST3215 (J4 = ID 4, J5 = ID 6, J6 = ID 5) sur l'adaptateur Waveshare "Bus Servo Adapter (A)" relie a l'ESP32 (GPIO 17 TX / 16 RX, bornier X3 de la carte porteuse, TX-TX et RX-RX), 3 encodeurs AS5600 via un multiplexeur TCA9548A (canaux 5, 6, 7).

## Regles de travail de Jibs

- Repondre en francais.
- Ne rien modifier dans le CAD quand il pose seulement une question.
- Toujours faire une sauvegarde avant de modifier un fichier Fusion critique.
- Noter chaque piece imprimee modifiee dans `mechanics/REPRINT_LOG.md` (sur le Drive).
- Pas de conges sur les aretes cote plateau : chanfreins a 45 degres.
- Il n'aime pas les modifications non demandees. Poser une question en cas de doute.
- Dire ce qui a ete compris avant de commencer une tache importante.

## Impression 3D

- Imprimantes : Prusa Core One (buse 0.4, profil "0.20mm STRUCTURAL @COREONE 0.4"), MK4S, Prusa XL du DLL pour les grandes pieces.
- Filament : `spot_petg`.
- Suivi des impressions dans `mechanics/3dprint/` : `TO_PRINT.md` (a imprimer) puis `being_printed.md` (en cours). Une piece passe de l'un a l'autre seulement quand Jibs le dit, et quitte `being_printed.md` a sa deuxieme confirmation.
- Regle de Jibs : toujours mettre des supports dans les lamages de vis verticaux qui s'ouvrent vers le plateau.
- Fichiers tranches (.gcode) et projets PrusaSlicer (`_claude.3mf`) : dans `Downloads\gcode` sur le PC Windows (regle de Jibs du 2026-11-18), pas en vrac dans `Downloads` ni dans `Downloads\to_print`.

## Securite pour tout test sur le bras

- Jibs present et arret d'urgence a portee pour tout mouvement. Ne pas lancer de test de mouvement sans demande explicite.
- Les limites d'angle et de vitesse sont dans le firmware. Ne jamais les desactiver depuis un script de test. Le courant se regle au menu des cartes Makerbase, pas dans le firmware.
- Regle de tenue (2026-11-18) : un moteur alimente est toujours tenu (verrouille). Le firmware ne libere jamais un moteur de lui-meme, ni au demarrage ni en cas d'erreur ; il arrete et il tient. Liberer un axe demande un ordre explicite de Jibs, un axe a la fois. Detail : `FIRMWARE_PLAN.md`, section 23.
- Rien ne bouge avant un autodiagnostic reussi et un ordre explicite.
- Il n'y a pas de frein : couper le 24 V ou l'arret d'urgence fait retomber J2 et J3. Jibs pose ou soutient le bras avant de couper.
- Couper le 24 V et le 12 V avant de flasher, quelle que soit la carte (decision de Jibs du 2026-11-18). Seule exception : Jibs demande explicitement, pour ce flash-la, de le faire sous tension ; un accord donne pour un flash ne vaut pas pour le suivant. Le bras doit donc etre pose avant chaque flash.
- Premier mouvement de chaque axe a faire valider par Jibs.

## Etat (ecrit le 2026-11-18, points ouverts revus le 2026-11-25)

- Lire d'abord `GUIDE_UTILISATION.md` (mode d'emploi, valeurs en vigueur, limites connues) et `JOURNAL_2026-11-17_18.md` (ce qui a ete fait et les erreurs commises), a la racine du projet. Le detail des mesures est dans `FIRMWARE_PLAN.md`, sections 16 a 33.
- Firmware regroupe (2026-12-12, ecrit et teste sans materiel, PAS ENCORE FLASHE : voir `A_FAIRE.md`) : `firmware/` fait tourner deux programmes dans deux taches du meme ESP32, le principal (J1 a J3 en CAN, encodeurs AS5600, `firmware/src/`) et celui des servos (J4 a J6, `firmware/src/servos/`, copie de `firmware_servos/`). Memes commandes serie sur les deux. Ils partagent le port USB a 460800 bauds : les lignes des servos sont prefixees `s:` (`firmware/include/canal.h`) ; cote PC, `tools/port_bras.py` ouvre le port une fois et rend deux cartes logiques. `firmware_servos/` reste pour l'ancienne carte "Servo Driver with ESP32", plus utilisee.
- Outils PC dans `tools/` : `bras.py` (six axes, poses, sequences), `jog.py` (pas a pas aux fleches), `commande.py` (commande brute), `cinematique.py` (calcul seul, NON VERIFIE sur le bras). Tests sans materiel : `python3 -m unittest discover -s tools -p "test_*.py"`.
- Le PC Linux de Jibs compile et flashe avec `uvx platformio` (la commande `pio` installee y est cassee). Utiliser les noms de port `/dev/serial/by-id/...` donnes dans le guide.
- Architecture : un seul ESP32 sur la carte porteuse, deux cartes logiques (principal, servos) coordonnees par le PC sur le meme port USB. Avant le 2026-12-12 : deux ESP32 sur deux ports USB.
- Application web dans `webapp/` (mode flux, simulateur, 3D) : `webapp/LISEZ_MOI.md`. Seance du 24 au 25 novembre (saccades du mode flux) : `JOURNAL_2026-11-24_25.md`. Carte porteuse : `electronics/PCB_HANDOFF_2026-11-20.md`.
- Procedures a suivre avant d'agir, dans `.claude/skills/` : `flasher-carte`, `zeros-et-limites`, `balayage-encodeurs`, `essai-flux`, `pcb-carte-porteuse`, `fin-de-seance`, `reste-a-faire`.
- Points ouverts : la seule liste a jour est `A_FAIRE.md`, a la racine. Principaux au 2026-11-25 : oscillation de J1 en mode flux ; aimants de J1 et J2 trop pres (ils etaient trop loin le 18) ; limites de J2 et J3 a reverifier apres la reprise de leurs zeros ; J2 lache a 150 tr/min sous charge (tout est a 60) ; cinematique jamais comparee a une mesure exterieure ; arret d'urgence jamais essaye volontairement. Le recentrage des servos, lui, a ete fait le 24.
