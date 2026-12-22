# Plaque electronique : carte porteuse PCB et 6 Wago (Cowork, 2026-12-14)

Decisions de Jibs le 2026-12-14. La plaque n'est PAS encore decoupee : ce fichier et le DXF ci-dessous REMPLACENT `Electronics_Plate_trous.md` et `Electronics_Plate_3mm_400x275_35holes.dxf` du 2026-11-23 (que le connecteur Drive ne peut ni modifier ni deplacer : a ranger dans `_ancien_2026-10/`).

## Ce qui change

- La carte porteuse PCB (`electronics/pcb/`, 85,09 x 64,77 mm, 4 trous de 3,2 mm a l'entraxe 77 x 56,5 d'apres les fichiers KiCad) porte l'ESP32 et le multiplexeur. Elle remplace le socle ESP32 et le socle de veroboard, qui sortent de l'implantation et de la liste a imprimer.
- Fixation de la PCB : 4 entretoises M3 vissees dans la plaque taraudee M3 (trous de 2,5 mm). Hauteur d'entretoise dessinee : 10 mm (a confirmer par Jibs).
- Orientation de la PCB : le bord USB / borniers CAN et SERVOS vers l'avant de la plaque, le bornier BUCK vers la carte Waveshare, les borniers ENCODEURS vers le bord gauche (la ou descendent les cables), l'antenne vers les alims.
- Le module CAN et le buck gardent leurs socles imprimes, inchanges. La carte Waveshare reste a part, decalee de 30 mm pour laisser la place a la PCB.
- 6 Wago au lieu de 4 : 2 pour le 24 V (a gauche, pres de l'alim 24 V), 2 pour le 12 V (a droite, pres de l'alim 12 V), 2 pour le 5 V (derriere la carte Waveshare). Sans socle ni trou.

## Table des trous (35)

DXF : `mechanics/lasercut/Electronics_Plate_3mm_400x275_35holes_PCB.dxf`, exporte depuis Fusion (`electronics_plate_layout` v15). Apercu : `Electronics_Plate_apercu_35_trous_PCB.png`. Cotes en mm, vue de dessus, origine a un coin : X le long du grand cote (400), Y le long du petit cote (275). La plaque etant traversante, le DXF peut apparaitre en miroir : c'est la meme piece, retournee.

| Composant | Fixation | Diametre | Taraude | Trous (X ; Y) |
|---|---|---|---|---|
| Cales PETG (16) | vis M3 traversantes, inchange | 3.4 | non | (7.0 ; 268.0) , (7.0 ; 242.0) , (7.0 ; 33.0) , (7.0 ; 7.0) , (33.0 ; 268.0) , (33.0 ; 242.0) , (33.0 ; 33.0) , (33.0 ; 7.0) , (367.0 ; 268.0) , (367.0 ; 242.0) , (367.0 ; 33.0) , (367.0 ; 7.0) , (393.0 ; 268.0) , (393.0 ; 242.0) , (393.0 ; 33.0) , (393.0 ; 7.0) |
| Alim 24 V RSP-320-24 | 4 vis M4 x 6 dans le boitier (prise maxi 3 mm) | 4.5 | non | (74.5 ; 76.5) , (224.5 ; 76.5) , (74.5 ; 126.5) , (224.5 ; 126.5) |
| Alim 12 V LRS-150-12 | 2 vis M3 x 6 dans le boitier (prise maxi 3 mm) | 3.4 | non | (292.0 ; 181.0) , (292.0 ; 103.0) |
| Carte Waveshare servos | 4 entretoises M2,5 deja taraudees, vis par dessous, entraxes 58 x 23. DEPLACEE de 30 mm | 2.9 | non | (145.5 ; 223.5) , (203.5 ; 223.5) , (145.5 ; 200.5) , (203.5 ; 200.5) |
| Carte porteuse PCB (ESP32 + multiplexeur) | 4 entretoises M3 vissees dans la plaque TARAUDEE M3, entraxes 77 x 56,5 | 2.5 | oui, M3 | (50.0 ; 260.1) , (127.0 ; 260.1) , (50.0 ; 203.6) , (127.0 ; 203.6) |
| Socle buck 44 x 21 | 2 vis M3 x 8 a tete fraisee, plaque TARAUDEE M3, entraxe 24 | 2.5 | oui, M3 | (56.3 ; 178.2) , (80.3 ; 178.2) |
| Socle module CAN 29,5 x 11 | 2 vis M3 x 8 a tete fraisee, plaque TARAUDEE M3, entraxe 16 | 2.5 | oui, M3 | (121.0 ; 177.2) , (137.1 ; 177.2) |
| Cosse de masse | vis M4 + rondelle eventail, alu a nu | 4.5 | non | (100.0 ; 170.2) |

Les 8 trous de 2,5 mm sont a tarauder M3 : 4 pour la PCB, 2 pour le socle buck, 2 pour le socle CAN.

## A verifier avant de decouper

- Hauteur des entretoises de la PCB et place pour brancher l'USB de l'ESP32 par l'avant (le bord de la PCB est a 10,8 mm du bord de la plaque).
- Carte Waveshare : entraxes 58 x 23 pris dans la doc, toujours pas mesures sur la carte.
- LRS-150-12 : sens des 2 trous a controler sur l'alim reelle.
- Prise maxi des vis dans les deux alims : 3 mm (M4 x 6 et M3 x 6).

## Fusion

`electronics_plate_layout` v15 et `arm_final_assembly` a jour. Sauvegardes : `electronics_plate_layout_backup_before_PCB_6wago`, `arm_final_assembly_backup_before_PCB_6wago`. Les documents `ESP32_Socket_PinsUp` et `Veroboard_Socket_64x42` existent encore mais ne sont plus utilises.

## A reporter (fichiers que cette session ne pouvait pas modifier)

- `mechanics/3dprint/TO_PRINT.md` : retirer les lignes `Electronics_ESP32_Socket_PinsUp.stl` et `Electronics_Veroboard_Socket_64x42.stl`.
- `electronics/WIRING.md` : la section « Mechanical mounting » dit encore que le multiplexeur est sur une veroboard et l'ESP32 dans un socle, et parle de 4 Wago.
- `webapp/modele/maillages/segment_0_base.stl` : a reexporter (cales de 40 mm, nouvelle implantation).
