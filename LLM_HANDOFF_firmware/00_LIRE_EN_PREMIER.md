# Dossier de reprise pour un LLM : bras robot 6DOF de Jibs

Ce dossier a servi a lancer l'ecriture du firmware. Ecrit le 2026-11-17, corrige le 2026-11-18 apres la mise en route.

MISE A JOUR DU 2026-11-18 : le firmware existe et le bras bouge sur ses six axes. Lire d'abord, a la racine du projet, `GUIDE_UTILISATION.md` puis `JOURNAL_2026-11-17_18.md`, et dans ce dossier `FIRMWARE_PLAN.md` sections 16 a 33 et `CLAUDE.md`. Le tableau et les listes ci-dessous ont ete remis a jour le 2026-11-18. Pour les valeurs, les deux `config.h` font foi.

## Ordre de lecture

1. `00_LIRE_EN_PREMIER.md` (ce fichier) : vue d'ensemble, regles, ce qui est sur et ce qui ne l'est pas.
2. `CLAUDE.md` : regles de travail de Jibs et regles de securite. A placer a la racine du projet de code.
3. `FIRMWARE_PLAN.md` : cablage, broches, geometrie, modules du firmware, autodiagnostic, journal, chaine de test.

Documents plus anciens dans le Drive, dossier `6DOF_ROBOTIC_ARM/electronics` : `WIRING.md`, `robot_schematic.py`, `robot_schematic.png/svg`. Ils decrivent le schema d'origine. `WIRING.md` a ete corrige le 2026-11-18 (broches CAN, canaux des encodeurs, ID des servos). Alimentation 24 V : Mean Well RSP-320-24 (confirme par Jibs le 2026-11-18 ; la feuille BOM est juste ; `BOM.md`, copie du 2026-10-27, indique encore LRS-350-24 et doit etre regenere avec `tools/update_bom.py`). Correction d'une erreur de la version precedente de ce fichier : `WIRING.md` ne decrit PAS un CAN en etoile, il decrit bien un bus en ligne (le mot "star" y designe la masse).

## Le systeme en une page

| Axe | Actionneur | Commande | Capteur de position absolue |
|---|---|---|---|
| J1 base | NEMA17 + reducteur 10:1 + courroie | carte Makerbase MKS SERVO42D, bus CAN, ID 1 | AS5600, canal 5 du multiplexeur |
| J2 epaule | NEMA23 + reducteur 50:1 + courroie | carte Makerbase MKS SERVO57D, bus CAN, ID 2 | AS5600, canal 6 |
| J3 coude | NEMA23 + reducteur 10:1 + courroie | carte Makerbase MKS SERVO57D, bus CAN, ID 3 | AS5600, canal 7 |
| J4 rotation avant-bras | servo ST3215, ID 4 | bus serie des servos | interne au servo |
| J5 poignet | servo ST3215, ID 6 | bus serie des servos | interne au servo |
| J6 rotation outil | servo ST3215, ID 5 | bus serie des servos | interne au servo |

- Deux cartes, coordonnees par le PC en USB : l'ESP32 DevKit 38 broches (CAN sur GPIO 4 TX / GPIO 5 RX, encodeurs en I2C) et la carte Waveshare "Servo Driver with ESP32" (servos sur ses GPIO 18 / 19, 1 Mbit/s). Cible : tout sur l'ESP32 principal quand le "Bus Servo Adapter (A)" arrive.
- 3 servos ST3215, un par axe. Attention : J5 = ID 6 et J6 = ID 5. Le quatrieme servo (pince) est abandonne pour l'instant.
- Alimentations : 24 V (moteurs pas a pas), 12 V (servos, et buck 12 -> 5 V pour l'ESP32). Fusibles et arret d'urgence sur les deux rails.

## Ce qui est certain

- Les broches de l'ESP32, le cablage des encodeurs, la topologie du bus CAN (en ligne, 120 ohm a chaque bout, 54,3 ohm mesures) : voir `FIRMWARE_PLAN.md`, sections 2 a 6.
- Reductions : J1 36,25 ; J2 88,33 (poulie d'epaule de 53 dents) ; J3 36.
- Zeros et limites des six axes : `GUIDE_UTILISATION.md` section 6.
- Les longueurs L1, L2, L3 et les axes J1, J2, J3, J5 : section 12, tires du modele CAO.
- Les encodeurs AS5600 ont l'adresse I2C 0x36, le multiplexeur 0x70.
- La broche DIR des AS5600 est en l'air sur ces cartes et doit etre pontee a GND.

## Ce qui n'est PAS verifie (ne pas l'inventer)

- Le sens positif de J4, J5, J6.
- La cinematique (`tools/cinematique.py`) : jamais comparee au bras.
- Le recentrage des servos (`centre`) et le comportement a l'arret d'urgence : jamais essayes.
- La justesse des encodeurs : les trois aimants sont trop loin ; zeros et limites a refaire apres leur rapprochement.
- Liste complete : `GUIDE_UTILISATION.md`, limites connues, et `JOURNAL_2026-11-17_18.md`, "ce qui reste a faire".

## Ce qu'il fallait produire (liste d'origine ; fait, sauf le journal structure du point 4)

1. Un projet PlatformIO (framework Arduino, ESP32) organise par modules, avec un seul fichier de configuration.
2. En premier : l'autodiagnostic (section 8 de `FIRMWARE_PLAN.md`), flashable et utile sans aucun mouvement.
3. Ensuite, dans l'ordre : lecture des encodeurs avec rejet du bruit, commande d'un moteur en CAN, commande d'un servo, securites, mise a zero, mouvements coordonnes, cinematique.
4. Un journal structure sur le port serie et un script PC qui l'enregistre dans `logs`.
5. Des tests sans materiel pour la cinematique, et des scenarios de test avec materiel rejouables.

Chaque module doit pouvoir etre teste seul. Les valeurs non verifiees ci-dessus doivent etre des parametres du fichier de configuration, signales comme "a confirmer", jamais des constantes enfouies dans le code.

## Regles non negociables

- Repondre a Jibs en francais.
- Un moteur alimente est toujours tenu ; le firmware ne libere jamais un moteur de lui-meme (regle de tenue du 2026-11-18, `FIRMWARE_PLAN.md` section 23). Aucun mouvement avant un autodiagnostic reussi et un ordre explicite.
- Limites d'angle et de vitesse dans le firmware ; aucun script ne les desactive. Le courant, lui, se regle au menu des cartes Makerbase, pas dans le firmware.
- Aucun test de mouvement sans Jibs present, l'arret d'urgence a portee, et sa demande explicite.
- Couper le 24 V et le 12 V avant de flasher, quelle que soit la carte (decision de Jibs du 2026-11-18). Seule exception : Jibs demande explicitement, pour ce flash-la, de le faire sous tension ; un accord donne pour un flash ne vaut pas pour le suivant.
- Ne pas modifier la CAO ni les fichiers de Jibs sans qu'il le demande.

## Autres fichiers du projet (sur le PC de Jibs, pas dans ce dossier)

- Mecanique, sur le Drive : `mechanics/3dprint` (STL reexportes de Fusion le 2026-11-18, suivi dans `TO_PRINT.md`), `mechanics/lasercut` (DXF), `mechanics/ASSEMBLY_GUIDE.md`.
- `C:\Users\allan\Desktop\6dof arm` (PC Windows) : anciennes copies des STL et DXF, `REPRINT_LOG.md` (pieces modifiees a reimprimer).
- Feuille Google "BOM 6dof arm" : liste des composants et liens d'achat.
- Modele Fusion : projet "6DOF ARM", document `arm_final_assembly`.
