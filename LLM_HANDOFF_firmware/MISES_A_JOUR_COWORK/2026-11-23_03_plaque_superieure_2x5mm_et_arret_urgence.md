# Plaque superieure en 2 x 5 mm alu et arret d'urgence (Cowork, 2026-11-23)

Decision de Jibs : la plaque superieure de la base (10 mm, bois) sera faite en aluminium decoupe au laser. Le laser est limite a 5 mm, donc DEUX plaques de 5 mm empilees. Epaisseur totale inchangee (10 mm) : rien d'autre ne bouge dans l'assemblage.

## Arret d'urgence

- Reference du BOM : DECA A20L-V4E02Q5R (Conrad 1233814). Ses cotes n'ont PAS pu etre lues en ligne : a mesurer sur le bouton reel.
- Plaque du dessus : trou de 40 mm (logement).
- Plaque du dessous : trou de 22,3 mm (decoupe standard d'un bouton de 22 mm). Le bouton se serre sur cette plaque seule (5 mm).
- Position du centre, vue de dessus : 100 mm du bord droit, 60,8 mm du bord avant (coin avant droit, devant le moteur de la base). Dans Fusion : x = 300, z = 0.
- Dessous : 21 mm derriere le profile avant, au-dessus de la zone libre de la plaque electronique (anciens porte-fusibles). 70 mm entre le dessous de la plaque et le dessus de l'alim 12 V, dont le bord est a 9 mm du centre du bouton.
- La tete est a 11 mm du coulisseau du moteur.

## A verifier sur le bouton reel avant de decouper

1. Diametre de la tete : si elle fait 40 mm et descend dans le logement a l'appui, agrandir le trou du dessus a 42-45 mm.
2. Profondeur derriere le panneau, bloc de contacts compris.
3. Ergot anti-rotation eventuel : encoche a ajouter au trou de 22,3 mm.

## Fichiers

- Fusion `frame` (v6) : corps `Base_Frame_Plate_Top_5mm` et `Base_Frame_Plate_Bottom_5mm` (ancien `Corps8` coupe a mi-epaisseur). Sauvegarde : `frame_backup_before_2x5mm_arret_urgence`.
- Fusion `arm_final_assembly` : frame a jour + composant `Arret_urgence_DECA_A20L_REF_cotes_a_mesurer` (volume de reference, cotes generiques, PAS le vrai bouton). Sauvegarde : `arm_final_assembly_backup_before_arret_urgence_2x5mm`.
- DXF : `mechanics/lasercut/Base_Frame_Plate_Top_5mm_alu_trou40.dxf` et `Base_Frame_Plate_Bottom_5mm_alu_trou22.dxf`. L'ancien `Base_Frame_Plate_10mm.dxf` est dans `_ancien_2026-10/`.
- Tous les autres trous sont identiques sur les deux plaques.

## Passe-cables (ajout du meme jour)

- 2 trous ronds de 20 mm traversant les deux plaques, a gauche de la tourelle (cote oppose au moteur et a la courroie de J1).
- Centres, vue de dessus : a 24 mm du bord gauche, et a 107,8 mm et 167,8 mm du bord avant (30 mm de part et d'autre de l'axe de J1). Dans Fusion : x = 24, z = 47 et z = 107.
- Dessous : les cables arrivent dans les 40 mm libres entre la plaque et le profile lateral gauche, puis partent vers l'electronique.
- Fusion `frame` v7, sauvegarde `frame_backup_before_trous_cables`. Les deux DXF des plaques superieures ont ete reexportes avec ces trous.

## Carter de la courroie de la base : abandonne

Un carter (capot 96 x 103 x 58 mm) et 4 trous M3 dans les plaques ont ete dessines puis retires le meme jour a la demande de Jibs (trop laid). Les plaques superieures et leurs DXF n'ont PAS ces trous (Fusion `frame` v9). Le document Fusion `J1_Belt_Guard` existe encore mais n'est utilise nulle part.
