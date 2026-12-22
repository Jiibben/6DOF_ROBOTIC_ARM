# Epaule J2 : version a goupille pour empecher l'axe de glisser (Cowork, 2026-12-14)

Probleme signale par Jibs : l'axe usine de l'epaule glisse dans le serrage, meme serre a fond. Le couple passait uniquement par friction : axe de 20 mm -> demi-colliers PETG -> 4 vis M5 -> poulie 53 dents.

Solution retenue par Jibs (a valider avec l'atelier mecanique) : une goupille elastique de 4 mm qui traverse la poulie et l'axe. Le couple passe alors directement de l'axe a la poulie ; les demi-colliers ne servent plus qu'a tenir la poulie en place.

## Ce qui est dessine (rien n'est modifie dans l'existant)

- Document Fusion `J2_axe_et_poulie_version_goupille_D4` (dossier `shaft_machining`) : copie de la poulie et de l'axe avec le trou. `J2_shaft_pulley_clamp`, `new_shaft` et `arm_final_assembly` ne sont PAS modifies.
- Poulie a imprimer : `mechanics/3dprint/petg/Shoulder_J2_Pulley_53T_bore20_goupille_D4.stl`. Identique a l'actuelle, plus un trou traversant de 4,1 mm perpendiculaire a l'axe, a 3 mm de la face cote colliers (hors de la zone de la courroie), a 90 degres des 4 inserts M5.
- Axe : trou traversant de 4 mm H12, par le centre, a 18,4 mm du bout de l'axe cote poulie (partie de 20 mm). Position angulaire libre. Plan : `Axe_J2_trou_goupille_D4_plan_atelier.png`, modele : `Axe_J2_avec_trou_goupille_D4.step` (dans ce dossier).
- Goupille elastique 4 x 45 mm (ISO 8752) : elle tient serree dans l'acier de l'axe et reste 2 a 3 mm sous le sommet des dents de chaque cote.

## A faire

- Demander a l'atelier si le percage de l'axe est possible.
- Si oui : imprimer la nouvelle poulie (axe de la poulie vertical, sans supports), percer, monter la goupille, puis refaire le zero de J2.
- `TO_PRINT.md` : ajouter la poulie quand l'atelier aura dit oui (non fait : fichier non modifiable depuis cette session).
