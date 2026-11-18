// Configuration unique du firmware des servos. Toute valeur reglable est ici.
// Origine : essais du 2026-11-18, FIRMWARE_PLAN.md section 27 et suivantes.
#pragma once

#include <Arduino.h>

// --- Liaison des servos sur la carte Waveshare (confirmee par essai) ---
static const int PIN_SERVO_RX = 18;
static const int PIN_SERVO_TX = 19;
static const uint32_t DEBIT_SERVOS = 1000000;
static const uint32_t STS_ATTENTE_MS = 8;   // delai d'une reponse
static const uint32_t DEBIT_SERIE = 115200;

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
    {"J4", 4, +1, 180.0f},  // rotation du poignet
    // CORRIGE par Jibs le 2026-11-18 : les ID 5 et 6 etaient inverses.
    // L'inclinaison du poignet est le servo 6, le porte-outil le servo 5.
    {"J5", 6, +1, 170.0f},  // inclinaison du poignet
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
// Vitesse en pas par seconde (4096 pas par tour) : 400 = environ 35 deg/s.
// Valeur de depart prudente, A AJUSTER apres essais.
static const uint16_t MVT_VITESSE = 400;
static const uint8_t MVT_ACCELERATION = 20;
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
