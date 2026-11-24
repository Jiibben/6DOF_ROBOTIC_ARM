# Plaque electronique 3 mm, 400 x 275 : table des trous

Mise a jour du 2026-11-23 (2e revision du jour, decisions de Jibs). DXF a jour : `Electronics_Plate_3mm_400x275_35holes.dxf`, exporte depuis Fusion (`electronics_plate_layout`). Apercu : `Electronics_Plate_apercu_35_trous.png`. Les versions a 50 et 31 trous sont dans `_ancien_2026-10/`, ne pas les utiliser.

35 trous. Cotes en mm, vue de dessus, origine a un coin : X le long du grand cote (400), Y le long du petit cote (275). La plaque etant traversante, le DXF peut apparaitre en miroir par rapport a cette table : c'est la meme piece, retournee.

| Composant | Fixation | Diametre | Taraude | Trous (X ; Y) |
|---|---|---|---|---|
| Cales PETG (16) | vis M3 traversantes, inchange | 3.4 | non | (7.0 ; 268.0) , (7.0 ; 242.0) , (7.0 ; 33.0) , (7.0 ; 7.0) , (33.0 ; 268.0) , (33.0 ; 242.0) , (33.0 ; 33.0) , (33.0 ; 7.0) , (367.0 ; 268.0) , (367.0 ; 242.0) , (367.0 ; 33.0) , (367.0 ; 7.0) , (393.0 ; 268.0) , (393.0 ; 242.0) , (393.0 ; 33.0) , (393.0 ; 7.0) |
| Alim 24 V RSP-320-24 | 4 vis M4 x 6 dans le boitier (prise maxi 3 mm) | 4.5 | non | (74.5 ; 76.5) , (224.5 ; 76.5) , (74.5 ; 126.5) , (224.5 ; 126.5) |
| Alim 12 V LRS-150-12 | 2 vis M3 x 6 dans le boitier (prise maxi 3 mm) | 3.4 | non | (292.0 ; 181.0) , (292.0 ; 103.0) |
| Carte Waveshare servos | 4 entretoises M2,5 deja taraudees, vis par dessous, entraxes 58 x 23 | 2.9 | non | (115.5 ; 223.5) , (173.5 ; 223.5) , (115.5 ; 200.5) , (173.5 ; 200.5) |
| Socle ESP32 | 2 vis M3 x 10 a tete fraisee, plaque TARAUDEE M3 | 2.5 | oui, M3 | (58.8 ; 213.0) , (88.8 ; 213.0) |
| Socle veroboard 64 x 42 (multiplexeur) | 2 vis M3 x 8 a tete fraisee, plaque TARAUDEE M3 | 2.5 | oui, M3 | (199.3 ; 209.2) , (239.3 ; 209.2) |
| Socle buck 44 x 21 | 2 vis M3 x 8 a tete fraisee, plaque TARAUDEE M3, entraxe 24 | 2.5 | oui, M3 | (56.3 ; 178.2) , (80.3 ; 178.2) |
| Socle module CAN 29,5 x 11 | 2 vis M3 x 8 a tete fraisee, plaque TARAUDEE M3, entraxe 16 | 2.5 | oui, M3 | (121.0 ; 177.2) , (137.1 ; 177.2) |
| Cosse de masse | vis M4 + rondelle eventail, alu a nu | 4.5 | non | (100.0 ; 170.2) |

## Changements par rapport a la version a 31 trous

- Socle de veroboard deplace du cote electronique (devant les alims), a droite de la carte Waveshare.
- Alim 24 V remise a sa position d'origine (ses 4 trous reculent de 4 mm).
- Nouveaux socles imprimes pour le buck (44 x 21) et le module CAN (29,5 x 11), 2 trous a tarauder M3 chacun.
- Porte-fusibles retires de l'implantation : Jibs ne les a pas montes.
- Wago : 4 au lieu de 6 (24V+, 24V-, 12V+, 12V-), sans socle et sans trou.
- Carte Waveshare : 4 entretoises M2,5 deja taraudees, vissees par dessous (trous de passage, inchanges).

## A verifier avant de percer

- LRS-150-12 : les 2 trous ne sont pas au milieu du boitier (24 mm et 102 mm du bout cote bornier, 32 mm d'un grand cote dans le modele). Sens a controler sur l'alim reelle.
- Prise maxi des vis dans les deux alims : 3 mm. Avec la plaque de 3 mm : M4 x 6 et M3 x 6, pas plus long.
- Carte Waveshare : entraxes 58 x 23 pris dans la doc, a mesurer sur la carte reelle (le modele Fusion ne fait que 42,5 mm de large).
- Taraudage M3 dans 3 mm d'alu : 6 filets, serrer a la main. Si les trous sont decoupes au laser ou au jet d'eau, les faire a 2,4 mm puis repasser un foret de 2,5 avant de tarauder.
- Socles buck et CAN : dessines d'apres les cotes donnees par Jibs (44 x 21 et 29,5 x 11), pas encore imprimes ni essayes.
