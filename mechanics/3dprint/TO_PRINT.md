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
| Base | `petg/Base_Electronics_Spacer_Block_40x40x20_x4.stl` | 4 |  |  |  |  | [ ] | [ ] |  |
| Base (TPU) | `tpu/Base_TPU_Foot_D26x6_x4.stl` | 4 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_AS5600_Encoder_Bracket.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Pulley_53T_bore20.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Clamp_Collar_Half_x2.stl` | 2 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Magnet_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Epaule J2 | `petg/Shoulder_J2_Tensioner_Cam_Core_6804.stl` | 1 |  | **oui** |  |  | [ ] | [ ] | demande du 2026-11-18 (tendeur d'epaule complet) |
| Epaule J2 | `petg/Shoulder_J2_Tensioner_Cam_Cap_6804.stl` | 1 |  | **oui** |  |  | [ ] | [ ] | demande du 2026-11-18 (tendeur d'epaule complet) |
| Epaule J2 | `petg/Shoulder_J2_Tensioner_Idler_Sleeve_6804x3.stl` | 1 |  | **oui** |  |  | [ ] | [ ] | demande du 2026-11-18 (tendeur d'epaule complet) |
| Epaule J2 | `petg/Shoulder_J2_Cable_Clip_Pontet_D9_D7_x2.stl` | 2 | non | oui |  | imprimer debout (axe du cable vertical), sans supports | [ ] | [ ] | nouveau le 2026-11-18 : pontet de cables D9 + D7, 2 vis M3 x 8 sur les inserts du bearing_holder_v2 |
| Biceps | `petg/Biceps_Casing_OnePiece.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Biceps | `petg/Biceps_Cable_Guide_L_x2.stl` | 2 | non | **oui** |  | imprimer debout sur la tranche (profil en L a plat), sans supports | [ ] | [ ] | nouveau le 2026-11-18 : equerre guide-cables, 2 fentes sur 2 vis M3 du bord de plaque (entraxe 25), passage reglable 4 a 11 mm. Vis M3 x 12 + rondelles a la place des M3 x 10. Paires de vis libres : les 2 du bas et les 3 du haut cote coude ; pres du carter du reducteur la course est limitee. ; confirme a imprimer par Jibs le 2026-11-18 |
| Coude J3 | `petg/Elbow_J3_B1_Bearing_Seat.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_Spindle_Turntable.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_Preload_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Coude J3 | `petg/Elbow_J3_Forearm_Output_Flange.stl` | 1 |  | **oui** |  |  | [ ] | [ ] | demande du 2026-11-18 |
| Coude J3 | `petg/Elbow_J3_AS5600_Holder.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Avant-bras J4 | `petg/Forearm_Casing_OnePiece.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Avant-bras J4 | `petg/Forearm_J4_Spindle_Tension_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Avant-bras J4 | `petg/Forearm_J4_Servo_Cradle.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Yoke_Base.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Right_Cheek.stl` | 1 |  | **oui** |  |  | [ ] | [ ] | demande du 2026-11-18 |
| Poignet J5 | `petg/Wrist_J5_Left_Cheek.stl` | 1 |  | **oui** |  |  | [ ] | [ ] | demande du 2026-11-18 |
| Poignet J5 | `petg/Wrist_J5_Knuckle_Body.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Knuckle_Lid.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Hollow_Drive_Plug.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Passive_Preload_Plug.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Left_Thrust_Spacer.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J5 | `petg/Wrist_J5_Left_Outer_Bearing_Cap.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J6 | `petg/Wrist_J6_Tool_Carrier.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J6 | `petg/Wrist_J6_Tool_Output_Flange.stl` | 1 |  |  |  |  | [ ] | [ ] |  |
| Poignet J6 | `petg/Wrist_J6_Tool_Frame_XYZ.stl` | 1 | non | a valider |  | a plat (platine et fleches X/Y sur le plateau, mat Z vertical), sans supports | [ ] | [ ] | nouveau le 2026-11-18 : repere XYZ pour visualiser la cinematique, 4 vis M3 x 8 sur les inserts de la bride d'outil |

## Hors assemblage principal

| Piece | Ou | Qte | A imprimer | Tranche | Imprime | Notes |
|---|---|---|---|---|---|---|
| Cale d'aimant J1 +3 mm | document Fusion `J1_AS5600_Magnet_Spacer_variantes_plus3_plus5` |  |  | [ ] | [ ] | prevu MK4S, 0.20 SPEED, 2 perimetres, 10 % |
| Cale d'aimant J1 +5 mm | meme document |  |  | [ ] | [ ] | idem |

## Points connus a regler avant d'imprimer

- `Wrist_J5_Hollow_Drive_Plug` : les 4 trous de vis du palonnier sont fermes par une peau de 0,12 mm dans le CAD. Correction non decidee.
