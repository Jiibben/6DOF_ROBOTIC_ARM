# Maillages du bras et limites physiques tirees du CAD (Cowork, 2026-11-23)

Pour Claude Code. Demande de Jibs : fournir de quoi alimenter la simulation (deplacement et limites physiques). Aucun fichier de code n'a ete modifie.

## Ce qui a ete depose

- `webapp/modele/maillages/segment_0_base.stl` a `segment_6_porte_outil.stl` : un maillage par segment, en mm, au format prevu par `webapp/LISEZ_MOI.md` section 4.
- `webapp/modele/apparence.json` : les 7 segments y sont declares (il etait vide). Pour revenir aux formes simples, vider `"segments"`.
- `webapp/modele/geometrie_cad.json` : chaine mesuree dans Fusion, ecarts avec `tools/cinematique.py`, limites par collision, carte de collision J2 x J3, niveau de la table.

## A faire de ton cote (au choix de Jibs)

1. **Decalage lateral de 12,81 mm.** Dans le CAD, l'axe de J4 et de J6 est decale de 12,81 mm le long de l'axe de J2 par rapport au plan qui contient l'axe de J1. `cinematique.py` le suppose nul. Les maillages 4, 5 et 6 sont exportes autour du vrai axe : ils apparaitront 12,81 mm a cote du segment 3 tant que `chaine()` n'a pas `(0, 12.81, ...)` comme origine de J4. C'est aussi une erreur reelle de 12,81 mm sur la position de la bride.
2. **HAUTEUR_EPAULE** : 246,68 dans le CAD (242,68 + 4 mm de la nouvelle poulie de J1). A verifier avec Jibs que la poulie est montee.
3. **Sens de X.** J'ai suppose X_modele = +z de Fusion. Si l'avant reel est de l'autre cote, mettre `"rot": [0, 0, 180]` sur les 7 segments.
4. **Table.** Elle est a Z = -69 avec les cales actuelles (20 mm), a Z = -84 avec les cales de 35 mm (dessinees, pas encore imprimees).
5. **Limites.** `limites_par_collision` donne le premier contact dans le CAD, sans cables : J2 +/-100,5 ; J3 -135,5 / +135 ; J5 -99 / +98 ; J1, J4, J6 sans contact, bornes a +/-180 (regle de Jibs : jamais plus de 360 degres sur un axe). Ce sont des plafonds physiques, pas des limites d'utilisation : garder une marge et les limites apprises.
6. **Collisions entre axes.** `carte_j2_j3` donne libre / collision / sous la table pour J2 x J3 par pas de 6 degres. Pour une vraie detection, les 7 maillages suffisent (c'est ce que j'ai utilise, avec python-fcl).

## Limites de ce travail

- Cables non modelises.
- Composants du commerce simplifies (boites englobantes pour les plus detailles).
- Masses et centres de gravite non fournis : materiaux faux dans le CAD.
- Decoupage en segments fait a la main d'apres les liaisons du CAD ; le support de roulement pose sur le chassis est range dans la base (dans Fusion il est groupe avec la tourelle).

## Conseil sur les limites (valide par Jibs le 2026-11-24, a titre de conseil)

Utiliser les limites par collision du CAD comme PLAFOND, jamais comme limites de travail.

1. **Plafond = premier contact moins 5 degres de marge.** Le contact est mesure a 0,5 degre pres, sans cables.

   | Axe | Premier contact CAD | Plafond conseille |
   |---|---|---|
   | J2 | -100,5 / +100,5 | -95 / +95 |
   | J3 | -135,5 / +135 | -130 / +130 |
   | J5 | -99 / +98 | -94 / +93 |
   | J1, J4, J6 | aucun contact | -180 / +180 (regle de Jibs : jamais plus de 360 degres sur un axe) |

2. **La limite utilisee est la plus serree des deux** : limite apprise sur le bras ou plafond CAD. Le plafond ne doit jamais elargir une limite apprise (elle tient compte des cables et du montage reel). Il sert a refuser une limite saisie trop large, et a proteger les axes dont les limites n'ont pas ete reverifiees en bout de course.

3. **Sur J1, J4 et J6 le plafond ne protege de rien** : il n'y a pas de contact dans le CAD, ce sont les cables qui limitent. Seules les limites apprises comptent sur ces trois axes.

4. **Les plafonds ne couvrent pas les combinaisons d'axes.** Ils sont mesures un axe a la fois, les autres a zero. Epaule et coude plies du meme cote, le bras touche la base ou la table bien avant ses limites : voir `carte_j2_j3` dans `geometrie_cad.json`, ou faire une vraie detection de collision avec les 7 maillages.

5. Attention au signe : les angles ci-dessus sont dans le sens du modele, avec X_modele = +z de Fusion (suppose). Les valeurs sont presque symetriques, donc l'erreur serait au plus de 1 degre si le sens reel est inverse.
