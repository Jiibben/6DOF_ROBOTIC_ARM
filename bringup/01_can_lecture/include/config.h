// Reglages du test 1. Tout ce qui peut changer est ici.
#pragma once

#include <Arduino.h>
#include "driver/twai.h"

// Cablage reel de Jibs (2026-11-17) : D5 sur la broche RX du module
// SN65HVD230, D4 sur sa broche TX. C'est l'inverse de FIRMWARE_PLAN.md
// (GPIO 5 = TX, GPIO 4 = RX).
// A CONFIRMER au premier essai : si aucune carte ne repond alors que le
// reste est bon, echanger ces deux valeurs avant de toucher aux fils.
static const gpio_num_t PIN_CAN_TX = GPIO_NUM_4;  // vers TX (CTX) du module
static const gpio_num_t PIN_CAN_RX = GPIO_NUM_5;  // vers RX (CRX) du module

// Debit du bus. 500 kbit/s = valeur d'usine des cartes Makerbase.
// Doit etre egal au reglage CanRate du menu de la carte.
#define CAN_TIMING TWAI_TIMING_CONFIG_500KBITS()

// ID CAN interroges a chaque cycle. Une carte neuve sort d'usine en ID 1.
static const uint8_t CAN_IDS[] = {1, 2, 3};

// Periode d'interrogation et delai d'attente d'une reponse.
static const uint32_t PERIODE_MS = 500;
static const uint32_t ATTENTE_REPONSE_MS = 30;

static const uint32_t DEBIT_SERIE = 115200;
