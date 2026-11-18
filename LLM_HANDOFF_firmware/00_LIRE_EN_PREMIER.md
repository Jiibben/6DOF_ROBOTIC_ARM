# Dossier de reprise pour un LLM : bras robot 6DOF de Jibs

Ce dossier contient tout ce qu'il faut pour ecrire le firmware et la chaine de test du bras sans avoir suivi les conversations precedentes. Etat au 2026-11-17.

MISE A JOUR DU 2026-11-18 : le firmware existe et le bras bouge sur ses six axes. Ce fichier decrit l'etat d'AVANT la mise en route ; plusieurs points de la liste "Ce qui n'est PAS verifie" sont maintenant regles. Lire d'abord, a la racine du projet, `GUIDE_UTILISATION.md` puis `JOURNAL_2026-11-17_18.md`, et dans ce dossier `FIRMWARE_PLAN.md` sections 16 a 33 et `CLAUDE.md` (etat a jour). Ecarts avec le tableau ci-dessous : il y a 3 servos et non 4 (J4 = ID 4, J5 = ID 6, J6 = ID 5) ; les encodeurs sont sur les canaux 5, 6, 7 du multiplexeur et non 0, 1, 2 ; le CAN est sur GPIO 4 (TX) et GPIO 5 (RX).

## Ordre de lecture

1. `00_LIRE_EN_PREMIER.md` (ce fichier) : vue d'ensemble, regles, ce qui est sur et ce qui ne l'est pas.
2. `CLAUDE.md` : regles de travail de Jibs et regles de securite. A placer a la racine du projet de code.
3. `FIRMWARE_PLAN.md` : cablage, broches, geometrie, modules du firmware, autodiagnostic, journal, chaine de test.

Documents plus anciens dans le Drive, dossier `6DOF_ROBOTIC_ARM/electronics` : `WIRING.md`, `robot_schematic.py`, `robot_schematic.png/svg`. Ils decrivent le schema d'origine. EN CAS DE DESACCORD, `FIRMWARE_PLAN.md` FAIT FOI : `WIRING.md` contient des incoherences connues (alimentation 24 V nommee LRS-350 au lieu de RSP-320, cablage CAN en etoile, numerotation des servos).

## Le systeme en une page

| Axe | Actionneur | Commande | Capteur de position absolue |
|---|---|---|---|
| J1 base | NEMA17 + reducteur 10:1 + courroie | carte Makerbase MKS SERVO42D, bus CAN | AS5600, canal 0 du multiplexeur |
| J2 epaule | NEMA23 + reducteur 50:1 + courroie | carte Makerbase MKS SERVO57D, bus CAN | AS5600, canal 1 |
| J3 coude | NEMA23 + reducteur 10:1 + courroie | carte Makerbase MKS SERVO57D, bus CAN | AS5600, canal 2 |
| J4 rotation avant-bras | servo ST3215 | bus serie des servos | interne au servo |
| J5 poignet | servo ST3215 (peut-etre deux, a confirmer) | bus serie des servos | interne au servo |
| J6 rotation outil | servo ST3215 | bus serie des servos | interne au servo |

- Controleur : ESP32 DevKit 38 broches. Il n'alimente rien en puissance.
- 4 servos ST3215 au total pour J4 a J6 ; la repartition exacte par axe est a confirmer avec Jibs.
- Alimentations : 24 V (moteurs pas a pas), 12 V (servos, et buck 12 -> 5 V pour l'ESP32). Fusibles et arret d'urgence sur les deux rails.

## Ce qui est certain

- Les broches par defaut de l'ESP32, le cablage des encodeurs, la topologie du bus CAN : voir `FIRMWARE_PLAN.md`, sections 2 a 6.
- Les longueurs L1, L2, L3 et les axes J1, J2, J3, J5 : section 12, tires du modele CAO.
- Les encodeurs AS5600 ont l'adresse I2C 0x36, le multiplexeur 0x70.
- La broche DIR des AS5600 est en l'air sur ces cartes et doit etre pontee a GND.

## Ce qui n'est PAS verifie (ne pas l'inventer)

- Le protocole CAN des cartes Makerbase MKS SERVO42D / 57D : a lire dans la documentation du fabricant avant d'ecrire le module.
- L'ordre des vis des borniers verts des cartes Makerbase.
- Les broches serie des servos sur la carte Waveshare "Servo Driver with ESP32".
- Les rapports de reduction complets, les courses de J1, J4, J5, J6, le sens positif et le zero de chaque axe.
- Le debit et l'ID reellement regles sur chaque carte et chaque servo.
- Rien du firmware n'a ete ecrit ni teste sur le materiel.

## Ce qu'il faut produire

1. Un projet PlatformIO (framework Arduino, ESP32) organise par modules, avec un seul fichier de configuration.
2. En premier : l'autodiagnostic (section 8 de `FIRMWARE_PLAN.md`), flashable et utile sans aucun mouvement.
3. Ensuite, dans l'ordre : lecture des encodeurs avec rejet du bruit, commande d'un moteur en CAN, commande d'un servo, securites, mise a zero, mouvements coordonnes, cinematique.
4. Un journal structure sur le port serie et un script PC qui l'enregistre dans `logs`.
5. Des tests sans materiel pour la cinematique, et des scenarios de test avec materiel rejouables.

Chaque module doit pouvoir etre teste seul. Les valeurs non verifiees ci-dessus doivent etre des parametres du fichier de configuration, signales comme "a confirmer", jamais des constantes enfouies dans le code.

## Regles non negociables

- Repondre a Jibs en francais.
- Un moteur alimente est toujours tenu ; le firmware ne libere jamais un moteur de lui-meme (regle de tenue du 2026-11-18, `FIRMWARE_PLAN.md` section 23). Aucun mouvement avant un autodiagnostic reussi et un ordre explicite.
- Limites d'angle, de vitesse et de courant dans le firmware ; aucun script ne les desactive.
- Aucun test de mouvement sans Jibs present, l'arret d'urgence a portee, et sa demande explicite.
- Couper le 24 V et le 12 V avant de flasher.
- Ne pas modifier la CAO ni les fichiers de Jibs sans qu'il le demande.

## Autres fichiers du projet (sur le PC de Jibs, pas dans ce dossier)

- `C:\Users\allan\Desktop\6dof arm` : STL (`3dprint`), DXF (`lasercut`), `REPRINT_LOG.md` (pieces a reimprimer), `6DOF_ARM_Guide_Montage_BOM.md`.
- Feuille Google "BOM 6dof arm" : liste des composants et liens d'achat.
- Modele Fusion : projet "6DOF ARM", document `arm_final_assembly`.
