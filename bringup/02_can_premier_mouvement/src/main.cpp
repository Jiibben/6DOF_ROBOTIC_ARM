// Test 2 : premier mouvement d'un moteur Makerbase par le bus CAN.
//
// Au demarrage : aucun moteur active, aucune trame de mouvement.
// Commandes sur le port serie (une par ligne) :
//   etat                  lit l'etat des cartes, sans rien bouger
//   bouge <id> [points]   UN moteur : activation, aller, pause, retour,
//                         desactivation. points : 16384 = 1 tour moteur,
//                         signe = sens, borne par DEPLACEMENT_MAX.
// Pendant un mouvement, n'importe quel caractere recu arrete le moteur.
//
// Trames (manuel "MKS SERVO42D/57D CAN User Manual V1.0.9", resume dans
// software/research/mks_can.md) :
//   ID = ID de la carte, donnees = [code, valeurs..., somme]
//   somme = (ID + tous les octets precedents) & 0xFF, poids fort en premier.

#include <Arduino.h>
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
}

// Un deplacement relatif, suivi jusqu'a l'arret. Renvoie true si le moteur
// s'est arrete normalement ; mesure = deplacement reel lu sur la carte.
static bool deplacer(uint8_t id, int32_t points, int64_t &mesure) {
  int64_t depart;
  if (!lirePosition(id, depart)) {
    Serial.println("  ERREUR : position illisible avant le depart");
    return false;
  }

  uint32_t brut = (uint32_t)points & 0xFFFFFF;  // entier signe sur 24 bits
  uint8_t d[6] = {(uint8_t)((VITESSE_TR_MIN >> 8) & 0x0F), (uint8_t)(VITESSE_TR_MIN & 0xFF),
                  ACCELERATION, (uint8_t)(brut >> 16), (uint8_t)(brut >> 8), (uint8_t)brut};
  twai_message_t r;
  if (!demander(id, DEPLACER_RELATIF, d, 6, r) || r.data_length_code < 3) {
    Serial.println("  ERREUR : pas de reponse a l'ordre de deplacement");
    return false;
  }
  if (r.data[1] != 1) {
    Serial.printf("  ERREUR : ordre refuse par la carte (code %d)\n", r.data[1]);
    return false;
  }

  // Duree prevue x2, plus 3 s de marge.
  uint32_t delai = 3000 + (uint32_t)(2.0 * abs(points) / 16384.0 * 60000.0 / VITESSE_TR_MIN);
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
      Serial.printf("  %lu ms : %+ld points\n", (unsigned long)(millis() - debut),
                    (long)(pos - depart));
    } else if (m.data[0] == DEPLACER_RELATIF && m.data_length_code >= 3) {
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
  delay(200);
  if (lirePosition(id, pos)) mesure = pos - depart;
  else mesure = pos - depart;
  return ok;
}

static void bouger(uint8_t id, int32_t points) {
  if (!idConnu(id)) {
    Serial.println("REFUS : ID absent de CAN_IDS");
    return;
  }
  if (points == 0 || abs(points) > DEPLACEMENT_MAX) {
    Serial.printf("REFUS : deplacement hors limites (1 a %ld points)\n", (long)DEPLACEMENT_MAX);
    return;
  }

  Serial.printf("=== Mouvement ID %d : %+ld points (%.1f deg moteur) a %d tr/min ===\n", id,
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

  int64_t aller = 0, retour = 0;
  bool ok = deplacer(id, points, aller);
  Serial.printf("  aller  : demande %+ld, mesure %+ld\n", (long)points, (long)aller);
  if (ok) {
    delay(PAUSE_MS);
    ok = deplacer(id, -points, retour);
    Serial.printf("  retour : demande %+ld, mesure %+ld\n", (long)-points, (long)retour);
  }

  bool libre = activer(id, false) || activer(id, false);
  Serial.println(libre ? "  moteur desactive" : "  ATTENTION : desactivation non confirmee");

  bool precis = ok && llabs(aller - points) <= TOLERANCE_POINTS &&
                llabs(retour + points) <= TOLERANCE_POINTS;
  Serial.printf("=== RESULTAT ID %d : %s ===\n", id,
                precis ? "OK" : (ok ? "ECART TROP GRAND" : "ECHEC"));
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
  } else if (ligne.startsWith("bouge ")) {
    int id = 0;
    long points = DEPLACEMENT_DEFAUT;
    int n = sscanf(ligne.c_str(), "bouge %d %ld", &id, &points);
    if (n < 1) {
      Serial.println("usage : bouge <id> [points]");
      return;
    }
    bouger((uint8_t)id, (int32_t)points);
  } else if (ligne.length() > 0) {
    Serial.println("commandes : etat | bouge <id> [points]");
  }
}

void setup() {
  Serial.begin(DEBIT_SERIE);
  delay(500);
  Serial.println();
  Serial.println("=== Test 2 : premier mouvement CAN. Rien ne bouge sans la commande 'bouge'. ===");

  twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT(PIN_CAN_TX, PIN_CAN_RX, TWAI_MODE_NORMAL);
  g.rx_queue_len = 32;
  twai_timing_config_t t = CAN_TIMING;
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  if (twai_driver_install(&g, &t, &f) != ESP_OK || twai_start() != ESP_OK) {
    Serial.println("ERREUR : le controleur CAN de l'ESP32 n'a pas demarre.");
    while (true) delay(1000);
  }
  Serial.println("commandes : etat | bouge <id> [points]");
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
