// Test 1 : le bus CAN est-il vivant ?
//
// LECTURE SEULE. Ce programme n'envoie que des demandes de lecture aux
// cartes Makerbase MKS SERVO42D / 57D. Il n'active aucun moteur, n'envoie
// aucune commande de mouvement et ne modifie aucun reglage.
//
// Trames (manuel "MKS SERVO42D/57D CAN User Manual V1.0.9", resume dans
// software/research/mks_can.md) :
//   demande : ID = ID de la carte, donnees = [code, somme]
//   reponse : ID = ID de la carte, donnees = [code, valeurs..., somme]
//   somme   = (ID + tous les octets precedents) & 0xFF
//   valeurs sur plusieurs octets : poids fort en premier.

#include <Arduino.h>
#include "driver/twai.h"
#include "config.h"

// Codes de lecture utilises (aucun code d'ecriture dans ce fichier).
static const uint8_t LIRE_POSITION = 0x31;   // position cumulee, 16384 par tour
static const uint8_t LIRE_VERSION = 0x40;    // version et etat de calibration
static const uint8_t LIRE_ACTIVATION = 0x3A; // moteur active ou non
static const uint8_t LIRE_BLOCAGE = 0x3E;    // protection de blocage declenchee
static const uint8_t LIRE_ETAT = 0xF1;       // arret, acceleration, ...

static const size_t NB_IDS = sizeof(CAN_IDS) / sizeof(CAN_IDS[0]);
static bool dejaVu[NB_IDS];
static uint32_t cyclesSansReponse = 0;

// Trames recues que personne n'a demandees pendant le cycle en cours.
// On n'en affiche que quelques-unes : sur un bus sature, tout afficher
// bloquerait le programme.
static const uint32_t MAX_INATTENDUES_AFFICHEES = 4;
static const uint32_t SEUIL_TEMPETE = 20;
static uint32_t inattendues = 0;

static uint8_t somme(uint32_t id, const uint8_t *octets, size_t n) {
  uint32_t s = id;
  for (size_t i = 0; i < n; i++) s += octets[i];
  return (uint8_t)(s & 0xFF);
}

static void afficherTrame(const char *prefixe, const twai_message_t &m) {
  Serial.printf("%s ID=0x%03lX [%d]", prefixe, (unsigned long)m.identifier,
                m.data_length_code);
  for (int i = 0; i < m.data_length_code; i++) Serial.printf(" %02X", m.data[i]);
  Serial.println();
}

static void noterInattendue(const twai_message_t &m) {
  if (inattendues++ < MAX_INATTENDUES_AFFICHEES) afficherTrame("  inattendu :", m);
}

static bool demarrerCan() {
  twai_general_config_t g =
      TWAI_GENERAL_CONFIG_DEFAULT(PIN_CAN_TX, PIN_CAN_RX, TWAI_MODE_NORMAL);
  g.rx_queue_len = 16;
  twai_timing_config_t t = CAN_TIMING;
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  if (twai_driver_install(&g, &t, &f) != ESP_OK) return false;
  return twai_start() == ESP_OK;
}

// Envoie une demande de lecture et attend la reponse de la meme carte.
// Renvoie true si une reponse valide (bon ID, bon code, bonne somme) arrive.
static bool lire(uint8_t id, uint8_t code, twai_message_t &rep) {
  // Vider ce qui traine dans la file de reception, en l'affichant.
  // Borne : sur un bus sature la file ne se vide jamais.
  twai_message_t vieux;
  for (int i = 0; i < 32 && twai_receive(&vieux, 0) == ESP_OK; i++)
    noterInattendue(vieux);

  twai_message_t dem = {};
  dem.identifier = id;
  dem.data_length_code = 2;
  dem.data[0] = code;
  dem.data[1] = somme(id, dem.data, 1);
  if (twai_transmit(&dem, pdMS_TO_TICKS(10)) != ESP_OK) return false;

  uint32_t debut = millis();
  while (millis() - debut < ATTENTE_REPONSE_MS) {
    if (twai_receive(&rep, pdMS_TO_TICKS(5)) != ESP_OK) continue;
    if (rep.rtr || rep.extd || rep.identifier != id ||
        rep.data_length_code < 2 || rep.data[0] != code) {
      noterInattendue(rep);
      continue;
    }
    uint8_t n = rep.data_length_code;
    if (somme(id, rep.data, n - 1) != rep.data[n - 1]) {
      afficherTrame("  SOMME FAUSSE :", rep);
      return false;
    }
    return true;
  }
  return false;
}

// Position cumulee : entier signe sur 48 bits, poids fort en premier.
static int64_t position48(const twai_message_t &m) {
  uint64_t v = 0;
  for (int i = 1; i <= 6; i++) v = (v << 8) | m.data[i];
  if (v & 0x800000000000ULL) v |= 0xFFFF000000000000ULL;
  return (int64_t)v;
}

// Premiere fois qu'une carte repond : afficher son identite et son etat.
static void presenter(uint8_t id) {
  twai_message_t r;
  Serial.printf("--- Carte ID %d detectee ---\n", id);
  if (lire(id, LIRE_VERSION, r)) {
    afficherTrame("  version (brut) :", r);
    if (r.data_length_code >= 6)
      Serial.printf("  micrologiciel : V%d.%d.%d\n", r.data[2], r.data[3], r.data[4]);
    if (r.data_length_code >= 3) {
      uint8_t cal = r.data[1] >> 4;
      uint8_t carte = r.data[1] & 0x0F;
      Serial.printf("  calibree : %s | type de carte : %d (2 = 42D, 4 = 57D)\n",
                    cal == 1 ? "OUI" : "NON -> lancer Cal, moteur a vide", carte);
    }
  } else {
    Serial.println("  version : pas de reponse (micrologiciel ancien ?)");
  }
  if (lire(id, LIRE_ACTIVATION, r) && r.data_length_code >= 3)
    Serial.printf("  moteur active : %s\n", r.data[1] ? "OUI" : "non");
  if (lire(id, LIRE_BLOCAGE, r) && r.data_length_code >= 3)
    Serial.printf("  protection de blocage : %s\n",
                  r.data[1] ? "DECLENCHEE" : "non");
  if (lire(id, LIRE_ETAT, r) && r.data_length_code >= 3)
    Serial.printf("  etat : %d (1 = arret ; 0 = echec, normal hors mode bus SR_*)\n",
                  r.data[1]);
}

static const char *nomEtat(twai_state_t e) {
  switch (e) {
    case TWAI_STATE_RUNNING: return "actif";
    case TWAI_STATE_BUS_OFF: return "BUS COUPE (bus-off)";
    case TWAI_STATE_RECOVERING: return "en recuperation";
    case TWAI_STATE_STOPPED: return "arrete";
    default: return "?";
  }
}

// Surveille le bus, le relance s'il s'est coupe, affiche les compteurs.
static void surveillerBus(bool quelquUnRepond) {
  twai_status_info_t s;
  if (twai_get_status_info(&s) != ESP_OK) return;

  Serial.printf("  bus %s | err emission %lu | err reception %lu | "
                "trames perdues %lu | erreurs de bus %lu\n",
                nomEtat(s.state), (unsigned long)s.tx_error_counter,
                (unsigned long)s.rx_error_counter,
                (unsigned long)s.tx_failed_count,
                (unsigned long)s.bus_error_count);

  if (s.state == TWAI_STATE_BUS_OFF) {
    twai_initiate_recovery();
  } else if (s.state == TWAI_STATE_STOPPED) {
    twai_start();
  } else if (!quelquUnRepond && s.msgs_to_tx > 0) {
    // Personne n'acquitte : ne pas laisser la file d'emission se remplir.
    twai_clear_transmit_queue();
  }

  if (quelquUnRepond) {
    cyclesSansReponse = 0;
    return;
  }
  if (++cyclesSansReponse % 10 == 3) {
    Serial.println("  >> Aucune carte ne repond. A verifier, dans l'ordre :");
    Serial.println("     1. carte Makerbase alimentee en 24 V, ecran allume");
    Serial.println("     2. GND de l'ESP32 relie au GND du 24 V");
    Serial.println("     3. H sur H, L sur L ; environ 60 ohm entre H et L hors tension");
    Serial.println("     4. menu : CanRate = 500K, CanID present dans CAN_IDS");
    Serial.println("     5. echanger PIN_CAN_TX et PIN_CAN_RX dans config.h");
    if (s.tx_error_counter >= 96)
      Serial.println("     (err emission elevee = personne n'acquitte nos trames)");
  }
}

void setup() {
  Serial.begin(DEBIT_SERIE);
  delay(500);
  Serial.println();
  Serial.println("=== Test 1 : bus CAN Makerbase, LECTURE SEULE ===");
  Serial.printf("TX = GPIO %d, RX = GPIO %d, 500 kbit/s\n", PIN_CAN_TX, PIN_CAN_RX);
  if (!demarrerCan()) {
    Serial.println("ERREUR : le controleur CAN de l'ESP32 n'a pas demarre.");
    while (true) delay(1000);
  }
  Serial.println("Tourner l'arbre a la main : la position doit changer.");
}

void loop() {
  static uint32_t prochain = 0;
  if ((int32_t)(millis() - prochain) < 0) return;
  prochain = millis() + PERIODE_MS;

  bool quelquUnRepond = false;
  String ligne = String(millis() / 1000.0f, 1) + " s";

  for (size_t i = 0; i < NB_IDS; i++) {
    uint8_t id = CAN_IDS[i];
    twai_message_t r;
    if (lire(id, LIRE_POSITION, r) && r.data_length_code == 8) {
      quelquUnRepond = true;
      if (!dejaVu[i]) {
        dejaVu[i] = true;
        presenter(id);
      }
      int64_t p = position48(r);
      ligne += " | ID" + String(id) + " : " + String((long)p) + " (" +
               String(p * 360.0 / 16384.0, 1) + " deg)";
    } else {
      if (dejaVu[i]) Serial.printf("--- Carte ID %d ne repond plus ---\n", id);
      dejaVu[i] = false;
      ligne += " | ID" + String(id) + " : --";
    }
  }

  Serial.println(ligne);
  if (inattendues > 0)
    Serial.printf("  trames inattendues pendant ce cycle : %lu\n",
                  (unsigned long)inattendues);
  if (inattendues >= SEUIL_TEMPETE) {
    Serial.println("  >> BUS SATURE. Cause la plus probable : plusieurs cartes ont");
    Serial.println("     le meme CanID et se repondent entre elles sans fin.");
    Serial.println("     Donner un CanID different a chaque carte (menu), ou n'en");
    Serial.println("     alimenter qu'une seule.");
  }
  inattendues = 0;
  surveillerBus(quelquUnRepond);
}
