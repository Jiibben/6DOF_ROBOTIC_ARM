# Passation : conception du PCB (2026-11-20)

Discussion entre Jibs et Claude (Opus 5.5) du 2026-11-20, reprise par Fable 5.2 le 2026-11-25. Le debut de ce document garde la discussion d'origine ; l'etat actuel (carte v0.5 dessinee, commande deposee) est plus bas, a partir de « Etat au 2026-11-25 », et ce qui reste a faire est dans `A_FAIRE.md`, section PCB.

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
| ESP32 DevKit 30 broches, enfiche sur barrettes femelles | ecartement des rangees inconnu (25,4 ou 22,86 mm) |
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

## Decisions du 2026-11-25 (Jibs, questions ci-dessous)

- **Hors du PCB** : le module CAN et le buck (LM2596). Ils restent sur leurs socles imprimes, vissés sur la plaque (`mechanics/lasercut/Electronics_Plate_trous.md`), relies par duponts et borniers. Le 12 V reste hors du PCB (distribution par les Wago).
- **Sur le PCB** : ESP32 (barrettes femelles, ecartement des rangees **25,4 mm**), multiplexeur TCA9548A (remplace le veroboard 64 x 42 du socle), borniers 3,3 V et encodeurs, et les connexions vers le CAN et l'adaptateur servos.
- **Adaptateur servos (Q1 : oui)** : bornier 3 bornes sur le PCB, GPIO 17 (TX), GPIO 16 (RX), GND (etoile). Bornes nommees comme les pastilles de l'adaptateur, pas de croisement. VIN 12 V vient du Wago, pas du PCB.
- **CAN** : comme il n'est pas sur le PCB, il faut aussi un bornier sur le PCB : GPIO 4 (TX), GPIO 5 (RX), 3V3, GND.
- **Borniers verts : 2,54 mm entre chaque broche** (Jibs, 2026-11-25). La valeur de 3,5 mm notee avant est remplacee par cette mesure.
- **Grille du PCB : 2,54 mm** pour tous les composants, borniers compris.
- **TCA9548A** : module a 2 rangees de 12 pattes, disposition courante confirmee par Jibs (« oui ») : rangee 1 = VIN, GND, SDA, SCL, RST, A0, A1, A2, SD0, SC0, SD1, SC1 ; rangee 2 = SD2, SC2 ... SD7, SC7. L'ordre exact dans la rangee 2 (sens de lecture) n'a pas ete lu sur le module.
- **Ecartement des rangees du TCA9548A : 20,32 mm** (8 pas), confirme deux fois par Jibs le 2026-11-25. Sa premiere description (« patte, 6 trous vides, patte ») donnerait 17,78 mm, valeur du module courant : controler quand meme en imprimant l'empreinte a l'echelle 1 sur papier et en posant le module dessus, avant toute commande.
- **Pattes du TCA9548A utilisees** (cablage valide, `WIRING.md` §2.8 et `FIRMWARE_PLAN.md` section 3) : VIN = 3V3 ; GND ; SDA = GPIO 21 ; SCL = GPIO 22 ; A0, A1, A2 = GND (adresse 0x70) ; SD5/SC5 = J1, SD6/SC6 = J2, SD7/SC7 = J3 ; RST non cable ; canaux 0 a 4 libres. Tirages 2,2 kohm vers 3V3 : 2 par canal utilise (6) + 2 cote ESP32. **Jibs veut garder les 8 resistances sur le PCB** (2026-11-25), meme si le module porte deja des tirages cote maitre.

## Questions posees le 2026-11-20

Etat au 2026-11-25 (reponses dans la section precedente) : Q1 oui, bornier sur la carte (4 poles depuis la v0.4) ; Q3 et Q4, le module CAN et le buck restent hors de la carte, sur leurs socles ; Q5, la carte passe sur la plaque et ses 4 trous seront perces a la pose ; Q6, KiCad 9.0.8 est installe. **Q2 reste ouverte** : les noms graves sur le module CAN reel n'ont pas ete lus (suivi dans `A_FAIRE.md`).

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

- Ecartement des rangees de l'ESP32 : **25,4 mm** (done).
- Pas des borniers verts : **2,54 mm entre broches** (done).
- TCA9548A : ecartement des rangees **20,32 mm** (done, a recontroler sur papier) ; ordre des pattes de la rangee 2 a lire sur le module ou a controler sur une impression papier a l'echelle 1.

## Etat au 2026-11-25 : carte v0.2 faite et revue, pas encore verifiee sur les pieces

KiCad 9.0.8 est installe. Projet dans `electronics/pcb/`, entierement genere par scripts :

- `generer_schema.py` ecrit `carte_porteuse.kicad_sch`, `bras_pcb.kicad_sym` et `sym-lib-table`. Le brochage des deux modules est en tete de ce script, c'est la seule source.
- `generer_empreintes.py` ecrit `bras_pcb.pretty/` (ESP32 30 broches avec sa rangee 2 dessinee TROIS fois depuis la v0.3, a 22,86, 25,4 et 27,94 mm ; TCA9548A avec sa rangee 2 dessinee DEUX fois, a 17,78 et a 20,32 mm ; les positions d'une meme rangee sont reliees) et `fp-lib-table`.
- `generer_pcb.py` ecrit `carte_porteuse.kicad_pcb` (placement dans `PLACEMENT`, routage par un petit routeur sur grille de 1,27 mm, plans de masse sur les deux faces, zones sans cuivre sous l'antenne et autour des 4 trous) et `carte_porteuse_echelle_1.pdf`, la carte a imprimer a 100 %.
- `exporter_fabrication.py` relance le controle des regles, puis ecrit `fabrication/` et `carte_porteuse_gerbers.zip`. Il refuse d'exporter s'il reste un defaut ou si la comparaison au schema n'a pas eu lieu.
- Ordre apres une correction : `generer_schema.py`, `generer_empreintes.py`, `generer_pcb.py`, `exporter_fabrication.py`. Les trois premiers ecrasent leurs sorties : ne plus les relancer apres une retouche a la main dans KiCad.

Carte v0.2 : 85,09 x 64,77 mm, 2 couches, 4 trous M3 aux entraxes 77,0 x 56,5 mm, pistes 0,5 mm (0,8 mm pour 3V3, 5V, GND), isolement 0,25 mm, 17 vias de 0,8 / 0,4 mm, borniers verts au pas de 2,54 mm (empreinte Xinya XY308, equivalente KF128 / DG308). Controles : ERC 0 erreur 0 avertissement ; DRC 0 defaut, 0 liaison manquante, 0 ecart avec le schema.

Carte v0.3 (2026-11-25, demande de Jibs, apres la revue) : meme contour, memes trous. La rangee 2 de l'ESP32 existe a 22,86 mm (carte etroite), 25,4 mm (la carte de Jibs) et 27,94 mm ; aucune source trouvee ne confirme 27,94 mm pour une carte 30 broches, la colonne est gardee par precaution. R9 quitte la rangee des resistances pour l'espace entre l'ESP32 et le TCA9548A (43,18 ; 38,1), la zone sans cuivre de l'antenne s'elargit de 2,54 mm. Reroutage complet : 32 vias au lieu de 17. DRC 0 defaut, 0 liaison manquante, 0 ecart avec le schema ; ERC inchange. La v0.3 n'a pas ete revue par les agents. `carte_porteuse_echelle_1_imprimante_uni.pdf` est la feuille agrandie de 100/96 pour l'imprimante de l'uni, qui reduit a 96 % ; elle est a refaire a la main apres chaque regeneration.

Carte v0.4 (2026-11-25, demande de Jibs) : le bornier des servos X3 passe de 3 a 4 poles (pas de 3 poles sur le campus) ; la 4e borne n'est reliee a rien, marquee NC. Jibs a pose les pieces sur la feuille imprimee : dimensions et broches conformes. Controle final sur la v0.4 : DRC 0 defaut, 0 liaison manquante, 0 ecart avec le schema ; liaisons recalculees depuis la geometrie du cuivre (pastilles, pistes, vias, plans de masse, sans les noms de reseaux de KiCad) et comparees a une liste ecrite a la main d'apres `WIRING.md` 2.4 a 2.8 : 16 reseaux conformes, aucune liaison en trop, les 27 pastilles dessinees en 2 ou 3 exemplaires reliees entre elles, aucun cuivre sous l'antenne ni autour des trous. Plus petit isolement entre deux reseaux : 0,47 mm entre pistes, pastilles et vias, et 0,38 a 0,40 mm entre le plan de masse et les autres reseaux. Percages : 170 metallises (0,4 a 1,2 mm) et 4 de 3,2 mm. Le controle a ete eprouve sur deux copies fautives (piste coupee, court-circuit), detectees toutes les deux.

Revue de la v0.4 par cinq agents (2026-11-25 : connexions, brochages, mecanique, electrique, fabrication) : aucun defaut bloquant. Connexions : les 16 reseaux recalcules depuis les Gerber et le fichier de percage sont conformes a `WIRING.md`, borne NC isolee, 27 pastilles multiples reliees, controle eprouve sur 149 copies fautives. Brochages : ordre des broches de l'ESP32 confirme par trois sources, TCA9548A conforme au fichier Adafruit (SC7 en face de VIN, confirme aussi par Jibs sur son module), 22 bornes avec le bon reseau et le bon texte, TX-TX et RX-RX vers le Waveshare, D1 dans le bon sens. Mecanique : aucune collision dans les 6 combinaisons de rangees, borniers et USB accessibles, trous M3 degages ; les trous des borniers font 1,2 mm pour 1,3 mm conseille par un fabricant (broche de 0,8 x 0,5 : passe), a controler sur les borniers du campus. Electrique : 4,65 V environ sur VIN apres D1 (regler le buck entre 5,0 et 5,2 V), moins de 200 mA sur le 3V3, tirages I2C corrects jusqu'a 1,5 m de cable, R9 tient CAN TX a 2,7 V pendant un reset ; seul point a corriger, le detour de CAN TX vers R9 (187 mm, 6 vias). Fabrication : archive identique a un re-export de la carte, 170 percages metallises et 4 non metallises conformes, capacites PCBWay respectees avec marge, 13 vias sous un texte de serigraphie (lisible), choisir « Tenting vias ». Les avertissements de l'ERC (22, tous `lib_symbol_issues` : bibliotheques Device, Connector, Mechanical, power absentes de la table du projet) ne touchent pas le schema ; 0 erreur. Non verifie par les agents : noms graves sur le module CAN reel et sur l'adaptateur Waveshare (pas livre), regulateur et diode USB du DevKit reel, borniers du campus.

Carte v0.5 (2026-11-25, suite de la revue) : R9 est retournee sur place (pastille 1 en 43,18 ; 30,48, rotation 270 : 3V3 en haut, CAN TX en bas, a 5 mm de D4). Reroutage : CAN TX 37 mm sans via (187 mm et 6 vias avant), I2C SCL 48 mm (85 avant), 18 vias au lieu de 32, 156 percages metallises. DRC 0 defaut, 0 liaison manquante, 0 ecart avec le schema ; `controle_liaisons.py` conforme (16 reseaux, isolement 0,47 mm hors plan). La v0.5 n'a pas ete relue par les agents : l'emplacement et l'encombrement des composants sont ceux de la v0.4, seul le cuivre a change. Les noms des resistances restent sous leur corps (pas de place a cote) : R1 a R8 sont toutes des 2k2, R9 (10k) est seule entre les deux modules.

Composants : U1 ESP32, U2 TCA9548A, R1 a R8 2k2 (tirages I2C), R9 10k (tirage de CAN TX), D1 1N5819 (en serie sur le 5 V), X1 a X6 borniers (X et non J, pour ne pas confondre avec les articulations), H1 a H4 trous M3. Borniers : X1 5 V du buck (bord gauche, GND en haut, 5 V en bas), X2 CAN et X3 servos (bord bas), X4 a X6 encodeurs J1 a J3 (bord droit). Il faut des borniers d'une piece : 1 de 2 poles et 5 de 4 poles (X3 a 4 poles depuis la v0.4).

## Revue du 2026-11-25 par cinq agents (connexions, brochages, mecanique, electrique, fabrication)

Verifie et bon sur la v0.1 : le cuivre fait exactement les liaisons de `WIRING.md` (recalcule depuis la geometrie et depuis les Gerber), aucun court-circuit ; ordre des broches et ecartement de l'ESP32 30 broches (3 sources) ; SC7 en face de VIN sur le TCA9548A (fichier Adafruit et fiche d'un clone) ; TX-TX et RX-RX vers l'adaptateur Waveshare, en 3,3 V, 3 fils suffisent (schema Waveshare) ; percages ; Gerber identiques a la carte et conformes a PCBWay.

Corrige dans la v0.2 :

- **Ecartement du TCA9548A** : aucun module a 20,32 mm n'existe dans les sources, les clones sont a 17,78 mm. Les deux positions sont dessinees.
- **Trous M3** : le plan de masse arrivait a 0,25 mm du trou. Zone sans cuivre de 4 mm de rayon (la plaque alu est a la terre).
- **D1** ajoutee : sans elle, l'USB seul renvoyait 4,7 V dans la sortie du buck, et une inversion des fils sur X1 mettait tout le 3V3 en negatif.
- **R9** ajoutee : GPIO 4 est tire vers le bas pendant un reset de l'ESP32, ce qui tient probablement le bus CAN dominant (SN65HVD230 sans temporisation). Lien possible, non prouve, avec le mouvement au flash note dans `JOURNAL_2026-11-24_25.md`.
- **Serigraphie** : traits a 0,15 mm au moins (81 textes sur 94 etaient sous le minimum de PCBWay), polarite de X1 lisible, noms de X2 et X3 colles a leurs bornes, reperes ANTENNE et VIN hors des modules.
- **Encombrement de l'ESP32** recale (8 mm cote antenne, 10 mm cote USB) et zone d'antenne deduite du placement.
- **Liens empreinte-symbole** (ils etaient vides) et controle de parite de l'export.

Non fait, volontairement : tirage sur RST du TCA9548A (les clones en portent un, et 0 lecture ratee aujourd'hui), rangee de pastilles libres pour les broches inutilisees de l'ESP32, points de test.

Reste a la charge de Jibs, aucun logiciel ne peut le trancher :

- lire sur le module TCA9548A ce qui est ecrit en face de VIN (attendu : SC7) et sa largeur (21 a 22 mm = rangees a 17,78 mm) ;
- mesurer les resistances du module entre SDA et VIN : si 10 kohm, ne pas monter R1 et R2, ou y mettre 4,7 kohm ;
- USB seul, mesurer la broche VIN de l'ESP32 : 4,6 a 4,75 V = la carte a sa diode USB ; environ 5,0 V = elle n'en a pas (D1 protege le buck dans les deux cas) ;
- emplacement sur la plaque : d'apres `Electronics_Plate_apercu_35_trous.png` (a +/- 1 mm), 85 mm ne tient ni a la place du socle ESP32 (76 mm) ni a celle du veroboard (83 mm) dans ce sens ; la carte tient tournee d'un quart de tour. Il faut 50 mm libres devant le bord bas (USB) ;
- visserie : les zones sans cuivre permettent des vis metalliques, mais pas de rondelle de plus de 7 mm.

## Prochaine etape

1. Jibs imprime `electronics/pcb/carte_porteuse_echelle_1.pdf` a 100 % et pose toutes les pieces dessus.
2. Il fait les lectures et mesures ci-dessus. Corriger si besoin, relancer les scripts.
3. Commande avec `carte_porteuse_gerbers.zip` regenere (PCBWay, 2 couches, 1,6 mm, 5 pieces).

Suite au 2026-11-25 : les points 1 et 2 sont faits pour l'essentiel (pieces posees sur la feuille, SC7 en face de VIN) et la commande de la v0.5 est deposee chez PCBWay, en attente de la verification de leurs fichiers. Les mesures qui restent, les achats et le montage sont suivis dans `A_FAIRE.md`, section PCB.
