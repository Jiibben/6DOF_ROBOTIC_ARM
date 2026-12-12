// Servos Feetech / Waveshare ST3215 (protocole STS) sur un bus serie a un fil.
// Registres et protocole : software/research/st3215.md.
#pragma once

#include <Arduino.h>

namespace servos {

struct EtatServo {
  uint16_t position;    // 0 a 4095 = 0 a 360 degres
  int16_t vitesse;      // pas par seconde
  int16_t charge;       // signe, en dixiemes de pour cent du couple maximal
  float tension;        // volts
  uint8_t temperature;  // degres C
  bool enMouvement;
  bool couple;          // vrai = tenu
  uint8_t mode;         // 0 = position
  uint8_t erreur;       // octet d'etat renvoye par le servo, 0 = rien
};

void stsDemarrer();
bool stsPing(uint8_t id);
bool stsLireEtat(uint8_t id, EtatServo &etat);
// Position seule (0 a 4095), en un echange : pour le suivi rapide.
bool stsLirePosition(uint8_t id, uint16_t &position);
// Position, vitesse (pas/s, signee) et charge (0,1 %, signee) en un echange.
bool stsLireMouvement(uint8_t id, uint16_t &position, int16_t &vitesse, int16_t &charge);
// Consigne de position avec vitesse et acceleration. Sur ces servos, une
// consigne active le couple.
bool stsAllerA(uint8_t id, uint16_t position, uint16_t vitesse, uint8_t acceleration);
// Couple actif (tenu) ou coupe (libre).
bool stsCouple(uint8_t id, bool actif);
// Recentrage : la position actuelle du servo devient le milieu de sa plage
// (2048). Le servo enregistre un decalage dans sa memoire (registre 31).
// Ecrit dans la memoire du servo. decalage recoit la valeur relue.
bool stsRecentrer(uint8_t id);
bool stsLireDecalage(uint8_t id, int16_t &decalage);
// Kp de la boucle de position (registre 21, EPROM). Ecriture relue par l'appelant.
bool stsLireKp(uint8_t id, uint8_t &kp);
bool stsEcrireKp(uint8_t id, uint8_t kp);

}  // namespace servos
