// Configuration unique du firmware des servos. Toute valeur reglable est ici.
// Origine : essais du 2026-11-18, FIRMWARE_PLAN.md section 27 et suivantes.
#pragma once

#include <Arduino.h>
#include "canal.h"

namespace servos {

// Dans ce programme, "Serial" est son canal sur le port USB partage avec le
// principal (include/canal.h) : lignes precedees de "s:".
static CanalSerie &Serial __attribute__((unused)) = canalServos;

// --- Liaison des servos : adaptateur Waveshare "Bus Servo Adapter (A)" ---
// Sur la carte porteuse, bornier X3 : GPIO 17 (TX2) vers la pastille TX de
// l'adaptateur et GPIO 16 (RX2) vers RX, SANS croisement (consigne Waveshare,
// electronics/WIRING.md 2.7). Cavalier de l'adaptateur sur A. Si aucun servo
// ne repond au premier essai, inverser ces deux fils. Sur l'ancienne carte
// "Servo Driver with ESP32" (firmware_servos/), le bus etait sur 18 / 19.
static const int PIN_SERVO_RX = 16;
static const int PIN_SERVO_TX = 17;
static const uint32_t DEBIT_SERVOS = 1000000;
static const uint32_t STS_ATTENTE_MS = 8;   // delai d'une reponse

// --- Axes commandes par cette carte ---
struct Axe {
  const char *nom;
  uint8_t id;          // ID du servo sur le bus
  int8_t signe;        // +1 ou -1 : sens positif de l'axe par rapport au servo
  float plafondDeg;    // course maximale absolue, de part et d'autre du zero
};

static const Axe AXES[] = {
    // Correspondance donnee par Jibs (2026-11-18). Signes et plafonds :
    // valeurs de depart, A CONFIRMER sur le bras.
    // Plafonds de J4 et J6 a 180 : demande de Jibs (2026-11-18). La plage
    // du servo (SERVO_BRUT_MIN / MAX) borne de toute facon a un tour.
    // Plafond de J5 : premier contact de la noix avec la fourche dans le CAD
    // (-99 / +98) moins 5 degres, cote le plus serre (2026-11-24,
    // webapp/modele/geometrie_cad.json). Il valait 170.
    {"J4", 4, +1, 180.0f},  // rotation du poignet (+1 : le sens reel doit suivre la 3D, voir tools/cinematique.py)
    // CORRIGE par Jibs le 2026-11-18 : les ID 5 et 6 etaient inverses.
    // L'inclinaison du poignet est le servo 6, le porte-outil le servo 5.
    {"J5", 6, +1, 93.0f},   // inclinaison du poignet
    {"J6", 5, +1, 180.0f},  // rotation du porte-outil
};
static const size_t NB_AXES = sizeof(AXES) / sizeof(AXES[0]);

// --- Regle de tenue (FIRMWARE_PLAN.md, section 23) ---
// Les ST3215 demarrent libres. Si vrai, le firmware les verrouille a son
// demarrage sur la position ou ils se trouvent (decision de Jibs du
// 2026-11-18). Verrouillage essaye sur J4, J5 et J6 : aucun n'a bouge.
static const bool TENIR_AU_DEMARRAGE = true;
// Vitesse et acceleration donnees avec la consigne de tenue : si le servo
// partait quand meme, il le ferait lentement. 200 pas/s = environ 18 deg/s.
static const uint16_t TENUE_VITESSE = 200;
static const uint8_t TENUE_ACCELERATION = 20;
// Ecart tolere entre la position avant et apres verrouillage, en pas
// (4096 par tour).
static const uint16_t TENUE_ECART_MAX = 12;   // environ 1 degre

// --- Autodiagnostic ---
static const float TENSION_MIN_V = 10.0f;
static const float TENSION_MAX_V = 12.8f;     // les ST3215 acceptent 12,6 V
static const uint8_t TEMPERATURE_AVERT_C = 55;
static const uint8_t TEMPERATURE_MAX_C = 65;  // coupure du servo a 70

// --- Plage du servo ---
// En mode position, un ST3215 va de 0 a 4095 sans franchir le passage de
// 4095 a 0. Aucune consigne en dehors de cette plage, avec une garde.
static const long SERVO_BRUT_MIN = 20;
static const long SERVO_BRUT_MAX = 4075;

// --- Mouvements ---
// Vitesse en pas par seconde (4096 pas par tour). 400 (environ 35 deg/s)
// jusqu'au 2026-12-12 ; puis 2000 (environ 176 deg/s) a la demande de Jibs
// (« presque la vitesse max ») : environ 65 % du maximum donne pour les ST
// (~3070 pas/s a vide, software/research/st3215.md), pour garder du couple
// sous charge. Acceleration passee de 20 a 40 (environ 4000 pas/s2). PAS
// ENCORE ESSAYE a cette vitesse. Le pas a pas reste a JOG_VITESSE.
// ESSAYE le meme soir, en flux : J4 ne depasse pas environ 850 pas/s en suivant
// une cible renouvelee toutes les 20 ms (charge 20 a 27 %) ; demande a 1230, il
// a pris 5 deg de retard et le flux s'est arrete (Kp 32 ou 64 : pareil). A
// 600-800 pas/s il suivait avec 1 a 2 deg de retard. D'ou 700 (environ 61 deg/s).
static const uint16_t MVT_VITESSE = 700;
static const uint8_t MVT_ACCELERATION = 40;
static const uint16_t JOG_VITESSE = 400;          // pas a pas (seance jog), prudent
// Rampe correspondant a MVT_ACCELERATION, en pas/s2 : environ 100 pas/s2
// par unite (software/research/st3215.md, valeur derivee, A CONFIRMER).
// Sert a calculer la duree d'un trajet.
static const float MVT_RAMPE_PAS_S2 = 100.0f * MVT_ACCELERATION;
static const uint16_t MVT_VITESSE_MIN = 20;       // plus petite vitesse envoyee
static const float PAS_MAX_DEG = 45.0f;           // plus grand pas accepte
static const float MARGE_LIMITE_DEG = 5.0f;       // retrait d'une limite apprise
static const float LIMITE_TOLERANCE_DEG = 2.0f;   // depassement tolere en mouvement
// Suivi d'un mouvement par la position du servo (pas, 4096 par tour).
// Un servo est "a l'arret" quand sa position ne varie plus de plus de
// ARRET_TOLERANCE pendant ARRET_MS.
static const int ARRET_TOLERANCE = 3;
static const uint32_t ARRET_MS = 400;
static const uint32_t SUIVI_PERIODE_MS = 50;
// Constate sur J4 le 2026-11-18 : a cause des frottements, le servo
// s'arrete a 7 a 10 pas (0,6 a 0,9 deg) de sa consigne. Ce n'est pas une
// butee. On corrige donc l'arrivee : tant que l'ecart depasse
// CORRECTION_SEUIL, la consigne est decalee de l'ecart restant, au plus
// CORRECTION_PASSES fois. Butee seulement si le servo s'arrete a plus de
// BUTEE_ECART de sa cible.
static const int CORRECTION_SEUIL = 3;            // environ 0,26 deg
static const uint8_t CORRECTION_PASSES = 3;
static const int BUTEE_ECART = 34;                // environ 3 deg

// --- Mode flux (commande "flux") : consignes continues du PC ---
// Utilise par l'application web (webapp/). Meme principe et memes noms que
// dans firmware/include/config.h et webapp/serveur/faux_bras.py.
// JAMAIS ESSAYE SUR LE BRAS au 2026-11-21 : valeurs de depart, A CONFIRMER.
static const uint32_t FLUX_PERIODE_MS = 20;       // un cycle de suivi
static const uint32_t FLUX_RETARD_MS = 100;       // retard de lecture des consignes (120 a l'origine ; 80 essaye le 2026-11-24 : quelques consignes en retard)
static const uint32_t FLUX_AVANCE_MS = 130;       // cible du servo : la consigne dans 130 ms (60 avant le 2026-12-13 : le servo se comporte comme une boucle de ~120 ms et prenait 67 ms de retard sur J4)
static const uint32_t FLUX_SILENCE_MS = 400;      // sans consigne du PC : arret et tenue
static const size_t FLUX_TAMPON = 24;             // consignes gardees en memoire
// Vitesse envoyee au servo = vitesse de la consigne + FLUX_GAIN_SUIVI x
// ecart de position (1/s).
static const float FLUX_GAIN_SUIVI = 6.0f;
static const float FLUX_PAS_VITESSE = 80.0f;      // variation maximale par cycle, pas/s (40 avant le 2026-12-12 : 2000 pas/s2, suit l'acceleration)
// Acceleration du servo pendant le flux : 0 = maximale. La douceur vient
// des consignes du PC ; une rampe lente ferait freiner le servo avant
// chaque cible intermediaire.
static const uint8_t FLUX_ACCELERATION = 0;
// Rattrapage continu a l'arret : l'ecart restant (frottements, constate
// sur J4) decale peu a peu la cible (1/s), au plus de FLUX_CORRECTION_MAX_DEG.
static const float FLUX_GAIN_CORRECTION = 2.0f;
static const float FLUX_BANDE_CORRECTION_DEG = 0.15f;
static const float FLUX_CORRECTION_MAX_DEG = 3.0f;
static const float FLUX_ECART_DEPART_DEG = 2.0f;  // premiere consigne : pres de la position
static const float FLUX_ERREUR_MAX_DEG = 5.0f;    // ecart consigne / position = arret
static const float FLUX_SURVITESSE = 1.25f;       // consigne refusee au-dela de vmax x 1,25
static const int FLUX_BANDE_PAS = 1;              // a l'arret : pas d'ordre en dessous
// Anti stick-slip (2026-11-24) : sur le poignet a 3 deg/s, le servo restait
// bloque jusqu'a 2 s puis rattrapait d'un coup. En mouvement, la cible est
// decalee de cette valeur dans le sens de la vitesse, pour que la friction
// statique soit vaincue. A l'arret, rien ne change.
static const float FLUX_FROTTEMENT_DEG = 0.0f;    // 0 = neutralise. Essais du 2026-11-24 (demo a 0,5, arrets reels de J5 par passage) : sans 8, a 0,44 deg 36, a 0,88 deg 57
// Un ordre qui ferait repartir le servo en arriere de moins de cette distance
// en mouvement est remplace par un maintien sur place (pas de va-et-vient).
static const int32_t FLUX_RECUL_TOLERE_PAS = 0;    // 0 = neutralise (essaye a 4 avec la poussee : voir ci-dessus)
// Vitesse plancher envoyee en flux : 20 pas/s (MVT_VITESSE_MIN) = 1,76 deg/s,
// trop rapide pour de petits pas ; 6 pas/s = 0,53 deg/s.
static const uint16_t FLUX_VITESSE_MIN = 20;       // = MVT_VITESSE_MIN, valeur d'origine (essaye a 6 avec la poussee)
static const uint8_t FLUX_ECHECS_MAX = 5;         // echanges rates de suite = arret
static const uint8_t FLUX_TELEMETRIE_TOUS_LES = 2;
// Diagnostic du flux : une ligne "D;" par cycle (flux.cpp), rangee par la webapp dans
// logs/diag_servos_*.csv. false = aucune ligne en plus.
static const bool FLUX_DIAGNOSTIC = true;

}  // namespace servos
