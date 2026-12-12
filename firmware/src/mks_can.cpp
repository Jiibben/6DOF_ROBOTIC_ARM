#include "mks_can.h"
#include "config.h"

namespace principal {

// Trame : ID = ID de la carte, donnees = [code, valeurs..., somme],
// somme = (ID + octets precedents) & 0xFF, poids fort en premier.
// La reponse porte le meme ID et le meme code que la question.

static const uint8_t LIRE_POSITION = 0x31;
static const uint8_t LIRE_ACTIVATION = 0x3A;
static const uint8_t LIRE_BLOCAGE = 0x3E;
static const uint8_t LIRE_VERSION = 0x40;
static const uint8_t RELIRE_REGLAGE = 0x00;
static const uint8_t REGLAGE_MODE = 0x82;
static const uint8_t REGLAGE_COURANT = 0x83;
static const uint8_t ACTIVER = 0xF3;
static const uint8_t DEPLACER_RELATIF = 0xF4;
static const uint8_t DEPLACER_ABSOLU = 0xF5;
static const uint8_t ARRET_URGENCE = 0xF7;
static const uint8_t REGLAGE_PID = 0x96;

bool canDemarrer() {
  twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT(PIN_CAN_TX, PIN_CAN_RX, TWAI_MODE_NORMAL);
  g.rx_queue_len = 32;
  twai_timing_config_t t = CAN_TIMING;
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  return twai_driver_install(&g, &t, &f) == ESP_OK && twai_start() == ESP_OK;
}

EtatBusCan canEtat() {
  EtatBusCan e = {};
  twai_status_info_t s;
  if (twai_get_status_info(&s) != ESP_OK) return e;
  e.actif = s.state == TWAI_STATE_RUNNING;
  e.erreursEmission = s.tx_error_counter;
  e.erreursReception = s.rx_error_counter;
  e.erreursBus = s.bus_error_count;
  return e;
}

void canEntretenir() {
  twai_status_info_t s;
  if (twai_get_status_info(&s) != ESP_OK) return;
  if (s.state == TWAI_STATE_BUS_OFF) twai_initiate_recovery();
  else if (s.state == TWAI_STATE_STOPPED) twai_start();
  // Personne n'acquitte (cartes hors tension) : ne pas laisser la file
  // d'emission se remplir de vieilles demandes.
  else if (s.msgs_to_tx > 2) twai_clear_transmit_queue();
}

static bool sommeValide(const twai_message_t &m) {
  if (m.data_length_code < 2) return false;
  uint32_t s = m.identifier;
  for (int i = 0; i < m.data_length_code - 1; i++) s += m.data[i];
  return (uint8_t)(s & 0xFF) == m.data[m.data_length_code - 1];
}

// Envoie [code, donnees..., somme] et attend la premiere trame valide de
// cette carte dont le premier octet vaut codeReponse.
static bool echanger(uint8_t id, uint8_t code, const uint8_t *donnees, size_t n,
                     uint8_t codeReponse, twai_message_t &rep, uint32_t attenteMs = CAN_ATTENTE_MS) {
  twai_message_t vieux;
  for (int i = 0; i < 32 && twai_receive(&vieux, 0) == ESP_OK; i++) {}

  twai_message_t m = {};
  m.identifier = id;
  m.data_length_code = n + 2;
  m.data[0] = code;
  uint32_t s = id + code;
  for (size_t i = 0; i < n; i++) {
    m.data[1 + i] = donnees[i];
    s += donnees[i];
  }
  m.data[1 + n] = (uint8_t)(s & 0xFF);
  if (twai_transmit(&m, pdMS_TO_TICKS(10)) != ESP_OK) return false;

  uint32_t debut = millis();
  while (millis() - debut < attenteMs) {
    if (twai_receive(&rep, pdMS_TO_TICKS(attenteMs < 5 ? attenteMs : 5)) != ESP_OK) continue;
    if (!rep.rtr && !rep.extd && rep.identifier == id && rep.data[0] == codeReponse &&
        sommeValide(rep))
      return true;
  }
  return false;
}

static bool lireOctet(uint8_t id, uint8_t code, uint8_t &valeur) {
  twai_message_t r;
  if (!echanger(id, code, nullptr, 0, code, r) || r.data_length_code < 3) return false;
  valeur = r.data[1];
  return true;
}

bool mksLireInfos(uint8_t id, InfosCarte &infos) {
  twai_message_t r;
  if (!echanger(id, LIRE_VERSION, nullptr, 0, LIRE_VERSION, r) || r.data_length_code < 6)
    return false;
  infos.calibree = (r.data[1] >> 4) == 1;
  infos.type = r.data[1] & 0x0F;
  infos.version[0] = r.data[2];
  infos.version[1] = r.data[3];
  infos.version[2] = r.data[4];
  return true;
}

bool mksLirePosition(uint8_t id, int64_t &points) {
  twai_message_t r;
  if (!echanger(id, LIRE_POSITION, nullptr, 0, LIRE_POSITION, r) || r.data_length_code != 8)
    return false;
  uint64_t v = 0;
  for (int i = 1; i <= 6; i++) v = (v << 8) | r.data[i];
  if (v & 0x800000000000ULL) v |= 0xFFFF000000000000ULL;  // signe sur 48 bits
  points = (int64_t)v;
  return true;
}

bool mksLireActive(uint8_t id, bool &active) {
  uint8_t v;
  if (!lireOctet(id, LIRE_ACTIVATION, v)) return false;
  active = v != 0;
  return true;
}

bool mksLireBlocage(uint8_t id, bool &bloque) {
  uint8_t v;
  if (!lireOctet(id, LIRE_BLOCAGE, v)) return false;
  bloque = v != 0;
  return true;
}

// La relecture d'un reglage repond avec le code du reglage (constate).
bool mksLireMode(uint8_t id, uint8_t &mode) {
  twai_message_t r;
  uint8_t quoi = REGLAGE_MODE;
  if (!echanger(id, RELIRE_REGLAGE, &quoi, 1, REGLAGE_MODE, r) || r.data_length_code != 3)
    return false;
  mode = r.data[1];
  return true;
}

// 83H avec un octet 00 en plus : plafond de courant NON sauvegarde (perdu a la
// coupure du 24 V). true si la carte repond 2 (regle, non sauvegarde) ou 1.
bool mksReglerCourant(uint8_t id, uint16_t mA) {
  twai_message_t r;
  uint8_t d[3] = {(uint8_t)(mA >> 8), (uint8_t)(mA & 0xFF), 0x00};
  return echanger(id, REGLAGE_COURANT, d, 3, REGLAGE_COURANT, r) && r.data_length_code >= 3 &&
         (r.data[1] == 2 || r.data[1] == 1);
}

bool mksLireCourant(uint8_t id, uint16_t &mA) {
  twai_message_t r;
  uint8_t quoi = REGLAGE_COURANT;
  if (!echanger(id, RELIRE_REGLAGE, &quoi, 1, REGLAGE_COURANT, r) || r.data_length_code != 4)
    return false;
  mA = ((uint16_t)r.data[1] << 8) | r.data[2];
  return true;
}

bool mksEcrirePid(uint8_t id, uint8_t quoi, uint16_t a, uint16_t b) {
  if (quoi > 1 || a > 1024 || b > 1024) return false;
  twai_message_t r;
  uint8_t d[5] = {quoi, (uint8_t)(a >> 8), (uint8_t)(a & 0xFF), (uint8_t)(b >> 8), (uint8_t)(b & 0xFF)};
  return echanger(id, REGLAGE_PID, d, 5, REGLAGE_PID, r) && r.data_length_code >= 3 && r.data[1] == 1;
}

bool mksRelirePid(uint8_t id, uint8_t quoi, uint16_t &a, uint16_t &b) {
  twai_message_t r;
  uint8_t d[2] = {REGLAGE_PID, quoi};
  if (!echanger(id, RELIRE_REGLAGE, d, 2, REGLAGE_PID, r) || r.data_length_code != 6) return false;
  a = ((uint16_t)r.data[1] << 8) | r.data[2];
  b = ((uint16_t)r.data[3] << 8) | r.data[4];
  return true;
}

bool mksActiver(uint8_t id, bool actif) {
  twai_message_t r;
  uint8_t d = actif ? 1 : 0;
  return echanger(id, ACTIVER, &d, 1, ACTIVER, r) && r.data_length_code >= 3 && r.data[1] == 1;
}

// Subdivision de chaque carte (84H), indexee par CanID. La vitesse envoyee est
// multipliee par subdivision / 16 : la doc calibre la vitesse sur 16 microsteps
// (RPM = vitesse x 16 / MStep pour 8 et 128). Pour 32 et 64, la doc dit
// "identique a 16" : c'est l'hypothese a verifier sur le bras.
// Non lue a la mise sous tension : remettre "microstep" apres chaque redemarrage.
static uint16_t subdivisionDe[4] = {16, 16, 16, 16};

static uint16_t vitesseEnvoyee(uint8_t id, uint16_t trMin) {
  uint16_t ms = (id < 4) ? subdivisionDe[id] : 16;
  uint32_t v = ((uint32_t)trMin * ms + 8) / 16;   // arrondi
  if (v < 1) v = 1;
  if (v > 0x0FFF) v = 0x0FFF;                       // champ de 12 bits
  return (uint16_t)v;
}

// 84H : subdivision (microsteps par pas). Le manuel accepte 1 a 256 ; on
// n'envoie ici que des puissances de 2 jusqu'a 128. true si la carte accepte.
bool mksSubdivision(uint8_t id, uint8_t n) {
  static const uint8_t SUBDIVISION = 0x84;
  twai_message_t r;
  uint8_t d = n;
  bool ok = echanger(id, SUBDIVISION, &d, 1, SUBDIVISION, r) && r.data_length_code >= 3 && r.data[1] == 1;
  if (ok && id < 4) subdivisionDe[id] = n;
  return ok;
}

bool mksDeplacerRelatif(uint8_t id, int32_t points, uint16_t trMin, uint8_t acc) {
  if (points == 0 || points > 8388607 || points < -8388607) return false;
  uint32_t brut = (uint32_t)points & 0xFFFFFF;  // entier signe sur 24 bits
  uint16_t v = vitesseEnvoyee(id, trMin);
  uint8_t d[6] = {(uint8_t)((v >> 8) & 0x0F), (uint8_t)(v & 0xFF), acc,
                  (uint8_t)(brut >> 16), (uint8_t)(brut >> 8), (uint8_t)brut};
  twai_message_t r;
  // Premiere reponse : 1 = deplacement commence.
  return echanger(id, DEPLACER_RELATIF, d, 6, DEPLACER_RELATIF, r) && r.data_length_code >= 3 &&
         r.data[1] == 1;
}

bool mksAttendreFin(uint8_t id, uint32_t delaiMs, uint8_t &code, bool &interrompu) {
  interrompu = false;
  uint32_t debut = millis();
  while (millis() - debut < delaiMs) {
    if (Serial.available()) {
      interrompu = true;
      return false;
    }
    twai_message_t m;
    if (twai_receive(&m, pdMS_TO_TICKS(10)) != ESP_OK) continue;
    if (m.identifier == id && m.data[0] == DEPLACER_RELATIF && m.data_length_code >= 3 &&
        sommeValide(m)) {
      code = m.data[1];
      return true;
    }
  }
  return false;
}

bool mksArreter(uint8_t id) {
  twai_message_t r;
  return echanger(id, ARRET_URGENCE, nullptr, 0, ARRET_URGENCE, r) && r.data_length_code >= 3 &&
         r.data[1] == 1;
}

int mksAllerAbsolu(uint8_t id, int32_t points, uint16_t trMin, uint8_t acc, uint32_t attenteMs) {
  // Vitesse 0 et position 0 ensemble = trame d'arret : jamais de vitesse 0.
  if (trMin == 0 || points > 8388607 || points < -8388607) return 0;
  uint32_t brut = (uint32_t)points & 0xFFFFFF;  // entier signe sur 24 bits
  uint16_t v = vitesseEnvoyee(id, trMin);
  uint8_t d[6] = {(uint8_t)((v >> 8) & 0x0F), (uint8_t)(v & 0xFF), acc,
                  (uint8_t)(brut >> 16), (uint8_t)(brut >> 8), (uint8_t)brut};
  twai_message_t r;
  if (!echanger(id, DEPLACER_ABSOLU, d, 6, DEPLACER_ABSOLU, r, attenteMs) || r.data_length_code < 3)
    return -1;
  // 1 = commence, 2 = termine, 5 = synchronise ; 0 = echec, 3 = fin de course.
  return (r.data[1] == 0 || r.data[1] == 3) ? 0 : 1;
}

}  // namespace principal
