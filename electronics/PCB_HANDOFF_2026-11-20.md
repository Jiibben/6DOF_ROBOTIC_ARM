# Passation : conception du PCB (2026-11-20)

Discussion entre Jibs et Claude (Opus 5.5) du 2026-11-20, a reprendre par Fable 5.2. Rien n'est encore dessine : on en est a clarifier le besoin, question par question.

## Regles a suivre (rappel, detail dans `LLM_HANDOFF_firmware/CLAUDE.md`)

- Repondre en francais.
- Dire ce qui a ete compris avant toute tache importante, et faire valider par Jibs.
- Pas de modification non demandee. En cas de doute, poser une question.
- Jibs veut avancer **ensemble, pas a pas** : poser peu de questions a la fois, reformuler ses reponses, ne rien supposer. Il a trouve la premiere proposition « tres vague ».

## A lire avant de continuer

- `LLM_HANDOFF_firmware/CLAUDE.md` : regles et contexte.
- `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md` : sections 1 a 6 (broches, encodeurs, CAN, alimentation) et section 10 (PCB).
- `electronics/WIRING.md` : liste des liaisons point a point, schema d'ensemble, budget 3V3.

## Fait plus tot dans la meme session (sans rapport avec le PCB)

- Le dossier du Drive `~/Drive/epfl/ba5/6DOF_ROBOTIC_ARM` est maintenant le depot git de `github.com:Jiibben/6DOF_ROBOTIC_ARM` (branche `main`, commit `4d5157f` pousse).
- Les dossiers de sauvegarde (`_ancien_2026-10/`, `_sauvegarde_md_avant_corrections_2026-11-18/`) sont dans le `.gitignore` : Jibs veut les garder seulement sur le Drive.
- L'ancien clone `~/6DOF_ROBOTIC_ARM/6DOF_ROBOTIC_ARM` est en retard et n'a pas ete touche. Ne pas le supprimer sans accord.

## Ce que doit faire le PCB (comprehension actuelle, a confirmer)

Carte porteuse : on y enfiche des modules et elle ne fait que les relier. **Aucune puissance moteur ne passe par elle.**

Contraintes deja donnees par Jibs (FIRMWARE_PLAN section 10) : composants traversants uniquement, borniers a vis verts, 100 x 100 mm au maximum, 4 trous M3. Fabrication a l'ACI de l'EPFL (7 jours ouvres, a verifier pour un projet etudiant) ou chez PCBWay.

Elements sur la carte :

| Element | Etat |
|---|---|
| ESP32 DevKit 38 broches, enfiche sur barrettes femelles | ecartement des rangees inconnu (25,4 ou 22,86 mm) |
| Module CAN SN65HVD230 | **pas de broches ni de trou de fixation** (voir Q2 et Q3) |
| Multiplexeur TCA9548A | brochage et dimensions a obtenir |
| Convertisseur 12 V -> 5 V **LM2596** (confirme par Jibs) | **un seul trou de vis** (voir Q4) |
| 8 resistances de tirage de 2,2 kohm | 2 sur le bus maitre, 2 par canal sur les canaux 5, 6, 7 |

Liaisons (reprises du cablage valide sur le bras) :

- CAN : GPIO 4 vers TX du module, GPIO 5 vers RX du module.
- I2C : GPIO 21 (SDA) et GPIO 22 (SCL) vers le TCA9548A ; A0, A1, A2 a GND (adresse 0x70). Encodeurs sur les canaux 5 (J1), 6 (J2), 7 (J3).
- Servos (architecture cible, adaptateur (A) pas encore livre) : GPIO 17 vers TX de l'adaptateur et GPIO 16 vers RX, **sans croisement** (RX-RX, TX-TX, selon Waveshare).
- Alimentation : 12 V protege par fusible, pris **avant** l'arret d'urgence, vers l'entree du LM2596 ; 5 V vers la broche 5V de l'ESP32 ; le 3V3 de l'ESP32 alimente le module CAN, le multiplexeur et les AS5600.
- Ne rien brancher sur GPIO 1 et 3 (USB). A eviter : GPIO 0, 2, 12, 15, 6 a 11, 34 a 39.

Borniers prevus : entree 12 V ; CAN H, L, GND vers J1 ; 3 encodeurs x 4 vis (3V3, GND, SDA, SCL) ; peut-etre une sortie vers l'adaptateur servos (Q1).

## Reponses deja donnees par Jibs

- Convertisseur : **LM2596**, avec un seul trou de vis.
- Arret d'urgence : **pas d'entree de detection** sur le PCB (« non pas besoin »).
- Module CAN : « pas de broche, juste une petite carte, meme pas de moyen de le visser ; je vais devoir designer un mount ».
- Il n'avait pas compris la question sur le « bornier pour l'adaptateur ». Elle a ete reexpliquee (Q1).

## Questions posees, en attente de reponse

1. **Q1. Sortie adaptateur servos.** L'adaptateur (A) est une carte Waveshare separee (12 V + bus des servos). L'ESP32 doit lui etre relie par 3 fils : TX, RX, GND. Faut-il prevoir ce bornier sur le PCB des maintenant ?
2. **Q2. Module CAN.** Combien de trous a la petite carte, et quels noms sont ecrits a cote ? Attendu : 3V3, GND, CTX, CRX, CANH, CANL.
3. **Q3. Fixation du module CAN.** Trois options proposees :
   - (a) souder une barrette de broches males dans ses trous et l'enficher sur une barrette femelle du PCB. Il est alors tenu par ses broches, sans support a dessiner. **C'est l'option recommandee.**
   - (b) supprimer le module et mettre une puce CAN traversante directement sur le PCB (par exemple MCP2562 en DIP-8, logique en 3,3 V par sa broche VIO).
   - (c) garder le module relie par des fils, avec un support imprime (idee de Jibs).
4. **Q4. LM2596.** Est-il regle sur 5,0 V ? Quelles sont ses dimensions et la position de son trou ? Idee : le tenir par ses 4 plots (IN+, IN-, OUT+, OUT-) avec des broches soudees, plus le trou unique avec une vis M3 et une entretoise.
5. **Q5. Emplacement.** La plaque alu `mechanics/lasercut/Electronics_Plate_3mm_400x275_16holes.dxf` n'a que les 16 trous D3.4 des cales PETG (4 par coin, carre de 26 mm, verifie dans le DXF). Le reste sera perce a la main (`mechanics/REPRINT_LOG.md`). La position du PCB est donc libre. A confirmer : Jibs percera les 4 trous du PCB lui-meme, sur des entretoises isolantes ?
6. **Q6. Outil.** KiCad n'est **pas installe** sur le PC Linux de Jibs (verifie). Il faut choisir entre :
   - KiCad : l'installer, puis mettre le projet dans `electronics/pcb/`, versionne sur GitHub. **C'est l'option recommandee.**
   - PCBEditor de claude.ai : outil MCP qui demande une reauthentification. Le premier brouillon fait avec etait inutilisable (multiplexeur et module CAN absents).

## Mesures qui manquent encore

- Ecartement des deux rangees de broches de l'ESP32.
- Photo de dessus, a cote d'une regle, du module CAN, du TCA9548A et du LM2596.
- Pas des borniers verts : 5,08 mm ou 3,5 mm ?

## Prochaine etape

Attendre les reponses de Jibs a Q1 a Q6, reformuler, faire valider. Ensuite seulement : schema, puis placement et routage.
