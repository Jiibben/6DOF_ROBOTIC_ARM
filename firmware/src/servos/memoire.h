// Zeros et limites des axes, gardes dans la memoire permanente de l'ESP32
// (ils survivent a une coupure et a un flash).
#pragma once

#include <Arduino.h>

namespace servos {

void memoireCharger();

// Zero : position brute du servo (0 a 4095) quand l'axe est a 0 degre.
bool zeroDefini(size_t axe);
uint16_t zeroValeur(size_t axe);
bool zeroEnregistrer(size_t axe, uint16_t brut);
// Angle de l'axe en degres (-180 a +180) pour une position brute du servo.
bool angleAxe(size_t axe, uint16_t brut, float &degres);
// Position brute du servo pour un angle de l'axe. false si le zero manque
// ou si la position sort de la plage du servo (voir SERVO_BRUT_MIN / MAX).
bool brutPourAngle(size_t axe, float degres, uint16_t &brut);

// Limites apprises, en degres par rapport au zero. cote : 0 basse, 1 haute.
bool limiteDefinie(size_t axe, int cote);
float limiteValeur(size_t axe, int cote);
bool limiteEnregistrer(size_t axe, int cote, float degres);

}  // namespace servos
