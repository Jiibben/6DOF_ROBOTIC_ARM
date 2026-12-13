# TO_PRINT : suivi des impressions

Fichier cree le 2026-11-18, vide, a remplir au fur et a mesure. Une ligne par piece.

Suivi en deux temps (regle de Jibs du 2026-11-18) : quand Jibs lance une piece, sa ligne quitte ce fichier et passe dans `being_printed.md` ; apres sa deuxieme confirmation (impression terminee), elle quitte `being_printed.md`.

- STL : `mechanics/3dprint/petg/` et `mechanics/3dprint/tpu/`, tous reexportes depuis Fusion (`arm_final_assembly`, v20) le 2026-11-18.
- Les STL d'octobre sont ranges dans `mechanics/3dprint/_ancien_2026-10/` (rien n'a ete supprime).
- Les axes des STL sont ceux du composant Fusion : l'orientation d'impression se regle dans le slicer.
- Colonne "Deja montee ?" : la piece actuellement sur le bras est-elle a cette version. Colonne "A imprimer" : oui / non / plus tard.
- Reglages par defaut : Core One buse 0.4, `0.20mm STRUCTURAL @COREONE 0.4`, `spot_petg`, supports dans les lamages de vis verticaux ouverts vers le plateau.

| Sous-ensemble | Fichier STL | Qte | Deja montee ? | A imprimer | Imprimante | Reglages (perim. / remplissage / supports) | Tranche | Imprime | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Base J1 | `petg/Base_J1_Bearing_Holder_Bottom.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Base J1 | `petg/Base_J1_Belt_Tension_Anchor.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Base J1 | `petg/Base_J1_AS5600_Magnet_Spacer.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Base J1 | `petg/Base_J1_AS5600_Spider_Bracket.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Base | `petg/Base_Electronics_Spacer_Block_40x40x35_x4.stl` | 4 | non | **oui** |  | a l'envers (face cote profile sur le plateau), sans supports | [ ] | [ ] | 2026-11-23 : cales de 35 mm au lieu de 20, lamage M4 de 21 mm, memes vis. Voir `REPRINT_LOG.md`. |
| Base (TPU) | `tpu/Base_TPU_Foot_D26x6_x4.stl` | 4 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_AS5600_Encoder_Bracket.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Pulley_53T_bore20.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Clamp_Collar_Half_x2.stl` | 2 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Magnet_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Biceps | `petg/Biceps_Casing_OnePiece.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_B1_Bearing_Seat.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_Spindle_Turntable.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_Preload_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_AS5600_Holder.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Avant-bras J4 | `petg/Forearm_Casing_OnePiece.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Avant-bras J4 | `petg/Forearm_J4_Spindle_Tension_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Avant-bras J4 | `petg/Forearm_J4_Servo_Cradle.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Yoke_Base.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Knuckle_Body.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Knuckle_Lid.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Hollow_Drive_Plug.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Passive_Preload_Plug.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Left_Thrust_Spacer.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Left_Outer_Bearing_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J6 | `petg/Wrist_J6_Tool_Carrier.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J6 | `petg/Wrist_J6_Tool_Output_Flange.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Base J1 | `petg/Base_J1_AS5600_Magnet_Spacer_plus4p25mm.stl` | 1 | non | **oui** |  |  | [ ] | [ ] | 2026-11-23 : cale d'aimant J1 de 18,25 mm (la +5 montee est trop pres, -0,75 mm). Voir `REPRINT_LOG.md`. |
| Epaule J2 | `petg/Shoulder_J2_Magnet_Cap_plus1mm.stl` | 1 | non | **oui** |  | poche d'aimant vers le plateau | [ ] | [ ] | 2026-11-23 : capuchon de 5,4 mm (le +2 monte touche presque, -1 mm). |
| Coude J3 | `petg/Elbow_J3_Preload_Cap_plus1mm.stl` | 1 | non | **oui** |  | poche d'aimant et lamages vers le plateau, supports dans les lamages | [ ] | [ ] | 2026-11-23 : capuchon de 13 mm (le +2 monte est trop pres, gain 2, -1 mm). |
| Electronique | `petg/Electronics_ESP32_Socket_PinsUp.stl` | 1 | non | **oui** | Core One | a plat, 2 perimetres, 10 %, sans supports | [x] | [ ] | v2 du 2026-11-23 : poche rallongee de 2 mm (51,7 x 28,9), largeur validee par Jibs sur la v1. 2 trous M3 FRAISES cote ESP (vis a tete fraisee M3 x 10 dans la plaque alu taraudee M3, percage 2,5 mm), entraxe 30. Document Fusion `ESP32_Socket_PinsUp` passe en v2 le 2026-11-23, STL reexporte depuis Fusion (meme geometrie). |
| Electronique | `petg/Electronics_Veroboard_Socket_64x42.stl` | 1 | non | **oui** | Core One | a plat, 2 perimetres, 10 %, sans supports | [x] | [ ] | nouveau le 2026-11-23 : socle de veroboard 64 x 42 (poche 64,6 x 42,6), meme principe que le socle ESP32 : levre fixe d'un cote, 2 crochets de l'autre, 2 trous M3 fraises entraxe 40 pour vis a tete fraisee M3 x 8 dans la plaque taraudee. Document Fusion `Veroboard_Socket_64x42` cree le 2026-11-23 (dossier electronics), STL reexporte depuis Fusion, socle place dans `electronics_plate_layout`. |
| Electronique | `petg/Electronics_Buck_Socket_44x21.stl` | 1 | non | **oui** | Core One | a plat, 2 perimetres, 10 %, sans supports | [x] | [ ] | nouveau le 2026-11-23 : socle du buck 44 x 21 (poche 44,6 x 21,6). Levre centrale d'un bout, 1 crochet central de l'autre, bouts bas pour laisser passer les fils. 2 trous M3 fraises entraxe 24, vis a tete fraisee M3 x 8 dans la plaque taraudee. Document Fusion `Buck_Socket_44x21`. |
| Electronique | `petg/Electronics_CAN_Module_Socket_29p5x11.stl` | 1 | non | **oui** | Core One | a plat, 2 perimetres, 10 %, sans supports | [x] | [ ] | v2 du 2026-11-23 : socle du module CAN 29,5 x 11 (poche 30,1 x 11,6). Levre fixe sur un grand cote, 1 crochet sur l'autre, au milieu de la longueur ; les deux petits cotes sont libres (butee basse au niveau de la carte) pour les duponts et le bornier a vis. 2 trous M3 fraises entraxe 16, vis M3 x 8. Document Fusion `CAN_Module_Socket_29p5x11`. La v1 (clips sur les petits cotes) est abandonnee. |

Le 2026-11-23, Jibs a confirme que toutes les pieces demandees jusque-la sont imprimees (tendeur d'epaule, pontets, guides de cables du biceps, flasque du coude, joues du poignet, repere XYZ) : leurs lignes ont ete retirees. Il ne reste a imprimer que les 4 socles d'electronique, tranches ensemble dans `Downloads\gcode\Socles_electronique_ESP32_veroboard_CAN_buck.gcode` (1 h 16, 28 g).

## Hors assemblage principal

| Piece | Ou | Qte | A imprimer | Tranche | Imprime | Notes |
|---|---|---|---|---|---|---|
| Cale d'aimant J1 +3 mm | document Fusion `J1_AS5600_Magnet_Spacer_variantes_plus3_plus5` |  |  | [ ] | [ ] | prevu MK4S, 0.20 SPEED, 2 perimetres, 10 % |
| Cale d'aimant J1 +5 mm | meme document |  |  | [ ] | [ ] | idem |
| Porte-stylo (outil) | `petg/Tool_PenHolder_Base.stl` | 1 | non | **oui** | Core One | tel quel, face Z=0 sur le plateau, sans supports | [ ] | [ ] | 2026-12-13, **prototype** (SolidCraft, `mechanics/porte_stylo/`). Se visse sur la bride de J6 : 4 x M3x8. 2 inserts M3 (blocage des tiges, M3x8). |
| Porte-stylo (outil) | `petg/Tool_PenHolder_Carriage.stl` | 1 | non | **oui** | Core One | debout comme exporte, logements d'ecrous ouverts vers le haut, sans supports | [ ] | [ ] | Prototype. 2 LM8UU emmanches (alesages D15,1), 2 inserts M3 + 2 vis M3x8 de serrage. |
| Porte-stylo (outil) | `petg/Tool_PenHolder_EndPlate.stl` | 1 | non | **oui** | Core One | a plat, sans supports | [ ] | [ ] | Prototype. Butee du chariot, tient le bout des tiges : 2 inserts M3 + 2 vis M3x8 de blocage. |
| Porte-stylo (outil) | `petg/Tool_PenHolder_Sleeve_D10.stl` | 1 | non | **oui** | Core One | debout, 100 % de remplissage | [ ] | [ ] | Prototype. Bague pour un stylo D10 ; une bague par diametre (parametre `dstylo` dans `porte_stylo.sc`). |
| Porte-stylo (outil) | `petg/Tool_PenHolder_Spring_Helix.stl` | 2 | non | **oui** | Core One | debout, supports touchant le plateau probables (spires a 8 deg), 100 % de remplissage | [ ] | [ ] | Prototype, a essayer contre des ressorts du commerce. |
| Porte-stylo (outil) | `petg/Tool_PenHolder_Spring_Rings.stl` | 2 | non | **oui** | Core One | debout, sans supports, 100 % de remplissage, couche 0,2 mm | [ ] | [ ] | Prototype. Trop dur : anneaux plus fins ; trop mou : plus epais (parametre a ajouter si on le garde). |

## Points connus a regler avant d'imprimer

- `Wrist_J5_Hollow_Drive_Plug` : les 4 trous de vis du palonnier sont fermes par une peau de 0,12 mm dans le CAD. Correction non decidee.
