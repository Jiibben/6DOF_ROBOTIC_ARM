# Bras 6DOF : notes de cablage et plan du firmware

Notes commencees le 2026-11-17, completees pendant la mise en route des 17 et 18 novembre. Les sections 1 a 15 sont le plan d'origine (corrige le 2026-11-18 la ou il etait devenu faux) ; les sections 16 a 33 sont le journal des essais, dans l'ordre ou ils ont eu lieu : une section peut etre remplacee par une suivante, c'est signale en tete de section. Valeurs en vigueur : `GUIDE_UTILISATION.md` section 6 et les deux `config.h`.

## 1. Qui pilote quoi

- ESP32 DevKit 38 broches = chef d'orchestre. Aucune puissance ne passe par lui.
- J1, J2, J3 : moteurs pas a pas avec cartes Makerbase MKS SERVO (57D / 42D), commandes par bus CAN via un module SN65HVD230.
- J4 a J6 : 3 servos ST3215 (J4 = ID 4, J5 = ID 6, J6 = ID 5). Aujourd'hui ils sont pilotes par la carte Waveshare "Servo Driver with ESP32" (son propre ESP32, GPIO 18 / 19, 1 Mbit/s, sections 27 et 28), coordonnee avec l'ESP32 principal par le PC en USB.
- Cible : les brancher sur l'ESP32 principal par le "Bus Servo Adapter (A)" Waveshare (commande, en attente de livraison).
- 3 encodeurs AS5600 (J1, J2, J3) lus en I2C a travers un multiplexeur TCA9548A.

## 2. Broches de l'ESP32 (valeurs par defaut)

| Fonction | Broches | Etat au 2026-11-17 |
|---|---|---|
| CAN vers SN65HVD230 | GPIO 4 (D4) vers TX du module, GPIO 5 (D5) vers RX du module ; 3V3 et GND de l'ESP32 vers 3V3 et GND du module | CABLE ET VALIDE (section 16). Inverse du plan d'origine (GPIO 5 = TX, GPIO 4 = RX). |
| Serie des servos vers l'adaptateur (A) | GPIO 17 (TX) et GPIO 16 (RX) | pas cable (cible future). Aujourd'hui les servos sont sur la carte Waveshare : GPIO 18 (RX) et GPIO 19 (TX) de cette carte. |
| I2C vers le TCA9548A | GPIO 21 (D21, SDA) et GPIO 22 (D22, SCL) | CABLE ET VALIDE (section 17). Encodeurs sur les canaux 5, 6, 7. |

Ne rien brancher sur RX0 / TX0 (GPIO 3 et GPIO 1) : c'est la liaison USB avec le PC.

A eviter : GPIO 0, 2, 12, 15 (demarrage), 6 a 11 (flash), 34 a 39 (entrees seulement).

## 3. Encodeurs AS5600

Carte blanche : rangee du haut GND, OUT, VCC ; rangee du bas GPO, SDA, SCL, DIR.
R1 = 0 ohm (carte configuree en 3,3 V), R2 et R3 = 10 k (tirages probables, a confirmer au multimetre), R4 = 1 k.

| Broche | Branchement |
|---|---|
| VCC | 3,3 V (jamais 5 V) |
| GND | GND |
| SDA | SDx du canal du multiplexeur |
| SCL | SCx du meme canal |
| DIR | GND, par un pont soude sur la carte (mesure : 6 Mohm vers VCC, donc en l'air) |
| OUT, GPO | rien |

- Canaux REELS (2026-11-17) : J1 = canal 5, J2 = canal 6, J3 = canal 7 (le plan d'origine prevoyait 0, 1, 2). Multiplexeur : A0, A1, A2 a GND (adresse 0x70), VIN en 3,3 V.
- Cable : SDA torsade avec GND, SCL torsade avec 3,3 V. Longueurs : 0,35 m (J1), 1,2 m (J2), 1,5 m (J3).
- Tirages : 2,2 a 2,7 k entre SD et 3,3 V et entre SC et 3,3 V, cote multiplexeur. Posees sur les trois canaux ; bus I2C a 100 kHz (`config.h`, section 17).
- Fils soudes directement dans les trous des cartes (pas de cosses femelles au labo), collier sur le support.
- Ecart aimant-puce vise : environ 1,5 mm. Sur J1 l'ecart reel est de 8 mm : cales rallongees +3 et +5 mm creees (document Fusion J1_AS5600_Magnet_Spacer_variantes_plus3_plus5, STL dans Downloads), PAS ENCORE TRANCHEES.

## 4. Cartes Makerbase (moteurs)

- Bornier bleu 4 vis : moteur. Une bobine sur A+ / A-, l'autre sur B+ / B-. Paires trouvees au multimetre (environ 0,9 ohm dans une paire, megaohms entre paires).
- Un bornier vert : alimentation (V+, GND) et CAN (H, L). L'autre : EN, STP, DIR, COM, entrees/sorties, inutilises en CAN.
- ORDRE DES VIS NON CONFIRME : lire les noms sur le circuit (photo de biais ou capot retire) avant de brancher le 24 V.
- Ne jamais brancher ou debrancher le moteur sous tension.
- Avant le premier mouvement : aimant en bout d'arbre, calibration ("Cal") moteur a vide, mode bus CAN en boucle fermee, ID unique, courant de travail bas.
- Deuxieme moteur sans cable blanc : essai sur table possible avec des jumpers (courant limite a 1000 mA, isoler les deux embouts voisins), cable correct ou fils soudes pour le montage final.

## 5. Bus CAN

- En ligne, pas en arbre : module SN65HVD230 -> J1 -> J2 -> J3. Deux fils par vis sur les cartes du milieu.
- 120 ohm entre H et L a chaque bout seulement (100 a 150 ohm acceptes). Sur J3, la resistance se serre dans le bornier avec les fils. Verifier si le module a deja la sienne (marquage 121).
- Controle hors tension : environ 60 ohm entre H et L.
- Paire torsadee 24 AWG. Debit par defaut : 500 kbit/s. ID : 1, 2, 3.

## 6. Alimentation

- 24 V : fil de 0,5 a 0,75 mm2. Etoile depuis les Wago de preference ; chaine acceptee si le fil est dimensionne pour le total.
- 12 V des servos : directement des Wago a la carte des servos (aujourd'hui la carte Waveshare, plus tard l'adaptateur (A)), pas par le PCB.
- GND commun entre l'ESP32 et le 24 V des moteurs.
- Plaque electronique en alu : a relier a la terre, cartes sur entretoises isolantes.

## 7. Firmware : ce qui est prevu

Outil : PlatformIO, framework Arduino pour ESP32. Toutes les valeurs reglables dans un seul fichier de configuration.

| Module | Contenu |
|---|---|
| Configuration | broches, ID, limites d'angle, rapports de reduction |
| Moteurs CAN | commandes Makerbase : position, vitesse, etat, activation |
| Servos | commandes ST3215 (aujourd'hui dans `firmware_servos/`, sur la carte Waveshare) |
| Encodeurs | lecture des 3 AS5600 via le multiplexeur |
| Autodiagnostic | voir section 8 ; premier programme a flasher, avant tout mouvement |
| Securite | limites logicielles, arret si un element ne repond plus, arret d'urgence |
| Mise a zero | prise d'origine a partir des encodeurs |
| Mouvements | deplacement coordonne avec acceleration progressive |
| Cinematique | directe et inverse avec la geometrie du bras |
| Commande | ordres simples par le port serie |

Ecrit au 2026-11-17 : seulement deux programmes d'essai du bus CAN (section 16). Aucun module du firmware final n'existe encore.

## 8. Autodiagnostic

Lance au demarrage et a la demande. Une ligne par element : OK, AVERTISSEMENT ou ERREUR, avec la valeur et la cause probable.

- Multiplexeur : repond a son adresse.
- Chaque AS5600 : repond sur son canal ; aimant detecte, ni trop loin ni trop pres ; valeur stable au repos.
- Chaque carte Makerbase : repond avec le bon ID ; pas d'erreur ; calibree ; tension presente.
- Bus CAN : compteur d'erreurs, bus actif.
- Chaque ST3215 : repond avec le bon ID ; tension, temperature, charge.
- Coherence encodeur / moteur, reduction comprise.
- Le bras refuse de bouger si un element critique est en erreur (forcage possible pour tester un axe seul).

## 9. Journal et jumeau numerique

- Le firmware envoie une ligne structuree par cycle : heure, puis par axe l'angle demande, l'angle lu, la charge, l'etat ; plus les evenements.
- Un script sur le PC enregistre ces lignes dans `6dof arm\logs`, que Claude lit directement.
- A partir du journal : dessin du bras dans la pose mesuree, comparaison pose demandee / pose reelle, courbes par axe, verification des trajectoires.
- Etape suivante, plus tard : un petit serveur local relie au port serie pour que Claude envoie des commandes en direct. Garde-fous : vitesses et courants plafonnes dans le firmware, limites verifiees par l'ESP32, arret d'urgence a portee, Jibs present.

## 10. PCB (carte porteuse)

- Modules enfiches, tout en traversant, borniers a vis verts, max 100 x 100 mm, 4 trous M3.
- Fabrication : ACI de l'EPFL (7 jours ouvres, a verifier pour un projet etudiant) ou PCBWay.
- Premier brouillon PCBEditor inutilisable (multiplexeur et module CAN absents). A refaire.
- Il manque : photos de dessus du multiplexeur, du module CAN et du buck ; ecartement des rangees de l'ESP32 ; pas des borniers verts.

## 11. En attente

- OUVERT (2026-11-17) : rapprocher les aimants des trois AS5600 (J1, J2, J3), tous signales "trop loin" avec le gain au maximum (section 17). Jibs le fera quand il aura reimprime et modifie les pieces ; a reverifier avec `bringup/03_encodeurs` ensuite. En attendant, les encodeurs restent utilisables pour les essais.
- Trancher les deux cales +3 et +5 mm (MK4S, 0.20mm SPEED, spot_petg, 2 perimetres, 10 %).
- Noms des vis des borniers verts des cartes Makerbase.
- Defaut du Hollow_Drive_Plug : 4 trous de vis fermes par une peau de 0,12 mm, correction du CAD a decider.
- Plateau 2 (769 g, 38 h 45) : a scinder ou non.
- Livraison de l'adaptateur (A).
- Feu vert pour ecrire le firmware avec les valeurs par defaut ci-dessus.

## 12. Geometrie du bras (pour la cinematique)

Repere du modele Fusion `arm_final_assembly` : Y vers le haut, cotes en mm.

| Element | Valeur |
|---|---|
| Axe J1 (rotation de la base) | vertical, passe par x = 135.22, z = 76.72 |
| Axe J2 (epaule) | horizontal, parallele a X, a y = 242.68, z = 77.99 |
| Axe J3 (coude) | parallele a J2, a y = 442.68 |
| Axe J5 (poignet) | a y = 679.2 |
| Face de la bride outil | a y = 779.9 |
| L1 (J2 -> J3) | 200.0 |
| L2 (J3 -> J5) | 236.5 |
| L3 (J5 -> bride outil) | 100.7 |
| Course J2 | +/- 100 degres |
| Course J3 | +/- 130 degres |

J4 = rotation de l'avant-bras autour de son axe, J5 = flexion du poignet, J6 = rotation de l'outil.

A CONFIRMER SUR LE BRAS, ne pas supposer :
- la course de J1, J4, J5, J6 ;
- les rapports de reduction complets de J1, J2, J3 (reducteur du moteur x poulies) ;
- le sens positif de chaque axe ;
- la position zero mecanique de chaque articulation.

Indices connus sur les reductions (BOM et modele) : J1 = NEMA17 avec reducteur 10:1 puis courroie GT2 40 dents -> 145 dents ; J2 = NEMA23 avec reducteur 50:1 puis courroie HTD3M 30 dents -> 53 dents ; J3 = NEMA23 avec reducteur 10:1 puis courroie HTD3M (pignon 20 dents, grande poulie a relever).

## 13. Architecture provisoire a deux ESP32

En attendant le "Bus Servo Adapter (A)" :

| Element | Role |
|---|---|
| ESP32 de la carte Waveshare "Servo Driver with ESP32" | recoit des ordres par USB, commande les 3 servos |
| ESP32 principal | recoit des ordres par USB, commande les 3 moteurs en CAN, lit les 3 encodeurs |
| Portable | coordonne les deux par deux ports serie |

- Chaque firmware repond a une commande "qui es-tu" ; le script verifie a qui il parle avant d'envoyer un ordre.
- Meme module "servos" dans les deux architectures ; seules les broches changent.
- Broches serie des servos sur la carte Waveshare : A VERIFIER dans la documentation Waveshare.
- Limite : la synchronisation des 6 axes passe par le PC (quelques ms de decalage variable). Suffisant pour du point a point.
- Cible finale : tout sur l'ESP32 principal.

## 14. Bruit sur les encodeurs

Les AS5600 ne sont pas dans la boucle rapide : chaque carte Makerbase asservit son moteur avec son propre capteur. Les AS5600 donnent la position absolue au demarrage et servent a verifier la coherence.

A coder :
- ignorer toute lecture dont l'etat signale "aimant non detecte" ;
- rejeter les sauts impossibles entre deux lectures ;
- filtrer sur plusieurs lectures ;
- delai maximal sur l'I2C et relance du bus s'il se bloque ;
- comparer en continu avec la position rapportee par le moteur ;
- compteur d'erreurs par encodeur dans le journal.

Premier test a faire : lire les 3 encodeurs plusieurs minutes, moteurs a l'arret puis en mouvement, et compter les lectures rejetees.

## 15. Flash et chaine de test

- Couper le 24 V et le 12 V avant de flasher, quelle que soit la carte (decision de Jibs du 2026-11-18). Seule exception : Jibs demande explicitement, pour ce flash-la, de le faire sous tension ; un accord donne pour un flash ne vaut pas pour le suivant. Flash par USB.
- Pendant la mise au point, alimenter l'ESP32 par l'USB seul (buck debranche de la broche 5 V) pour eviter deux sources de 5 V.
- Hub USB alimente ou isolateur USB entre le PC et le robot, comme protection.
- Au demarrage : moteurs tenus par leurs cartes, aucun ordre envoye ; rien ne bouge avant un autodiagnostic reussi et un ordre explicite (regle de tenue, section 23).

Chaine de test visee (Claude Code sur le PC de Jibs) :
1. compiler (PlatformIO) ;
2. tests sans materiel (cinematique, trajectoires) ;
3. flasher et attendre le redemarrage ;
4. lire l'autodiagnostic, s'arreter en cas d'erreur ;
5. tester chaque axe : petit aller-retour a vitesse reduite ;
6. comparer consigne et mesure des encodeurs ;
7. rapport.

Les etapes 1 a 4 peuvent tourner seules. Les etapes 5 et 6 exigent Jibs present, l'arret d'urgence a portee, et une demande explicite.

Webcam (option) : photos fixes avant, pendant et apres chaque test, horodatees comme le journal. Sert a verifier la pose et le sens de rotation, pas a reagir en temps reel. Extension possible : marqueurs imprimes colles sur les segments pour mesurer la pose par programme.

## 16. Resultats des essais du 2026-11-17 (bus CAN et premiers mouvements)

Programmes : `bringup/01_can_lecture` (lecture seule) et `bringup/02_can_premier_mouvement` (commandes serie `etat` et `bouge <id> [points]`). Compilation et flash depuis le PC Linux avec `uvx platformio run -t upload` (la commande `pio` installee y est cassee).

Materiel utilise :
- ESP32 DevKit, puce USB CH340, port `/dev/ttyUSB0`. Un premier ESP32 a ete ecarte : sa liaison USB decrochait au bout de 5 s.
- Module SN65HVD230 sur GPIO 4 (TX) et GPIO 5 (RX), 500 kbit/s.
- Les trois cartes Makerbase sur le meme bus, moteurs alimentes en 24 V.

Constate sur le bus :

| ID CAN | Carte | Micrologiciel | Calibree | Mode | Courant regle (Ma) |
|---|---|---|---|---|---|
| 1 | MKS SERVO42D | V1.0.9 | oui | SR_vFOC | 1600 mA (valeur d'usine) |
| 2 | MKS SERVO57D | V1.0.9 | oui | SR_vFOC | 3200 mA (valeur d'usine) |
| 3 | MKS SERVO57D | V1.0.9 | oui | SR_vFOC | 3200 mA (valeur d'usine) |

- Correspondance ID 1 = J1, ID 2 = J2, ID 3 = J3 : CONFIRMEE par le test 4 (section 18).
- Bus propre : aucune erreur une fois les ID distincts.
- Piege rencontre : avec plusieurs cartes sur le meme ID (toutes sortent d'usine en ID 1), le bus sature. La reponse d'une carte porte le meme ID que la question, donc chaque carte repond aux reponses des autres, sans fin. Regler les ID un par un au menu avant de relier les cartes.
- La reponse a la lecture de version (40H) fait 7 octets, pas 5 comme note dans `software/research/mks_can.md`.
- La relecture d'un reglage (00H suivi du code) repond avec le code du reglage : `82 05` pour le mode, `83` puis le courant en mA sur 2 octets.

Mouvements (aller-retour d'un tour moteur, deplacement relatif F4H, 30 tr/min, acc 2, moteurs testes un par un) :

| ID | Aller demande | Aller lu (31H) | Retour lu | Remarque |
|---|---|---|---|---|
| 1 | +16384 | +16404 a +16431 | -16395 a -16438 | OK, 4 passages |
| 2 | +16384 | +16386 a +16394 | -16394 a -16396 | OK, 2 passages |
| 3 | +16384 | -16396 a -16400 | +16398 a +16400 | amplitude juste, SIGNE DE LA LECTURE INVERSE, 2 passages |

- La carte signale elle-meme la fin du deplacement (deuxieme reponse F4H, code 2).
- ID 3 : pour un meme ordre positif, l'arbre tourne dans le meme sens que celui de l'ID 2 (vu par Jibs), mais la position lue (31H) evolue en sens oppose. Cause non trouvee ; reglage Dir du menu a comparer entre les cartes 2 et 3.
- Deplacements absolus F5H : testes ensuite, voir section 19. FEH non teste.
- En mode SR_vFOC, les moteurs sont ACTIVES des la mise sous 24 V (arbres verrouilles). C'est l'etat voulu depuis la regle de tenue (section 23) : le firmware ne les desactive pas.
- Sens physique (horaire ou antihoraire) d'un ordre positif : pas encore releve.

Reste a faire cote cartes Makerbase : baisser Ma pour les essais (800 mA sur la 42D, 1200 ou 1600 mA sur les 57D), surtout moteurs montes dans le bras.

## 17. Resultats des essais du 2026-11-17 (encodeurs)

Programme : `bringup/03_encodeurs` (lecture seule, aucun moteur commande, 24 V coupe).

- Multiplexeur TCA9548A : repond a 0x70, alimente par le 3,3 V de l'ESP32.
- Trois AS5600 presents, sur les canaux 5, 6 et 7. Correspondance verifiee en tournant chaque articulation a la main, une a la fois :

| Canal | Articulation | Variation lue pendant l'essai |
|---|---|---|
| 5 | J1 | 142,4 -> 105,6 deg |
| 6 | J2 | 139,2 -> 155,0 deg |
| 7 | J3 | 60,0 -> 41,1 deg |

- Bus I2C a 100 kHz : 0 lecture ratee sur 324, resistances de tirage posees sur les trois canaux.
- Angles stables au repos (0 a 2 points de variation sur 4096).
- AIMANTS TROP LOIN sur les trois : aimant detecte (MD = 1) mais alerte "champ trop faible" (ML = 1) et gain automatique au maximum (128). Utilisable pour les essais ; rapprocher les aimants vers 1,5 mm pour le montage final.
- Pas encore fait : sens de comptage de chaque encodeur par rapport au sens positif de l'axe, zero de chaque axe, lecture pendant que les moteurs tournent (bruit), comparaison avec la position des cartes Makerbase.
- Les servos seront pilotes par un autre ESP32 (architecture provisoire de la section 13).

## 18. Resultats des essais du 2026-11-17 (moteur + encodeur, axes accouples)

Programme : `bringup/04_axe_moteur_encodeur` (commandes serie `etat`, `libre`, `axe <id> [points]`). Tous les moteurs sont accouples aux articulations. Un passage par axe : un tour moteur aller-retour (F4H, 30 tr/min, acc 2), courant laisse aux valeurs d'usine par choix de Jibs (1600 mA sur la 42D, 3200 mA sur les 57D).

| Axe | ID CAN | Canal encodeur | Encodeur a l'aller | Reduction mesuree | Reduction du plan | Sens de l'encodeur pour un ordre positif | Ecart apres retour |
|---|---|---|---|---|---|---|---|
| J1 | 1 | 5 | -110 points (-9,67 deg) | 37,2 | 36,25 (10 x 145/40) | oppose | -3 points (-0,26 deg) |
| J2 | 2 | 6 | +46 points (+4,04 deg) | 89,0 | 88,3 (50 x 53/30) | identique | -1 point (-0,09 deg) |
| J3 | 3 | 7 | -108 points (-9,49 deg) | 37,9 | inconnue (10 x poulie a relever) | oppose | 0 point |

- Chaque moteur fait bien bouger l'encodeur de son articulation : la correspondance ID / axe / canal est confirmee.
- Les reductions mesurees sont a 1 a 3 % pres : un point d'encodeur pese environ 1 % sur un deplacement de 100 points (2 % sur J2), et les aimants sont trop loin. A refaire sur une plus grande course pour une valeur fine. Elles recoupent le plan pour J1 et J2.
- 0 lecture d'encodeur ratee pendant les mouvements (134 lectures).
- Sens physique d'un ordre relatif positif (F4H), observe par Jibs pendant ce test :
  - J1 : sens antihoraire, bras oriente avec le NEMA17 au sud et le bras au nord (point de vue suppose : de dessus, A CONFIRMER) ;
  - J2 : le bras descend ;
  - J3 : le bras descend.

## 19. Resultats des essais du 2026-11-17 (deplacement absolu F5H)

Programme : `bringup/05_deplacement_absolu` (commande `abs <id> [points]` : cible = position lue + 1 tour moteur, puis retour a la position lue ; garde-fou de depassement). Un passage sur J2 et un sur J3, depuis une position lue de 0 (cartes tout juste mises sous tension). J1 non teste en absolu.

| Axe | Cible envoyee (F5H) | Lecture 31H atteinte | Encodeur d'articulation | Conclusion |
|---|---|---|---|---|
| J2 (ID 2) | +16384 | +16393 | +47 points (+4,13 deg) | ordre et lecture sur la meme echelle |
| J3 (ID 3) | +16384 | -16387 | -109 points (-9,58 deg) | ordre et lecture de signes opposes |

- Sur l'ID 3, un ordre absolu positif fait tourner le moteur dans le meme sens physique qu'un ordre relatif positif (encodeur -109 contre -108 en F4H). Les ordres relatifs et absolus sont donc coherents entre eux et avec les autres cartes ; seule la LECTURE de position (31H) de l'ID 3 est de signe oppose.
- Pour le firmware : sur l'ID 3, position reelle dans l'echelle des ordres = - (lecture 31H). A prevoir comme un signe par axe dans la configuration.
- Limite de cet essai : fait uniquement depuis une lecture de 0. Le cas d'un depart loin de zero sur l'ID 3 n'est pas verifie.
- La carte signale la fin du deplacement absolu comme en relatif (deuxieme reponse F5H, code 2).
- Meme essai refait sur 3 tours moteur (J2 puis J3) : J2 +141 points d'encodeur (12,39 deg), J3 -325 points (28,56 deg), retour exact au point de depart. Reductions tirees de cette course plus longue : J2 = 87,2 ; J3 = 37,8 (a refaire aimants rapproches).

## 20. Firmware structure (debut, 2026-11-17)

Projet `firmware/` (PlatformIO, Arduino). Compile ; PAS ENCORE FLASHE NI ESSAYE sur le materiel.

- `include/config.h` : seule source des reglages (broches, bus, table des axes : ID CAN, type de carte, canal d'encodeur, reduction, signe de la lecture moteur, signe de l'encodeur).
- `mks_can` : lectures des cartes Makerbase et activation / liberation. Aucun ordre de mouvement.
- `encodeurs` : AS5600 via le multiplexeur, etat de l'aimant, compteurs d'echecs.
- `autodiag` : une ligne `DIAG;element;OK|AVERT|ERREUR;detail` par element (multiplexeur, encodeurs avec stabilite au repos, cartes, bus CAN). Coherence encodeur / moteur et servos : pas faits.
- `main` : lance l'autodiagnostic au demarrage, puis surveille la presence des cartes toutes les 500 ms. PREMIERE VERSION (abandonnee) : elle liberait les moteurs au demarrage et en continu, ce qui a fait tomber J2 ; remplacee par la regle de tenue, section 23.

## 21. Zero des articulations (2026-11-17)

ATTENTION (ajoute le 2026-11-18) : la methode "a la main, moteurs libres" decrite ici est ABANDONNEE, elle est contraire a la regle de tenue (section 23). Methode en vigueur : moteurs tenus, bras amene droit aux fleches avec `tools/jog.py`, puis touche `z`. Zeros en vigueur : J1 = 1166, J2 = 1486, J3 = 1096 (sections 26 et 29).

Pose de reference : bras tout droit (le 2026-11-17 : mis en place a la main par Jibs, moteurs libres). Dans cette pose tous les angles valent 0.

| Axe | Zero (valeur brute AS5600, 0 a 4095) |
|---|---|
| J1 | 1166 (2026-11-17) ; refait a 338 le 2026-11-18, puis 1166 REMIS avec l'accord de Jibs (section 26). En vigueur : 1166 |
| J2 | 1511 (2026-11-17) ; refait a 1486 le 2026-11-18 |
| J3 | 1116 (2026-11-17) ; refait a 1096 le 2026-11-18 |

Zero refait le 2026-11-18 apres la chute de J2, bras remis droit a la main par Jibs, moteurs liberes puis reverrouilles. Ecart avec la veille : 2,2 deg sur J2 et 1,8 deg sur J3 (precision du placement a la main, ou glissement dans la chute : non tranche). Sur J1 l'ecart est de 72,8 deg : J1 n'avait pas ete ramene a son orientation de reference (NEMA17 au sud, bras au nord) avant la mesure. Tranche le 2026-11-18 : l'ancien zero 1166 a ete remis (section 26).

- Les zeros sont enregistres dans la memoire permanente de l'ESP32 (ils survivent a une coupure et a un flash ; verifie apres un redemarrage). La sauvegarde a jour est le tableau de la section 29.
- Angle d'articulation = signe de l'encodeur x (lecture - zero), ramene entre -180 et +180 deg. Positif = sens d'un ordre moteur positif (J1 antihoraire, J2 et J3 vers le bas).
- Remise a zero, a refaire si une piece a bouge ou apres le rapprochement des aimants : moteurs tenus, amener le bras droit aux fleches (`tools/jog.py`), puis touche `z`, ou commande serie `zero` (tous les axes) ou `zero J2` (un seul). Ne jamais liberer les moteurs pour placer le bras a la main. Le firmware refuse si l'encodeur est illisible ou si l'articulation bouge pendant la mesure, et affiche l'ancienne valeur.
- Remettre une valeur notee sans repositionner le bras : `zero J2 1486` (valeur en vigueur ; 1511 etait celle du 2026-11-17). Voir les valeurs : `zeros`.
- L'autodiagnostic signale en erreur un axe sans zero.
- ATTENTION : ces zeros dependent de la position des aimants. Ils seront faux apres la reimpression des supports d'aimant : refaire `zero`.

## 22. Limites d'angle : apprentissage pas a pas aux fleches (2026-11-18)

ATTENTION (ajoute le 2026-11-18) : cette section decrit la PREMIERE version du pas a pas, celle qui liberait les moteurs et qui a fait tomber J2. Elle est remplacee par la section 23 (regle de tenue : `q` quitte et l'axe reste tenu, les autres axes restent tenus) et la section 24 (pas de 0,2 / 1 / 5 / 15 / 45 deg). Les limites sont apprises (sections 25, 26, 29) et appliquees par `bouge`.

Methode choisie avec Jibs : le moteur tient l'axe, Jibs l'amene en bout de course par petits pas avec les fleches du clavier, puis enregistre la position comme limite.

- Outil PC : `tools/jog.py`, a lancer par Jibs dans un terminal : `uvx --from pyserial python3 tools/jog.py J2`. Fleches haut / bas = un pas, droite / gauche = taille du pas (0,2 / 1 / 5 deg), `m` = limite basse, `M` = limite haute, `0` = retour a 0, `q` = retour a 0 + liberation + fin, toute touche pendant un mouvement = arret.
- Firmware (module `jog`) : commandes `jog <axe>`, `pas <deg>`, `va <deg>`, `limite min|max`, `fin`, `limites`. Un seul axe par seance ; l'axe de la seance garde son moteur active, les autres restent liberes.
- Securites dans le firmware : autodiagnostic sans erreur et zero defini exiges ; pas de 5 deg au maximum ; 60 tr/min moteur, rampe la plus douce ; plafond par axe dans `config.h` (J1 +/-180 decide par Jibs, J2 +/-100, J3 +/-130) ; aucun mouvement au-dela de +/-178 deg (l'encodeur ne distingue pas +180 de -180) ; detection de butee (deplacement mesure inferieur a la moitie du pas demande, ou pas de fin signalee par la carte) qui interdit de continuer dans ce sens.
- Une limite est enregistree 5 deg en retrait de la position montree, en degres par rapport au zero, dans la memoire permanente de l'ESP32. Limites apprises : AUCUNE pour l'instant.
- ETAT : compile et flashe ; les refus sans 24 V sont verifies. AUCUN PAS N'A ENCORE ETE EXECUTE sur le materiel.
- Pas encore fait : utiliser ces limites pour borner les mouvements (elles sont seulement enregistrees) ; collisions entre axes.

## 23. Regle de tenue des moteurs (decidee avec Jibs le 2026-11-18)

Origine : la premiere version du firmware liberait les moteurs au demarrage (ancienne regle "moteurs desactives au demarrage"). L'ouverture du port USB redemarre l'ESP32, donc lancer `tools/jog.py` relachait tous les axes : J2 est tombe. Pour un axe qui porte du poids, "libre" n'est pas l'etat sur.

Regles :
1. Tant que le 24 V est la, chaque moteur est verrouille et tient sa position.
2. Le firmware ne libere jamais un moteur de lui-meme.
3. Rien ne bouge sans ordre : tenu ne veut pas dire en mouvement.
4. En cas de probleme, la reaction est "arreter et tenir", jamais "relacher".

| Situation | Comportement |
|---|---|
| Mise sous 24 V | les cartes verrouillent les moteurs ; le firmware les laisse ainsi |
| Demarrage ou redemarrage de l'ESP32 (ouverture du port USB, reset, plantage) | aucun ordre aux moteurs, ils restent tenus ; autodiagnostic puis attente |
| Attente, aucune seance | les trois axes tenus |
| Seance pas a pas sur un axe | cet axe bouge sur ordre, les deux autres restent tenus |
| Fin de seance (`fin`, touche `q`) | l'axe reste tenu sur place, pas de retour automatique a 0 (choix de Jibs) |
| Programme PC plante, USB debranche | le pas en cours se termine, tout reste tenu |
| Touche pendant un mouvement | arret immediat, axe tenu sur place |
| Butee ou blocage detecte | arret, axe tenu, sens interdit jusqu'a un pas dans l'autre sens |
| Erreur d'autodiagnostic | aucun mouvement accepte, moteurs tenus |
| Carte muette sur le bus | mouvements refuses ; la carte tient seule tant qu'elle est alimentee |
| Mise a zero | moteurs tenus : amener le bras droit aux fleches, puis `zero` |
| Liberation | seulement par `libre <axe>`, un axe a la fois ; confirmation dans `tools/jog.py` (touche `L`) ; `tiens [axe]` reverrouille |
| Coupure du 24 V, arret d'urgence | pas de frein : J2 et J3 retombent, aucun logiciel n'y peut rien |

Decisions de Jibs :
- Flash : la regle "couper le 24 V avant de flasher" est MAINTENUE. Le bras doit donc etre pose ou soutenu avant chaque flash. (Regle complete, section 15 : 24 V ET 12 V, sauf demande explicite de Jibs pour le flash en question.)
- Position de repos avant coupure, et chauffe des moteurs en tenue prolongee : geres par Jibs, rien dans le firmware pour l'instant.

L'autodiagnostic signale maintenant un moteur LIBRE comme avertissement (avant : un moteur active).

## 24. Pas a pas : corrections du 2026-11-18

- Pas maximal porte a 45 deg a la demande de Jibs (tailles dans `tools/jog.py` : 0,2 / 1 / 5 / 15 / 45). Au-dela de 5 deg le moteur tourne a 150 tr/min au lieu de 60. Les pas de 15 et 45 deg n'ont pas encore ete essayes par Claude.
- Fausse alerte "l'axe a force" sur J2 : la carte de J2 n'envoie plus son message de fin de deplacement (deuxieme reponse F4H), alors qu'elle l'envoyait le 2026-11-17. CanRSP est active d'apres Jibs. Cause non trouvee. Jibs a modifie Ma (5200 mA) et Hold Ma (90 %) au menu de cette carte entre-temps.
- Correction : le firmware ne compte plus sur ce message. Il suit chaque pas en lisant la position du moteur toutes les 50 ms : termine quand le moteur est a moins de 200 points de sa cible et a l'arret ; butee s'il n'avance plus pendant 1,5 s avant sa cible. Controle cote articulation conserve pour les pas de plus de 5 deg, avec 2,5 deg de jeu tolere.
- Essai apres correction, J2 : +5, -5, -5, +5, +1, -1 deg, tous acceptes ; mesure a l'articulation 5,01 et 1,05 deg ; moteur 99 a 100 % ; 2,5 s par pas de 5 deg ; retour exact a l'angle de depart.
- Jeu de J2 : environ 2 deg (l'articulation a bouge de 1,9 deg, moteur immobile et tenu).
- Deux flashs faits sous 24 V avec l'accord ponctuel de Jibs : les positions des trois moteurs sont restees identiques, a un point pres, avant et apres. La regle "couper le 24 V avant de flasher" reste la regle.
- Inexplique : pendant une seance de Jibs, le compteur du moteur de J2 a pris l'equivalent de 46 deg d'ecart avec l'encodeur de l'articulation. La transmission suit correctement depuis. Le firmware se repere sur l'encodeur de l'articulation.
- Hold Ma est sans effet en SR_vFOC (manuel Makerbase) ; le courant s'adapte a la charge, Ma n'est qu'un plafond.
- Suite du 2026-11-18 : avec les pas de plus de 5 deg a 150 tr/min, J2 ne tenait plus pendant un pas de 45 deg dans les positions tres chargees et le bras tombait (constate par Jibs ; d'apres lui rien ne saute dans la transmission ; les petits pas a 60 tr/min passaient). Tous les pas sont repasses a 60 tr/min (`JOG_VITESSE_RAPIDE_TR_MIN = 60`), flashe sous 24 V avec l'accord de Jibs, rien n'a bouge. Pas encore reessaye en mouvement.
- Mesure a creuser : la correspondance entre le compteur du moteur de J2 (31H) et l'encodeur de l'articulation s'est decalee deux fois d'environ 46 deg (11,2 tours moteur, soit a peu pres un pas de 45 deg), une fois dans chaque sens ; elle est revenue a sa valeur d'origine a 1 deg pres. Les compteurs de J1 et J3 n'ont pas bouge pendant ce temps. Causes possibles non departagees : glissement entre l'arbre moteur et l'articulation de J2, ou perte du compteur par la carte de J2 (redemarrage de la carte). Essai propose : trait de feutre sur la poulie moteur et sur l'articulation, et journal des redemarrages de carte dans le firmware.

## 25. Limites d'angle apprises par Jibs aux fleches (2026-11-18)

ATTENTION (ajoute le 2026-11-18) : la ligne J1 de ce tableau est exprimee avec le zero provisoire 338, qui n'est plus en vigueur. NE PAS s'en servir comme sauvegarde. Valeurs en vigueur (zero J1 = 1166) : J1 -97,48 / +106,09 ; J2 -94,49 / +94,58 ; J3 -121,56 / +117,87 (sections 26 et 29).

En degres par rapport au zero du moment (J1 = 338, J2 = 1486, J3 = 1096), marge de 5 deg deja retiree. Enregistrees dans la memoire permanente de l'ESP32.

| Axe | Limite basse | Limite haute | Plafond de la config |
|---|---|---|---|
| J1 | -170,25 | +33,32 | +/-180 |
| J2 | -94,49 | +94,58 | +/-100 |
| J3 | -121,56 | +117,87 | +/-130 |

- J2 : les deux limites sont a environ 5,5 deg du plafond de +/-100 ; il est probable que Jibs ait ete arrete par le plafond et non par une butee physique.
- J1 : limites tres dissymetriques parce que le zero de J1 du 2026-11-18 (338) est decale de 72,8 deg par rapport a celui de la veille (1166). Dans le repere de la veille elles vaudraient -97,5 et +106,1, soit a peu pres symetriques. Si l'ancien zero de J1 est remis, ces deux limites doivent etre decalees de +72,77 deg en meme temps. Decision prise le 2026-11-18 : ancien zero remis et limites decalees (section 26).
- Au moment de cette section, ces limites n'etaient pas encore appliquees. Depuis la section 26, la commande `bouge` les applique ; le pas a pas, lui, ne connait toujours que les plafonds de la config (voulu, pour pouvoir reapprendre une limite).

## 26. Mouvement coordonne `bouge` et retour a l'ancien zero de J1 (2026-11-18)

Zero et limites en vigueur (memoire de l'ESP32) :

| Axe | Zero | Limite basse | Limite haute |
|---|---|---|---|
| J1 | 1166 (ancien zero remis, accord de Jibs) | -97,48 | +106,09 |
| J2 | 1486 | -94,49 | +94,58 |
| J3 | 1096 | -121,56 | +117,87 |

Les limites de J1 sont celles apprises par Jibs, decalees de +72,77 deg pour suivre le changement de zero : rien n'a change physiquement. Pour tout remettre : `zero J1 1166`, `zero J2 1486`, `zero J3 1096`, `limites J1 -97.48 106.09`, `limites J2 -94.49 94.58`, `limites J3 -121.56 117.87`.

Commande `bouge <j1> <j2> <j3>` (degres, `=` = axe laisse en place), module `mouvement` :
- refus avant de partir : autodiagnostic en erreur, zero ou limite manquant, cible hors limites apprises, moteur libre, seance pas a pas en cours ;
- les axes partent ensemble, vitesses reglees pour arriver a peu pres en meme temps, le plus rapide a 60 tr/min moteur, rampe acc 2 ;
- arret de tous les axes (qui restent tenus) : articulation a plus de 2 deg hors limites, moteur qui n'avance plus pendant 1,5 s, carte ou encodeur muet, caractere recu sur le port serie ;
- rattrapage du jeu : apres le mouvement, ecart cible / encodeur d'articulation ; au-dela de 0,2 deg, deplacement de correction a 20 tr/min, 2 passes au plus ; au-dela de 5 deg, erreur signalee et non corrigee. Corrige l'arrivee, pas le trajet.

Essais (bras pres de la pose droite, J1 vers 70 deg) :

| Ordre | Resultat | Erreurs finales (deg) | Corrections | Duree |
|---|---|---|---|---|
| `bouge = 150 =` | refuse, hors limites | - | - | - |
| `bouge 200 = =` | refuse, hors limites | - | - | - |
| `bouge = 5 =` | ok | J2 -0,01 | 0 | 2,7 s |
| `bouge = 0 =` | ok | J2 0,00 | 0 | 2,7 s |
| `bouge 75 5 5` | ok | J1 -0,06 ; J2 -0,10 ; J3 +0,08 | 1 | 3,1 s |
| `bouge 70 0 0` | ok | J1 -0,05 ; J2 +0,09 ; J3 -0,09 | 1 | 3,1 s |

Non essaye : grands deplacements, positions tres chargees, arret en cours de mouvement, sortie de limite en mouvement, vraie butee. Les limites apprises ne sont pas encore appliquees au pas a pas (`jog`), qui garde les plafonds de la config.

Serie de validation du 2026-11-18, Jibs present (toutes acceptees, bras revenu a 0 / 0 / 0) :

| Ordre | Erreur finale (deg) | Corrections | Duree |
|---|---|---|---|
| J1 de 70 a 0 | 0,18 | 1 | 9,5 s |
| J3 a 30 | 0,12 | 1 | 5,7 s |
| J3 a 0 | 0,00 | 2 | 5,9 s |
| J2 a 30 | -0,06 | 1 | 9,3 s |
| J2 a 0 | 0,00 | 1 | 9,3 s |
| J2 a 45 et J3 a 45 ensemble | 0,00 et 0,00 | 1 | 13,5 s |
| J2 et J3 a 0 | 0,00 et 0,00 | 2 | 13,9 s |

0 lecture d'encodeur ratee sur 2160. Le compteur du moteur de J2 est reste coherent avec l'articulation sur toute la serie (pas de decalage de 46 deg cette fois).

## 27. Servos ST3215 : premier contact (2026-11-18)

Carte Waveshare "Servo Driver with ESP32" branchee en USB sur le PC Linux, en plus de l'ESP32 principal.

| Carte | Puce USB | Port a utiliser (stable) |
|---|---|---|
| ESP32 principal (CAN + encodeurs) | CH340 | `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` (ttyUSB0 ce jour-la) |
| Waveshare servos | CP2102 | `/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0` (ttyUSB1 ce jour-la) |

- Le programme d'usine de la carte Waveshare a ete sauvegarde avant d'etre remplace : `bringup/06_servos_lecture/sauvegarde_usine_waveshare.bin` (4 Mo, image complete de la memoire ; a remettre avec `esptool write-flash 0 <fichier>`).
- Programme `bringup/06_servos_lecture` : LECTURE SEULE (PING et lectures de registres).
- CONFIRME : liaison des servos sur GPIO 18 (RX) et GPIO 19 (TX) de cette carte, 1 000 000 bauds. Pas d'echo de nos demandes sur le fil.
- Trois servos repondent, ID 4, 5 et 6 (deja attribues), modele 777, mode 0 (position), limites d'angle 0 a 4095 (aucune limite reglee), couple libre, 12,1 a 12,2 V, 32 a 35 C.
- Positions lues ce jour : ID 4 = 3665, ID 5 = 1979, ID 6 = 1221 (0 a 4095 = 0 a 360 deg).
- Confirme par Jibs le 2026-11-18 : 3 servos seulement (le quatrieme, prevu pour une pince, est abandonne pour l'instant), dans l'ordre :

| ID | Axe | Role |
|---|---|---|
| 4 | J4 | rotation du poignet (autour de l'axe de l'avant-bras) |
| 6 | J5 | inclinaison du poignet |
| 5 | J6 | rotation du porte-outil |

- CORRIGE par Jibs le 2026-11-18 apres essai aux fleches : les ID 5 et 6 etaient inverses dans la premiere version de ce tableau. Tout ce qui est ecrit plus bas sur "J5" et "J6" avant cette correction concerne en realite l'autre servo (le premier verrouillage et le premier essai de mouvement dits "J6" ont porte sur le servo 6, donc sur l'inclinaison du poignet).
- Pas encore fait : sens, zeros, limites, tout mouvement.

## 28. Firmware des servos (2026-11-18)

ATTENTION (ajoute le 2026-11-18) : dans cette section, jusqu'au point "Apres correction de l'inversion", les noms "J5" et "J6" sont INVERSES par rapport a la numerotation en vigueur (ce qui est appele "J6" ici est le servo 6, donc J5 actuel, l'inclinaison du poignet). Les zeros provisoires cites (3666, 1980, 1221) ne sont plus en vigueur. Valeurs en vigueur : section 29 (J4 = ID 4, zero 2660 ; J5 = ID 6, zero 1216 ; J6 = ID 5, zero 1116).

Projet `firmware_servos/` (PlatformIO, Arduino), flashe sur la carte Waveshare. Memes commandes que `firmware/` : `qui`, `diag`, `etat`, `tiens [axe]`, `libre <axe>`, `zeros`, `zero [axe [valeur]]`, `limites [axe min max]`, `jog` / `pas` / `va` / `limite min|max` / `fin`, `bouge <j4> <j5> <j6>`.

- Regle de tenue appliquee aux servos (decision de Jibs) : les ST3215 demarrent libres, donc le firmware les verrouille a son demarrage sur la position ou ils se trouvent (consigne = position actuelle, puis couple actif). Essaye sur J6, J4 et J5 : aucun n'a bouge d'un pas. Verifie aussi apres un redemarrage de la carte.
- Flash de cette carte avec le 12 V allume : autorise par Jibs le 2026-11-18 pour ces flashs-la seulement. Ce n'est PAS une autorisation permanente : la regle en vigueur (section 15) est de couper le 24 V et le 12 V, sauf demande explicite de Jibs pour le flash en question.
- Zeros PROVISOIRES poses a la position du moment pour permettre le pas a pas : J4 = 3666, J5 = 1980, J6 = 1221 (positions brutes du servo). Jibs les refera aux fleches (touche `z` de `tools/jog.py`), puis apprendra les limites.
- Angle d'un axe = signe x (position brute - zero) x 360 / 4096. Signes a +1 par defaut, sens physique pas encore releve.
- Un ST3215 en mode position ne franchit pas le passage 4095 -> 0 : le firmware refuse toute consigne hors de 20 a 4075. J4 est monte pres de ce bord (3666) : sa course dans le sens des positions croissantes est limitee a environ 36 deg tant que le servo n'est pas recale (reglage interne du decalage, registre 31, ou remontage d'un cran).
- Mouvements : 400 pas/s (environ 35 deg/s), acceleration 20, pas de 45 deg au maximum, plafonds provisoires de +/-170 deg. Arret (servo fige et tenu) si le servo n'avance plus pendant 1,5 s, s'il sort de ses limites apprises (commande `bouge`), s'il ne repond plus, ou si un caractere arrive sur le port serie.
- Essai de mouvement, J6 seul : +5 / -5 / +1 / -1 deg acceptes ; mesure 4,92 / -4,92 / 0,79 / -0,97 deg ; retour a -0,18 deg du depart. La precision d'arrivee est d'environ 0,2 deg (zone morte du servo).
- `tools/jog.py` choisit la carte d'apres l'axe (J1-J3 : ESP32 principal ; J4-J6 : carte des servos) et a une touche `z` pour poser le zero.
- Pas encore fait : zeros et limites definitifs, sens de chaque axe, essai de J4 et J5 en mouvement, commande `bouge` sur les servos, programme PC commandant les six axes.
- Fausse alerte "l'axe a force" sur J4 (2026-11-18) : a cause des frottements, le servo de J4 s'arrete a 7 a 10 pas (0,6 a 0,9 deg) de sa consigne, avec une charge de 6 a 9 % ; l'ancienne detection (arrivee a moins de 8 pas) concluait a une butee. Correction : un mouvement est fini quand le servo est a l'arret ; si l'ecart depasse 3 pas, la consigne est decalee de l'ecart restant (3 passes au plus) ; butee seulement si le servo s'arrete a plus de 34 pas (3 deg) de sa cible. Essai apres correction sur J4 : pas de +/-5, +/-15, +/-1 et +/-45 deg tous acceptes, mesures a 0,1 deg pres (0,3 deg sur un pas de 1 deg apres inversion).
- Charge lue (registre 60) : 0 a 1000, bit 10 = sens. Corrige dans `sts.cpp`.
- Plafonds de J4 et J6 portes a +/-180 deg a la demande de Jibs (J5 reste a +/-170).
- Commande `centre <axe>` ajoutee (recentrage du servo, ecrit dans sa memoire) : PAS ENCORE ESSAYEE.
- Decisions de Jibs (2026-11-18) : J4, il pose le zero lui-meme ; limites de J4 et J6 = +/-180 deg (enregistrees dans la carte des servos, sans apprentissage) ; J6, zero = position actuelle (1221) faute d'outil pour le reperer ; J5, zero et limites a apprendre aux fleches par Jibs.
- Le recentrage de J4 (`centre J4`) n'a PAS ete fait : l'ordre a ete bloque par le systeme de permissions avant d'etre envoye. Tant qu'un servo n'est pas recentre, sa course reelle est bornee par sa plage (20 a 4075) autour de son zero, quelles que soient les limites enregistrees : avec les zeros du moment, J4 (zero 3665) va de -180 a +36 deg et J6 (zero 1221) de -105 a +180 deg.
- Apres correction de l'inversion (config `firmware_servos/include/config.h` : J5 = servo 6, J6 = servo 5), etat au 2026-11-18 : zero de J4 = 2660 (pose par Jibs) ; zero de J5 = 1216 (PROVISOIRE, position du moment) ; zero de J6 = 1116 (position du moment). Limites : J4 et J6 +/-180, J5 aucune. Avec ces zeros, courses atteignables sans recentrage : J4 -180 a +124 deg, J6 -96 a +180 deg.

## 29. Zeros et limites des six axes (releve du 2026-11-18, apres reglage par Jibs)

| Axe | Carte | Zero | Limite basse | Limite haute | Origine |
|---|---|---|---|---|---|
| J1 | principale | 1166 (AS5600) | -97,48 | +106,09 | apprises aux fleches |
| J2 | principale | 1486 (AS5600) | -94,49 | +94,58 | apprises (probablement bornees par le plafond de 100) |
| J3 | principale | 1096 (AS5600) | -121,56 | +117,87 | apprises aux fleches |
| J4 | servos (ID 4) | 2660 (servo) | -180 | +180 | zero pose par Jibs, limites fixees sans apprentissage |
| J5 | servos (ID 6) | 1216 (servo) | -90,36 | +91,86 | apprises aux fleches |
| J6 | servos (ID 5) | 1116 (servo) | -180 | +180 | zero = position du moment (pas d'outil pour le reperer), limites fixees |

Pour tout remettre sur la carte des servos : `zero J4 2660`, `zero J5 1216`, `zero J6 1116`, `limites J4 -180 180`, `limites J5 -90.36 91.86`, `limites J6 -180 180`. Carte principale : voir section 26.

Sans recentrage des servos, courses reellement atteignables : J4 de -180 a +124 deg, J6 de -96 a +180 deg, J5 entierement dans sa plage.

## 30. Six axes ensemble (2026-11-18)

Outil PC `tools/bras.py` : `etat`, `diag`, `bouge <j1> ... <j6>` (degres, `=` = axe laisse en place). Il envoie `bouge` aux deux cartes l'une derriere l'autre, apres un autodiagnostic sans erreur sur chacune. Si une carte refuse ou s'arrete, l'autre recoit un ordre d'arret ; Ctrl+C arrete les deux. Les axes demarrent ensemble mais n'arrivent pas forcement ensemble : chaque carte regle ses vitesses (servos environ 35 deg/s, moteurs 4 a 10 deg/s). Limite connue : si une carte refuse son ordre, l'autre a deja commence a bouger avant d'etre arretee.

Essais, Jibs present :

| Ordre | Resultat | Plus grande erreur finale | Duree |
|---|---|---|---|
| J5 de -95,6 a 0 (pas a pas) | ok | 0,26 deg | 3,9 s |
| servos : J5 a 120 | refuse, hors limites | - | - |
| servos : J5 a 5 puis 0 | ok | 0,18 deg | 1,3 s |
| servos : J4, J5, J6 a 5 puis 0 | ok | 0,18 deg | 1,9 s |
| six axes a 5 | ok | 0,17 deg | 2,7 s |
| six axes a 0 | ok | 0,18 deg | 2,7 s |
| J1 15, J2 15, J3 20, J4 30, J5 30, J6 30 | ok | 0,21 deg | 5,5 s |
| six axes a 0 | ok | 0,18 deg | 5,5 s |

Non essaye : arret en cours de mouvement depuis `bras.py`, refus d'une seule carte, grandes poses, arrivee simultanee des six axes.

## 31. Suites de poses, duree commune et documentation (2026-11-18)

- Guide d'utilisation complet : `GUIDE_UTILISATION.md` a la racine du projet (mise en route, securite, outils, commandes, valeurs en vigueur, limites connues, developpement).
- Les deux firmwares acceptent `bouge ... t=<secondes>` (duree du trajet, les axes de la carte arrivent ensemble) et `duree ...` (verifie l'ordre sans bouger et renvoie la duree minimale). Calcul d'apres le profil rampe / palier / rampe : rampe de 78,7 tr/min par seconde pour les cartes Makerbase a acc = 2 (formule du manuel), 2000 pas/s2 supposes pour les servos a acc = 20 (A CONFIRMER).
- `tools/bras.py` reecrit : avant chaque mouvement, les deux cartes verifient l'ordre sans bouger, puis recoivent la meme duree ; si l'une refuse, rien ne bouge. Poses nommees dans `poses/poses.json`, sequences dans `sequences/*.seq` (instructions `pose`, `angles`, `attends`, `allure`, `repete` / `fin`), verification complete d'une sequence avant de la jouer, journal dans `logs/`.
- Garde-fou de hauteur dans `tools/bras.py` : refuse une pose ou l'outil pourrait descendre sous 100 mm, en prenant le pire cas (sens de J3 inconnu, outil vers le bas). HYPOTHESE non verifiee : la pose zero est le bras vertical.
- Tests sans materiel : `tools/test_bras.py`, 15 tests, tous passent. Ils ont trouve un defaut avant tout essai (les etapes d'un bloc `repete` partageaient la meme liste d'angles).
- Demonstration `sequences/demo.seq` : 20 mouvements, verifiee hors materiel contre les limites notees et le garde-fou (hauteur mini de l'outil au pire cas : 315 mm).

## 32. Premiere execution de la demonstration (2026-11-18)

- Arrivee simultanee verifiee : sur `bouge 15 15 20 30 30 30` et son retour, les deux cartes terminent a 0,05 et 0,25 s d'ecart (duree commune 4,4 s, imposee par la carte principale ; les servos seuls auraient mis 1,05 s).
- Demonstration : les 14 premiers mouvements passent (reveil, regard des deux cotes, salut du poignet). Arret au 15e, la reverence : `J3 : erreur de -7,12 deg apres le mouvement`, sur un trajet de J3 de -49,9 a +45 deg. Les axes sont restes tenus ; le bras a ensuite ete ramene a zero par `bouge 0 0 0 0 0 0` sans probleme.
- Mesure : le moteur de J3 a bien fait le trajet demande, mais l'encodeur de l'articulation a vu 102 deg au lieu de 95. Points releves (angle d'apres l'encodeur / d'apres le moteur avec une reduction de 37,8) : -49,9 / -46,0 ; 0,2 / 0,2 ; 52,1 / 48,9. Reduction apparente de 34,8 a 35,6 sur ces grands trajets, contre 37,8 mesuree sur 28 deg pres de zero : la relation n'est pas lineaire. Causes probables, non departagees : justesse de l'AS5600 degradee par l'aimant trop loin ou decentre, et reduction reelle de J3 differente de 37,8 (10 x 72 / 20 = 36 est plausible, grande poulie a compter).
- Consequence : tant que ce n'est pas regle, la position reelle de J3 loin de zero est incertaine de plusieurs degres, que l'on se fie au moteur ou a l'encodeur.
- Modification du firmware principal (compilee, PAS ENCORE FLASHEE) : l'ecart corrige a l'arrivee passe de 5 deg fixes a 5 deg + 10 % du trajet ; le compte rendu indique la plus grande correction appliquee.
- A faire : compter les dents de la grande poulie de J3 ; rapprocher les aimants ; puis balayer chaque axe J1 a J3 sur toute sa course en comparant moteur et encodeur, pour corriger les reductions et, si besoin, etablir une table de correction de l'encodeur.

## 33. Suite du 2026-11-18 : demonstration complete, surveillance, cinematique

- Firmware principal flashe sous 24 V avec l'accord de Jibs (positions identiques avant et apres) : ecart corrige a l'arrivee = 5 deg + 10 % du trajet ; surveillance moteur / encodeur au repos.
- Surveillance au repos : reference prise apres chaque commande ; toutes les 500 ms, si une articulation s'ecarte de son moteur de plus de 3,5 deg, evenement `INCOHERENCE`, axe marque dans `etat`, mouvements bloques jusqu'a `diag`. 20 s au repos sans fausse alerte, puis toute la demonstration sans declenchement. NON ESSAYEE sur un vrai decrochage.
- Demonstration `sequences/demo.seq` jouee EN ENTIER : 20 mouvements en 183 s, aucun arret. Plus grandes corrections appliquees a l'arrivee par la carte principale : 7,8 a 8,1 deg, sur les grands trajets de J3 du "serpent" (120 deg). Cela confirme le desaccord moteur / encodeur de la section 32 ; le bras suit l'encodeur.
- Recentrage des servos (`centre J4`) : toujours PAS FAIT. L'ordre a ete bloque deux fois par le systeme de permissions de Claude Code avant d'etre envoye (ecriture permanente dans la memoire du servo, jamais essayee). Jibs peut l'envoyer lui-meme avec `tools/commande.py servos "centre J4"`, bras a la position voulue comme milieu ; le zero de l'axe est ensuite a refaire.
- `tools/commande.py` : envoie une commande brute a une carte.
- `tools/cinematique.py` : cinematique directe et inverse analytique (poignet a axes concourants, jusqu'a 8 solutions), calcul seul. MODELE NON VERIFIE SUR LE BRAS : pose zero verticale, sens des axes et poignet concourant sont des hypotheses. La pose zero du modele place la bride a 779,88 mm, comme le modele 3D (779,9). Tests `tools/test_cinematique.py` : 11 tests, dont l'aller-retour sur 2000 poses aleatoires. Total des tests sans materiel : 26, tous passent.
- Pas fait dans la liste annoncee : reduction de J3 (attend le nombre de dents de la grande poulie) ; sens positif de J4, J5, J6 (a observer par Jibs) ; cause du decrochage de J2 a 150 tr/min et comportement a l'arret d'urgence (essais a risque, a faire avec Jibs) ; limites apprises dans le pas a pas (laisse tel quel : le pas a pas sert a les apprendre) ; mouvement fluide, trajectoire de l'outil, collisions du bras avec lui-meme.
- Reductions (2026-11-18) : le guide de montage (`mechanics/ASSEMBLY_GUIDE.md`) donne J3 = 20 dents -> 72 dents, soit 10 x 3,6 = 36, ce que Jibs confirme de memoire. La configuration du firmware principal passe aux valeurs de conception : J1 = 36,25, J2 = 88,33, J3 = 36 (au lieu des valeurs mesurees a l'encodeur 37,2 / 87,2 / 37,8). Compile, PAS ENCORE FLASHE. Avec 36 sur J3, l'ecart moteur / encodeur releve en section 32 tombe d'environ 7 % a 1 a 3 % sur les grands trajets ; le reste est attribue a la justesse de l'encodeur. Incoherence de documents a noter : le guide de montage donne 42 dents pour la poulie de J2 (reduction 70), alors que la section 12 de ce plan donne 53 dents (88,33) et que la mesure donne 87 a 89 ; la poulie de 42 dents semble etre une ancienne version. TRANCHE le 2026-11-18 : Jibs confirme 53 dents sur le bras (reduction 88,33) ; le guide de montage du Drive etait une copie ancienne, corrige le 2026-11-18.
- Reductions de conception FLASHEES le 2026-11-18 (sous 24 V, accord de Jibs, positions identiques avant et apres). Essai `sequences/essai_court.seq`, 5 mouvements en 52 s, tous acceptes. Plus grande correction a l'arrivee par mouvement : 1,20 / 0,36 / 2,37 / 2,58 / 1,76 deg. Le trajet de J3 de -50 a +45 deg, qui donnait 7,12 deg d'ecart avec la reduction de 37,8, n'en donne plus que 2,37 avec 36. L'ecart restant (2 a 3 % du trajet) est attribue a la justesse des encodeurs. La tolerance de correction de 5 deg + 10 % du trajet reste en place.
