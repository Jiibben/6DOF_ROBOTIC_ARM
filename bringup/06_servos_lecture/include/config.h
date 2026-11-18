// Reglages du test 6. Tout ce qui peut changer est ici.
#pragma once

#include <Arduino.h>

// Liaison des servos sur la carte Waveshare "Servo Driver with ESP32".
// Source : manuel Waveshare ST3215 (software/research/st3215.md, [S15]) :
// GPIO 18 = RX, GPIO 19 = TX, 1 000 000 bauds.
// A CONFIRMER par ce test : si aucun servo ne repond, c'est le premier
// reglage a remettre en question.
static const int PIN_SERVO_RX = 18;
static const int PIN_SERVO_TX = 19;
static const uint32_t DEBIT_SERVOS = 1000000;

// ID cherches sur le bus. Un ST3215 neuf sort d'usine avec l'ID 1.
static const uint8_t ID_MIN = 0;
static const uint8_t ID_MAX = 20;

static const uint32_t ATTENTE_REPONSE_MS = 8;
static const uint32_t PERIODE_MS = 1000;
static const uint32_t DEBIT_SERIE = 115200;
