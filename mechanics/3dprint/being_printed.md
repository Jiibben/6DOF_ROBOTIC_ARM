# being_printed : pieces en cours d'impression

Fichier cree le 2026-11-18. Regle fixee par Jibs :

1. Une piece a imprimer est dans `TO_PRINT.md`.
2. Quand Jibs dit qu'il lance l'impression d'une piece, elle est ajoutee ici et RETIREE de `TO_PRINT.md`.
3. Quand Jibs confirme une deuxieme fois (impression terminee et bonne), elle est retiree d'ici.
4. Si l'impression rate, la piece retourne dans `TO_PRINT.md` avec une note.

Rien n'est deplace sans que Jibs le dise.

| Piece | Fichier STL | Qte | Lancee le | Imprimante | Filament / couleur | Notes |
|---|---|---|---|---|---|---|
| Cale d'aimant J1 **+2 mm** (16 mm de haut) | `petg/Base_J1_AS5600_Magnet_Spacer_plus2mm.stl` | 1 | 2026-11-18 |  |  | demande du 2026-11-18, remplace l'originale |
| Cap d'aimant epaule J2 **+2 mm** (6,4 mm) | `petg/Shoulder_J2_Magnet_Cap_plus2mm.stl` | 1 | 2026-11-18 |  |  | demande du 2026-11-18 |
| Cap du coude J3 **+2 mm** (14 mm) | `petg/Elbow_J3_Preload_Cap_plus2mm.stl` | 1 | 2026-11-18 |  |  | demande du 2026-11-18 ; lamages des 4 vis M4 plus profonds de 2 mm, memes vis |
| Poulie 145 dents de la base (+4 mm) | `petg/Base_J1_GT2_Pulley_145T.stl` | 1 | signale par Jibs le 2026-11-18 |  |  | modifie le 2026-11-18 : dents 20 -> 24 mm vers le haut, le bras monte de 4 mm |
| Support du moteur de l'epaule | `petg/Shoulder_J2_Motor_Mount.stl` | 1 | signale par Jibs le 2026-11-18 |  |  |  |
| Support de roulements de l'epaule (avec trous d'inserts) | `petg/Shoulder_J2_Bearing_Holder_v2.stl` | 1 | signale par Jibs le 2026-11-18 |  |  | modifie le 2026-11-18 : 4 trous d'inserts M3 pour clips de cables ; la piece actuelle peut etre percee a la place ; confirme a imprimer par Jibs le 2026-11-18 |
| Carter du reducteur NEMA23 | `petg/Biceps_NEMA23_Gearbox_Housing.stl` | 1 | signale par Jibs le 2026-11-18 |  |  | demande du 2026-11-18 ; EN NOIR |
| Support de roulement du chassis | `petg/Base_J1_Turntable_Disc.stl` | 1 | 2026-11-18 |  |  | demande du 2026-11-18 ; c'est le support de roulement pose sur le chassis (dans Fusion : `Configuration 1:1` / `Corps2`) |
| Motor slider de la base (poches a ecrou 8,15 mm) | `petg/Base_J1_NEMA17_Slider_Mount.stl` | 1 | 2026-11-18 |  |  | modifie le 2026-11-18 : poches a ecrou 8,40 -> 8,15 mm |
| Roll spindle de l'avant-bras | `petg/Forearm_J4_Roll_Spindle.stl` | 1 | 2026-11-18 |  |  | demande du 2026-11-18 |
