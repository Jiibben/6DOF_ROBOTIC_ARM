// Encodeurs AS5600 des articulations, derriere le multiplexeur TCA9548A.
#pragma once

#include <Arduino.h>

namespace principal {

enum class Aimant { Ok, NonDetecte, TropLoin, TropPres };

struct LectureEncodeur {
  uint16_t brut;   // 0 a 4095 = 0 a 360 degres de l'articulation
  Aimant aimant;
  uint8_t gain;    // gain automatique, 0 a 128 en 3,3 V
};

void encodeursDemarrer();
bool multiplexeurPresent();
// false si le capteur ne repond pas. Une lecture avec Aimant::NonDetecte
// repond mais son angle n'est pas utilisable.
bool encodeurLire(uint8_t canal, LectureEncodeur &lecture);
// Lecture rapide pour le mode flux : etat et angle en un seul echange I2C,
// sans le gain (lecture.gain = 0).
bool encodeurLireRapide(uint8_t canal, LectureEncodeur &lecture);
const char *aimantTexte(Aimant a);
// Compteurs depuis le demarrage, pour le journal.
uint32_t encodeursNbLectures();
uint32_t encodeursNbEchecs();

}  // namespace principal
