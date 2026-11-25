---
name: essai-flux
description: Essai du mode flux sur le vrai bras 6DOF et analyse des journaux qui en sortent (telemetrie_*.csv, diag_*.csv, cycles_*.csv, webapp_*.log), avec les scripts de tools/diagnostic_flux/. À utiliser dès que Jibs parle de saccades, de tremblement, d'hésitation, d'ondulation, d'arrêts des poignets, de l'oscillation de J1, de « rejouer la démo », de comparer deux réglages (Kp, gain de suivi, retard de lecture, accélération, courant) ou de savoir si un changement a amélioré le mouvement ; et aussi quand il demande d'analyser ou de relire la télémétrie ou un journal d'une séance. Ce skill fait bouger le vrai bras : il dit quoi vérifier avant, quelle mesure utiliser et quand un écart ne veut rien dire.
---

# Essai du mode flux et analyse des journaux

Le mode flux : le PC envoie une consigne par carte toutes les 20 ms, les cartes la rejouent 100 ms plus tard (`FLUX_RETARD_MS`). La webapp écrit ce qui se passe dans des journaux ; ce skill sert à faire un essai propre et à en tirer une conclusion qui tient.

Répondre à Jibs en français. L'état de l'enquête en cours (oscillation de J1) est dans `A_FAIRE.md` et `JOURNAL_2026-11-24_25.md` : les lire avant de proposer un essai, pour ne pas refaire ce qui a déjà été écarté.

## Avant de bouger

Les règles du projet s'appliquent (`LLM_HANDOFF_firmware/CLAUDE.md`) : mouvement sur demande explicite, Jibs présent, arrêt d'urgence à portée, volume dégagé. Les faire confirmer juste avant de lancer.

- **Un seul programme par port.** Les scripts d'essai passent par la webapp (WebSocket, port 8770), qui tient les deux ports série. Pendant un essai, n'envoyer aucune commande par `tools/commande.py`, `tools/bras.py` ou `tools/jog.py` : la carte prendrait le premier caractère pour un arrêt du flux.
- **Vrai bras ou simulation ?** Jibs les confond facilement (badge en haut à gauche de la page). En cas de doute, lire la fin de `webapp_AAAA-MM-JJ.log` : « Connexion aux cartes » = réel, « Connexion au bras simule » = simulation.
- **Après un axe relâché (`libre`) et bougé à la main** : faire couper et remettre le 24 V, bras soutenu, puis `diag` et contrôle du zéro à l'œil, avant d'activer le flux. Le 2026-11-24, J2 a dérivé de 12° en six essais dans cet état, arrêté à chaque fois par les sécurités de la carte. Cause supposée, non prouvée : la référence absolue interne de la carte moteur ne suit pas un déplacement fait à la main.
- **Journaux hors du Drive.** Lancer la webapp avec `BRAS_JOURNAUX=~/bras6dof_journaux python3 webapp/lancer.py --reel`. Dans `logs/`, la synchronisation du Drive fabrique des copies `.conflict` de fichiers de 100 Mo pendant qu'on écrit dedans.

## Faire l'essai

Essai de référence, celui de tous les chiffres du journal : `demo_lignes` à allure 0,5.

```
python3 tools/diagnostic_flux/essai_seq.py demo_lignes 0.5    # une séquence, à une allure
python3 tools/diagnostic_flux/essai_j1.py                     # J1 seul, ±25°, 3 et 6°/s, bras vertical puis tendu
python3 tools/diagnostic_flux/essai_poignet.py                # J5 puis J6 seuls, ±25° à 3°/s
python3 tools/diagnostic_flux/mesure_jitter.py                # 20 s à l'arrêt, sans la webapp (ports libres)
python3 tools/diagnostic_flux/deconnecter.py                  # rend les ports, aucun mouvement
```

Les trois premiers connectent la webapp au vrai bras, activent, jouent, désactivent. Ils s'arrêtent au premier message d'erreur, avec un arrêt immédiat ; le bras reste tenu. Si un essai s'arrête, lire le message avant de relancer : « ecart de 5 deg entre la consigne et l'encodeur » ou « moteur et encodeur divergent » sont les sécurités de la carte, pas un incident du script.

Noter l'heure de début de chaque passage (HH:MM:SS) et ce qui distinguait ce passage : c'est avec elle qu'on retrouve le passage dans les journaux.

## Les journaux

Tous dans `$BRAS_JOURNAUX` (sinon `logs/`), un fichier par jour, séparateur `;`.

| Fichier | Une ligne par | Contenu |
|---|---|---|
| `telemetrie_*.csv` | cycle de 20 ms | `heure;t_ms;mouvement;ref1..6;mes1..6;ecart1..6` : consigne et angle mesuré de chaque axe |
| `diag_principal_*.csv`, `diag_servos_*.csv` | cycle de la carte (ligne `D;` du firmware, si `FLUX_DIAGNOSTIC` vaut `true`) | côté moteur et côté encodeur : position moteur, encodeur, vitesse envoyée, correction |
| `cycles_*.csv` | cycle du PC | durée du cycle, attente du verrou, calcul, écriture, remplissage des tampons |
| `webapp_*.log` | événement | ordres et réponses série, bilans de cadence, arrêts avec leur cause |

Une télémétrie d'une journée pèse plus de 100 Mo. Ne pas l'ouvrir en entier : découper par heure avec un script, et ne sortir que des nombres. `logs/telemetrie_2026-11-24.csv` contient des lignes de simulation entre 15 h 37 et 15 h 46 (écrites par les tests, corrigé depuis).

## Mesurer

```
python3 tools/diagnostic_flux/analyse_demo.py HH:MM                              # J1, J5, J6 sur un passage de la démo
python3 tools/diagnostic_flux/metriques_agent.py <telemetrie.csv> <début> <fin>  # tous les axes, entre deux heures
python3 tools/diagnostic_flux/analyse_j1_diag.py <fichier_de_segments>           # J1 : moteur contre encodeur, fréquence
```

`analyse_demo.py` et `analyse_j1_diag.py` ont le chemin et la date du journal écrits en dur, en tête de fichier : les adapter au jour de l'essai avant de s'y fier.

Les définitions qui comptent :

- **Arrêt réel** : la mesure reste figée au moins 80 ms **alors que la consigne de l'axe dépasse 3°/s**. En dessous de cette vitesse, une lecture figée n'est que la résolution du capteur (0,088° par pas, 25 lectures par seconde sur les servos). Compter les lectures figées sans ce seuil a faussé toutes les conclusions sur J2 et J3 pendant une soirée, le 24.
- **Ondulation** : écart entre mesure et consigne, tendance lente retirée. Plancher dû à la résolution : 0,025 à 0,030°. Une ondulation à ce niveau veut dire « rien à voir », pas « un peu de bruit ».
- **Retard** : décalage qui aligne le mieux mesure et consigne.

Repères mesurés (démo à 0,5, 2026-11-25) :

| Quoi | Valeur |
|---|---|
| J1, bras tendu, 3 à 6,5°/s | oscillation à 6,5 à 7 Hz ; moteur 0,033 à 0,065°, encodeur 0,062 à 0,125° |
| J5 / J6, arrêts réels par passage | 0 à 6 / 0 à 3 (Kp 64 / 96) ; 8 à 14 / 25 à 30 avec le Kp d'usine |
| Cadence du PC | 20,0 ms, p99 20,6 ms |
| Temps de cycle des cartes | 11 ms (principale), 2 ms (servos) |

## Conclure

- **Un seul changement à la fois**, et un seul par flash.
- **Deux passages par réglage.** Un écart de moins de 15 % entre deux réglages ne veut rien dire : c'est l'écart qu'on trouve entre deux passages du même réglage.
- **Même essai des deux côtés** : même séquence, même allure, même pose, même mesure. Si la mesure a été corrigée entre-temps, refaire le calcul sur l'ancien passage plutôt que de comparer deux définitions.
- **Séparer ce qui est mesuré de ce qui est supposé**, dans la réponse à Jibs et dans le journal. Une cause non prouvée s'écrit « hypothèse ».
- **Ce que Jibs voit compte autant que les chiffres.** Lui demander ce qu'il a vu avant de lui donner le résultat : un correctif qui réduisait l'écart moyen a fait passer les arrêts de J5 de 8 à 36, et c'est à l'œil que ça se voyait.

Si l'analyse est confiée à un agent, lui donner le fichier, la fenêtre horaire et les définitions ci-dessus, lui demander les nombres et pas une interprétation, puis recouper un chiffre soi-même avant de le répéter.

## Après

- Désactiver et déconnecter la webapp si Jibs a fini ; le bras reste tenu. Avant de couper le 24 V, le poser ou le soutenir.
- Écrire le résultat dans le journal de la séance (`JOURNAL_AAAA-MM-JJ.md`) : réglage, heure du passage, nombres, ce que Jibs a vu, et ce qui a été raté.
- Mettre `A_FAIRE.md` à jour (skill `reste-a-faire`).
- Quand l'enquête est finie, remettre `FLUX_DIAGNOSTIC` à `false` sur les deux cartes (115 octets par cycle sur le port série) : c'est un flash, voir le skill `flasher-carte`.
