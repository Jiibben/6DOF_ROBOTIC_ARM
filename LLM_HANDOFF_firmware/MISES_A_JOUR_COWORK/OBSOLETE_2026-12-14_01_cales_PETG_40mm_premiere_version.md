# Cales PETG de la plaque electronique : 35 -> 40 mm (Cowork, 2026-12-14)

Demande de Jibs le 2026-12-14 : les 4 cales entre la plaque electronique et les profiles passent a 40 mm de haut. La version de 35 mm (2026-11-23) n'a jamais ete imprimee et est abandonnee.

## La piece

- STL : `mechanics/3dprint/petg/Base_Electronics_Spacer_Block_40x40x40_x4.stl` (x4).
- 40 x 40 x 40 mm. Trou central de 4,5 mm traversant pour la vis M4 du profile. Lamage de 8 mm de diametre, profond de 26 mm depuis le dessous : il reste 14 mm de matiere entre la tete de vis et le profile, comme sur la version de 35 mm, donc memes vis.
- 4 trous d'inserts M3 (4,0 x 6,7 mm) dessous, aux memes positions (+/-13 mm) : la plaque electronique et son DXF ne changent pas.
- Imprimer a l'envers (face cote profile sur le plateau), sans supports.

## Ce que ca change

- La plaque electronique est 20 mm plus bas qu'a l'origine par rapport au chassis (5 mm de plus qu'avec les cales de 35) : l'epaule et tout le bras sont 20 mm plus haut au-dessus de la table qu'avec les cales d'origine de 20 mm.
- 90 mm libres au-dessus des alims.
- **Pour Claude Code** : dans le repere de `tools/cinematique.py`, la table (dessous des pieds TPU) est a Z = -89 avec ces cales (-69 avec les cales de 20 mm encore montees, -84 avec celles de 35 qui n'existeront pas). A appliquer au garde-fou de hauteur seulement quand Jibs aura monte les cales de 40.

## Ce qui N'A PAS pu etre fait (a rattraper)

Cette session Cowork etait liee a un PC ou le Drive n'est pas monte et ou le module MCP de Fusion ne repondait pas. Le STL a ete genere par calcul (meme methode que pour les socles du 2026-11-23) et depose par le connecteur Google Drive, qui ne peut pas modifier les fichiers existants.

1. `mechanics/3dprint/TO_PRINT.md` : remplacer la ligne `Base_Electronics_Spacer_Block_40x40x35_x4.stl` par :
   `| Base | petg/Base_Electronics_Spacer_Block_40x40x40_x4.stl | 4 | non | **oui** |  | a l'envers (face cote profile sur le plateau), sans supports | [ ] | [ ] | 2026-12-14 : cales de 40 mm (au lieu de 20 ; la version de 35 est abandonnee), lamage M4 de 26 mm, memes vis. |`
2. `mechanics/REPRINT_LOG.md` : ajouter une entree « 2026-12-14 : cales PETG 35 -> 40 mm » reprenant la section « La piece » ci-dessus.
3. `mechanics/3dprint/petg/Base_Electronics_Spacer_Block_40x40x35_x4.stl` : a ranger dans `_ancien_2026-10/petg/` (NE PAS L'IMPRIMER).
4. Fusion : `electronics_plate_layout` (composant `PETG_Spacer_Block_40x40x35`) et `arm_final_assembly` (implantation descendue de 15 mm) sont encore a 35 mm. A passer a 40 mm et -20 mm, avec sauvegarde, des que Fusion repond.
5. `webapp/modele/maillages/segment_0_base.stl`, `geometrie_cad.json` (niveau de la table) et la carte `carte_j2_j3` sont faits avec les cales de 35 mm : a refaire avec 40 mm apres le point 4. Ecart : 5 mm sur la hauteur de la table et de la plaque electronique, rien d'autre.
