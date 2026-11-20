# Mise a jour du 2026-11-18 (session Cowork, PC Windows)

Ce dossier `MISES_A_JOUR_COWORK` recoit une note datee par mise a jour venant de la session Cowork (CAO, impression 3D, questions de cablage). Depuis le 2026-11-18 au soir, la session Cowork a acces au dossier du Drive et peut corriger les fichiers directement ; chaque serie de corrections est resumee dans une note de ce dossier. Elle ne touche pas au code.

## 1. Poulie d'epaule : 53 dents, confirme par Jibs

- Jibs confirme le 2026-11-18 que la grande poulie de J2 montee sur le bras a 53 dents.
- Le modele Fusion dit la meme chose : piece `Shoulder_J2_Pulley53T_Bore20`, poulie moteur de 30 dents.
- Reduction de J2 : 50 x 53 / 30 = 88,33. La valeur du firmware est donc correcte, rien a changer dans `config.h`.
- CORRECTION du 2026-11-18 : cette note disait que le "42 dents" se trouvait dans le guide du dossier Windows. C'etait faux : le guide Windows disait deja 53 dents ; c'est la copie du Drive, `mechanics/ASSEMBLY_GUIDE.md`, plus ancienne, qui disait 42. Elle a ete corrigee le 2026-11-18.

A reporter : retirer "compter les dents de la poulie d'epaule" de la liste "Ce qui reste a faire" du journal et des points ouverts.

## 2. Notes du dossier Windows remises en phase avec le Drive

Dans `C:\Users\allan\Desktop\6dof arm` :

- `CLAUDE.md` : recopie de la version du Drive du 2026-11-18, avec en plus la precision que le code vit sur le PC Linux et non dans ce dossier.
- `FIRMWARE_PLAN.md` et `00_LIRE_EN_PREMIER.md` : remplaces par de courts renvois vers le Drive, avec le tableau des zeros et limites en vigueur comme sauvegarde. Les anciennes copies du 2026-11-17 etaient devenues fausses (broches CAN, canaux des encodeurs, nombre de servos, regle au demarrage).

Le Drive reste la seule source de verite pour le firmware et sa documentation.

## 3. Mecanique en attente (cote Cowork)

- Cales d'aimant de J1 rallongees de +3 mm et +5 mm : modelisees dans un document Fusion separe (`J1_AS5600_Magnet_Spacer_variantes_plus3_plus5`), STL exportes dans `3dprint\petg` et `Downloads`. Pas encore tranchees ni imprimees. L'ecart aimant-puce mesure par Jibs sur J1 etait de 8 mm pour 1,5 mm vise.
- Aimants de J2 et J3 signales trop loin eux aussi par l'autodiagnostic : aucune modification mecanique faite ni decidee.
- Apres tout rapprochement d'aimant, les zeros de J1, J2, J3 sont a refaire (deja note dans le guide).
- Defaut du `Hollow_Drive_Plug` (J5) : les 4 trous des vis du palonnier sont fermes par une peau de 0,12 mm dans le modele. Correction du CAD non decidee.
