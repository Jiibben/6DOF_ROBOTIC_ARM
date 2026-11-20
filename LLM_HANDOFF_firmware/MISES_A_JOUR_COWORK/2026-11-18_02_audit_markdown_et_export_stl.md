# Audit des Markdown et nouvel export STL (Cowork, 2026-11-18)

Note écrite par la session Cowork (PC Windows). Aucun Markdown existant n'a été modifié à ce stade : ce fichier liste ce qui a été trouvé et ce qui est proposé, en attente des réponses de Jibs.

## 1. Ce qui a été fait

- Relecture complète des 27 Markdown du Drive, des deux `config.h` et des deux Markdown du dossier Windows (`REPRINT_LOG.md`, `6DOF_ARM_Guide_Montage_BOM.md`).
- Export STL repris de zéro depuis Fusion (`arm_final_assembly`, v20) : 39 fichiers dans `mechanics/3dprint/petg/`, 1 dans `mechanics/3dprint/tpu/`.
- Les 37 STL d'octobre ont été déplacés (pas supprimés) dans `mechanics/3dprint/_ancien_2026-10/`.
- Nouveau fichier `mechanics/3dprint/TO_PRINT.md`, vide, une ligne par pièce.

## 2. Vérification des valeurs contre le code

Toutes les valeurs de référence concordent avec `firmware/include/config.h` et `firmware_servos/include/config.h` : CAN TX 4 / RX 5, canaux 5-6-7, ID CAN 1-2-3, réductions 36,25 / 88,33 / 36, 60 tr/min, servos J4 = 4, J5 = 6, J6 = 5 sur 18/19 à 1 Mbit/s. Les écarts sont uniquement dans la documentation.

## 3. Contradictions où la bonne réponse est connue

| Sujet | Version fausse (où) | Version juste |
|---|---|---|
| Broches CAN | TX 5 / RX 4 : `electronics/WIRING.md`, `software/SOFTWARE_STRUCTURE.md` | TX 4 / RX 5 |
| Canaux encodeurs | 0, 1, 2 : `00_LIRE_EN_PREMIER.md`, `WIRING.md`, `software/*` | 5, 6, 7 |
| Servos | 4 servos, ID 4-5-6 dans l'ordre : `FIRMWARE_PLAN.md` §1 et §13, `CLAUDE.md` (Drive), `WIRING.md`, `software/*` | 3 servos, J5 = ID 6, J6 = ID 5 |
| Carte des servos | adaptateur (A) sur GPIO 16/17, carte Waveshare « ne sert pas » : `FIRMWARE_PLAN.md` §1, `WIRING.md` | carte Waveshare à ESP32, GPIO 18/19 ; l'adaptateur (A) est la cible future |
| Poulie J2 | 42 dents, réduction 70 : `mechanics/ASSEMBLY_GUIDE.md`, `software/*`, `research/*` | 53 dents, 88,33 |
| Tendeur d'épaule | 4 × 6802 : `ASSEMBLY_GUIDE.md`, `BOM.md` | 3 × 6804 |
| Encodeur J1 | « à ajouter » : `README.md`, `ASSEMBLY_GUIDE.md` | monté et lu |
| Carters | deux pièces PLA : `ASSEMBLY_GUIDE.md`, `README.md` | une pièce PETG |
| Règle au démarrage | libération des moteurs : `FIRMWARE_PLAN.md` §20-22, `software/ARCHITECTURE.md`, `research/firmware_host.md` | toujours tenu (§23) |
| Zéro de J1 | 338 et limites −170 / +33 : `FIRMWARE_PLAN.md` §24 (tableau dit « sauvegarde ») | 1166, −97,48 / +106,09 |
| Exemple de zéro J2 | `zero J2 1511` : `FIRMWARE_PLAN.md` §22 | 1486 |
| Inversion J5 / J6 | `FIRMWARE_PLAN.md` §28 | tableau final §29 |
| Limites apprises | « pas appliquées » : `FIRMWARE_PLAN.md` §22 et §24 | appliquées par `bouge`, ignorées par le pas à pas |
| I²C | 10 kHz / 400 kHz selon les fichiers | 100 kHz |
| Courant | « bas », 800-1600 mA : `FIRMWARE_PLAN.md` §4 | J2 à 5200 mA, réglé au menu de la carte |
| Longueurs des segments | avant-bras 200 mm, portée 500 : `software/*` | 200,0 / 236,5 / 100,7, portée 537 |
| Framework | ESP-IDF, protocole binaire, démon : `software/*` | Arduino, texte à 115200 bauds, scripts `tools/` |

Erreur de ma part à corriger : la note `2026-11-18_01` dit que le « 42 dents » est dans le guide du dossier Windows. C'est faux : le guide Windows dit déjà 53, c'est `mechanics/ASSEMBLY_GUIDE.md` du Drive (copie plus ancienne) qui dit 42. De même `00_LIRE_EN_PREMIER.md` reproche à `WIRING.md` un CAN en étoile qui n'y est pas (le mot « star » y désigne la masse).

## 4. Points à trancher avec Jibs

1. Règle de flash : trois versions. `CLAUDE.md` : couper 24 V et 12 V. `GUIDE_UTILISATION.md` : couper le 24 V, la carte des servos peut être flashée 12 V allumé. `JOURNAL` classe ces flashs 12 V allumé dans les erreurs, `FIRMWARE_PLAN.md` §28 dit « autorisé par Jibs ». En pratique au moins 4 flashs ont été faits sous 24 V.
2. Alimentation 24 V : LRS-350-24 (`BOM.md`, `WIRING.md`) ou RSP-320-24 (modèle Fusion de la plaque, `00_LIRE_EN_PREMIER.md`) ?
3. Quatrième servo : abandonné, ou prévu (pince) ?
4. Dossier `software/` (conception d'octobre, jamais suivie) : bandeau d'avertissement + correction des faits matériels, ou archivage ?
5. `FIRMWARE_PLAN.md` : le scinder (référence câblage et géométrie d'un côté, journal de mesures gelé de l'autre) ou seulement annoter les passages périmés ?
6. Guide de montage : remplacer `mechanics/ASSEMBLY_GUIDE.md` par la version Windows plus récente, puis le mettre à jour (arbre usiné, collier, carters une pièce, alu, encodeur J1, plaque électronique).
7. Plaques : lesquelles sont en aluminium et à quelles épaisseurs ? Roulement de J6 : 6708 ou 6906 ?
8. `REPRINT_LOG.md` : le déplacer dans `mechanics/` du Drive et le fusionner avec `TO_PRINT.md` ?
9. `BOM.md` est généré depuis la Google Sheet : erreurs à corriger dans la Sheet (cartes 57D ×3 et 42D ×3 au lieu de 2 + 1, 6802 au lieu de 6804, total 486,35 au lieu de 488,35, ESP32 / carte Waveshare / buck / WAGO absents).

## 5. Doutes techniques (rien à corriger dans les textes, à discuter)

- « Limites de courant dans le firmware » (`CLAUDE.md`) est faux : aucun réglage de courant dans `config.h`, tout est au menu des cartes.
- J4 et J6 : limites ±180° enregistrées mais inatteignables (plage utile 20 à 4075, soit ±178,2° au mieux ; en pratique J4 −180 / +124, J6 −96 / +180).
- Limites de J2 (−94,49 / +94,58) : c'est le plafond de 100° moins la marge de 5°, pas des butées mesurées.
- Le firmware corrige l'arrivée d'après l'encodeur (jusqu'à 5° + 10 % du trajet) alors que les aimants sont trop loin : tant qu'ils ne sont pas rapprochés, le moteur est probablement plus juste que l'encodeur. Zéros et limites à refaire après.
- J2 qui lâche à 150 tr/min : les notes de recherche disent qu'une protection de décrochage de la carte relâche l'arbre. Réglage « Protect » de la carte 2 jamais relevé. Courant au maximum (5200 mA) sans essai thermique.
- Décalage de 46° du compteur moteur de J2, deux fois, inexpliqué ; la surveillance moteur / encodeur ne tourne qu'au repos.
- Redémarrage de l'ESP32 (ouverture du port USB) pendant un `bouge` : l'ordre continuerait seul sur la carte, sans surveillance.
- Arrêt d'urgence : coupe le 24 V, donc J2 et J3 retombent. Jamais essayé.
- Servos libres entre la mise sous 12 V et le démarrage du firmware.
- « Sens positif : le bras descend » pour J2 et J3 depuis la verticale : le côté n'est pas défini.
- Broche DIR des AS5600 : aucun document ne confirme que le pont à GND a été soudé sur les trois cartes.
- `tools/commande.py` donne accès à `libre`, `centre`, `limites` sans garde-fou.
- Fusible 12 V de 7,5 A pour 3 servos (pointe estimée 8,3 A) ; fil 24 V : 1,5 mm² (`WIRING.md`) ou 0,5-0,75 mm² (`FIRMWARE_PLAN.md`) derrière 10 A.
- Courroie J2 : 338 mm annoncés, or une HTD3M est multiple de 3 mm (113 dents = 339 mm).
- `research/st3215.md` : plage du registre de décalage et persistance du centrage douteuses, à lire sur un servo avant le premier `centre`.

## 6. Pièces vues dans Fusion et absentes des listes

`Base_J1_Belt_Tension_Anchor`, `Forearm_J4_Servo_Cradle`, `Shoulder_J2_Magnet_Cap`, `Base_J1_Bearing_Holder_Bottom` : exportées et ajoutées à `TO_PRINT.md`.
