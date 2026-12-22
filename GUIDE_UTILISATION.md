# Bras 6DOF : guide d'utilisation

État au 2026-11-18. Ce guide décrit comment mettre le bras en route, le régler et le faire bouger avec ce qui existe aujourd'hui. L'historique des essais et les mesures sont dans `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md`, sections 16 à 31.

## 1. Vue d'ensemble

| Élément | Rôle | Dossier |
|---|---|---|
| ESP32 de la carte porteuse (puce USB CH340), programme « principal » | moteurs J1, J2, J3 par bus CAN, encodeurs AS5600 des trois articulations | `firmware/src/` |
| Même ESP32, programme « servos » (depuis le 2026-12-12) | servos ST3215 de J4, J5, J6, par l'adaptateur Waveshare « Bus Servo Adapter (A) » (GPIO 17/16) | `firmware/src/servos/` |
| PC Linux | coordonne les deux programmes par le même port USB | `tools/` |
| PC Linux, application web (ajoutée le 2026-11-21) | interface dans le navigateur : articulations, lignes droites, séquences, vue 3D, simulation. Mode d'emploi : `webapp/LISEZ_MOI.md`. Son mode « flux » n'a pas encore été essayé sur le bras | `webapp/` |

| Axe | Mouvement | Actionneur | Mesure de l'angle |
|---|---|---|---|
| J1 | rotation de la base | NEMA17, carte MKS SERVO42D, ID CAN 1 | AS5600, canal 5 |
| J2 | épaule | NEMA23, carte MKS SERVO57D, ID CAN 2 | AS5600, canal 6 |
| J3 | coude | NEMA23, carte MKS SERVO57D, ID CAN 3 | AS5600, canal 7 |
| J4 | rotation du poignet | servo ID 4 | capteur du servo |
| J5 | inclinaison du poignet | servo ID 6 | capteur du servo |
| J6 | rotation du porte-outil | servo ID 5 | capteur du servo |

Les deux programmes ont les mêmes commandes et la même logique ; ce guide les appelle encore « les deux cartes ». Jusqu'au 2026-12-12 c'étaient deux ESP32 (les servos étaient sur la carte Waveshare « Servo Driver with ESP32 », `firmware_servos/`). Aujourd'hui ils tournent dans deux tâches du même ESP32 et partagent son port USB, à 460800 bauds : une commande précédée de `s:` va aux servos, toute autre au principal, et les réponses des servos reviennent précédées de `s:` (`firmware/include/canal.h`). Les outils du PC font ce tri eux-mêmes (`tools/port_bras.py`) : on continue d'écrire `tools/commande.py servos etat`. Les programmes du PC n'ajoutent que la coordination : toutes les sécurités sont dans les firmwares.

## 2. Règles de sécurité

1. **Un moteur alimenté est toujours tenu.** Les firmwares ne libèrent jamais un axe d'eux-mêmes. En cas de problème, ils arrêtent et ils tiennent.
2. **Il n'y a pas de frein.** Couper le 24 V, ou appuyer sur l'arrêt d'urgence, fait retomber J2 et J3. Poser ou soutenir le bras avant de couper.
3. **Rien ne bouge sans ordre**, et aucun ordre de mouvement n'est accepté si l'autodiagnostic a une erreur.
4. **Libérer un axe** demande un ordre explicite, un axe à la fois (`libre <axe>`, ou la touche `L` du pas à pas).
5. **Arrêt d'un mouvement** : n'importe quelle touche dans le pas à pas, `Ctrl+C` dans `tools/bras.py`. Les axes restent tenus sur place.
6. **Flash** : couper le 24 V **et** le 12 V avant de flasher, quelle que soit la carte (décision de Jibs du 2026-11-18), donc poser le bras d'abord. Seule exception : Jibs demande explicitement, pour ce flash-là, de le faire sous tension ; un accord donné pour un flash ne vaut pas pour le suivant. (Les flashs sous tension faits pendant la mise en route l'ont été avec son accord au cas par cas ; rien n'avait bougé.)
7. Présence de Jibs et arrêt d'urgence à portée pour tout mouvement.

## 3. Mise en route

1. Brancher l'ESP32 de la carte porteuse en USB sur le PC (un seul câble depuis le 2026-12-12).
2. Mettre le bras dans une position où il tient seul, puis allumer le 12 V et le 24 V. Les cartes des moteurs verrouillent J1 à J3 ; le firmware des servos verrouille J4 à J6 sur leur position du moment.
3. Vérifier :
   ```
   cd ~/6DOF_ROBOTIC_ARM/6DOF_ROBOTIC_ARM
   uvx --from pyserial python3 tools/bras.py diag
   ```
   Chaque élément doit être `OK` ou `AVERT`. Une ligne `ERREUR` bloque les mouvements de cette carte.

Avertissement connu et sans gravité aujourd'hui : « aimant trop loin » sur les trois encodeurs, à corriger en rapprochant les aimants.

Un seul programme peut utiliser le port série à la fois : fermer `tools/jog.py` avant de lancer `tools/bras.py` ou la webapp, et inversement. Depuis le regroupement, c'est le même port pour les six axes : `tools/jog.py J5` occupe aussi celui de J1 à J3.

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

La webapp écrit ses propres journaux : `webapp_*.log` (événements, échanges série, cadence), `telemetrie_*.csv` (consigne et mesure de chaque axe toutes les 20 ms), `cycles_*.csv` (durée des cycles du PC) et, quand le firmware a `FLUX_DIAGNOSTIC` à `true`, `diag_<carte>_*.csv` (une ligne par cycle de la carte). Ils vont dans `logs/`, ou dans le dossier donné par la variable `BRAS_JOURNAUX` : `BRAS_JOURNAUX=~/bras6dof_journaux python3 webapp/lancer.py --reel` les garde hors du Drive, dont la synchronisation fabrique sinon des copies `.conflict`. Git ignore ces journaux bruts.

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

Depuis le 2026-11-24, le modèle tient compte du décalage latéral de l'avant-bras : son axe est à 12,81 mm du plan de l'axe de J1, le long de l'axe de J2 (mesuré dans le CAD, `webapp/modele/geometrie_cad.json`). Le signe de ce décalage suppose que l'avant du modèle est le +z de Fusion : **à confirmer sur le bras** (`DECALAGE_LATERAL` en tête du fichier). La hauteur de l'épaule est restée à 242,68 mm ; le CAD donne 246,68 mm avec la poulie de J1 rallongée de 4 mm, à reporter une fois cette poulie montée (`HAUTEUR_EPAULE` dans `tools/cinematique.py` et dans `tools/bras.py`).

Le même fichier porte les plafonds physiques des axes (`PLAFONDS_CAD`) : premier contact entre deux pièces dans le CAD, moins 5° (J2 ±95°, J3 ±130°, J5 −94° / +93° ; rien sur J1, J4, J6). Ce ne sont pas des limites de travail : ils ne servent qu'à refuser une limite trop large, la limite utilisée est toujours la plus serrée des deux. Les mêmes plafonds sont écrits dans les deux `config.h` (J2 : 100 → 95 ; J5 : 170 → 93) ; **les cartes ne les appliqueront qu'après un nouveau flash**, pas encore fait.

**Ce modèle n'est pas vérifié sur le bras et ne commande aucun mouvement.** Les longueurs viennent du modèle 3D ; la pose zéro verticale, les sens des axes et le poignet à trois axes concourants sont des hypothèses, écrites en tête du fichier. Les tests prouvent seulement que le calcul est cohérent avec lui-même. Avant de s'en servir pour bouger, il faut comparer quelques poses calculées avec des mesures à la règle sur le bras.

### Balayage des encodeurs : `tools/balayage_encodeurs.py`

À refaire après toute retouche d'un aimant, d'un zéro ou d'une limite de J1 à J3 (ajouté le 2026-11-24).

```
python3 tools/balayage_encodeurs.py --verifie     # ne bouge pas : diagnostic, limites, plan
python3 tools/balayage_encodeurs.py               # J1, J2, J3, environ 30 min
python3 tools/balayage_encodeurs.py J3            # un seul axe
```

Le programme met le bras à zéro, puis fait parcourir à chaque axe toute sa course par petits pas, dans les deux sens, les autres axes à zéro. À chaque pas il note la position du moteur et l'angle de l'encodeur. Il en tire le jeu (écart entre les deux sens), la justesse de l'encodeur (écart avec le moteur le long de la course) et l'écart de réduction, et les compare au balayage précédent. Résultats dans `logs/balayage_encodeurs/AAAA-MM-JJ_HHhMM/` (`rapport.md`, `mesures.csv`).

- **Jusqu'où il va** : la plus serrée entre la limite apprise sur la carte (déjà 5° en retrait de la position montrée) et le plafond du CAD (premier contact dans les maillages moins 5°), moins 0,5°. Le maillage ne peut que resserrer.
- **Vitesse** : pas de 5°, puis de 2° dans les 20 derniers degrés, de plus en plus lents à l'approche d'une limite.
- **Sécurité** : les mouvements passent par la commande `bouge` des cartes, qui refusent toute cible hors limites. Ctrl+C arrête tout, axes tenus. Si un axe est trouvé au-delà de ses limites au départ (bras retombé sur une butée à la coupure), il est d'abord ramené dedans au pas à pas, vers zéro, de 20° au plus.

Mode d'emploi détaillé et lecture des résultats : `.claude/skills/balayage-encodeurs/SKILL.md`.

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

**Zéro de J3 repris le 2026-11-24 au soir** : son aimant a été déplacé (gain 2 → 72) et le zéro refait, 3711 au lieu de 1890 (valeur notée dans `JOURNAL_2026-11-24_25.md`, pas relue sur la carte depuis). Ses limites n'ont pas été revérifiées en bout de course après ce changement, et le balayage des encodeurs du 24 à 1 h 12 date d'avant.

**Réglages en vigueur au 2026-12-13** (firmware principal 1.2, servos 0.6) : jeu de J1 compensé à chaque changement de sens (1,0°) ; servos visant 130 ms devant ; encodeurs en I2C à 400 kHz ; vitesses maximales J1 120, J2 75, J3 150 tr/min au moteur, servos 700 pas/s ; carte de J1 Kd 750 (remis par l'ESP32 à chaque démarrage, `pid J1` pour relire) et gain de suivi de J1 à 3, contre la vibration à 7 Hz ; commandes `reglage` et `pid` pour essayer d'autres valeurs sans flasher (`diag` signale tout écart). **Autres réglages en vigueur au 2026-11-25** : Kp des servos J4 32 (usine), J5 64, J6 96, écrits dans la mémoire des servos (commande `kp`) et absents du dépôt ; retard de lecture des consignes du mode flux 100 ms sur les deux cartes (`FLUX_RETARD_MS`) ; `FLUX_DIAGNOSTIC` à `true` sur les deux cartes, à remettre à `false` quand l'enquête sur J1 est finie ; plafond de courant de J1 1600 mA ; 16 microsteps sur J1 à J3.

**Zéros de J1 à J3 repris le 2026-11-24** : Jibs a mis le bras droit à la main, moteurs relâchés, et cette position a été enregistrée (anciens, du 2026-11-23 : 3557, 54, 1911). Dans cette position les anciens zéros donnaient J1 −0,79°, **J2 −25,40°**, J3 +1,85° : le zéro de J2 était faux de 25°, cause non établie (zéro du 23 pris bras pas droit, ou aimant de J2 qui a tourné sur son arbre depuis). Si l'écart revient, c'est le capuchon d'aimant de J2 qui glisse. Les limites n'ont pas été réapprises : comptées à partir du zéro, celles de J2 se sont donc déplacées de 25° sur le bras, et sont à revérifier en bout de course avant de s'y fier.

Zéros précédents de J1 à J3 : repris le 2026-11-23, après le rapprochement des aimants (anciens : 1166, 1486, 1096). Les limites de J1 à J3 ci-dessous datent d'avant : Jibs a décidé le 2026-11-23 de les garder telles quelles (elles sont comptées à partir du zéro). Elles n'ont pas été revérifiées en bout de course depuis.

| Axe | Zéro | Limite basse | Limite haute | Sens positif |
|---|---|---|---|---|
| J1 | 3046 | -97,48° | +106,09° | antihoraire, bras au nord et NEMA17 au sud |
| J2 | 3477 | -94,49° | +94,58° | le bras descend |
| J3 | 3734 | -121,56° | +117,87° | le bras descend |
| J4 | 2048 | -178° | +178° | suit la vue 3D de la webapp (confirmé par Jibs le 2026-11-25 : firmware +1, modèle −1) |
| J5 | 2048 | -90,36° | +91,86° | à l'envers du modèle : un J5 négatif plie l'outil vers l'avant (relevé le 2026-11-24) |
| J6 | 2048 | -178° | +178° | pas encore relevé |

Pour tout remettre, envoyer sur la carte concernée (`tools/commande.py principal "zero J1 3566"`, `tools/commande.py servos "zero J4 2048"`). **Au premier démarrage du firmware regroupé, les zéros et limites de J4 à J6 sont à remettre ainsi** : ils étaient dans la mémoire de l'ancien ESP32 Waveshare. Ceux de J1 à J3 restent dans l'ESP32 principal.

```
zero J1 3046        limites J1 -97.48 106.09
zero J2 3477        limites J2 -94.49 94.58
zero J3 3734        limites J3 -121.56 117.87
zero J4 2048        limites J4 -178 178
zero J5 2048        limites J5 -90.36 91.86
zero J6 2048        limites J6 -178 178
```

**Zéros de J1 à J3 repris le 2026-12-12**, après que Jibs a déplacé les aimants de J1 et J2 : 24 V coupé, bras mis droit à la main par Jibs. Puis le même soir, bras redressé par Jibs (J3 retouché à la main), J1 et J2 relus à +0,09° et +0,18° (gardés) et zéro de J3 refait : 3754 → 3734 (+1,76°). Anciens : 3566, 3861, 3711 ; dans la première pose ils donnaient J1 +45,70°, J2 −12,22°, J3 −3,78° (normal pour J1 et J2 : un aimant remonté change l'origine de son encodeur). Gains des aimants : J1 18, J2 7, J3 58 (Jibs les garde). Les limites sont gardées telles quelles (décision de Jibs) : elles sont enregistrées en degrés depuis le zéro, et le nouveau zéro est de nouveau le bras droit, donc elles désignent les mêmes butées. Toujours pas revérifiées en bout de course (celles de J2 datent d'un zéro faux de 25°).

**Zéro de J2 repris le 2026-12-15**, après que Jibs a changé l'aimant de J2 (gain 7 → 36) : bras d'épaule remis droit par Jibs, `zero J2` : 3722 → 3477. Dans cette position, l'ancien zéro donnait J2 −21,53°. En le redressant, l'encodeur est passé de −5,9 à −21,5° sans que le moteur tourne d'un pas (INCOHERENT au diagnostic) : la transmission a cédé, probablement le collier de la poulie sur l'arbre (`A_FAIRE.md`, point 1). Limites de J2 gardées en degrés, pas revérifiées en bout de course. Le même jour, J1, J3, J5 et J6 ont été ramenés à 0° par la webapp à 5 % ; J4 lisait 176,4° (brut 4055, puis 4079) poignet droit après une coupure du 12 V : `libre J4` puis `centre J4`, poignet tenu droit par Jibs : décalage interne du servo −1333 → +699, zéro 2048 → 2047 ; limites de J4 remises à −178/+178° (la carte avait ±180°, qui avec le zéro à 2047 franchissait le passage 0/4095). J6 ensuite, outil remis droit par Jibs : `centre J6` deux fois, la première faussée par une rotation d'environ 60° du servo au démarrage (`A_FAIRE.md`, point 1c) ; décalage interne 1695 → −1065 → −354, zéro 2048, limites −178/+178°. Puis les six axes à 0° par la webapp. Ensuite J2 a glissé de nouveau (collier), jusqu'à 46,6°, pendant un mouvement de J2 par la webapp : remis droit à la main par Jibs. **J4 était en fait à un demi-tour de son orientation d'origine** : J5 pliait à l'envers de la vue 3D (un demi-tour de J4 inverse le sens de J5). J4 et J6 relâchés dans la même ouverture du port, J4 retourné à la main par Jibs, `centre J4` et `centre J6` : décalages J4 +699 → −1338 (retour à l'origine), J6 d'abord laissé à −354, puis retourné d'un demi-tour à la main par Jibs (mauvais sens) et recentré : décalage −354 → +1697, soit son décalage d'origine (+1695). Zéros J4 à J6 à 2048. `SIGNES` de `tools/cinematique.py` inchangés.

**2026-12-12, passage à l'ESP32 unique** : zéros 2048 et limites ci-dessus remis sur le nouvel ESP32 ; `bouge 0 0 0` amène le poignet droit (contrôlé à l'œil par Jibs), les décalages internes des servos n'ont pas changé.

Zéros de J4 à J6 repris le 2026-11-23, poignet droit d'après Jibs (anciens : 2660, 1216, 1116) ; limites inchangées, non revérifiées. Zéro de J6 retouché à la main par Jibs le 2026-11-24 : 553 → 577 (2,1°). **Zéros du poignet repris le 2026-11-24**, servos relâchés et poignet remis droit à la main par Jibs : J4 1672 → 631 (l'ancien zéro était faux de 91,5°), J5 361 → 360, J6 inchangé à 577. **Servo de J5 recentré le même jour** (`centre J5`, première utilisation, réussie) : le poignet droit est maintenant au milieu de l'échelle du servo, zéro de J5 = 2048, décalage interne du servo −1602. À vérifier après une coupure du 12 V : si J5 ne lit plus 0° poignet droit, refaire `centre J5`.

**Les trois servos du poignet ont été recentrés le 2026-11-24** (`centre J5`, puis `centre J6` et `centre J4`) : poignet droit, chacun est au milieu de son échelle (zéro 2048) et dispose d'environ 178° de chaque côté. J6 a d'abord été tourné à la main par Jibs d'un quart de tour (lu 270,8°, soit −89,2°) : son zéro est là. Décalages internes des servos : J4 −1338 (depuis le 2026-12-15), J5 −1602, J6 +1697 (+1695 avant le 2026-12-15). Ces zéros ne se remettent pas avec `zero Jx valeur` seul : ils supposent le décalage du servo. Si un servo ne lit plus 0° poignet droit après une coupure du 12 V, refaire `centre` sur cet axe. `LIMITES` dans `tools/cinematique.py` suit : J4 et J6 de −178° à +178°.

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
| `kp` / `kp <axe> <valeur>` | carte des servos seulement : lit le Kp de J4 à J6, ou l'écrit (0 à 254) dans la mémoire du servo et le relit |
| `courant J1 <mA>` | carte principale seulement : plafond de courant de J1, de 800 à 3000 mA. Non sauvegardé : revient à 1600 mA à la coupure du 24 V |
| `microstep <axe> <n>` | carte principale seulement : subdivision de la carte moteur. Fait dériver J1 à J3 de 2 à 3° : bras soutenu. Les vitesses sont calées sur 16 |
| `flux` | mode flux : le PC envoie des consignes en continu (`c <t_ms> <a> <b> <c>`), la carte les suit sans arrêt et corrige en continu ; `stop` en sort. Utilisé par `webapp/`. Protocole : `firmware/include/flux.h`. Ajouté le 2026-11-21, utilisé sur le vrai bras depuis le 2026-11-24 (mesures dans `JOURNAL_2026-11-24_25.md`) |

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
- **Aimants des encodeurs : maintenant trop près (à faire).** Les porte-aimants rallongés ont été montés le 2026-11-23 (+5 mm sur J1, +2 mm sur J2 et J3). Les trois encodeurs répondent sans alerte et sans lecture ratée, mais leur gain automatique est presque au minimum, signe d'un champ trop fort. Le gain va de 0 à 128 ; la datasheet de l'AS5600 demande de régler la distance pour être au milieu, vers 64. Avant le changement il était à 128 avec l'alerte « trop loin ».

  | Axe | Pièce qui porte l'aimant | Gain relevé le 2026-11-23 | À faire |
  |---|---|---|---|
  | J1 (base) | cale d'aimant en variante **+5 mm** (19 mm), imprimée et collée ; ce n'est pas `Base_J1_AS5600_Magnet_Spacer_plus2mm` (correction du 2026-11-24, d'après Cowork) | 5 à 7 | reculer l'aimant de 0,5 à 1 mm |
  | J2 (épaule) | capuchon `Shoulder_J2_Magnet_Cap_plus2mm` | 6 à 7 | reculer l'aimant de 0,5 à 1 mm |
  | J3 (coude) | capuchon `Elbow_J3_Preload_Cap_plus2mm` | 2, au bord de l'alerte « trop près » | reculer l'aimant d'environ 1 mm, en priorité |

  De nouveaux porte-aimants plus courts sont en cours d'impression (noté le 2026-11-24, détail dans `mechanics/REPRINT_LOG.md`) : J1 18,25 mm (−0,75 mm), J2 5,4 mm (−1 mm), J3 13 mm (−1 mm). Sur J2, l'aimant touche presque le capteur avec le capuchon actuel. Après leur montage : relire les gains avec `diag` et refaire les zéros de J1, J2 et J3.

  Les distances sont des estimations (quelques millimètres de plus ont fait passer d'un extrême à l'autre) : retoucher, relire le gain avec `diag`, viser entre 40 et 90. Après toute retouche d'un aimant, refaire le zéro de cet axe. Le gain ne dit rien du centrage ni de l'inclinaison de l'aimant, qui comptent le plus pour la justesse : à contrôler par un balayage moteur contre encodeur. Pas urgent : le bras est utilisable en l'état.
- **Balayage des encodeurs du 2026-11-24** (`tools/balayage_encodeurs.py`, rapports dans `logs/balayage_encodeurs/2026-11-24_01h12` et `_01h24`), fait juste après la reprise des zéros, gains AS5600 de 6, 8 et 2 :

  | Axe | Course balayée | Jeu | Justesse de l'encodeur (droite retirée) | Réduction vue par l'encodeur |
  |---|---|---|---|---|
  | J1 | −97,0° à +105,6° | 1,73° en moyenne (0,97 à 2,10) | 0,71° au pire, 0,31° efficace | 36,22 pour 36,25 |
  | J3 | −121,1° à +117,4° | 0,22° en moyenne (0,03 à 0,48) | 0,91° au pire, 0,40° efficace | 36,06 pour 36 |
  | J2 | −84,5° à +84,6° (10° de retrait) | environ 3°, visible comme une marche quand le bras passe la verticale | environ 0,9° au pire, glissement retiré | non concluant (faussé par la marche du jeu) |

  Les réductions de conception de J1 et J3 sont donc confirmées à mieux que 0,2 %.
- **J2 a glissé sous la charge (2026-11-24, à voir).** Pendant ce balayage, à 55° (bras penché), l'épaule est descendue toute seule de 9,6° en une seconde environ, entre deux pas, sans que le moteur bouge (compteur de la carte inchangé) : le glissement est entre le moteur et l'articulation (courroie qui saute, poulie qui tourne sur son arbre, réducteur). Une seule fois sur tout le balayage. Le firmware n'a rien signalé : sa surveillance au repos n'avait pas eu le temps d'agir. Le script de balayage s'arrête maintenant sur un tel glissement. Tension de la courroie de J2 et poulies contrôlées par Jibs le 2026-11-25 : rien d'anormal, la cause reste à trouver. Décision de Jibs le même jour : on part du principe que J2 ne glisse pas tant que cela ne se reproduit pas, et on ne bloque rien sur ce point.
- **Mode flux après un axe relâché et déplacé à la main (2026-11-24, hypothèse à confirmer).** Après `libre` sur J1 à J3, bras remis droit à la main, `tiens` puis reprise des zéros, le mode flux de la webapp a fait dériver J2 de −12° en six essais, chacun arrêté par les sécurités de la carte (« moteur et encodeur divergent de 12 deg », « écart de 5 deg entre la consigne et l'encodeur »). Entre les essais le moteur tenait parfaitement, et `bouge` avait fonctionné juste avant sur ±84°. Explication la plus probable, non prouvée : le flux est le seul à donner des ordres en position absolue (F5) aux cartes Makerbase ; `bouge` et le pas à pas donnent des ordres relatifs (F4). Après un déplacement à la main moteur désactivé, la référence absolue de la carte ne correspondrait plus au compteur qu'on relit (31H), et le moteur part vers une cible décalée de ce déplacement (25° sur J2). **En attendant : après tout `libre` suivi d'un déplacement à la main, couper et remettre le 24 V (bras soutenu) avant d'utiliser le mode flux.** Correction possible dans le firmware : recaler la carte au moment du `tiens`.
- **Sens de J6 à l'essai (2026-11-24) ; sens de J4 confirmé le 2026-11-25** (le poignet suit la 3D avec le firmware des servos à +1 et `SIGNES[3]` = −1 ; la suite de ce point date d'avant). `SIGNES` dans `tools/cinematique.py` : J5 = −1 (constaté par Jibs), J6 = −1 à l'essai (la tête de l'outil tournait mal pendant les lignes droites), J4 = +1 jamais vérifié. À confirmer en regardant si la tête de l'outil garde son orientation pendant `sequences/carre_3_cotes.seq`.
- **Mouvement saccadé en mode flux (2026-11-24, ouvert).** Constaté par Jibs sur `carre_3_cotes`. D'après la télémétrie : consignes du PC régulières (20 ms, aucun retard), écart de suivi inférieur à 1° sur tous les axes ; les servos J5 et J6 avancent par à-coups (0,2 à 0,4° toutes les 0,1 à 0,4 s) aux faibles vitesses demandées (1 à 5°/s). Pour J1 à J3, les encodeurs sont trop grossiers pour conclure ; piste : `FLUX_ACCELERATION = 0` dans `firmware/include/config.h`. Essai sans flash : rejouer avec l'allure à 100 %. Toute correction de fond demande un flash.
- **Plage des servos.** Un ST3215 couvre un tour mais ne franchit pas son passage de 4095 à 0. La commande `centre <axe>` déplace cette plage pour la centrer sur la position actuelle ; elle écrit dans la mémoire du servo. Essayée pour la première fois le 2026-11-24 sur J5, avec succès (position 361 → 2048, zéro reposé automatiquement, limites gardées) ; par prudence le servo avait été relâché juste avant (`libre J5`), poignet tenu à la main. Refaite le même jour sur J6 et J4, avec succès. On ne sait pas encore si le recentrage survit à une coupure du 12 V.
- **Jeu mécanique.** Il est corrigé à l'arrivée, pas pendant le trajet. J2 a environ 2° de jeu.
- **Jeu en aval des servos.** Rien ne mesure l'articulation elle-même sur J4 à J6.
- **Collisions.** `tools/bras.py` n'a que le garde-fou de hauteur. L'application web détecte en plus, depuis le 2026-11-24, les collisions du bras avec lui-même, la base et la table, à partir des maillages du CAD (`webapp/LISEZ_MOI.md`, section 9). Cette détection ne voit ni les câbles, ni un outil monté, ni les objets autour, et repose sur un modèle non vérifié sur le bras.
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
cd firmware
uvx platformio run                      # compiler
uvx platformio run -t upload --upload-port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
```

Un seul firmware depuis le 2026-12-12 : il contient les deux programmes, et un flash les redémarre tous les deux (skill `flasher-carte`). `firmware_servos/` ne sert plus qu'à l'ancienne carte Waveshare « Servo Driver with ESP32 ». Moniteur série : `uvx platformio device monitor -b 460800`.

Le programme d'usine de la carte Waveshare est sauvegardé dans `bringup/06_servos_lecture/sauvegarde_usine_waveshare.bin`.

### Tests sans matériel

```
python3 -m unittest discover -s tools -p "test_*.py"
```

Pour l'application web : `python3 -m unittest discover -s webapp/tests -t webapp` (35 tests, environ 1 min, voir `webapp/LISEZ_MOI.md`).

Pour `tools/` : quarante-cinq tests (dont le balayage des encodeurs, sur un bras simulé). Ils couvrent l'analyse des séquences, le garde-fou de hauteur, le fichier de poses, la lecture des réponses des cartes, le refus des commandes mal formées, et la cinématique (positions connues, aller-retour directe / inverse sur 2000 poses aléatoires, singularités, points hors d'atteinte).

### Organisation des dossiers

| Dossier | Contenu |
|---|---|
| `firmware/` | firmware de l'ESP32 principal : `mks_can` (cartes Makerbase), `encodeurs`, `zero` (zéros et limites), `autodiag`, `jog` (pas à pas), `mouvement` (commande `bouge`), `flux` (consignes continues), `main` (commandes série) |
| `firmware_servos/` | firmware de la carte des servos : `sts` (protocole des servos), `memoire` (zéros et limites), `mouvement` (pas à pas et `bouge`), `flux` (consignes continues), `main` |
| `tools/` | `bras.py` (six axes, poses, séquences), `jog.py` (pas à pas aux flèches), `commande.py` (commande brute), `cinematique.py` (calcul seul), `balayage_encodeurs.py` (moteur contre encodeur), et leurs tests `test_*.py` |
| `webapp/` | application web : `serveur/` (Python), `interface/` (navigateur), `modele/` (apparence 3D), `tests/` |
| `poses/`, `sequences/` | poses enregistrées et séquences |
| `logs/` | journaux de `bras.py` |
| `bringup/` | les programmes d'essai du 2026-11-17, un par étape de la mise en route |
| `LLM_HANDOFF_firmware/` | plan, règles du projet et journal détaillé des essais |
