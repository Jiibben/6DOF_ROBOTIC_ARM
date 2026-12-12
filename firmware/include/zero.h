// Zero de chaque articulation : valeur brute de l'encodeur AS5600 quand le
// bras est dans la pose de reference (bras tout droit, tous les angles a 0).
// Les zeros sont gardes dans la memoire permanente de l'ESP32 : ils
// survivent a une coupure de courant et a un nouveau flash.
#pragma once

#include <Arduino.h>

namespace principal {

void zerosCharger();
bool zeroDefini(size_t axe);
uint16_t zeroValeur(size_t axe);
// Enregistre un zero (0 a 4095) dans la memoire permanente.
bool zeroEnregistrer(size_t axe, uint16_t brut);
// Angle de l'articulation en degres, entre -180 et +180, a partir d'une
// lecture brute. Positif = sens d'un ordre moteur positif. false si le
// zero de cet axe n'est pas defini.
bool angleArticulation(size_t axe, uint16_t brut, float &degres);

// --- Limites d'angle apprises, en degres par rapport au zero ---
// cote : 0 = limite basse (angle negatif), 1 = limite haute.
bool limiteDefinie(size_t axe, int cote);
float limiteValeur(size_t axe, int cote);
bool limiteEnregistrer(size_t axe, int cote, float degres);

}  // namespace principal
