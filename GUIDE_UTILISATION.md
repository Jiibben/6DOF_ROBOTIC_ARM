# Bras 6DOF : guide d'utilisation

État au 2026-11-18. Ce guide décrit comment mettre le bras en route, le régler et le faire bouger avec ce qui existe aujourd'hui. L'historique des essais et les mesures sont dans `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md`, sections 16 à 31.

## 1. Vue d'ensemble

| Élément | Rôle | Dossier |
|---|---|---|
| ESP32 principal (puce USB CH340) | moteurs J1, J2, J3 par bus CAN, encodeurs AS5600 des trois articulations | `firmware/` |
| Carte Waveshare « Servo Driver with ESP32 » (puce USB CP2102) | servos ST3215 de J4, J5, J6 | `firmware_servos/` |
| PC Linux | coordonne les deux cartes par USB | `tools/` |

| Axe | Mouvement | Actionneur | Mesure de l'angle |
|---|---|---|---|
| J1 | rotation de la base | NEMA17, carte MKS SERVO42D, ID CAN 1 | AS5600, canal 5 |
| J2 | épaule | NEMA23, carte MKS SERVO57D, ID CAN 2 | AS5600, canal 6 |
| J3 | coude | NEMA23, carte MKS SERVO57D, ID CAN 3 | AS5600, canal 7 |
| J4 | rotation du poignet | servo ID 4 | capteur du servo |
| J5 | inclinaison du poignet | servo ID 6 | capteur du servo |
| J6 | rotation du porte-outil | servo ID 5 | capteur du servo |

Les deux cartes ont les mêmes commandes et la même logique. Les programmes du PC n'ajoutent que la coordination : toutes les sécurités sont dans les firmwares.

## 2. Règles de sécurité

1. **Un moteur alimenté est toujours tenu.** Les firmwares ne libèrent jamais un axe d'eux-mêmes. En cas de problème, ils arrêtent et ils tiennent.
2. **Il n'y a pas de frein.** Couper le 24 V, ou appuyer sur l'arrêt d'urgence, fait retomber J2 et J3. Poser ou soutenir le bras avant de couper.
3. **Rien ne bouge sans ordre**, et aucun ordre de mouvement n'est accepté si l'autodiagnostic a une erreur.
4. **Libérer un axe** demande un ordre explicite, un axe à la fois (`libre <axe>`, ou la touche `L` du pas à pas).
5. **Arrêt d'un mouvement** : n'importe quelle touche dans le pas à pas, `Ctrl+C` dans `tools/bras.py`. Les axes restent tenus sur place.
6. **Flash** : couper le 24 V **et** le 12 V avant de flasher, quelle que soit la carte (décision de Jibs du 2026-11-18), donc poser le bras d'abord. Seule exception : Jibs demande explicitement, pour ce flash-là, de le faire sous tension ; un accord donné pour un flash ne vaut pas pour le suivant. (Les flashs sous tension faits pendant la mise en route l'ont été avec son accord au cas par cas ; rien n'avait bougé.)
7. Présence de Jibs et arrêt d'urgence à portée pour tout mouvement.

## 3. Mise en route

1. Brancher les deux cartes en USB sur le PC.
2. Mettre le bras dans une position où il tient seul, puis allumer le 12 V et le 24 V. Les cartes des moteurs verrouillent J1 à J3 ; le firmware des servos verrouille J4 à J6 sur leur position du moment.
3. Vérifier :
   ```
   cd ~/6DOF_ROBOTIC_ARM/6DOF_ROBOTIC_ARM
   uvx --from pyserial python3 tools/bras.py diag
   ```
   Chaque élément doit être `OK` ou `AVERT`. Une ligne `ERREUR` bloque les mouvements de cette carte.

Avertissement connu et sans gravité aujourd'hui : « aimant trop loin » sur les trois encodeurs, à corriger en rapprochant les aimants.

Un seul programme peut utiliser le port série d'une carte à la fois : fermer `tools/jog.py` avant de lancer `tools/bras.py`, et inversement.

## 4. Commander les six axes : `tools/bras.py`

```
uvx --from pyserial python3 tools/bras.py <commande>
```

| Commande | Effet |
|---|---|
| `etat` | angle et état de chaque axe |
| `diag` | autodiagnostic des deux cartes |
| `bouge J1 J2 J3 J4 J5 J6` | va à ces six angles, en degrés ; `=` laisse un axe en place |
| `bouge ... t=8` | idem, en imposant une durée de 8 secondes |
| `pose liste` | poses enregistrées |
| `pose enregistre NOM` | enregistre la pose actuelle du bras sous ce nom |
| `pose va NOM` | va à une pose enregistrée (accepte aussi `t=`) |
| `pose supprime NOM` | supprime une pose |
| `joue FICHIER` | joue une séquence |
| `joue FICHIER --verifie` | vérifie la séquence sans rien bouger |

Exemples :

```
uvx --from pyserial python3 tools/bras.py bouge 15 15 20 30 30 30
uvx --from pyserial python3 tools/bras.py bouge = = = 0 45 0
uvx --from pyserial python3 tools/bras.py pose enregistre prise_haute
uvx --from pyserial python3 tools/bras.py joue sequences/demo.seq
```

### Ce qui se passe à chaque mouvement

1. Autodiagnostic des deux cartes : une erreur, et aucun ordre n'est envoyé.
2. Garde-fou de hauteur (voir plus bas).
3. Chaque carte vérifie l'ordre **sans bouger** et annonce sa durée minimale. Si l'une refuse (cible hors limites, axe libre, zéro manquant), rien ne bouge.
4. Les deux cartes reçoivent la même durée : les six axes partent et arrivent ensemble.
5. Si une carte s'arrête en route, l'autre reçoit aussitôt un ordre d'arrêt.

La durée est celle de l'axe le plus lent. Si la durée demandée avec `t=` est trop courte, le mouvement prend sa durée minimale.

### Garde-fou de hauteur

Avant chaque pose, le programme calcule la hauteur la plus basse que l'outil pourrait atteindre et refuse en dessous de 100 mm au-dessus du dessous de la base. C'est une borne prudente, pas la vraie position de l'outil : faute de cinématique vérifiée, il prend le sens de J3 le plus défavorable et suppose l'outil pointé droit vers le bas. Il suppose aussi que la pose zéro est le bras vertical.

Il ne protège ni des collisions du bras avec sa propre base, ni des objets posés autour.

### Poses

Les poses sont dans `poses/poses.json`, six angles par pose, dans l'ordre J1 à J6. Le fichier peut être modifié à la main.

Pour apprendre une pose : amener le bras où il faut avec le pas à pas (section 5) ou avec `bouge`, puis `pose enregistre NOM`.

### Séquences

Une séquence est un fichier texte, une instruction par ligne. `#` commence un commentaire.

| Instruction | Effet |
|---|---|
| `pose NOM` | va à une pose enregistrée ; `t=S` optionnel |
| `angles J1 J2 J3 J4 J5 J6` | va à ces angles ; `=` laisse un axe en place ; `t=S` optionnel |
| `attends S` | pause de S secondes, bras tenu |
| `allure F` | multiplie les durées minimales : 1 = le plus vite, 2 = deux fois plus lent |
| `repete N` … `fin` | répète N fois le bloc ; les blocs peuvent s'imbriquer |

Exemple :

```
allure 1.5
pose droit
repete 3
  angles = = = = 25 45
  angles = = = = -25 -45
fin
attends 1
pose droit
```

Avant de jouer, toute la séquence est vérifiée sans bouger : syntaxe, poses connues, garde-fou de hauteur sur chaque étape, et limites d'angle auprès des deux cartes. Une erreur indique le numéro de ligne. Le bras s'arrête à chaque pose ; il ne passe pas encore par les points sans s'arrêter.

`sequences/demo.seq` est une démonstration d'environ trois minutes.

### Journal

Chaque ordre envoyé et chaque réponse reçue sont notés avec l'heure dans `logs/bras_AAAA-MM-JJ.log`.

### Envoyer une commande brute : `tools/commande.py`

```
uvx --from pyserial python3 tools/commande.py principal etat
uvx --from pyserial python3 tools/commande.py servos "centre J4"
```

Il envoie une commande de la section 7 à une carte et affiche la réponse, sans rien vérifier lui-même. Une commande de mouvement s'exécute vraiment.

### Cinématique : `tools/cinematique.py`

```
python3 tools/cinematique.py directe 0 35 45 0 40 0
python3 tools/cinematique.py inverse 300 0 200
python3 tools/cinematique.py inverse 300 0 200 1 0 0
```

`directe` donne la position de la bride de l'outil, en millimètres, pour six angles. `inverse` donne tous les jeux d'angles qui amènent la bride au point demandé, l'outil pointant dans la direction donnée (vers le bas par défaut), en indiquant ceux qui respectent les limites.

**Ce modèle n'est pas vérifié sur le bras et ne commande aucun mouvement.** Les longueurs viennent du modèle 3D ; la pose zéro verticale, les sens des axes et le poignet à trois axes concourants sont des hypothèses, écrites en tête du fichier. Les tests prouvent seulement que le calcul est cohérent avec lui-même. Avant de s'en servir pour bouger, il faut comparer quelques poses calculées avec des mesures à la règle sur le bras.

## 5. Régler un axe : `tools/jog.py`

Le pas à pas fait bouger un seul axe avec les flèches du clavier. Il sert à poser le zéro et à apprendre les limites. Il se lance dans un vrai terminal :

```
uvx --from pyserial python3 tools/jog.py J2
```

Le programme choisit la bonne carte d'après l'axe.

| Touche | Effet |
|---|---|
| Flèche haut / bas | un pas dans le sens positif / négatif |
| Flèche droite / gauche | taille du pas : 0,2°, 1°, 5°, 15°, 45° |
| `z` | la position actuelle devient le zéro de l'axe |
| `m` / `M` | la position actuelle devient la limite basse / haute |
| `0` | retour à 0° |
| `q` | quitter ; l'axe reste tenu sur place |
| `L` | libérer l'axe, après confirmation |
| une touche pendant un mouvement | arrêt immédiat |

### Poser le zéro

Le zéro est la position où l'angle de l'axe vaut 0°. La pose de référence est le bras tout droit.

- Amener l'axe à sa position de référence aux flèches, puis `z`.
- Faire le zéro **avant** les limites : les limites sont comptées à partir du zéro.
- Le zéro d'un axe J1 à J3 dépend de la position de l'aimant de son encodeur : il est à refaire après tout démontage de l'aimant.

### Apprendre les limites

Aller en bout de course au petit pas, puis `m` d'un côté et `M` de l'autre. La limite est enregistrée 5° en retrait de la position montrée.

Le pas à pas ne connaît que les plafonds de la configuration, pas les limites apprises : c'est lui qui sert à les définir. La commande `bouge`, elle, refuse tout ce qui sort des limites apprises.

### Si le pas à pas refuse

| Message | Signification |
|---|---|
| « BUTEE ou blocage, sens interdit » | le moteur ou le servo n'a pas atteint sa cible. Repartir dans l'autre sens lève l'interdiction. |
| « l'axe a forcé dans ce sens » | suite du message précédent : ce sens reste interdit tant qu'un pas inverse n'a pas réussi |
| « au-delà du plafond » | plafond de la configuration atteint (`config.h`) |
| « au-delà de la plage du servo » | un servo ne franchit pas son passage de 4095 à 0 ; voir section 8 |
| « autodiagnostic en erreur » | envoyer `diag` pour voir quel élément est en défaut |

## 6. Valeurs en vigueur

Enregistrées dans la mémoire permanente de chaque carte ; elles survivent à une coupure et à un flash. Ce tableau sert de sauvegarde.

| Axe | Zéro | Limite basse | Limite haute | Sens positif |
|---|---|---|---|---|
| J1 | 1166 | -97,48° | +106,09° | antihoraire, bras au nord et NEMA17 au sud |
| J2 | 1486 | -94,49° | +94,58° | le bras descend |
| J3 | 1096 | -121,56° | +117,87° | le bras descend |
| J4 | 2660 | -180° | +180° | pas encore relevé |
| J5 | 1216 | -90,36° | +91,86° | pas encore relevé |
| J6 | 1116 | -180° | +180° | pas encore relevé |

Pour tout remettre, envoyer sur la carte concernée :

```
zero J1 1166        limites J1 -97.48 106.09
zero J2 1486        limites J2 -94.49 94.58
zero J3 1096        limites J3 -121.56 117.87
zero J4 2660        limites J4 -180 180
zero J5 1216        limites J5 -90.36 91.86
zero J6 1116        limites J6 -180 180
```

Sans recentrage des servos (section 8), J4 ne va en réalité que de -180° à +124°, et J6 de -96° à +180°.

## 7. Commandes des firmwares

Les deux cartes se pilotent par le port série, à 115200 bauds, une commande par ligne. C'est ce que font les outils du PC ; on peut aussi les taper à la main dans un terminal série.

| Commande | Effet |
|---|---|
| `qui` | identité du firmware |
| `diag` | autodiagnostic |
| `etat` | une ligne par axe : position, tenu ou libre, angle |
| `tiens [axe]` | verrouille un axe, ou tous |
| `libre <axe>` | libère un axe |
| `zeros` | zéros enregistrés |
| `zero [axe [valeur]]` | pose le zéro sur la position actuelle (tous les axes, ou un seul), ou remet une valeur notée |
| `limites` | limites enregistrées |
| `limites <axe> <min> <max>` | remet des limites notées |
| `jog <axe>` | début d'une séance de pas à pas |
| `pas <deg>` | un pas, 45° au maximum |
| `va <deg>` | va à cet angle, dans les plafonds |
| `limite min` / `limite max` | la position actuelle devient une limite |
| `fin` | fin de séance, l'axe reste tenu |
| `bouge <a> <b> <c> [t=S]` | mouvement des trois axes de la carte ; `=` pour un axe inchangé |
| `duree <a> <b> <c>` | ne bouge pas : vérifie l'ordre et donne sa durée minimale |
| `centre <axe>` | carte des servos seulement : recentre un servo (section 8) |

Réponses : `DIAG;élément;OK|AVERT|ERREUR;détail`, `ETAT;axe;…`, et pour tout mouvement une ligne finale `REP;ok;…` ou `REP;refus;…` qui donne les angles et la raison.

### Ce que vérifie un mouvement `bouge`

- Avant de partir : autodiagnostic sans erreur, zéro et limites définis, cible dans les limites, axe tenu.
- Pendant : arrêt de tous les axes de la carte si une articulation dépasse une limite de plus de 2°, si un moteur ou un servo n'avance plus, si une carte ou un capteur ne répond plus, ou si un caractère arrive sur le port série.
- À l'arrivée : correction de l'écart. Sur J1 à J3, d'après l'encodeur de l'articulation, ce qui rattrape le jeu mécanique ; l'écart corrigé va jusqu'à 5° plus 10 % du trajet, et le compte rendu donne la plus grande correction appliquée. Sur J4 à J6, d'après le capteur du servo, ce qui rattrape les frottements.

### Surveillance moteur / encodeur au repos (J1 à J3)

Après chaque commande, le firmware principal note la position de chaque moteur et l'angle de son articulation. Tant qu'aucune commande n'arrive, il vérifie toutes les demi-secondes que les deux évoluent ensemble. Si une articulation s'écarte de son moteur de plus de 3,5°, il affiche `EVT;Jx;INCOHERENCE…`, marque l'axe `INCOHERENT` dans `etat` et refuse tout mouvement jusqu'au prochain `diag`. C'est le signe d'une transmission qui glisse, d'une carte qui a perdu son compteur ou d'un encodeur défaillant.

Cette surveillance ne couvre pas la durée d'un mouvement, et elle ne dit pas lequel des deux capteurs a raison.

### Réglages

Tous les réglages d'une carte sont dans son fichier `include/config.h` : broches, table des axes (identifiants, réductions, signes, plafonds), vitesses, tolérances. Chaque valeur y est commentée avec son origine.

Vitesses actuelles : 60 tr/min à l'arbre moteur pour J1 à J3, soit environ 10°/s sur J1 et J3 et 4°/s sur J2 ; environ 35°/s pour les servos.

## 8. Limites connues et points ouverts

- **Vitesse de J2.** À 150 tr/min, J2 ne tenait plus pendant un grand mouvement dans les positions très chargées, et le bras tombait. Cause non établie. Tout est plafonné à 60 tr/min, vitesse à laquelle il tient.
- **Aimants des encodeurs trop loin** sur J1, J2 et J3. Les lectures sont stables mais la justesse est dégradée. À rapprocher vers 1,5 mm, puis refaire les zéros.
- **Plage des servos.** Un ST3215 couvre un tour mais ne franchit pas son passage de 4095 à 0. La commande `centre <axe>` déplace cette plage pour la centrer sur la position actuelle ; elle écrit dans la mémoire du servo et **n'a jamais été essayée**. Après un recentrage, le zéro de l'axe est à refaire.
- **Jeu mécanique.** Il est corrigé à l'arrivée, pas pendant le trajet. J2 a environ 2° de jeu.
- **Jeu en aval des servos.** Rien ne mesure l'articulation elle-même sur J4 à J6.
- **Collisions.** Seul le garde-fou de hauteur existe. Pas de détection de collision du bras avec lui-même.
- **Trajectoires.** Le bras va de pose en pose en s'arrêtant à chacune. Le mouvement fluide et la trajectoire de l'outil en ligne droite ne sont pas faits. La cinématique existe (`tools/cinematique.py`) mais n'est pas vérifiée sur le bras et ne commande rien.
- **Moteur et encodeur en léger désaccord sur les grands trajets.** Avec les réductions de conception (J1 36,25, J2 88,33, J3 36), il reste 2 à 3 % d'écart entre le moteur et l'encodeur d'articulation sur un grand trajet (2,4° sur 95° de J3), attribué à la justesse des AS5600 tant que leurs aimants sont trop loin. Le firmware suit l'encodeur et corrige à l'arrivée. Avec l'ancienne réduction de J3 (37,8, mesurée à l'encodeur), l'écart atteignait 7 à 8°.
- **Carte de J2.** Elle n'envoie plus son message de fin de déplacement ; le firmware ne s'en sert plus. Son plafond de courant a été monté à 5200 mA au menu, le maximum de la carte.
- **Cohérence moteur / encodeur.** Elle est surveillée au repos, pas pendant les mouvements. Le compteur du moteur de J2 s'est décalé deux fois de 46° par rapport à l'articulation le 2026-11-18, sans explication ; la surveillance le signalerait désormais.
- **Pas à pas et limites apprises.** Le pas à pas ne respecte que les plafonds de la configuration, puisqu'il sert à apprendre les limites.
- **Arrêt d'urgence.** Le comportement des firmwares à la coupure puis au retour du 24 V ou du 12 V n'a pas été essayé volontairement.
- **Sens positif de J4, J5, J6** : pas encore relevé.

## 9. Développement

### Compiler et flasher

```
cd firmware            # ou firmware_servos
uvx platformio run                      # compiler
uvx platformio run -t upload            # flasher
```

Le port de la carte des servos est fixé dans son `platformio.ini`. Pour l'ESP32 principal, ajouter `--upload-port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`. Utiliser ces noms fixes plutôt que `ttyUSB0` et `ttyUSB1`, qui peuvent s'inverser.

Le programme d'usine de la carte Waveshare est sauvegardé dans `bringup/06_servos_lecture/sauvegarde_usine_waveshare.bin`.

### Tests sans matériel

```
python3 -m unittest discover -s tools -p "test_*.py"
```

Vingt-six tests. Ils couvrent l'analyse des séquences, le garde-fou de hauteur, le fichier de poses, la lecture des réponses des cartes, le refus des commandes mal formées, et la cinématique (positions connues, aller-retour directe / inverse sur 2000 poses aléatoires, singularités, points hors d'atteinte).

### Organisation des dossiers

| Dossier | Contenu |
|---|---|
| `firmware/` | firmware de l'ESP32 principal : `mks_can` (cartes Makerbase), `encodeurs`, `zero` (zéros et limites), `autodiag`, `jog` (pas à pas), `mouvement` (commande `bouge`), `main` (commandes série) |
| `firmware_servos/` | firmware de la carte des servos : `sts` (protocole des servos), `memoire` (zéros et limites), `mouvement` (pas à pas et `bouge`), `main` |
| `tools/` | `bras.py` (six axes, poses, séquences), `jog.py` (pas à pas aux flèches), `commande.py` (commande brute), `cinematique.py` (calcul seul), `test_bras.py`, `test_cinematique.py` |
| `poses/`, `sequences/` | poses enregistrées et séquences |
| `logs/` | journaux de `bras.py` |
| `bringup/` | les programmes d'essai du 2026-11-17, un par étape de la mise en route |
| `LLM_HANDOFF_firmware/` | plan, règles du projet et journal détaillé des essais |
