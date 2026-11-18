// Reglages du test 3. Tout ce qui peut changer est ici.
#pragma once

#include <Arduino.h>

// I2C vers le multiplexeur TCA9548A (FIRMWARE_PLAN.md, section 2).
static const int PIN_SDA = 21;
static const int PIN_SCL = 22;

// 100 kHz. A baisser a 10000 si les longs cables (J2, J3) n'ont pas leurs
// resistances de tirage et que les lectures echouent.
static const uint32_t I2C_HZ = 100000;
static const uint16_t I2C_DELAI_MS = 50;

static const uint8_t ADR_MUX = 0x70;     // A0, A1, A2 a GND
static const uint8_t ADR_AS5600 = 0x36;  // adresse fixe de l'AS5600

// Cablage reel (2026-11-17) : les trois AS5600 sont sur les canaux 5, 6
// et 7, pas 0, 1, 2 comme prevu dans FIRMWARE_PLAN.md.
// Correspondance verifiee en tournant chaque articulation a la main :
// J1 = canal 5, J2 = canal 6, J3 = canal 7.
static const uint8_t CANAUX[] = {5, 6, 7};
static const char *const NOMS[] = {"J1", "J2", "J3"};

static const uint32_t PERIODE_MS = 500;
static const uint32_t DEBIT_SERIE = 115200;
