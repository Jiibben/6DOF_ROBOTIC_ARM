# Bras robot 6DOF de Jibs

Contexte pour Claude Code. Le detail du cablage et du plan firmware est dans `FIRMWARE_PLAN.md` : le lire avant toute tache sur l'electronique ou le code.

## Le projet

- Bras robot 6 axes concu dans Autodesk Fusion (projet "6DOF ARM"), pieces imprimees en PETG, plaques decoupees au laser.
- Ce dossier (`C:\Users\allan\Desktop\6dof arm`) contient les STL (`3dprint\petg`, `3dprint\tpu`), les DXF (`lasercut`), les plateaux tranches (`3dprint\plateaux`) et les journaux.
- Electronique : ESP32 DevKit 38 broches, 3 moteurs pas a pas avec cartes Makerbase MKS SERVO en CAN (J1 a J3), 4 servos ST3215 (J4 a J6), 3 encodeurs AS5600 via un multiplexeur TCA9548A.

## Regles de travail de Jibs

- Repondre en francais.
- Ne rien modifier dans le CAD quand il pose seulement une question.
- Toujours faire une sauvegarde avant de modifier un fichier Fusion critique.
- Noter chaque piece imprimee modifiee dans `REPRINT_LOG.md`.
- Pas de conges sur les aretes cote plateau : chanfreins a 45 degres.
- Il n'aime pas les modifications non demandees. Poser une question en cas de doute.
- Dire ce qui a ete compris avant de commencer une tache importante.

## Impression 3D

- Imprimantes : Prusa Core One (buse 0.4, profil "0.20mm STRUCTURAL @COREONE 0.4"), MK4S, Prusa XL du DLL pour les grandes pieces.
- Filament : `spot_petg`.
- Regle de Jibs : toujours mettre des supports dans les lamages de vis verticaux qui s'ouvrent vers le plateau.
- Fichiers tranches et projets PrusaSlicer : dans `Downloads`, pas dans `Downloads\to_print`.

## Securite pour tout test sur le bras

- Jibs present et arret d'urgence a portee pour tout mouvement. Ne pas lancer de test de mouvement sans demande explicite.
- Les limites d'angle, de vitesse et de courant sont dans le firmware. Ne jamais les desactiver depuis un script de test.
- Regle de tenue (2026-11-18) : un moteur alimente est toujours tenu (verrouille). Le firmware ne libere jamais un moteur de lui-meme, ni au demarrage ni en cas d'erreur ; il arrete et il tient. Liberer un axe demande un ordre explicite de Jibs, un axe a la fois. Detail : `FIRMWARE_PLAN.md`, section 23.
- Rien ne bouge avant un autodiagnostic reussi et un ordre explicite.
- Il n'y a pas de frein : couper le 24 V ou l'arret d'urgence fait retomber J2 et J3. Jibs pose ou soutient le bras avant de couper.
- Couper le 24 V et le 12 V avant de flasher (confirme par Jibs le 2026-11-18). Le bras doit donc etre pose avant chaque flash.
- Premier mouvement de chaque axe a faire valider par Jibs.

## Etat au 2026-11-18

- Lire d'abord `GUIDE_UTILISATION.md` (mode d'emploi, valeurs en vigueur, limites connues) et `JOURNAL_2026-11-17_18.md` (ce qui a ete fait et les erreurs commises), a la racine du projet. Le detail des mesures est dans `FIRMWARE_PLAN.md`, sections 16 a 33.
- Deux firmwares ecrits et flashes : `firmware/` (ESP32 principal : J1 a J3 en CAN, encodeurs AS5600) et `firmware_servos/` (carte Waveshare : servos J4 a J6). Memes commandes serie sur les deux.
- Outils PC dans `tools/` : `bras.py` (six axes, poses, sequences), `jog.py` (pas a pas aux fleches), `commande.py` (commande brute), `cinematique.py` (calcul seul, NON VERIFIE sur le bras). Tests sans materiel : `python3 -m unittest discover -s tools -p "test_*.py"`.
- Le PC Linux de Jibs compile et flashe avec `uvx platformio` (la commande `pio` installee y est cassee). Utiliser les noms de port `/dev/serial/by-id/...` donnes dans le guide.
- Architecture actuelle : deux cartes coordonnees par le PC en USB. A regrouper sur un seul ESP32 quand le "Bus Servo Adapter (A)" arrive.
- Points ouverts principaux : aimants des encodeurs trop loin ; J2 lache a 150 tr/min sous charge (tout est a 60) ; cinematique a verifier sur le bras ; recentrage des servos jamais essaye ; arret d'urgence jamais essaye.
