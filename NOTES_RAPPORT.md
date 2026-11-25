# Notes pour le rapport

Points techniques à reprendre dans le rapport au professeur. Chaque note dit ce qui est fait, où c'est dans le code, et ce qui est vérifié ou non à la date indiquée.

## 1. Loi de commande du mode flux (noté le 2026-11-21)

**État au 2026-11-21 : compilé et essayé en simulation seulement, tous les gains sont des valeurs de départ. Depuis : utilisé sur le vrai bras à partir du 2026-11-24, retard de lecture ramené de 120 à 100 ms ; mesures et réglages dans `JOURNAL_2026-11-24_25.md`.**

### En une phrase

Ce n'est pas un PID classique : c'est une **anticipation de vitesse + un terme proportionnel + un terme intégral, sans terme dérivé**, posée par-dessus la régulation interne des cartes moteur (commande en cascade).

### Architecture

Trois étages, du plus lent au plus rapide :

1. **PC (50 Hz)** : calcule la trajectoire et envoie une consigne d'angles horodatée toutes les 20 ms. La douceur du mouvement vient d'ici : trajet brut à vitesse constante, lissé par deux moyennes glissantes, ralenti là où l'accélération dépasserait la limite d'un axe (`webapp/serveur/planif.py`).
2. **ESP32 (50 Hz)** : la loi de suivi décrite ci-dessous. Elle n'agit pas sur le couple : elle envoie à chaque cycle une **cible de position** et une **vitesse** à la carte du moteur.
3. **Carte du moteur** : boucle interne de position et de courant. Cartes Makerbase en mode `SR_vFOC` pour J1 à J3 (ordre CAN F5, position absolue modifiable en cours de route), régulateur interne des servos ST3215 pour J4 à J6.

### Loi de suivi, J1 à J3 (`firmware/src/flux.cpp`)

Les consignes reçues sont rangées dans un tampon et jouées 100 ms plus tard (120 ms à l'origine), avec interpolation linéaire : les irrégularités de la liaison USB ne se voient pas. Le PC les horodate à l'instant prévu de son cycle (toutes les 20 ms exactement), pas à l'heure réelle : s'il prend quelques millisecondes de retard, la carte voit quand même des consignes régulières. Avant cette correction du 2026-11-21, un retard de 12 ms du PC pendant un mouvement à pleine vitesse faisait refuser la consigne (« trop rapide ») et arrêtait le bras, en simulation. On note `ref(t)` la consigne interpolée, `T` = 20 ms.

Deux capteurs par axe :

- `moteur` : position lue sur la carte Makerbase (encodeur de l'arbre moteur, 16384 points par tour), ramenée en degrés d'articulation ;
- `deg` : angle de l'articulation lu sur l'encodeur AS5600.

À chaque cycle :

```
ecart       = ref(t) - deg                          écart vu par l'encodeur de l'articulation
correction += Ki * ecart * T      si |ecart| > 0,10°         terme I
decale      = moteur_0 - deg_0 + correction         (valeurs _0 : à l'entrée dans le mode)

v     = (ref(t + T) - ref(t)) / T                   anticipation de vitesse
      + Kp * (ref(t) + decale - moteur)             terme P, sur la position du moteur
cible = ref(t + 60 ms) + decale

ordre à la carte : aller à « cible » à la vitesse |v|
```

| Paramètre | Constante | Valeur |
|---|---|---|
| `Kp` | `FLUX_GAIN_SUIVI` | 6 /s |
| `Ki` | `FLUX_GAIN_CORRECTION` | 2 /s |
| Période `T` | `FLUX_PERIODE_MS` | 20 ms |
| Retard de lecture des consignes | `FLUX_RETARD_MS` | 100 ms (120 à l'origine) |
| Avance de la cible | `FLUX_AVANCE_MS` | 60 ms |
| Écart ignoré par le terme I | `FLUX_BANDE_CORRECTION_DEG` | 0,10° |
| Variation maximale de la vitesse par cycle | `FLUX_PAS_VITESSE_TR_MIN` | 3 tr/min |
| Vitesse maximale du moteur | `FLUX_VITESSE_MAX_TR_MIN` | 60 tr/min |
| Rampe de la carte | `FLUX_ACCELERATION` | 236 |

Constantes dans `firmware/include/config.h`, section « Mode flux ».

Rôle de chaque terme :

- **Anticipation** : fait l'essentiel du mouvement. Le moteur tourne à la vitesse de la consigne, donc il n'atteint jamais sa cible intermédiaire et ne freine pas entre deux consignes : pas d'à-coups.
- **P** : rattrape le retard du moteur sur la consigne. Il est calculé sur l'encodeur du moteur, qui est précis et sans jeu.
- **I** : recale lentement sur l'encodeur de l'articulation. Il rattrape ce que le moteur ne voit pas (élasticité des courroies, jeu, glissement). Il agit en mouvement comme à l'arrêt, et remplace les passes de correction en fin de mouvement de l'ancien mode point par point (`bouge`).

Détails qui comptent :

- si la cible est passée de l'autre côté du moteur par rapport au sens de `v`, la vitesse envoyée est la vitesse minimale (1 tr/min) ;
- à l'arrêt, si le moteur est à moins de 20 points de sa cible, aucun ordre n'est envoyé : la carte tient seule.

### Loi de suivi, J4 à J6 (`firmware_servos/src/flux.cpp`)

Même loi, avec deux différences :

- un seul capteur, la position interne du servo : le terme P et le terme I utilisent la même mesure ;
- le terme I n'agit **qu'à l'arrêt** (bande de 0,15°) et il est écrêté à ±3°. Il sert à vaincre les frottements secs constatés sur J4.

Constantes dans `firmware_servos/include/config.h`.

### Pourquoi pas de terme dérivé

- L'amortissement est déjà assuré par la boucle interne des cartes.
- À 50 Hz par le bus CAN, avec des AS5600 bruités, dériver l'erreur amplifierait surtout le bruit.
- L'anticipation de vitesse joue le rôle utile d'un terme D sur la consigne, sans dériver la mesure.

### Garde-fous sur le terme intégral (anti-emballement)

| | J1 à J3 | J4 à J6 |
|---|---|---|
| Écart ignoré en dessous de | 0,10° | 0,15° |
| Accumulation | en permanence | à l'arrêt seulement |
| Plafond | 12° : au-delà, arrêt (« moteur et encodeur divergent ») | 3°, écrêté |

### Sécurités, toutes dans les cartes

Arrêt et tenue des moteurs si :

- une consigne est hors limites ou plus rapide que 1,25 fois la vitesse maximale de l'axe (consigne refusée) ;
- l'écart entre la consigne et l'encodeur dépasse 5° ;
- l'articulation sort de ses limites apprises ;
- une carte ou un capteur ne répond plus 5 fois de suite, ou une lecture d'encodeur saute de plus de 3° d'un cycle à l'autre ;
- le PC ne dit plus rien pendant 0,4 s.

### Limites connues, à dire dans le rapport

- **Jamais essayé sur le bras** au 2026-11-21. La loi a été essayée dans le simulateur `webapp/serveur/faux_bras.py` (classe `Suivi`, même loi et mêmes noms), qui modélise les moteurs de façon simple.
- **Le terme I fait confiance aux AS5600.** Tant que les aimants sont trop loin, ces encodeurs sont faux de plusieurs degrés par endroits (sur J3, 2,4° d'écart avec le moteur pour 95° de trajet, avec la réduction de conception de 36 ; 7 à 8° avec l'ancienne réduction mesurée de 37,8). Le bras sera répétable, mais une ligne droite calculée ne sera pas droite en vrai. Avec `FLUX_GAIN_CORRECTION = 0`, le bras suit le moteur seul. La vraie solution : rapprocher les aimants ou étalonner chaque encodeur contre son moteur.
- **Le modèle cinématique n'est pas vérifié** (sens de J4 à J6 inconnus) : les lignes droites sur le vrai bras en dépendent.
- **Les réductions sont des valeurs de conception** (J1 36,25, J2 88,33, J3 36), pas encore vérifiées en comptant les dents des poulies. La part de l'écart moteur / encodeur due à l'encodeur et celle due à la réduction ne sont donc pas séparées.
- Les gains n'ont pas été réglés par une méthode (pas d'identification, pas de marge de stabilité calculée) : valeurs choisies puis essayées en simulation.

### Où regarder

- Loi de suivi : `firmware/src/flux.cpp`, `firmware_servos/src/flux.cpp`
- Protocole : `firmware/include/flux.h`
- Simulation de la même loi : `webapp/serveur/faux_bras.py`
- Trajectoires : `webapp/serveur/planif.py`
- Mode d'emploi et procédure de premier essai : `webapp/LISEZ_MOI.md`, section 3
