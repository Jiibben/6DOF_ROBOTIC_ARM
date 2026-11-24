# Porte-aimants J1 a J3 : nouvelles hauteurs (Cowork, 2026-11-23)

Pour Claude Code. Rien n'est encore imprime ni monte.

- Correction d'un fait dans `GUIDE_UTILISATION.md` (tableau des aimants trop pres) : sur J1, la piece montee est la variante **+5 mm** (19 mm), imprimee et collee, pas `Base_J1_AS5600_Magnet_Spacer_plus2mm`. J2 et J3 sont bien les versions +2 mm. Je n'ai pas modifie le guide (fichier en cours d'edition de ton cote, il y a deja un `.conflict1`).
- Jibs indique que sur J2 l'aimant touche presque le capteur.
- Nouvelles pieces a imprimer : J1 18,25 mm (-0,75), J2 5,4 mm (-1), J3 13 mm (-1). Details dans `mechanics/REPRINT_LOG.md`.
- Apres montage : relire les gains avec `diag` (cible 40 a 90) et refaire les zeros de J1, J2, J3.

## Hauteur du bras au-dessus de la table (meme jour)

- Les 4 cales PETG entre la plaque electronique et le chassis passent de 20 a 35 mm (pas encore imprimees). Une fois montees, l'epaule est 15 mm plus haut au-dessus de la table. A ajouter aux +4 mm de la poulie de J1 si la cinematique prend la table comme reference.
