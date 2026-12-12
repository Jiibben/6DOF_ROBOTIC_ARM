"""Reglages de l'application web. Toute valeur reglable est ici.

Les longueurs, signes et limites par defaut du bras ne sont PAS ici : ils
restent dans tools/cinematique.py (seule source), et les limites reelles
sont relues sur les cartes a la connexion.
"""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent.parent
DOSSIER_WEBAPP = RACINE / "webapp"
FICHIER_POSES = RACINE / "poses" / "poses.json"
DOSSIER_SEQUENCES = RACINE / "sequences"
# Journaux et telemetrie. Hors du dossier synchronise (~/Drive) quand
# BRAS_JOURNAUX est defini : un client de synchronisation peut bloquer une ecriture.
DOSSIER_JOURNAUX = Path(os.environ["BRAS_JOURNAUX"]) if os.environ.get("BRAS_JOURNAUX") else RACINE / "logs"
DOSSIER_INTERFACE = DOSSIER_WEBAPP / "interface" / "dist"
FICHIER_APPARENCE = DOSSIER_WEBAPP / "modele" / "apparence.json"
DOSSIER_MAILLAGES = DOSSIER_WEBAPP / "modele" / "maillages"

AXES = ("J1", "J2", "J3", "J4", "J5", "J6")

# --- Liaison avec les cartes (memes valeurs que tools/port_bras.py) ---
# Un seul ESP32 depuis le 2026-12-12 : les deux cartes logiques partagent son
# port USB, les lignes des servos sont prefixees "s:" (firmware/include/canal.h).
PORT_PRINCIPAL = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
PORT_SERVOS = PORT_PRINCIPAL
# (nom, port, debut attendu de la reponse a "qui", indices des axes)
CARTES = (("principal", PORT_PRINCIPAL, "QUI;bras6dof-principal", (0, 1, 2)),
          ("servos", PORT_SERVOS, "QUI;bras6dof-servos", (3, 4, 5)))
DEBIT = 460800

# --- Cadences ---
PERIODE_S = 0.02            # consignes envoyees aux cartes : 50 Hz
PERIODE_INTERFACE_S = 0.04  # etat envoye au navigateur : 25 Hz
PERIODE_ETAT_S = 0.5        # lecture "etat" des cartes hors flux

# --- Vitesses et accelerations maximales, par axe (deg/s, deg/s2) ---
# J1 a J3 : vitesse maximale de l'arbre moteur de chaque axe (firmware/include/
# config.h, champ vMaxTrMin de AXES) : 120 / 75 / 150 tr/min depuis le
# 2026-12-12 (60 pour tous avant ; J3 a 120 jusqu'au soir), soit 19,86 / 5,09 /
# 25,0 deg/s, avec 5 % de marge. A garder en phase avec le firmware FLASHE : une
# vitesse plus haute ici que sur la carte ferait prendre du retard a l'axe. Acceleration de J1 et J3 : 22 deg/s2 depuis le 2026-12-12 (12 avant,
# d'apres la rampe de "bouge") : en mode flux, la vitesse envoyee varie d'au
# plus 3 tr/min par cycle de 20 ms (FLUX_PAS_VITESSE_TR_MIN), soit 150 tr/min/s,
# 24,8 deg/s2 a l'articulation ; sans cela, le lissage de 0,8 s gardait la
# duree des trajets. J2 : 5 deg/s2, inchange (axe le plus charge).
# J4 a J6 : 700 pas/s = 61,5 deg/s depuis le 2026-12-12 (400 avant ; 2000
# essaye le meme soir : J4 ne suivait pas au-dela d'environ 850 pas/s,
# firmware/src/servos/config.h, MVT_VITESSE), 5 % de marge ; acceleration
# 300 deg/s2 (environ 3400 pas/s2, sous les 4000 du servo).
VITESSE_MAX = (18.9, 4.85, 23.7, 58.0, 58.0, 58.0)
ACCEL_MAX = (22.0, 5.0, 22.0, 300.0, 300.0, 300.0)

# --- Lissage des trajectoires (double moyenne glissante) ---
# LISSAGE_1_S fixe la duree des accelerations et le rayon des raccords
# entre deux segments ; LISSAGE_2_S arrondit l'acceleration (jerk limite).
LISSAGE_1_S = 0.80
LISSAGE_2_S = 0.24

# --- Lignes droites ---
VITESSE_OUTIL_MM_S = 40.0     # vitesse par defaut de l'outil en ligne droite
VITESSE_OUTIL_MAX_MM_S = 120.0
ROTATION_OUTIL_DEG_S = 25.0   # vitesse de reorientation de l'outil
PAS_LIGNE_MM = 1.0            # finesse du decoupage d'une ligne
PAS_LIGNE_DEG = 0.5
# Une ligne est refusee si un axe devrait aller plus de RALENTI_MAX fois
# plus vite que sa vitesse maximale (proximite d'une singularite).
RALENTI_MAX = 12.0
SAUT_MAX_DEG = 8.0            # saut d'angle entre deux points voisins = refus

# --- Garde-fou de hauteur (modele, mm au-dessus du dessous de la base) ---
# Coude, centre du poignet et bride doivent rester au-dessus.
HAUTEUR_MINI_MM = 60.0

# --- Table et collisions (webapp/serveur/collisions.py) ---
# Niveau de la table dans le repere du modele (dessous des pieds), d'apres le
# CAD : -69 avec les cales de 20 mm montees aujourd'hui, -84 avec les cales
# de 35 mm (dessinees, pas encore montees le 2026-11-24). A changer le jour
# ou elles sont montees.
Z_TABLE_MM = -69.0
# Deux segments non voisins, ou le bras et la table, a moins de la marge :
# pose refusee. Le pas est celui des points pris sur les maillages.
COLLISION_MARGE_MM = 10.0
COLLISION_PAS_MM = 4.0

# --- Jog ---
JOG_DELAI_S = 0.30            # sans rappel du navigateur : arret
JOG_VITESSE_MM_S = 40.0
JOG_ROTATION_DEG_S = 20.0
# Outil deplace a la souris dans la vue 3D : vitesse a laquelle il rejoint
# le point vise (a 50 % d'allure et plus ; les vitesses des axes priment).
VISEE_VITESSE_MM_S = 80.0
JOG_AMORTI = 0.02             # amortissement pres des singularites
JOG_GAIN_RAPPEL = 4.0         # rappel de l'outil sur sa trajectoire ideale (1/s)

# --- Surveillance du suivi ---
# Ecart entre la consigne et la mesure au-dela duquel l'interface avertit.
ECART_AVERT_DEG = 1.5

# Pose de travail proposee par l'interface : outil vers le bas, loin des
# singularites. La pose zero (bras vertical) est singuliere.
# J5 negatif : le J5 du bras tourne a l'envers du modele (cinematique.SIGNES).
POSE_TRAVAIL = (0.0, 35.0, 75.0, 0.0, -70.0, 0.0)
