# Bras robot 6DOF — Guide de montage & BOM

Généré depuis les modèles Fusion : `turntable_assembly_v2` (v37), `forearm_final_assembly` (v18), `wrist_v2_assembly`, `biceps_final_assembly`, `bearing_holder_v2`.
Les fichiers d'impression et de découpe sont dans ce dossier `mechanics/` (`3dprint/petg`, `3dprint/tpu`, `lasercut`), réexportés de Fusion le 2026-11-18 ; le suivi des impressions est dans `3dprint/TO_PRINT.md`. La BOM d'achat (liens, prix) est dans `../BOM.md`, générée depuis la Google Sheet « BOM 6dof arm » ; le câblage électrique est dans `../electronics/WIRING.md`.

> **Mise à jour du 2026-11-18.** Ce fichier remplace l'ancienne copie du Drive (qui disait encore 42 dents sur J2 et un tendeur en 6802) par la version la plus récente du guide, corrigée sur les points suivants : poulie d'épaule **53 dents** (réduction J2 = 50 × 53 / 30 = 88,33), tendeur d'épaule sur **3 × 6804**, **3 encodeurs AS5600** (J1, J2, J3), tout en **PETG** (pieds en TPU), plaques du biceps et de l'avant-bras en **aluminium** (les autres suivront), carters du biceps et de l'avant-bras en **une pièce**.
>
> **Ce qui n'est PAS encore remis à jour** (le décompte de vis et d'inserts ci-dessous date d'avant ces changements, ne pas s'y fier pour ces zones) :
> - Épaule : `Shoulder_Spindle_A` et `Shoulder_Spindle_B` n'existent plus. Ils sont remplacés par un arbre usiné, `Shoulder_J2_Pulley_53T_bore20`, deux `Shoulder_J2_Clamp_Collar_Half` et `Shoulder_J2_Magnet_Cap`. Visserie de cette zone : voir `REPRINT_LOG.md`.
> - Carter du biceps en une pièce : les vis entre les deux anciennes moitiés disparaissent.
> - Carter de l'avant-bras en une pièce (`Forearm_Casing_OnePiece`) : `Casing_Front` et `Casing_Rear` ne font plus qu'un, les 3 vis de recouvrement et leurs inserts disparaissent.
> - Pièces absentes du guide : encodeur J1 (`Base_J1_AS5600_Magnet_Spacer`, `Base_J1_AS5600_Spider_Bracket`), plaque électronique 3 mm à 16 trous, 4 cales `Base_Electronics_Spacer_Block_40x40x20`, 4 pieds TPU.
> - Base : le cadre est en profilés aluminium 40 × 40 dans le modèle.

**Légende :** ✅ = longueur calculée à partir de l'empilement des trous dans la CAO · ⚠️ = déduit / à vérifier au montage.

**Règle de calcul des vis :** la vis va de l'appui sous tête (fond de lamage) jusqu'à environ 1 mm avant le fond du trou d'insert (trou = L insert + 1 mm). On a pris la longueur standard la plus longue qui reste dans cette fenêtre, avec au moins 3 mm (M3) ou 4 mm (M4) de filet en prise.

---

## 1. BOM — résumé

| Catégorie | Article | Qté | Où | Statut |
|---|---|---|---|---|
| **Moteurs** | NEMA17 17HS4401S + réducteur planétaire MG17 10:1 (sortie Ø8) | 1 | J1 base | ✅ |
| | NEMA23 56 mm (arbre Ø6.35) + réducteur EG23 50:1 (sortie Ø14) | 1 | J2 épaule | ✅ |
| | NEMA23 56 mm (arbre Ø6.35) + réducteur PLE23/EG23 10:1 (sortie Ø14) | 1 | J3 coude | ✅ |
| **Servos** | Feetech ST3215 (avec horn métal) | 3 | J4 roll avant-bras, J5 pitch poignet, J6 roll outil | ✅ |
| **Roulements** | 6708-2RS (40×50×6) | 9 | 2 épaule · 2 coude · 2 avant-bras · 3 poignet | ✅ |
| | SKF 30213 (conique 65×120×24.75) | 2 | J1 base | ✅ |
| | 6804-2RS (20×32×7) | 3 | Tendeur excentrique J2 (galet Ø36) | ✅ |
| | 608-2RS (8×22×7) | 2 | Galet tendeur J3 (1 modélisé, 2 en pile pour couvrir 10 mm de courroie) | ⚠️ |
| **Courroies** | GT2 fermée **500 mm** (250 dents), largeur 15 mm | 1 | J1 : 40T → 145T, entraxe 153.8 mm | ⚠️ largeur |
| | HTD3M fermée **338 mm**, largeur 20 mm | 1 | J2 : 30T → 53T (rapport 1.77) | ✅ |
| | HTD3M fermée **375 mm** (125 dents), largeur **10 mm** | 1 | J3 : 20T → 72T + galet 608 (entraxe 115 mm) | ✅ |
| **Poulies achetées** | GT2 40T, 15 mm, alésage 8 mm | 1 | J1 sur MG17 | ✅ |
| | HTD3M 30T, 20 mm, alésage 14 mm | 1 | J2 sur EG23 50:1 | ✅ |
| | HTD3M 20T, 10 mm, alésage 14 mm | 1 | J3 sur réducteur 10:1 | ⚠️ alésage 14 rare en 20T |
| **Poulies imprimées** | GT2 145T (pre_loading_bearingV2), HTD3M 53T (Shoulder_Spindle_B), 72T (Elbow_Spindle_Turntable) | 3 | — | ✅ |
| **Inserts à chaud** | M3 (Ø4.0 × 6.7) | 147 → **acheter 160** | voir §3 | ✅ |
| | M4 (Ø5.6 × 9.1) | 25 → **acheter 30** | voir §3 | ✅ |
| **Vis** | voir tableau §2 | ≈ 190 | — | — |
| **Écrous** | M3 ×6 ⚠️ · M4 ×8 · M5 ×8 · M8 nylstop ×6 | — | base / réducteurs | ⚠️ |
| **Rondelles** | M4 ×5 · M5 ×8 · M8 ×12 | — | — | — |
| **Capteurs** | AS5600 (carte) | 3 | J1, J2, J3 (les ST3215 ont leur codeur) | ✅ |
| | Aimant diamétral Ø4 × 2 mm | 2 | bout d'axe J2, J3 | ✅ |
| **Électronique** (rappel, non modélisé) | Makerbase MKS SERVO42D (NEMA17) ×1, MKS SERVO57D (NEMA23) ×2, adaptateur bus série ST3215, alimentation | — | — | ⚠️ |
| **Matière** | PETG : 39 fichiers STL · TPU : 1 (pieds) · plus de PLA | — | `3dprint/` | ✅ |
| | Plaques : à ce jour (2026-11-18) la plaque du **biceps** et celle de l'**avant-bras** sont en **aluminium** ; les autres sont encore en bois (MDF) et passeront toutes en aluminium. Le mot « MDF » dans la suite du guide désigne la plaque, quel que soit son matériau. Épaisseurs du modèle : 10 mm × 1 (400 × 275) · 5 mm × 3 · 3 mm × 3 (dont la plaque électronique) | — | `lasercut/` (7 DXF) | ✅ |

### Visserie — totaux (tête cylindrique ISO 4762 sauf mention)

| Vis | Qté | Statut |
|---|---|---|
| M3 × 8 | 41 | ✅ |
| M3 × 10 | 48 | ✅ |
| M3 × 10 **fraisée** (ISO 10642) | 6 | ✅ |
| M3 × 12 | 8 | ✅ |
| M3 × 16 | 7 | ✅ |
| M3 × 18 | 5 | ✅ |
| M3 × 20 | 4 | ✅ |
| M3 × 35 raccourcie à 33 mm (ou M3 × 30) | 6 | ⚠️ |
| M3 × 16 / M3 × 20 + écrous (base) | 4 + 2 | ⚠️ |
| M3 × 6 (cartes AS5600) | 4–8 | ⚠️ |
| M4 × 8 | 4 | ✅ |
| M4 × 10 | 4 | ✅ |
| M4 × 16 | 11 | ✅ |
| M4 × 20 (sans écrou) | 4 | ✅ |
| M4 × 20 + écrou + rondelle | 4 | ⚠️ |
| M4 × 25 | 3 | ✅ |
| M4 × 40 + 2 écrous (tiges de tension J1) | 2 | ⚠️ |
| M4 × 45 + rondelle | 1 | ✅ |
| M5 × 20 + écrou + rondelle | 8 | ✅ |
| M8 × 85 (ou tige filetée M8 ≈ 86 mm) + nylstop + 2 rondelles | 5 | ⚠️ |
| M8 × 30 + nylstop (axe du galet 608) | 1 | ⚠️ |

Prévoir aussi un taraud **M3** (trous Ø2.5 des 3 horns ST3215), une clé Allen 2.5 mm longue (lamages profonds de 65 mm sur la poulie 53T) et une panne pour les inserts.

---

## 2. Visserie détaillée par assemblage

| Assemblage | Liaison | Vis | Qté | Filetage dans | Statut |
|---|---|---|---|---|---|
| **Base J1** | Disque turntable → plaque frame → bearing_holder_bottom | M4 × 20 + écrou + rondelle | 4 | écrou sous holder | ⚠️ |
| | Précharge 30213 : base_plate_under → poulie 145T | M8 × 85 (ou tige) + nylstop | 5 | écrou dans la poulie | ⚠️ |
| | Réducteur MG17 → NEMA17_Slider_Mount | M4 × 8 | 4 | taraudage MG17 | ✅ |
| | NEMA17_Slider_Mount → frame (fentes) | M3 × 16 + écrou | 4 | — | ⚠️ |
| | Belt_Tension_Anchor → frame | M3 × 20 + écrou | 2 | — | ⚠️ |
| | Tiges de tension anchor → slider | M4 × 40 + 2 écrous | 2 | — | ⚠️ |
| **Tourelle / épaule J2** | Poulie 145T → motor_mount | M3 × 10 | 8 | inserts poulie | ✅ |
| | motor_mount → motor_mounting_plate (MDF 5) | M3 × 10 | 4 | inserts motor_mount | ✅ |
| | Réducteur EG23 50:1 → motor_mounting_plate | M5 × 20 + écrou | 4 | écrou | ✅ |
| | bearing_holder_v2 → motor_mount | M3 × 35 raccourcie à 33 (M3 × 30 = 2.5 mm en prise) | 6 | inserts motor_mount | ⚠️ |
| | Shoulder_Spindle_B (53T) → Shoulder_Spindle_A | M4 × 25 | 3 | inserts spindle A | ✅ |
| | Tendeur : Cam_Cap + Cam_Core → bearing_holder_v2 | M4 × 45 + rondelle | 1 | insert M4 du holder | ✅ |
| | AS5600_Encoder_Bracket → bearing_holder_v2 (face côté came) | M3 × 8 | 2 | inserts holder | ✅ |
| | Carte AS5600 → AS5600_Encoder_Bracket | M3 × 6 | 2–4 | inserts bracket | ⚠️ |
| **Biceps / coude J3** | Carter biceps (une pièce) → plaque | M3 × 10 | 22 | inserts carter | ✅ |
| | Carter + MDF → Shoulder_Spindle_A | M3 × 18 | 5 | inserts spindle A | ✅ |
| | NEMA23_Gearbox_Housing → MDF (avant le carter) | M3 × 10 | 4 | inserts housing | ✅ |
| | Réducteur PLE23 10:1 → MDF | M5 × 20 + écrou | 4 | écrou | ✅ |
| | B1_Bearing_Seat → MDF | M3 × 8 | 4 | inserts seat | ✅ |
| | Forearm_Output_Flange → Elbow_Spindle_Turntable | M4 × 20 | 4 | inserts spindle | ✅ |
| | Elbow_Preload_Cap → Elbow_Spindle_Turntable | M4 × 16 | 4 | inserts spindle | ✅ |
| | Elbow_AS5600_Holder → carter | M3 × 8 | 3 | inserts carter | ✅ |
| | Carte AS5600 → holder | M3 × 6 | 2–4 | inserts holder | ⚠️ |
| | Galet 608 (fente de tension) | M8 × 30 + nylstop | 1 | — | ⚠️ |
| **Avant-bras J4** | Forearm_Casing_Rear + MDF → Forearm_Output_Flange (coude) | M4 × 16 | 6 | inserts flange | ✅ |
| | MDF → Casing_Front | M3 × 8 | 10 | inserts carter | ✅ |
| | MDF → Casing_Rear | M3 × 8 | 8 | inserts carter | ✅ |
| | Casing_Front → Casing_Rear (recouvrement) | M3 × 8 | 3 | inserts rear | ✅ |
| | Retainer_Plate + MDF → ST3215_Servo_Cradle | M3 × 12 | 4 | inserts cradle | ✅ |
| | Casing_Front → ST3215_Servo_Cradle (par le dessus) | M3 × 10 | 4 | inserts cradle | ✅ |
| | Spindle_Tension_Cap → horn ST3215 J4 | M3 × 16 | 4 | horn taraudé M3 | ✅ |
| | Forearm_Roll_Spindle → Spindle_Tension_Cap (tension) | M3 × 16 | 3 | inserts cap | ✅ |
| **Poignet J5 / J6** | Yoke_Base → Forearm_Roll_Spindle | M4 × 10 | 4 | inserts spindle | ✅ |
| | Joues → Yoke_Base | M3 × 10 | 6 | inserts yoke | ✅ |
| | Hollow_Drive_Plug → Right_Cheek | M3 × 8 | 3 | inserts joue | ✅ |
| | Hollow_Drive_Plug → horn ST3215 J5 | M3 × 20 | 4 | horn taraudé M3 | ✅ |
| | Left_Outer_Bearing_Cap → Left_Cheek (précharge) | M3 × 10 fraisée | 6 | inserts joue | ✅ |
| | Passive_Preload_Plug + Spacer → Knuckle_Body | M4 × 16 | 1 | insert knuckle | ✅ |
| | Knuckle_Lid → Knuckle_Body | M3 × 8 | 4 | inserts knuckle | ✅ |
| | Tool_Carrier → Knuckle_Body | M3 × 8 | 4 | inserts knuckle | ✅ |
| | Tool_Output_Flange → horn ST3215 J6 | M3 × 12 | 4 | horn taraudé M3 | ✅ |
| | Outil → Tool_Output_Flange (BCD 40) | M3 × (selon outil) | 4 | inserts flange | — |

### Inserts par pièce

| Pièce | M3 | M4 |
|---|---|---|
| AS5600_Encoder_Bracket | 22 | — |
| Bicep_PETG_Casing (une pièce ; décompte d'avant la fusion) | 27 | — |
| B1_Bearing_Seat | 4 | — |
| NEMA23_Gearbox_Housing | 4 | — |
| Elbow_AS5600_Holder | 4 | — |
| Elbow_Spindle_Turntable | — | 8 |
| Forearm_Output_Flange | — | 6 |
| Forearm_Casing_OnePiece (ex Front / Rear ; décompte d'avant la fusion) | 10 / 11 | — |
| ST3215_Servo_Cradle | 8 | — |
| Spindle_Tension_Cap | 3 | — |
| Forearm_Roll_Spindle | — | 6 |
| Poulie GT2 145T | 8 | — |
| motor_mount | 10 | — |
| Shoulder_Spindle_A_biceps | 5 | 3 |
| bearing_holder_v2 | 4 | 1 |
| Yoke_Base | 6 | — |
| Right_Cheek / Left_Cheek | 3 / 6 | — |
| Knuckle_Body | 8 | 1 |
| Tool_Output_Flange | 4 | — |
| **Total** | **147** | **25** |

---

## 3. Préparation

1. **Impression** (Prusa Core One, MK4S, XL du DLL pour les grands carters) : tout en PETG (`3dprint/petg`), pieds en TPU (`3dprint/tpu`). Les STL sont dans la position de l'assemblage : les remettre à plat dans le slicer.
   - Knuckle_Body sur son flanc gauche · joues sur leur face intérieure · Tool_Carrier sur sa bride · plugs et Tool_Output_Flange sur leur collier · Left_Thrust_Spacer à plat, téton vers le haut.
   - Pièces qui portent des roulements ou des vis de précharge (spindles, plugs, caps, spacer) : 100 % de remplissage ou 6 parois minimum.
2. **Découpe** : les 7 DXF de `lasercut/` (plaques de 10, 5 et 3 mm ; biceps et avant-bras en aluminium, les autres en bois pour l'instant, aluminium à terme).
3. **Inserts** : poser tous les inserts du tableau ci-dessus avant tout montage, bien perpendiculaires, et laisser refroidir.
4. **Horns ST3215** : tarauder en M3 les 4 trous Ø2.5 des horns métal (J4, J5, J6). 2.5 mm de filet en prise par vis.
5. Contrôler à blanc que chaque roulement 6708 entre dans sa poche (Ø50.25) et sur ses portées (Ø39.8). Ajustements 6708 : poche Ø50.25, arbre Ø39.8, lèvre sur la bague intérieure Ø42.75.

---

## 4. Montage pas à pas

### 4.1 Base — J1 (NEMA17 + MG17 10:1, GT2 40T → 145T)
1. Poser le **bearing_holder_bottom** dans la poche du bloc de base (Body6 du frame), avec la cuvette du 30213 inférieur.
2. Monter **pre_loading_bearingV2** : poulie imprimée **GT2 145T** + 2 × **30213** (montage en opposition) + **base_plate_under**.
3. Précharge : 5 × **M8** à travers base_plate_under et la poulie, nylstop dans la poche haute. Serrer en croix jusqu'à supprimer le jeu axial, sans point dur. ⚠️
4. Poser la plaque **frame 10 mm** puis le **disque 23 mm**, et serrer 4 × **M4 × 20** + écrou sous le holder. ⚠️ D'après les trous, le disque est boulonné à la base fixe (voir §5).
5. Monter **MG17 sur NEMA17_Slider_Mount** (4 × M4 × 8), puis la poulie **GT2 40T** sur l'arbre Ø8.
6. Fixer le slider sur le frame (4 × M3 dans les fentes) et le **Belt_Tension_Anchor** (2 × M3).
7. Poser la courroie **GT2 500 mm**, puis tendre avec les 2 tiges **M4 × 40** de l'anchor vers le slider. Bloquer le slider.

### 4.2 Tourelle / épaule — J2 (NEMA23 + EG23 50:1, HTD3M 30T → 53T)
1. **motor_mount** sur la poulie 145T : 8 × **M3 × 10**.
2. Plaque MDF **motor_mounting_plate** sur motor_mount : 4 × **M3 × 10**.
3. Réducteur **EG23 50:1** sur la plaque : 4 × **M5 × 20** + écrou. Poulie **HTD3M 30T** sur l'arbre Ø14.
4. Presser **2 × 6708** dans **bearing_holder_v2**, puis fixer le holder sur motor_mount : 6 × M3 (⚠️ longueur, voir §5).
5. **Shoulder_Spindle_A** (côté biceps) et **Shoulder_Spindle_B (53T)** de part et d'autre des roulements, serrés par 3 × **M4 × 25** (clé longue). L'aimant **Ø4 × 2** va en bout d'axe.
6. **Tendeur excentrique** : 3 × **6804** dans **Idler_Sleeve** (entrer par le côté ouvert, jusqu'à l'épaulement), sleeve sur le tourillon Ø20 de **Cam_Core**, puis **Cam_Cap** (le disque Ø24.5, trou excentré). Fixer avec **M4 × 45** + rondelle dans l'insert M4 du holder.
7. Mettre la came en position la plus détendue (excentrique de 5 mm tourné vers la courroie), poser la courroie **HTD3M 338 × 20**. ⚠️ Avec le galet Ø36 le trajet mini est 338.6 mm : la 338 est 0.6 mm trop courte en théorie, elle ne passe qu'en l'étirant (la faire rouler sur la 53T en tournant le moteur). Si elle refuse : poulie 51T (plage 335.2 → 342.1). Tourner la came (méplats 22 mm sur l'épaulement) pour tendre, puis serrer la M4. Plage de la came : 338.6 → 345.8 mm.
8. **AS5600_Encoder_Bracket** sur bearing_holder_v2 (face côté came) : 2 × **M3 × 8** dans les 2 inserts. Puis la carte **AS5600** sur le bracket, face à l'aimant (≈1–2 mm).

### 4.3 Biceps — J3 (NEMA23 + réducteur 10:1, HTD3M 20T → 72T)
1. **NEMA23_Gearbox_Housing** sur la plaque MDF biceps : 4 × **M3 × 10** (avant le carter).
2. Réducteur **10:1** sur la MDF : 4 × **M5 × 20** + écrou. Pignon **HTD3M 20T** sur l'arbre Ø14.
3. **B1_Bearing_Seat** sur la MDF : 4 × **M3 × 8**.
4. Coude : **2 × 6708**, puis **Elbow_Spindle_Turntable (72T)** + **Forearm_Output_Flange** (4 × **M4 × 20**). **Elbow_Preload_Cap** (4 × **M4 × 16**) pour précharger. Le cap et la flange ont chacun un téton Ø39.85 × 1 mm qui se centre dans la bague intérieure (1 mm d'air avec le spindle) : les lèvres Ø42.75 serrent les bagues intérieures. Aimant **Ø4 × 2** dans le cap.
5. Galet **608** (×2) sur son axe M8 dans la fente, puis courroie **HTD3M 375 × 10** (125 dents). Tendre au galet.
6. Carter biceps (une pièce depuis novembre, ex main + shoulder) : 22 × **M3 × 10** depuis la MDF, plus 5 × **M3 × 18** vers Shoulder_Spindle_A (liaison biceps ↔ épaule).
7. **Elbow_AS5600_Holder** sur le carter (3 × **M3 × 8**) et sa carte AS5600.

### 4.4 Avant-bras — J4 (ST3215 #1)
1. Servo **ST3215** dans **ST3215_Servo_Cradle**. **Servo_Retainer_Plate** + MDF → cradle : 4 × **M3 × 12**.
2. **Casing_Rear** et **Casing_Front** sur la MDF : 8 + 10 × **M3 × 8**. Recouvrement rear/front : 3 × **M3 × 8** par le dessus.
3. Cradle vissé depuis le dessus du carter : 4 × **M3 × 10**. Laisser sortir le câble par le passage prévu.
4. **6708** côté cap dans le carter. **Spindle_Tension_Cap** sur le horn taraudé : 4 × **M3 × 16**, têtes dans la poche Ø20.5. ⚠️ À faire **avant** de poser l'autre moitié du spindle.
5. Second **6708**, **Forearm_Roll_Spindle**, puis 3 × **M3 × 16** de tension (spindle → inserts du cap). Serrer jusqu'à supprimer le jeu : on garde un écart de 2 mm entre les deux moitiés.
6. Avant-bras sur le coude : 6 × **M4 × 16** à travers Casing_Rear + MDF dans les inserts de Forearm_Output_Flange.

### 4.5 Poignet — J5 / J6 (ST3215 #2 et #3)
1. Servo **J5** dans **Knuckle_Body**, puis **Knuckle_Lid** (4 × **M3 × 8**).
2. Servo **J6** dans **Tool_Carrier**. Carrier → knuckle : 4 × **M3 × 8**.
3. **6708** (J6) dans le carrier. **Tool_Output_Flange** sur le horn J6 : 4 × **M3 × 12** (fermer modérément : c'est aussi la précharge de J6).
4. **Yoke_Base** sur le spindle de l'avant-bras : 4 × **M4 × 10**. Joues : 6 × **M3 × 10**.
5. **2 × 6708** dans les joues. Insérer le knuckle.
6. Côté droit : **Hollow_Drive_Plug** → joue (3 × **M3 × 8**) et → horn J5 (4 × **M3 × 20**). Serrer les vis du horn **en dernier**.
7. Côté gauche : **Left_Thrust_Spacer** (téton dans le roulement) + **Passive_Preload_Plug**, puis **M4 × 16** dans l'insert du knuckle.
8. **Précharge J5** : **Left_Outer_Bearing_Cap** avec 6 × **M3 × 10 fraisées**, serrées en croix jusqu'à supprimer le jeu, sans refermer tout l'écart de 0.47 mm.

### 4.6 Contrôles finaux
- Jeu axial nul et rotation sans point dur sur chaque axe (J1 30213, J2/J3/J4/J5 paires 6708).
- Tension des courroies J1, J2, J3. Re-serrer les vis de came et de galet.
- Calibrer les AS5600 (aimant centré, entrefer 1–2 mm) et le zéro de chaque ST3215. Le zéro de J4 dans l'assemblage correspond au spindle tourné de 90°, avec l'axe J5 parallèle à J2/J3.
- Butées logicielles conseillées : J1 ±170°, J2 ±100°, J3 ±130°, J4 ±180°, J5 ±95°, J6 ±180°.

---

## 5. Points à vérifier ⚠️

1. **Disque turntable (« Configuration 1 », 23 mm)** : ses 4 trous M4 lamés tombent pile sur ceux de la plaque frame et du bearing_holder_bottom. Il est donc probablement fixe et non entraîné par J1. À confirmer : si c'est le cas, il faut le passer dans le groupe de base de l'assemblage pour l'animation.
2. **bearing_holder_v2 → motor_mount** : avec un lamage de 54 mm, il reste 33 mm sous tête. Une M3 × 30 ne prend que 2.5 mm dans l'insert, et une M3 × 35 touche le fond. Solutions : raccourcir des M3 × 35 à 33 mm, ou réduire le lamage de 3 mm dans la CAO.
3. **Pignon J3 HTD3M 20T alésé Ø14** : rare. Les 20T sont souvent limités à 10–12 mm d'alésage. Vérifier la disponibilité, sinon passer à 22–24T et recalculer la courroie.
4. **Courroie J3** : HTD3M **375 mm / 125 dents / 10 mm** confirmée. Le calcul avec le pignon 20T, la poulie 72T du modèle et le galet donne ≈376 mm, ce qui colle. Avec une poulie 80T, il faudrait ≈390 mm.
5. **Largeur de la courroie J1** : 15 mm d'après le nom de la poulie 40T, à confirmer.
6. **Précharge J1 (5 × M8)** : la longueur exacte dépend de la hauteur de la poche à écrou dans la poulie 145T. Une tige filetée coupée sur mesure est la solution la plus sûre.
7. **Fixations dans le bloc de base (Body6)** : slider, anchor et coins de la plaque. Vis à bois ou écrous selon le matériau du bloc.
8. **Cartes AS5600** : nombre et taille des vis selon ta carte (2 ou 4 trous).
9. **Encodeur J1** : fait. AS5600 monté sur J1 (`Base_J1_AS5600_Spider_Bracket`, aimant dans `Base_J1_AS5600_Magnet_Spacer`). L'aimant est trop loin de la puce (8 mm mesurés pour 1,5 mm visés) : cales rallongées +3 et +5 mm modélisées, pas encore imprimées.
