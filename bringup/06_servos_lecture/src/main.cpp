// Test 6 : les servos ST3215 repondent-ils ?
//
// LECTURE SEULE. Ce programme n'envoie que des PING et des lectures de
// registres. Il n'active pas le couple, n'envoie aucune position et
// n'ecrit rien dans les servos.
//
// Protocole Feetech STS (software/research/st3215.md) :
//   demande : FF FF ID LONGUEUR INSTRUCTION parametres... SOMME
//   reponse : FF FF ID LONGUEUR ERREUR donnees... SOMME
//   LONGUEUR = nombre d'octets qui suivent (parametres + 2)
//   SOMME = complement a 1 de (ID + LONGUEUR + tout le reste), sur 8 bits
//   valeurs sur 2 octets : poids faible en premier.
// La liaison est a un seul fil : selon la carte, l'ESP32 peut relire sa
// propre demande. Une trame identique a la demande est donc ignoree.

#include <Arduino.h>
#include "config.h"

static const uint8_t PING = 0x01;
static const uint8_t LIRE = 0x02;

static HardwareSerial &bus = Serial2;
static bool echoVu = false;

static uint8_t somme(const uint8_t *p, size_t n) {
  uint8_t s = 0;
  for (size_t i = 0; i < n; i++) s += p[i];
  return ~s;
}

// Envoie une instruction et attend la reponse du servo. Renvoie le nombre
// d'octets de donnees recus (-1 si pas de reponse valide). erreur recoit
// l'octet d'etat du servo.
static int echanger(uint8_t id, uint8_t instr, const uint8_t *params, size_t np, uint8_t *donnees,
                    size_t maxDonnees, uint8_t &erreur) {
  uint8_t dem[16];
  size_t n = 0;
  dem[n++] = 0xFF;
  dem[n++] = 0xFF;
  dem[n++] = id;
  dem[n++] = np + 2;
  dem[n++] = instr;
  for (size_t i = 0; i < np; i++) dem[n++] = params[i];
  dem[n] = somme(dem + 2, n - 2);
  n++;

  while (bus.available()) bus.read();
  bus.write(dem, n);
  bus.flush();

  uint8_t buf[64];
  size_t recu = 0;
  uint32_t debut = millis();
  while (millis() - debut < ATTENTE_REPONSE_MS) {
    while (bus.available() && recu < sizeof(buf)) buf[recu++] = bus.read();
    // Chercher une trame complete et valide qui n'est pas notre demande.
    for (size_t i = 0; i + 5 < recu + 1 && i + 4 < recu; i++) {
      if (buf[i] != 0xFF || buf[i + 1] != 0xFF || buf[i + 2] == 0xFF) continue;
      uint8_t lon = buf[i + 3];
      if (lon < 2 || i + 4 + lon > recu) continue;
      if (somme(buf + i + 2, lon + 1) != buf[i + 3 + lon]) continue;
      size_t taille = 4 + lon;
      if (taille == n && memcmp(buf + i, dem, n) == 0) {
        echoVu = true;  // notre propre demande relue sur le fil
        continue;
      }
      if (buf[i + 2] != id) continue;
      erreur = buf[i + 4];
      size_t nd = lon - 2;
      if (nd > maxDonnees) nd = maxDonnees;
      memcpy(donnees, buf + i + 5, nd);
      return (int)nd;
    }
  }
  return -1;
}

static bool lire(uint8_t id, uint8_t adresse, uint8_t nb, uint8_t *donnees, uint8_t &erreur) {
  uint8_t p[2] = {adresse, nb};
  return echanger(id, LIRE, p, 2, donnees, nb, erreur) == nb;
}

static int16_t signe15(uint16_t v) {  // bit 15 = signe, le reste = valeur
  return (v & 0x8000) ? -(int16_t)(v & 0x7FFF) : (int16_t)v;
}

static void decrire(uint8_t id) {
  uint8_t d[20], err = 0;
  Serial.printf("--- Servo ID %d ---\n", id);
  if (lire(id, 3, 2, d, err)) Serial.printf("  modele : %d\n", d[0] | (d[1] << 8));
  if (lire(id, 9, 4, d, err))
    Serial.printf("  limites d'angle : %d a %d (0 a 4095 = 0 a 360 deg)\n", d[0] | (d[1] << 8),
                  d[2] | (d[3] << 8));
  if (lire(id, 33, 1, d, err)) Serial.printf("  mode : %d (0 = position)\n", d[0]);
  if (lire(id, 40, 1, d, err)) Serial.printf("  couple : %s\n", d[0] ? "ACTIVE" : "libre");
  // Registres 56 a 70 : position, vitesse, charge, tension, temperature,
  // ..., deplacement en cours (66), ..., courant (69-70).
  if (lire(id, 56, 15, d, err)) {
    uint16_t pos = d[0] | (d[1] << 8);
    Serial.printf("  position : %d (%.1f deg) | vitesse %d | charge %d\n", pos, pos * 360.0 / 4096.0,
                  signe15(d[2] | (d[3] << 8)), signe15(d[4] | (d[5] << 8)));
    Serial.printf("  tension : %.1f V | temperature : %d C | en mouvement : %s | courant (brut) : %d\n",
                  d[6] / 10.0, d[7], d[10] ? "oui" : "non", signe15(d[13] | (d[14] << 8)));
  } else {
    Serial.println("  lecture de l'etat : pas de reponse");
  }
  if (err) Serial.printf("  octet d'erreur du servo : 0x%02X\n", err);
}

void setup() {
  Serial.begin(DEBIT_SERIE);
  delay(500);
  Serial.println();
  Serial.println("=== Test 6 : servos ST3215, LECTURE SEULE ===");
  Serial.printf("RX = GPIO %d, TX = GPIO %d, %lu bauds\n", PIN_SERVO_RX, PIN_SERVO_TX,
                (unsigned long)DEBIT_SERVOS);
  bus.begin(DEBIT_SERVOS, SERIAL_8N1, PIN_SERVO_RX, PIN_SERVO_TX);
}

void loop() {
  static uint32_t prochain = 0;
  if ((int32_t)(millis() - prochain) < 0) return;
  prochain = millis() + PERIODE_MS;

  int trouves = 0;
  uint8_t d[4], err;
  for (uint8_t id = ID_MIN; id <= ID_MAX; id++) {
    if (echanger(id, PING, nullptr, 0, d, 0, err) < 0) continue;
    trouves++;
    decrire(id);
  }
  Serial.printf("%.0f s : %d servo(s) trouve(s) entre les ID %d et %d%s\n", millis() / 1000.0f,
                trouves, ID_MIN, ID_MAX, echoVu ? " (echo de nos demandes vu sur le fil)" : "");
  if (trouves == 0)
    Serial.println("  Verifier : 12 V sur la carte, servo branche, sinon broches RX/TX dans config.h");
  Serial.println("=== FIN TOUR ===");
}
