#include "encodeurs.h"
#include <Wire.h>
#include "config.h"

namespace principal {

// Registres AS5600 : 0x0B STATUS (bit 5 MD aimant detecte, bit 4 ML trop
// faible, bit 3 MH trop fort), 0x0C-0x0D RAW ANGLE, 0x1A AGC.

static uint32_t nbLectures = 0, nbEchecs = 0;

void encodeursDemarrer() {
  Wire.begin(PIN_SDA, PIN_SCL, I2C_HZ);
  Wire.setTimeOut(I2C_DELAI_MS);
}

bool multiplexeurPresent() {
  Wire.beginTransmission(ADR_MUX);
  return Wire.endTransmission() == 0;
}

static bool lireReg(uint8_t reg, uint8_t n, uint16_t &valeur) {
  Wire.beginTransmission(ADR_AS5600);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(ADR_AS5600, n) != n) return false;
  valeur = 0;
  for (uint8_t i = 0; i < n; i++) valeur = (valeur << 8) | Wire.read();
  return true;
}

bool encodeurLire(uint8_t canal, LectureEncodeur &lecture) {
  nbLectures++;
  uint16_t etat, brut, gain;
  Wire.beginTransmission(ADR_MUX);
  Wire.write((uint8_t)(1 << canal));
  bool ok = Wire.endTransmission() == 0 && lireReg(0x0B, 1, etat) && lireReg(0x0C, 2, brut) &&
            lireReg(0x1A, 1, gain);
  if (!ok) {
    nbEchecs++;
    return false;
  }
  lecture.brut = brut & 0x0FFF;
  lecture.gain = (uint8_t)gain;
  lecture.aimant = !(etat & 0x20)  ? Aimant::NonDetecte
                   : (etat & 0x10) ? Aimant::TropLoin
                   : (etat & 0x08) ? Aimant::TropPres
                                   : Aimant::Ok;
  return true;
}

bool encodeurLireRapide(uint8_t canal, LectureEncodeur &lecture) {
  nbLectures++;
  Wire.beginTransmission(ADR_MUX);
  Wire.write((uint8_t)(1 << canal));
  bool ok = Wire.endTransmission() == 0;
  uint8_t o[3] = {};
  if (ok) {
    // 0x0B STATUS puis 0x0C-0x0D RAW ANGLE : trois registres qui se suivent.
    Wire.beginTransmission(ADR_AS5600);
    Wire.write(0x0B);
    ok = Wire.endTransmission(false) == 0 && Wire.requestFrom(ADR_AS5600, (uint8_t)3) == 3;
    for (int i = 0; ok && i < 3; i++) o[i] = Wire.read();
  }
  if (!ok) {
    nbEchecs++;
    return false;
  }
  uint8_t etat = o[0];
  lecture.brut = ((uint16_t)o[1] << 8 | o[2]) & 0x0FFF;
  lecture.gain = 0;
  lecture.aimant = !(etat & 0x20)  ? Aimant::NonDetecte
                   : (etat & 0x10) ? Aimant::TropLoin
                   : (etat & 0x08) ? Aimant::TropPres
                                   : Aimant::Ok;
  return true;
}

const char *aimantTexte(Aimant a) {
  switch (a) {
    case Aimant::Ok: return "aimant OK";
    case Aimant::NonDetecte: return "aimant non detecte";
    case Aimant::TropLoin: return "aimant trop loin";
    case Aimant::TropPres: return "aimant trop pres";
  }
  return "?";
}

uint32_t encodeursNbLectures() { return nbLectures; }
uint32_t encodeursNbEchecs() { return nbEchecs; }

}  // namespace principal
