#include "sts.h"
#include "config.h"

namespace servos {

// Trame : FF FF ID LONGUEUR INSTRUCTION parametres... SOMME
// LONGUEUR = parametres + 2 ; SOMME = complement a 1 de la somme des octets
// depuis ID. Valeurs sur 2 octets : poids faible en premier.

static const uint8_t PING = 0x01;
static const uint8_t LIRE = 0x02;
static const uint8_t ECRIRE = 0x03;

static const uint8_t REG_DECALAGE = 31;      // decalage de position, 2 octets
static const uint8_t REG_MODE = 33;
static const uint8_t REG_COUPLE = 40;
static const uint8_t REG_ACCELERATION = 41;  // suivi de position, temps, vitesse
static const uint8_t REG_POSITION = 56;      // debut du bloc d'etat

static HardwareSerial &bus = Serial2;

void stsDemarrer() { bus.begin(DEBIT_SERVOS, SERIAL_8N1, PIN_SERVO_RX, PIN_SERVO_TX); }

static uint8_t somme(const uint8_t *p, size_t n) {
  uint8_t s = 0;
  for (size_t i = 0; i < n; i++) s += p[i];
  return ~s;
}

// Renvoie le nombre d'octets de donnees recus, ou -1 sans reponse valide.
static int echanger(uint8_t id, uint8_t instr, const uint8_t *params, size_t np, uint8_t *donnees,
                    size_t maxDonnees, uint8_t &erreur) {
  uint8_t dem[24];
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
  while (millis() - debut < STS_ATTENTE_MS) {
    while (bus.available() && recu < sizeof(buf)) buf[recu++] = bus.read();
    for (size_t i = 0; i + 5 < recu + 1 && i + 4 < recu; i++) {
      if (buf[i] != 0xFF || buf[i + 1] != 0xFF || buf[i + 2] != id) continue;
      uint8_t lon = buf[i + 3];
      if (lon < 2 || i + 4 + lon > recu) continue;
      if (somme(buf + i + 2, lon + 1) != buf[i + 3 + lon]) continue;
      // Ignorer notre propre demande si elle revient sur le fil.
      if ((size_t)(4 + lon) == n && memcmp(buf + i, dem, n) == 0) continue;
      erreur = buf[i + 4];
      size_t nd = lon - 2;
      if (nd > maxDonnees) nd = maxDonnees;
      if (nd) memcpy(donnees, buf + i + 5, nd);
      return (int)nd;
    }
  }
  return -1;
}

static bool lire(uint8_t id, uint8_t adresse, uint8_t nb, uint8_t *donnees, uint8_t &erreur) {
  uint8_t p[2] = {adresse, nb};
  for (int essai = 0; essai < 2; essai++)
    if (echanger(id, LIRE, p, 2, donnees, nb, erreur) == nb) return true;
  return false;
}

static bool ecrire(uint8_t id, uint8_t adresse, const uint8_t *valeurs, uint8_t nb) {
  uint8_t p[12], rien, erreur = 0;
  if (nb > 10) return false;
  p[0] = adresse;
  memcpy(p + 1, valeurs, nb);
  // Le servo accuse reception par une trame sans donnees.
  return echanger(id, ECRIRE, p, nb + 1, &rien, 0, erreur) == 0;
}

static int16_t signe15(uint16_t v) {  // bit 15 = signe, le reste = valeur
  return (v & 0x8000) ? -(int16_t)(v & 0x7FFF) : (int16_t)v;
}

bool stsPing(uint8_t id) {
  uint8_t rien, erreur;
  return echanger(id, PING, nullptr, 0, &rien, 0, erreur) == 0;
}

bool stsLireEtat(uint8_t id, EtatServo &e) {
  uint8_t d[16], err = 0;
  // Registres 56 a 66 : position, vitesse, charge, tension, temperature,
  // 64, 65, deplacement en cours.
  if (!lire(id, REG_POSITION, 11, d, err)) return false;
  e.position = (d[0] | (d[1] << 8)) & 0x0FFF;
  e.vitesse = signe15(d[2] | (d[3] << 8));
  // Charge : 0 a 1000 (dixiemes de pour cent du couple maximal), le bit 10
  // donne le sens (constate : 1088 = 64 dans le sens negatif).
  uint16_t ch = d[4] | (d[5] << 8);
  e.charge = (ch & 0x0400) ? -(int16_t)(ch & 0x03FF) : (int16_t)(ch & 0x03FF);
  e.tension = d[6] / 10.0f;
  e.temperature = d[7];
  e.enMouvement = d[10] != 0;
  e.erreur = err;
  uint8_t v;
  if (!lire(id, REG_COUPLE, 1, &v, err)) return false;
  e.couple = v != 0;
  if (!lire(id, REG_MODE, 1, &v, err)) return false;
  e.mode = v;
  return true;
}

bool stsLirePosition(uint8_t id, uint16_t &position) {
  uint8_t d[2], err = 0;
  if (!lire(id, REG_POSITION, 2, d, err)) return false;
  position = (d[0] | (d[1] << 8)) & 0x0FFF;
  return true;
}

bool stsLireMouvement(uint8_t id, uint16_t &position, int16_t &vitesse, int16_t &charge) {
  uint8_t d[6], err = 0;
  if (!lire(id, REG_POSITION, 6, d, err)) return false;
  position = (d[0] | (d[1] << 8)) & 0x0FFF;
  vitesse = signe15(d[2] | (d[3] << 8));
  uint16_t ch = d[4] | (d[5] << 8);
  charge = (ch & 0x0400) ? -(int16_t)(ch & 0x03FF) : (int16_t)(ch & 0x03FF);
  return true;
}

bool stsAllerA(uint8_t id, uint16_t position, uint16_t vitesse, uint8_t acceleration) {
  if (position > 4095) return false;
  // Une vitesse 0 peut signifier « sans limite » chez le servo : jamais envoyee.
  if (vitesse == 0) vitesse = 1;
  uint8_t v[7] = {acceleration, (uint8_t)(position & 0xFF), (uint8_t)(position >> 8), 0, 0,
                  (uint8_t)(vitesse & 0xFF), (uint8_t)(vitesse >> 8)};
  return ecrire(id, REG_ACCELERATION, v, 7);
}

bool stsCouple(uint8_t id, bool actif) {
  uint8_t v = actif ? 1 : 0;
  return ecrire(id, REG_COUPLE, &v, 1);
}

// Fonction "position milieu" des servos STS : ecrire 128 dans le registre
// du couple (software/research/st3215.md). Jamais essayee avant le
// 2026-11-18 sur ces servos : l'appelant verifie le resultat.
bool stsRecentrer(uint8_t id) {
  uint8_t v = 128;
  return ecrire(id, REG_COUPLE, &v, 1);
}

bool stsLireDecalage(uint8_t id, int16_t &decalage) {
  uint8_t d[2], err = 0;
  if (!lire(id, REG_DECALAGE, 2, d, err)) return false;
  uint16_t v = d[0] | (d[1] << 8);
  // Bit 11 = signe, le reste = valeur (codage Feetech du registre 31).
  decalage = (v & 0x0800) ? -(int16_t)(v & 0x07FF) : (int16_t)(v & 0x07FF);
  return true;
}

// Gains internes de la boucle de position (EPROM) : Kp registre 21, Kd 22.
// Ecriture : deverrouiller (registre 55 = 0), ecrire, reverrouiller (= 1).
static const uint8_t REG_KP = 21;
static const uint8_t REG_VERROU = 55;

bool stsLireKp(uint8_t id, uint8_t &kp) {
  uint8_t err = 0;
  return lire(id, REG_KP, 1, &kp, err);
}

bool stsEcrireKp(uint8_t id, uint8_t kp) {
  uint8_t deverrou = 0, verrou = 1;
  if (!ecrire(id, REG_VERROU, &deverrou, 1)) return false;
  bool ok = ecrire(id, REG_KP, &kp, 1);
  ecrire(id, REG_VERROU, &verrou, 1);
  return ok;
}

}  // namespace servos
