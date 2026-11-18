// Reglages du test 5. Tout ce qui peut changer est ici.
#pragma once

#include <Arduino.h>
#include "driver/twai.h"

// Cablage valide par le test 1 (2026-11-17) : D4 vers TX du module
// SN65HVD230, D5 vers RX.
static const gpio_num_t PIN_CAN_TX = GPIO_NUM_4;
static const gpio_num_t PIN_CAN_RX = GPIO_NUM_5;
#define CAN_TIMING TWAI_TIMING_CONFIG_500KBITS()

// Cartes presentes sur le bus (test 1) : 1 = 42D, 2 et 3 = 57D.
static const uint8_t CAN_IDS[] = {1, 2, 3};

// I2C vers le multiplexeur TCA9548A et les AS5600 (valide par le test 3).
static const int PIN_SDA = 21;
static const int PIN_SCL = 22;
static const uint32_t I2C_HZ = 100000;
static const uint16_t I2C_DELAI_MS = 50;
static const uint8_t ADR_MUX = 0x70;
static const uint8_t ADR_AS5600 = 0x36;

// Canal du multiplexeur pour l'encodeur de chaque ID, dans l'ordre de
// CAN_IDS : J1 = canal 5, J2 = canal 6, J3 = canal 7 (verifie a la main).
// Suppose ID 1 = J1, ID 2 = J2, ID 3 = J3 : le test le confirme, puisque
// l'encodeur de l'axe doit bouger avec son moteur.
static const uint8_t CANAL_ENCODEUR[] = {5, 6, 7};

// --- Limites du test. Le programme refuse tout ordre qui les depasse. ---

// Deplacement en points du capteur de la carte : 16384 points = 1 tour
// de l'arbre MOTEUR (avant reducteur et courroie).
// Avec les reductions du plan (A CONFIRMER) : 1 tour moteur = environ
// 10 deg sur J1 (36,25:1), 4 deg sur J2 (88:1), 10 deg sur J3 (~36:1).
static const int32_t DEPLACEMENT_DEFAUT = 16384;  // 1 tour moteur
static const int32_t DEPLACEMENT_MAX = 49152;     // 3 tours moteur

// Vitesse de l'arbre moteur, en tours par minute, et rampe.
// acc = 2 : environ 79 tr/min par seconde (rampe la plus douce utile).
static const uint16_t VITESSE_TR_MIN = 30;
static const uint8_t ACCELERATION = 2;

// Ecart tolere entre le deplacement demande et le deplacement mesure.
static const int32_t TOLERANCE_POINTS = 300;  // environ 6,6 degres moteur

// Garde-fou des deplacements absolus : si le moteur s'eloigne de son point
// de depart de plus que le deplacement prevu + cette marge, arret immediat.
static const int32_t MARGE_DEPASSEMENT = 2000;  // environ 44 degres moteur

// Pause entre l'aller et le retour.
static const uint32_t PAUSE_MS = 1000;

static const uint32_t ATTENTE_REPONSE_MS = 30;
static const uint32_t DEBIT_SERIE = 115200;
