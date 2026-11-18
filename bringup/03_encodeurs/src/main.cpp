// Test 3 : les encodeurs AS5600 repondent-ils, et voient-ils leur aimant ?
//
// Lecture seule en I2C. Aucun moteur n'est commande.
// Au demarrage : recherche du multiplexeur, puis d'un AS5600 sur chacun
// des 8 canaux (pour reperer un encodeur branche sur le mauvais canal).
// Ensuite, toutes les 500 ms, une ligne par encodeur attendu.
//
// Registres AS5600 (fiche technique ams) :
//   0x0B STATUS    bit 5 MD = aimant detecte, bit 4 ML = trop faible (trop
//                  loin), bit 3 MH = trop fort (trop pres)
//   0x0C-0x0D RAW ANGLE, 12 bits : 0 a 4095 = 0 a 360 degres
//   0x1A AGC       gain automatique : 0 a 128 en 3,3 V, ideal vers le milieu
//   0x1B-0x1C MAGNITUDE

#include <Arduino.h>
#include <Wire.h>
#include "config.h"

static const size_t NB = sizeof(CANAUX) / sizeof(CANAUX[0]);
static uint32_t erreurs[NB];
static uint32_t lectures = 0;

static bool present(uint8_t adr) {
  Wire.beginTransmission(adr);
  return Wire.endTransmission() == 0;
}

static bool choisirCanal(uint8_t canal) {
  Wire.beginTransmission(ADR_MUX);
  Wire.write((uint8_t)(1 << canal));
  return Wire.endTransmission() == 0;
}

// Lit n octets (1 ou 2) a partir du registre reg de l'AS5600.
static bool lireReg(uint8_t reg, uint8_t n, uint16_t &valeur) {
  Wire.beginTransmission(ADR_AS5600);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(ADR_AS5600, n) != n) return false;
  valeur = 0;
  for (uint8_t i = 0; i < n; i++) valeur = (valeur << 8) | Wire.read();
  return true;
}

static void recherche() {
  Serial.println("--- Recherche ---");
  if (!present(ADR_MUX)) {
    Serial.println("ERREUR : multiplexeur absent a l'adresse 0x70.");
    Serial.println("  Verifier : VIN en 3,3 V, GND, SDA sur D21, SCL sur D22,");
    Serial.println("  A0 A1 A2 a GND.");
    if (present(ADR_AS5600))
      Serial.println("  Un AS5600 repond en direct : encodeur branche sans multiplexeur ?");
    return;
  }
  Serial.println("multiplexeur : OK (0x70)");
  for (uint8_t c = 0; c < 8; c++) {
    if (!choisirCanal(c)) {
      Serial.printf("canal %d : selection impossible\n", c);
      continue;
    }
    Serial.printf("canal %d : %s\n", c, present(ADR_AS5600) ? "AS5600 present" : "rien");
  }
}

void setup() {
  Serial.begin(DEBIT_SERIE);
  delay(500);
  Serial.println();
  Serial.println("=== Test 3 : encodeurs AS5600, LECTURE SEULE ===");
  Wire.begin(PIN_SDA, PIN_SCL, I2C_HZ);
  Wire.setTimeOut(I2C_DELAI_MS);
  recherche();
  Serial.println("Tourner chaque articulation a la main : l'angle doit changer.");
}

void loop() {
  static uint32_t prochain = 0;
  if ((int32_t)(millis() - prochain) < 0) return;
  prochain = millis() + PERIODE_MS;
  lectures++;

  // Nouvelle recherche toutes les 20 lectures tant que rien ne repond.
  static bool quelquUn = false;
  if (!quelquUn && lectures % 20 == 0) recherche();
  quelquUn = false;

  Serial.printf("%.1f s\n", millis() / 1000.0f);
  for (size_t i = 0; i < NB; i++) {
    uint16_t etat, brut, agc, force;
    bool ok = choisirCanal(CANAUX[i]) && lireReg(0x0B, 1, etat) && lireReg(0x0C, 2, brut) &&
              lireReg(0x1A, 1, agc) && lireReg(0x1B, 2, force);
    if (!ok) {
      erreurs[i]++;
      Serial.printf("  %s (canal %d) : PAS DE REPONSE | echecs %lu / %lu\n", NOMS[i], CANAUX[i],
                    (unsigned long)erreurs[i], (unsigned long)lectures);
      continue;
    }
    quelquUn = true;
    brut &= 0x0FFF;
    const char *aimant = !(etat & 0x20)  ? "AIMANT NON DETECTE"
                         : (etat & 0x10) ? "aimant trop loin"
                         : (etat & 0x08) ? "aimant trop pres"
                                         : "aimant OK";
    Serial.printf("  %s (canal %d) : %4d (%5.1f deg) | %s | gain %d | force %d | echecs %lu / %lu\n",
                  NOMS[i], CANAUX[i], brut, brut * 360.0 / 4096.0, aimant, agc, force & 0x0FFF,
                  (unsigned long)erreurs[i], (unsigned long)lectures);
  }
}
