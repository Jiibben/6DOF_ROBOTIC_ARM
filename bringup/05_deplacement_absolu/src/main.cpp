// Test 5 : deplacement absolu (F5H) en plus du test 4. Un axe a la fois, moteur (bus CAN) et encodeur d'articulation
// (AS5600 en I2C) suivis ensemble.
//
// Au demarrage : aucune trame de mouvement ; le programme demande aux
// cartes de liberer les moteurs (elles les activent seules a la mise
// sous tension en mode SR_vFOC).
// Commandes sur le port serie (une par ligne) :
//   etat                 lit les cartes et les encodeurs, sans rien bouger
//   libre                desactive les trois moteurs
//   axe <id> [points]    UN axe : activation, aller, pause, retour,
//                        desactivation, avec releve moteur + encodeur.
//                        points : 16384 = 1 tour moteur, signe = sens,
//                        borne par DEPLACEMENT_MAX.
//   abs <id> [points]    meme sequence, mais avec des ordres de position
//                        ABSOLUE : cible = position lue + points, puis
//                        retour a la position lue au depart. Sert a savoir
//                        si l'echelle des ordres absolus est celle de la
//                        lecture (31H), en particulier sur l'ID 3.
// Pendant un mouvement, n'importe quel caractere recu arrete le moteur.
//
// Trames CAN : voir bringup/02_can_premier_mouvement et
// software/research/mks_can.md. AS5600 : voir bringup/03_encodeurs.

#include <Arduino.h>
#include <Wire.h>
#include "driver/twai.h"
#include "config.h"

// Lectures.
static const uint8_t LIRE_POSITION = 0x31;    // 16384 points par tour
static const uint8_t LIRE_VERSION = 0x40;
static const uint8_t LIRE_ACTIVATION = 0x3A;
static const uint8_t LIRE_BLOCAGE = 0x3E;
static const uint8_t LIRE_ETAT = 0xF1;        // 1 = arret
static const uint8_t RELIRE_REGLAGE = 0x00;   // relit un reglage (mode, courant)
static const uint8_t REGLAGE_MODE = 0x82;
static const uint8_t REGLAGE_COURANT = 0x83;
// Ordres. Aucun ne modifie un reglage enregistre dans la carte.
static const uint8_t ACTIVER = 0xF3;
static const uint8_t ARRET_URGENCE = 0xF7;
static const uint8_t DEPLACER_RELATIF = 0xF4; // deplacement relatif en points
static const uint8_t DEPLACER_ABSOLU = 0xF5;  // position absolue en points

static void afficherTrame(const char *prefixe, const twai_message_t &m) {
  Serial.printf("%s ID=0x%03lX [%d]", prefixe, (unsigned long)m.identifier,
                m.data_length_code);
  for (int i = 0; i < m.data_length_code; i++) Serial.printf(" %02X", m.data[i]);
  Serial.println();
}

static bool sommeValide(const twai_message_t &m) {
  if (m.data_length_code < 2) return false;
  uint32_t s = m.identifier;
  for (int i = 0; i < m.data_length_code - 1; i++) s += m.data[i];
  return (uint8_t)(s & 0xFF) == m.data[m.data_length_code - 1];
}

// Envoie [code, donnees..., somme] a la carte id.
static bool envoyer(uint8_t id, uint8_t code, const uint8_t *donnees, size_t n) {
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
  return twai_transmit(&m, pdMS_TO_TICKS(10)) == ESP_OK;
}

// Attend une trame valide de la carte id portant ce code.
static bool attendre(uint8_t id, uint8_t code, twai_message_t &rep, uint32_t delaiMs) {
  uint32_t debut = millis();
  while (millis() - debut < delaiMs) {
    if (twai_receive(&rep, pdMS_TO_TICKS(5)) != ESP_OK) continue;
    if (!rep.rtr && !rep.extd && rep.identifier == id && rep.data[0] == code &&
        sommeValide(rep))
      return true;
  }
  return false;
}

static void viderReception() {
  twai_message_t m;
  for (int i = 0; i < 32 && twai_receive(&m, 0) == ESP_OK; i++) {}
}

// Question simple : envoie, puis attend la reponse de meme code.
static bool demander(uint8_t id, uint8_t code, const uint8_t *donnees, size_t n,
                     twai_message_t &rep) {
  viderReception();
  if (!envoyer(id, code, donnees, n)) return false;
  return attendre(id, code, rep, ATTENTE_REPONSE_MS);
}

static bool lireOctet(uint8_t id, uint8_t code, uint8_t &valeur) {
  twai_message_t r;
  if (!demander(id, code, nullptr, 0, r) || r.data_length_code < 3) return false;
  valeur = r.data[1];
  return true;
}

static bool lirePosition(uint8_t id, int64_t &pos) {
  twai_message_t r;
  if (!demander(id, LIRE_POSITION, nullptr, 0, r) || r.data_length_code != 8)
    return false;
  uint64_t v = 0;
  for (int i = 1; i <= 6; i++) v = (v << 8) | r.data[i];
  if (v & 0x800000000000ULL) v |= 0xFFFF000000000000ULL;
  pos = (int64_t)v;
  return true;
}

static bool activer(uint8_t id, bool oui) {
  uint8_t d = oui ? 1 : 0;
  twai_message_t r;
  return demander(id, ACTIVER, &d, 1, r) && r.data_length_code >= 3 && r.data[1] == 1;
}

// Arret immediat puis moteur libre. Sans danger a 30 tr/min.
static void arreter(uint8_t id) {
  twai_message_t r;
  demander(id, ARRET_URGENCE, nullptr, 0, r);
  if (!activer(id, false)) activer(id, false);
}

static bool idConnu(uint8_t id) {
  for (uint8_t c : CAN_IDS)
    if (c == id) return true;
  return false;
}

// --- Encodeurs AS5600 derriere le multiplexeur ---

static uint32_t lecturesI2c = 0, echecsI2c = 0;

static bool canalDe(uint8_t id, uint8_t &canal) {
  for (size_t i = 0; i < sizeof(CAN_IDS); i++)
    if (CAN_IDS[i] == id) {
      canal = CANAL_ENCODEUR[i];
      return true;
    }
  return false;
}

static bool lireRegAs5600(uint8_t reg, uint8_t n, uint16_t &valeur) {
  Wire.beginTransmission(ADR_AS5600);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(ADR_AS5600, n) != n) return false;
  valeur = 0;
  for (uint8_t i = 0; i < n; i++) valeur = (valeur << 8) | Wire.read();
  return true;
}

// Angle brut de l'encodeur du canal donne : 0 a 4095 = 0 a 360 degres de
// l'ARTICULATION. Refuse la lecture si l'aimant n'est pas detecte.
static bool lireEncodeur(uint8_t canal, uint16_t &brut) {
  lecturesI2c++;
  uint16_t etat;
  Wire.beginTransmission(ADR_MUX);
  Wire.write((uint8_t)(1 << canal));
  bool ok = Wire.endTransmission() == 0 && lireRegAs5600(0x0B, 1, etat) && (etat & 0x20) &&
            lireRegAs5600(0x0C, 2, brut);
  if (!ok) echecsI2c++;
  brut &= 0x0FFF;
  return ok;
}

// Relit un reglage et affiche la premiere trame valide de la carte, quel
// que soit son code (le manuel ne precise pas le code de la reponse).
static void relireBrut(uint8_t id, uint8_t reglage, const char *titre) {
  viderReception();
  envoyer(id, RELIRE_REGLAGE, &reglage, 1);
  uint32_t debut = millis();
  twai_message_t m;
  while (millis() - debut < ATTENTE_REPONSE_MS) {
    if (twai_receive(&m, pdMS_TO_TICKS(5)) != ESP_OK) continue;
    if (m.identifier == id && sommeValide(m)) {
      afficherTrame(titre, m);
      return;
    }
  }
  Serial.printf("%s sans reponse\n", titre);
}

static void afficherEtat(uint8_t id) {
  twai_message_t r;
  uint8_t v;
  int64_t pos;
  Serial.printf("--- ID %d ---\n", id);
  if (!lirePosition(id, pos)) {
    Serial.println("  pas de reponse");
    return;
  }
  Serial.printf("  position : %ld (%.1f deg moteur)\n", (long)pos, pos * 360.0 / 16384.0);
  if (demander(id, LIRE_VERSION, nullptr, 0, r) && r.data_length_code >= 3)
    Serial.printf("  type %d (2 = 42D, 4 = 57D) | calibree : %s\n", r.data[1] & 0x0F,
                  (r.data[1] >> 4) == 1 ? "oui" : "NON");
  if (lireOctet(id, LIRE_ACTIVATION, v)) Serial.printf("  moteur active : %s\n", v ? "OUI" : "non");
  if (lireOctet(id, LIRE_BLOCAGE, v)) Serial.printf("  blocage : %s\n", v ? "OUI" : "non");
  if (lireOctet(id, LIRE_ETAT, v)) Serial.printf("  etat : %d (1 = arret)\n", v);
  // Relecture des reglages : format de reponse non verifie, affiche brut.
  relireBrut(id, REGLAGE_MODE, "  mode (brut, 05 = SR_vFOC) :");
  relireBrut(id, REGLAGE_COURANT, "  courant (brut, mA) :");
  uint8_t canal;
  uint16_t enc;
  if (canalDe(id, canal) && lireEncodeur(canal, enc))
    Serial.printf("  encodeur (canal %d) : %d (%.1f deg articulation)\n", canal, enc,
                  enc * 360.0 / 4096.0);
  else
    Serial.println("  encodeur : PAS DE LECTURE");
}

// Un deplacement relatif, suivi jusqu'a l'arret. Renvoie true si le moteur
// s'est arrete normalement ; mesure = deplacement reel lu sur la carte ;
// encPoints = deplacement de l'encodeur d'articulation (4096 par tour).
// Si absolu : "points" est la position cible (echelle de la lecture 31H)
// et l'ordre envoye est F5H ; sinon c'est un deplacement relatif F4H.
static bool deplacer(uint8_t id, uint8_t canal, int32_t points, int64_t &mesure,
                     int32_t &encPoints, bool absolu = false) {
  encPoints = 0;
  uint16_t encDernier, enc;
  if (!lireEncodeur(canal, encDernier)) {
    Serial.println("  ERREUR : encodeur illisible avant le depart");
    return false;
  }
  // Ajoute a encPoints le chemin parcouru depuis la lecture precedente,
  // en tenant compte du passage par zero.
  auto suivreEncodeur = [&]() {
    if (!lireEncodeur(canal, enc)) return false;
    int32_t d = (int32_t)enc - (int32_t)encDernier;
    if (d > 2048) d -= 4096;
    if (d < -2048) d += 4096;
    encPoints += d;
    encDernier = enc;
    return true;
  };
  int64_t depart;
  if (!lirePosition(id, depart)) {
    Serial.println("  ERREUR : position illisible avant le depart");
    return false;
  }

  uint8_t code = absolu ? DEPLACER_ABSOLU : DEPLACER_RELATIF;
  uint32_t brut = (uint32_t)points & 0xFFFFFF;  // entier signe sur 24 bits
  // Deplacement attendu, pour le delai et le garde-fou.
  int32_t prevu = absolu ? (int32_t)(points - depart) : points;
  uint8_t d[6] = {(uint8_t)((VITESSE_TR_MIN >> 8) & 0x0F), (uint8_t)(VITESSE_TR_MIN & 0xFF),
                  ACCELERATION, (uint8_t)(brut >> 16), (uint8_t)(brut >> 8), (uint8_t)brut};
  twai_message_t r;
  if (!demander(id, code, d, 6, r) || r.data_length_code < 3) {
    Serial.println("  ERREUR : pas de reponse a l'ordre de deplacement");
    return false;
  }
  if (r.data[1] != 1) {
    Serial.printf("  ERREUR : ordre refuse par la carte (code %d)\n", r.data[1]);
    return false;
  }

  // Duree prevue x2, plus 3 s de marge.
  uint32_t delai = 3000 + (uint32_t)(2.0 * abs(prevu) / 16384.0 * 60000.0 / VITESSE_TR_MIN);
  uint32_t debut = millis(), prochaineLecture = 0;
  int64_t pos = depart;
  bool fini = false, ok = false;

  while (!fini && millis() - debut < delai) {
    if (Serial.available()) {
      Serial.println("  ARRET demande par le port serie");
      break;
    }
    if (millis() >= prochaineLecture) {
      prochaineLecture = millis() + 100;
      envoyer(id, LIRE_POSITION, nullptr, 0);
    }
    twai_message_t m;
    if (twai_receive(&m, pdMS_TO_TICKS(10)) != ESP_OK) continue;
    if (m.identifier != id || !sommeValide(m)) continue;
    if (m.data[0] == LIRE_POSITION && m.data_length_code == 8) {
      uint64_t v = 0;
      for (int i = 1; i <= 6; i++) v = (v << 8) | m.data[i];
      if (v & 0x800000000000ULL) v |= 0xFFFF000000000000ULL;
      pos = (int64_t)v;
      if (llabs(pos - depart) > (int64_t)abs(prevu) + MARGE_DEPASSEMENT) {
        Serial.println("  DEPASSEMENT : le moteur va plus loin que prevu");
        break;
      }
      bool encOk = suivreEncodeur();
      Serial.printf("  %lu ms ; moteur %+ld ; encodeur %+ld%s\n",
                    (unsigned long)(millis() - debut), (long)(pos - depart), (long)encPoints,
                    encOk ? "" : " (lecture ratee)");
    } else if (m.data[0] == code && m.data_length_code >= 3) {
      // Deuxieme reponse de la carte : 2 = termine, 3 = fin de course, 0 = echec.
      fini = true;
      ok = (m.data[1] == 2);
      Serial.printf("  fin de deplacement signalee par la carte : code %d\n", m.data[1]);
    }
  }

  if (!fini) {
    Serial.println("  pas de fin signalee -> arret et desactivation");
    arreter(id);
  }
  delay(300);
  lirePosition(id, pos);
  mesure = pos - depart;
  suivreEncodeur();
  return ok;
}

static void bouger(uint8_t id, int32_t points) {
  uint8_t canalTest;
  uint16_t encTest;
  if (!idConnu(id)) {
    Serial.println("REFUS : ID absent de CAN_IDS");
    return;
  }
  if (!canalDe(id, canalTest) || !lireEncodeur(canalTest, encTest)) {
    Serial.println("REFUS : encodeur de cet axe illisible ou aimant non detecte");
    return;
  }
  if (points == 0 || abs(points) > DEPLACEMENT_MAX) {
    Serial.printf("REFUS : deplacement hors limites (1 a %ld points)\n", (long)DEPLACEMENT_MAX);
    return;
  }

  Serial.printf("=== Axe ID %d : %+ld points (%.1f deg moteur) a %d tr/min ===\n", id,
                (long)points, points * 360.0 / 16384.0, VITESSE_TR_MIN);

  // Verifications avant d'activer.
  twai_message_t r;
  uint8_t v;
  if (!demander(id, LIRE_VERSION, nullptr, 0, r) || r.data_length_code < 3) {
    Serial.println("REFUS : la carte ne repond pas");
    return;
  }
  if ((r.data[1] >> 4) != 1) {
    Serial.println("REFUS : carte non calibree");
    return;
  }
  if (!lireOctet(id, LIRE_BLOCAGE, v) || v != 0) {
    Serial.println("REFUS : protection de blocage declenchee ou illisible");
    return;
  }
  while (Serial.available()) Serial.read();

  if (!activer(id, true)) {
    Serial.println("ERREUR : activation refusee (mode SR_vFOC regle ?)");
    activer(id, false);
    return;
  }
  Serial.println("  moteur active");
  delay(300);

  uint8_t canal = 0;
  canalDe(id, canal);
  uint32_t echecsAvant = echecsI2c, lecturesAvant = lecturesI2c;
  int64_t aller = 0, retour = 0;
  int32_t encAller = 0, encRetour = 0;
  bool ok = deplacer(id, canal, points, aller, encAller);
  Serial.printf("  aller  : demande %+ld, moteur %+ld, encodeur %+ld (%.2f deg articulation)\n",
                (long)points, (long)aller, (long)encAller, encAller * 360.0 / 4096.0);
  if (ok) {
    delay(PAUSE_MS);
    ok = deplacer(id, canal, -points, retour, encRetour);
    Serial.printf("  retour : demande %+ld, moteur %+ld, encodeur %+ld (%.2f deg articulation)\n",
                  (long)-points, (long)retour, (long)encRetour, encRetour * 360.0 / 4096.0);
  }
  if (encAller != 0)
    Serial.printf("  reduction mesuree a l'aller : %.1f tours moteur pour 1 tour d'articulation"
                  " ; l'encodeur compte en sens %s de l'ordre\n",
                  fabs((points / 16384.0) / (encAller / 4096.0)),
                  ((points > 0) == (encAller > 0)) ? "IDENTIQUE" : "OPPOSE");
  Serial.printf("  ecart de l'articulation apres retour : %+ld points encodeur (%.2f deg)\n",
                (long)(encAller + encRetour), (encAller + encRetour) * 360.0 / 4096.0);
  Serial.printf("  lectures encodeur ratees : %lu sur %lu\n",
                (unsigned long)(echecsI2c - echecsAvant),
                (unsigned long)(lecturesI2c - lecturesAvant));

  bool libre = activer(id, false) || activer(id, false);
  Serial.println(libre ? "  moteur desactive" : "  ATTENTION : desactivation non confirmee");

  // Comparaison en valeur absolue : la lecture de l'ID 3 est de signe oppose.
  bool precis = ok && llabs(llabs(aller) - labs(points)) <= TOLERANCE_POINTS &&
                llabs(llabs(retour) - labs(points)) <= TOLERANCE_POINTS;
  Serial.printf("=== RESULTAT ID %d : %s ===\n", id,
                precis ? "OK" : (ok ? "ECART TROP GRAND" : "ECHEC"));
}

// Aller vers (position lue + points) puis retour a la position lue, avec
// des ordres de position absolue.
static void bougerAbsolu(uint8_t id, int32_t points) {
  uint8_t canal;
  uint16_t encTest;
  uint8_t v;
  twai_message_t r;
  int64_t p0;
  if (!idConnu(id) || !canalDe(id, canal) || !lireEncodeur(canal, encTest)) {
    Serial.println("REFUS : ID inconnu ou encodeur de cet axe illisible");
    return;
  }
  if (points == 0 || abs(points) > DEPLACEMENT_MAX) {
    Serial.printf("REFUS : deplacement hors limites (1 a %ld points)\n", (long)DEPLACEMENT_MAX);
    return;
  }
  if (!demander(id, LIRE_VERSION, nullptr, 0, r) || r.data_length_code < 3 ||
      (r.data[1] >> 4) != 1 || !lireOctet(id, LIRE_BLOCAGE, v) || v != 0 ||
      !lirePosition(id, p0)) {
    Serial.println("REFUS : carte muette, non calibree ou en blocage");
    return;
  }
  if (llabs(p0) + abs(points) > 4000000) {
    Serial.println("REFUS : position trop loin de zero pour un ordre sur 24 bits");
    return;
  }
  int32_t cible = (int32_t)p0 + points;
  Serial.printf("=== Absolu ID %d : lecture %ld, cible %ld (%+ld points) a %d tr/min ===\n", id,
                (long)p0, (long)cible, (long)points, VITESSE_TR_MIN);
  while (Serial.available()) Serial.read();

  if (!activer(id, true)) {
    Serial.println("ERREUR : activation refusee");
    activer(id, false);
    return;
  }
  Serial.println("  moteur active");
  delay(300);

  int64_t aller = 0, retour = 0;
  int32_t encAller = 0, encRetour = 0;
  bool ok = deplacer(id, canal, cible, aller, encAller, true);
  Serial.printf("  aller  : cible %ld, lecture %+ld depuis le depart, encodeur %+ld (%.2f deg)\n",
                (long)cible, (long)aller, (long)encAller, encAller * 360.0 / 4096.0);
  if (ok) {
    delay(PAUSE_MS);
    ok = deplacer(id, canal, (int32_t)p0, retour, encRetour, true);
    Serial.printf("  retour : cible %ld, lecture %+ld, encodeur %+ld (%.2f deg)\n", (long)p0,
                  (long)retour, (long)encRetour, encRetour * 360.0 / 4096.0);
  }
  bool libre = activer(id, false) || activer(id, false);
  Serial.println(libre ? "  moteur desactive" : "  ATTENTION : desactivation non confirmee");

  bool memeEchelle = ok && llabs(aller - points) <= TOLERANCE_POINTS;
  bool echelleOpposee = ok && llabs(aller + points) <= TOLERANCE_POINTS;
  Serial.printf("  echelle des ordres absolus : %s\n",
                memeEchelle ? "IDENTIQUE a la lecture (la lecture atteint la cible)"
                : echelleOpposee ? "OPPOSEE a la lecture (la lecture part a l'inverse)"
                                 : "INDETERMINEE");
  Serial.printf("=== RESULTAT ABSOLU ID %d : %s ===\n", id,
                !ok ? "ECHEC" : (memeEchelle || echelleOpposee) ? "OK" : "ECART TROP GRAND");
}

static void traiter(String ligne) {
  ligne.trim();
  if (ligne == "etat") {
    for (uint8_t id : CAN_IDS) afficherEtat(id);
    twai_status_info_t s;
    if (twai_get_status_info(&s) == ESP_OK)
      Serial.printf("bus : err emission %lu | err reception %lu | erreurs de bus %lu\n",
                    (unsigned long)s.tx_error_counter, (unsigned long)s.rx_error_counter,
                    (unsigned long)s.bus_error_count);
    Serial.println("=== FIN ETAT ===");
  } else if (ligne == "libre") {
    for (uint8_t id : CAN_IDS)
      Serial.printf("ID %d : %s\n", id, activer(id, false) ? "libre" : "pas de reponse");
    Serial.println("=== FIN LIBRE ===");
  } else if (ligne.startsWith("axe ")) {
    int id = 0;
    long points = DEPLACEMENT_DEFAUT;
    int n = sscanf(ligne.c_str(), "axe %d %ld", &id, &points);
    if (n < 1) {
      Serial.println("usage : axe <id> [points]");
      return;
    }
    bouger((uint8_t)id, (int32_t)points);
  } else if (ligne.startsWith("abs ")) {
    int id = 0;
    long points = DEPLACEMENT_DEFAUT;
    if (sscanf(ligne.c_str(), "abs %d %ld", &id, &points) < 1) {
      Serial.println("usage : abs <id> [points]");
      return;
    }
    bougerAbsolu((uint8_t)id, (int32_t)points);
  } else if (ligne.length() > 0) {
    Serial.println("commandes : etat | libre | axe <id> [points] | abs <id> [points]");
  }
}

void setup() {
  Serial.begin(DEBIT_SERIE);
  delay(500);
  Serial.println();
  Serial.println("=== Test 5 : relatif (axe) et absolu (abs), un axe. Rien ne bouge sans commande. ===");
  Wire.begin(PIN_SDA, PIN_SCL, I2C_HZ);
  Wire.setTimeOut(I2C_DELAI_MS);

  twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT(PIN_CAN_TX, PIN_CAN_RX, TWAI_MODE_NORMAL);
  g.rx_queue_len = 32;
  twai_timing_config_t t = CAN_TIMING;
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  if (twai_driver_install(&g, &t, &f) != ESP_OK || twai_start() != ESP_OK) {
    Serial.println("ERREUR : le controleur CAN de l'ESP32 n'a pas demarre.");
    while (true) delay(1000);
  }
  // Regle du projet : moteurs desactives au demarrage.
  for (uint8_t id : CAN_IDS) activer(id, false);
  Serial.println("commandes : etat | libre | axe <id> [points] | abs <id> [points]");
}

void loop() {
  static String ligne;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      traiter(ligne);
      ligne = "";
    } else if (ligne.length() < 40) {
      ligne += c;
    }
  }
  delay(5);
}
