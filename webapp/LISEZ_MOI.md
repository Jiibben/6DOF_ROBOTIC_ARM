# Application web du bras 6DOF

État au 2026-11-24 (vrais maillages du bras, détection de collision, décalage latéral de l'avant-bras : sections 4 et 9). Interface dans le navigateur pour commander chaque articulation, déplacer l'outil en ligne droite et jouer des séquences, avec une vue 3D du bras. Elle tourne en simulation sans aucun matériel, et sur le vrai bras une fois les deux firmwares mis à jour.

**Ce qui est vérifié et ce qui ne l'est pas**

| Élément | État |
|---|---|
| Simulation, planification, interface | essayées : 41 tests automatiques, plus des essais dans un navigateur sans écran (rendu logiciel) |
| Maillages du bras et détection de collision (2026-11-24) | essayés en simulation seulement ; fidèles au CAD, **pas comparés au vrai bras** |
| Firmwares `firmware/` et `firmware_servos/` avec le mode « flux » | compilent sans avertissement ; flashés et utilisés sur le vrai bras depuis le 2026-11-24 (`JOURNAL_2026-11-24_25.md`) |
| Liaison série avec de vraies cartes | utilisée avec les vraies cartes depuis le 2026-11-24 ; les tests la couvrent contre le faux bras, à travers un pseudo-terminal |
| Modèle cinématique (`tools/cinematique.py`) | toujours **non vérifié sur le bras** : sens de J4 à J6 inconnus, zéros de J5 et J6 provisoires |

Tant que le modèle n'est pas vérifié, le jog articulaire et les séquences d'angles se comportent comme prévu sur le vrai bras, mais les lignes droites, la position de l'outil affichée et le garde-fou de hauteur reposent sur des hypothèses.

## 1. Lancer

```
python3 webapp/lancer.py          # démarre en simulation
```

Puis ouvrir http://127.0.0.1:8770. Si le port est pris : `--port 8771`.

Il faut Python avec `fastapi`, `uvicorn`, `numpy`, `scipy` pour la détection de collision (sans lui elle est inactive), et `pyserial` pour le vrai bras. L'interface est déjà construite dans `webapp/interface/dist/`. Node n'est nécessaire que pour la modifier (section 7).

## 2. Utiliser

1. **Connexion.** En simulation elle est faite au lancement. Sinon : bouton « Simulation » ou « Bras réel ».
2. **Activer.** Le serveur demande aux cartes d'entrer en mode flux et leur envoie une consigne toutes les 20 ms. Rien ne bouge tant qu'aucun ordre n'est donné.
3. **Commander**, par les trois onglets :
   - *Articulations* : un curseur par axe (le bras rejoint la valeur) et des boutons − / + à maintenir. Le rond bleu est la cible, le trait orange la position mesurée.
   - *Outil* : position de l'outil, jog cartésien à maintenir (repère du monde ou de l'outil), « aller à un point » en ligne droite ou en articulaire, avec aperçu, et trois figures en lignes droites enchaînées.
   - *Séquences* : poses enregistrées (`poses/poses.json`, le même fichier que `tools/bras.py`) et séquences (`sequences/*.seq`). « Boucle » (2026-12-18) rejoue une séquence sans fin : « Finir le tour », dans la barre du bas, l'arrête à la fin du tour en cours, « Arrêt doux » tout de suite. Refusé si la séquence ne revient pas à son point de départ.
4. **Barre du bas** : allure (agit aussi pendant un trajet), pause et reprise, arrêt doux (le bras ralentit sur sa trajectoire), `STOP` (touche Échap : les cartes stoppent net et tiennent).

Dans la vue 3D : le bras blanc est la position mesurée, le bras bleu translucide la cible, le trait orange le chemin parcouru par l'outil, les pointillés bleus le trajet prévu. Le cercle au sol est la portée maximale.

**Déplacer l'outil à la souris.** Quand le bras est actif, une boule orange apparaît au bout du bras. La faire glisser déplace l'outil, qui garde son orientation :

- le déplacement se fait dans le plan de l'écran : tourner la vue (glisser ailleurs que sur la boule) change le plan ; avec **Maj** enfoncée, seule la hauteur change ;
- le point visé est le rond bleu, relié à l'outil et au sol par deux traits. Le bras le suit à sa vitesse (réglage « Allure ») et **continue jusqu'au point où la boule est lâchée**. « Arrêt doux » ou `STOP` l'arrêtent avant ;
- rond rouge : le point est hors d'atteinte ou trop bas. L'outil va alors aussi loin que possible vers lui, en ligne droite. La raison s'affiche sous la vue.

Le bras est lent (4°/s sur J2) : il est normal que le rond bleu parte loin devant lui.

Le `STOP` de l'interface passe par le PC et l'USB. Il ne remplace pas l'arrêt d'urgence.

### Séquences

Même format que `tools/bras.py` (GUIDE_UTILISATION.md, section 4), avec une instruction en plus :

```
ligne X Y Z [v=MM_S]      ligne droite de l'outil jusqu'à ce point, orientation gardée
```

Différence de comportement : ici les étapes qui se suivent sont **raccordées sans arrêt**, et les angles entre deux étapes sont arrondis. Seul `attends S` immobilise le bras sur le point. `sequences/demo_lignes.seq` montre des lignes droites ; `tools/bras.py` ne sait pas la jouer.

### Dessin (onglet « Dessin », 2026-12-13)

Dessiner à la souris ou au doigt dans le carré, ou **importer un SVG** (chemins, cercles, ellipses, rectangles, lignes, polylignes, polygones ; lu par le navigateur, transformations comprises). « Exporter en SVG » garde le dessin. Réglages : plan vertical (360 mm devant le bras, outil horizontal, comme `coeur_z.seq`) ou au-dessus de la table (outil vers le bas), taille, vitesse sur le trait, recul de l'outil entre deux traits. **Miroir** (2026-12-18) retourne le dessin gauche-droite : à cocher pour un tableau, qui se lit du côté du bras (sans lui, le plan vertical se lit de face, depuis l'autre côté).

- **Aperçu** : le trajet de l'outil s'affiche en pointillés dans la vue 3D, rien ne bouge.
- **Tracer** : le bras le trace (bras actif et immobile).
- **Enregistrer en séquence** : écrit `sequences/<nom>.seq`, à rejouer depuis l'onglet Séquences.

Le serveur reprend `tools/dessin.py` (mise à l'échelle, traits ordonnés au plus court, découpage à 0,3 mm près) ; le planificateur refuse tout point hors d'atteinte, hors limites ou trop près d'une singularité. Pour un DXF : `tools/dessin.py` en ligne de commande. Essayé dans Chrome sans écran (dessin, import, aperçu en simulation) ; pas encore sur le vrai bras, ni au doigt sur un écran tactile.

## 3. Sur le vrai bras

Règles du projet inchangées : Jibs présent, arrêt d'urgence à portée, premier mouvement de chaque axe validé par lui, 24 V et 12 V coupés et bras posé avant chaque flash.

Le mode flux n'a jamais tourné sur le bras. Ordre d'essai proposé, à faire avec Jibs, en s'arrêtant au premier écart :

1. **Flasher** les deux cartes (GUIDE_UTILISATION.md, section 9). `qui` doit répondre `… 0.2 (…, flux)`.
2. **Entrée et sortie sans mouvement.** `tools/commande.py principal flux` : la carte doit répondre `REP;ok;…;flux actif`. Sans consigne, elle sort seule du flux 0,4 s plus tard. Envoyer ensuite `etat` : la carte doit répondre normalement et le bras ne doit pas avoir bougé. Même essai sur `servos`.
3. **Application, sans ordre.** `python3 webapp/lancer.py --reel`, « Bras réel », vérifier que les angles et les limites affichés sont ceux de `tools/bras.py etat`, puis « Diagnostic », puis « Activer ». Le bras doit rester immobile. Regarder sous les boutons : `cycle` doit rester sous 20 ms et `tampon` autour de 120 ms.
4. **Un axe à la fois, allure à 5 %.** Un bref appui sur + puis − : J6, J4, J5, puis J1, J3, et J2 en dernier, bras peu chargé.
5. **Monter l'allure** par paliers, puis un trajet articulaire court, puis une séquence d'angles.
6. **Vérifier le modèle** avant toute ligne droite : pose zéro, sens de chaque axe (le bras 3D doit bouger comme le vrai), puis corriger `SIGNES` dans `tools/cinematique.py`.

Si le mouvement de J1 à J3 est haché : essayer `FLUX_ACCELERATION = 0` dans `firmware/include/config.h` (voir le commentaire à cet endroit).

### Ce que font les cartes en mode flux

Protocole : `firmware/include/flux.h`. Loi de suivi : `firmware/src/flux.cpp`, identique à `webapp/serveur/faux_bras.py` où elle a été essayée en simulation.

- Les consignes sont horodatées, rangées dans un tampon et jouées 100 ms plus tard avec interpolation : les irrégularités de l'USB ne se voient pas.
- J1 à J3 : ordre F5 des cartes Makerbase (position absolue, modifiable en cours de route), à une vitesse égale à celle de la consigne, corrigée de l'écart de position. Le moteur ne rattrape jamais sa cible en cours de trajet, donc pas d'à-coups.
- **Correction continue** : l'écart entre la consigne et l'encodeur AS5600 de l'articulation décale peu à peu la cible du moteur, en mouvement comme à l'arrêt. Cela remplace les passes de correction en fin de `bouge`. Sur les servos, elle n'agit qu'à l'arrêt (frottements).
- Sécurités, toutes dans les cartes : consigne hors limites ou trop rapide refusée, arrêt si l'écart consigne / encodeur dépasse 5°, si le décalage accumulé dépasse 12° (moteur et encodeur divergent), si une carte ou un capteur ne répond plus, ou si le PC se tait plus de 0,4 s. En sortie, les moteurs sont arrêtés et restent tenus.

**À savoir sur la correction continue.** Elle fait confiance à l'encodeur de l'articulation. Tant que les aimants sont trop loin, les AS5600 sont faux de plusieurs degrés par endroits (sur J3, 2,4° d'écart avec le moteur pour 95° de trajet, avec la réduction de conception de 36 ; 7 à 8° avec l'ancienne réduction mesurée de 37,8) : le bras sera répétable, mais une ligne droite calculée ne sera pas droite en vrai. Pour suivre le moteur seul, mettre `FLUX_GAIN_CORRECTION = 0` : les trajets sont alors justes à partir de la position de départ, qui reste lue sur l'encodeur. La vraie solution est de rapprocher les aimants, ou d'étalonner chaque encodeur contre son moteur.

## 4. Changer le modèle 3D

Les longueurs viennent de `tools/cinematique.py` (`HAUTEUR_EPAULE`, `L1`, `L2`, `L3`, `DECALAGE_LATERAL`) : les changer là change la cinématique et le dessin.

**Depuis le 2026-11-24, le bras est dessiné avec les vraies pièces** : sept maillages exportés de Fusion par Cowork (`webapp/modele/maillages/segment_0_base.stl` à `segment_6_porte_outil.stl`), déclarés dans `webapp/modele/apparence.json`. Leurs repères, les écarts avec le code et les limites tirées du CAD sont dans `webapp/modele/geometrie_cad.json`. Pour revenir aux formes simples, vider `"segments"` dans `apparence.json`. À savoir :

- **Décalage latéral.** L'axe de J4 est à 12,81 mm du plan de l'axe de J1, le long de l'axe de J2 : c'est maintenant dans la cinématique (`DECALAGE_LATERAL`), donc dans le dessin, la position de l'outil et les lignes droites. Son signe dépend du sens de X, voir ci-dessous.
- **Sens de X, à confirmer.** Cowork a supposé que l'avant du modèle (côté où le bras penche quand J2 est positif, J1 à 0) est le +z de Fusion, c'est-à-dire le côté opposé à l'arrêt d'urgence. Si le vrai bras penche de l'autre côté : mettre `"rot": [0, 0, 180]` sur les sept segments de `apparence.json`, et `DECALAGE_LATERAL = -12.81`.
- **Hauteur de l'épaule.** Les maillages sont faits pour 246,68 mm (poulie de J1 rallongée de 4 mm). Le code vaut 246,68 mm depuis le 2026-11-25, la poulie étant montée d'après Jibs ; avant, il valait 242,68 mm et les segments 2 à 6 étaient dessinés 4 mm trop bas.
- **Table.** Le sol de la vue est la table, à `Z_TABLE_MM` = −69 mm (cales de 20 mm). Le maillage de la base est dessiné avec les cales de 35 mm, pas encore montées : ses pieds dépassent de 15 mm sous le sol. Le jour où elles sont montées, mettre −84 dans `reglages.py`.
- **Repère XYZ sur la bride.** Le maillage du segment 6 contient le repère du CAD (trois flèches de 60 mm). Il reste dessiné, mais ne compte pas pour les collisions (`"collision_boite"` dans `apparence.json`). Le mieux serait de réexporter ce segment sans lui.

Sans maillage, le dessin est fait de formes simples calculées à partir des longueurs (`webapp/serveur/modele.py`, fonction `_formes`). Pour fournir d'autres maillages :

1. Exporter un maillage STL par segment, en millimètres, dans le repère du segment : origine sur l'axe de son articulation, Z le long du segment, bras dans sa pose zéro (vertical).
2. Les déposer dans `webapp/modele/maillages/`.
3. Les déclarer dans `webapp/modele/apparence.json` :

```json
{ "segments": {
    "2": { "maillage": "bras.stl", "pos": [0, 0, 0], "rot": [0, 0, 0], "echelle": 1, "couleur": "corps" }
} }
```

Segments : 0 base, 1 tourelle (tourne avec J1), 2 bras (J2), 3 avant-bras côté coude (J3), 4 avant-bras côté poignet (J4), 5 poignet (J5), 6 porte-outil (J6). `pos` (mm) et `rot` (degrés, X Y Z) recalent un maillage exporté dans un autre repère. Couleurs : `corps`, `sombre`, `accent`, `metal`. Un segment non déclaré garde ses formes simples. Recharger la page suffit pour le dessin ; la détection de collision relit les maillages à la connexion suivante.

À partir d'un fichier STEP de l'assemblage, il reste à découper l'assemblage en ces sept segments et à exporter chacun.

## 5. Réglages

- `webapp/serveur/reglages.py` : ports, vitesses et accélérations maximales par axe, lissage des trajectoires, vitesse de l'outil, hauteur minimale, niveau de la table (`Z_TABLE_MM`), marge et finesse de la détection de collision (`COLLISION_MARGE_MM`, `COLLISION_PAS_MM`), jog, vitesse de l'outil déplacé à la souris (`VISEE_VITESSE_MM_S`).
- `firmware/include/config.h` et `firmware_servos/include/config.h`, valeurs `FLUX_…` : retard, gains, seuils d'arrêt.

Les vitesses sont celles déjà en vigueur : 60 tr/min à l'arbre moteur pour J1 à J3 (10°/s, 4°/s sur J2), 35°/s pour les servos. Les cartes refusent toute consigne plus rapide.

## 6. Comment ça marche

```
navigateur  ──WebSocket──  serveur Python  ──USB série──  ESP32 principal (J1-J3)
(interface/)               (serveur/)      ──USB série──  carte des servos (J4-J6)
                                           ou faux_bras.py en simulation
```

| Fichier | Rôle |
|---|---|
| `serveur/app.py` | pages, WebSocket, traduction des ordres du navigateur |
| `serveur/pilote.py` | possède les deux liaisons, génère une consigne toutes les 20 ms : poursuite (curseurs, jog), jog cartésien, outil visant un point (souris dans la vue 3D), trajectoire planifiée |
| `serveur/planif.py` | trajets : droites en angles ou droites de l'outil, mises bout à bout puis lissées par deux moyennes glissantes ; ralentissement local là où l'accélération dépasserait la limite |
| `serveur/modele.py` | chaîne cinématique, jacobienne, apparence |
| `serveur/collisions.py` | détection de collision à partir des maillages |
| `serveur/sequences.py` | lecture des fichiers `.seq` |
| `serveur/faux_bras.py` | cartes simulées derrière le même protocole série |
| `serveur/liaison.py` | port série |
| `interface/src/` | interface (React, three.js) |

Le navigateur n'est qu'un client : limites, hauteur, vitesses sont vérifiées par le serveur, puis par les cartes.

## 7. Développer

```
python3 -m unittest discover -s webapp/tests -t webapp     # 35 tests, environ 1 min
cd webapp/interface && npm install && npm run build        # reconstruire l'interface
npm run dev                                                # ou : interface en direct sur le port 5173
```

Il faut `scipy` en plus pour la détection de collision. Les tests couvrent la détection de collision (sautés sans les maillages), le modèle (identique à `tools/cinematique.py`), le planificateur (rectitude des lignes, raccords sans arrêt, limites de vitesse et d'accélération, refus), les séquences du dépôt, le pilote sur le bras simulé et la liaison série à travers un pseudo-terminal.

## 8. Limites connues

- Mode flux jamais essayé sur le bras ; tous ses réglages sont des valeurs de départ.
- Modèle cinématique non vérifié sur le bras.
- Détection de collision : limites en section 9 (ni câbles, ni outil, ni objets autour ; modèle non vérifié sur le bras).
- La pose zéro (bras vertical) est singulière : le jog cartésien y est lent et imprécis. Partir de la « pose de travail ».
- Sens de X du modèle et hauteur de l'épaule : à confirmer sur le bras (section 4).
- Jeu de 2° sur J2 : 1 à 2 cm en bout d'outil bras tendu. La correction continue le rattrape lentement après une inversion de sens, pas instantanément.

## 9. Limites et collisions

Trois protections, vérifiées par le serveur avant tout envoi aux cartes, qui gardent en plus leurs propres limites :

1. **Limites des axes.** Pour chaque axe, la plus serrée de trois : la limite apprise sur la carte, la plage connue du modèle (`LIMITES` dans `tools/cinematique.py`) et le plafond du CAD (`PLAFONDS_CAD` : premier contact entre deux pièces moins 5°, soit J2 ±95°, J3 ±130°, J5 −94° / +93°). Le plafond ne peut que resserrer. Si une carte annonce une limite au-delà, un avertissement s'affiche à la connexion.
2. **Hauteur minimale** : coude, poignet et bride à plus de 60 mm au-dessus du dessous de la base (inchangé).
3. **Collisions** (`webapp/serveur/collisions.py`, depuis le 2026-11-24) : le bras ne doit s'approcher à moins de 10 mm ni de lui-même, ni de la base, ni de la table. Le message dit quelles pièces se toucheraient.

Comment la détection se comporte :

- Curseur, « aller à », séquence, point visé à la souris : la cible ou le trajet est refusé d'avance.
- Boutons − / + : le bras freine pour s'arrêter avant la marge, pas dedans. Rappuyer dans le même sens ne le fait pas avancer.
- Si le bras est déjà dans la marge (pose de départ, écart entre le modèle et le bras), il garde le droit de s'éloigner avec les boutons − / + et le jog cartésien. Un trajet planifié, lui, est refusé tant qu'il passe dans la marge.
- À la connexion, le journal dit « Détection de collision active ». Sans maillage ou sans le module Python `scipy`, elle est inactive et il ne reste que les deux premières protections.

Ce qu'elle ne voit pas :

- deux segments voisins (reliés par une articulation) : leur butée est le plafond de l'axe ;
- les câbles, un outil monté sur la bride, tout objet posé sur la table ou autour ;
- l'écart entre le modèle et le vrai bras : le modèle n'est pas vérifié, et le sens de X est une hypothèse (section 4). **Elle ne remplace ni la présence de Jibs ni l'arrêt d'urgence.**

Méthode et justesse : chaque maillage est remplacé par des points pris sur sa surface tous les 4 mm ; deux pièces se « touchent » quand deux points sont à moins de 10 mm. La distance ainsi mesurée surestime la vraie de moins de 1 mm dans 95 % des cas et de 3,4 mm au pire (comparaison avec des points tous les 1 mm) : l'alerte tombe entre 6 et 10 mm de distance réelle. Sur les 1485 cases de la carte J2 × J3 de Cowork (`geometrie_cad.json`, calculée avec python-fcl), le résultat est le même, hors butées des axes. Coût : 1,6 ms par pose en médiane, 8 ms au pire, pour un cycle de 20 ms ; une seconde de préparation à la connexion.
