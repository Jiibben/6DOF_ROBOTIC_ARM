#include "reglages.h"
#include <Preferences.h>
#include "config.h"
#include "mks_can.h"

namespace principal {

// Bornes acceptees : de quoi essayer, sans valeur absurde.
static const float SUIVI_MAX = 20.0f;
static const float CORRECTION_MAX = 10.0f;
static const float FILTRE_MIN_HZ = 2.0f, FILTRE_MAX_HZ = 20.0f;  // ou 0 = coupe

static Preferences memoire;
static uint8_t acceleration = FLUX_ACCELERATION;
static float suivi[NB_AXES];
static float correction[NB_AXES];
static float filtre[NB_AXES];
static float jeu[NB_AXES];
static bool table = TABLE_ENCODEURS_DEFAUT;
static uint16_t pid[NB_AXES][4];

static String cleSuivi(size_t i) { return String("rSuivi") + AXES[i].nom; }
static String cleCorrection(size_t i) { return String("rCorr") + AXES[i].nom; }
static String cleFiltre(size_t i) { return String("rFilt") + AXES[i].nom; }
static String cleJeu(size_t i) { return String("rJeu") + AXES[i].nom; }
static String clePid(size_t i) { return String("rPid") + AXES[i].nom; }

void reglagesCharger() {
  memoire.begin("bras6dof", true);
  acceleration = memoire.getUChar("rAcc", FLUX_ACCELERATION);
  table = memoire.getBool("rTable", TABLE_ENCODEURS_DEFAUT);
  for (size_t i = 0; i < NB_AXES; i++) {
    suivi[i] = memoire.getFloat(cleSuivi(i).c_str(), FLUX_GAIN_SUIVI_AXE[i]);
    correction[i] = memoire.getFloat(cleCorrection(i).c_str(), FLUX_GAIN_CORRECTION);
    filtre[i] = memoire.getFloat(cleFiltre(i).c_str(), 0.0f);
    jeu[i] = memoire.getFloat(cleJeu(i).c_str(), JEU_FLUX_DEG[i]);
    for (int k = 0; k < 4; k++) pid[i][k] = PID_CARTE[i][k];
    if (memoire.isKey(clePid(i).c_str())) memoire.getBytes(clePid(i).c_str(), pid[i], sizeof(pid[i]));
  }
  memoire.end();
}

uint8_t reglageAcceleration() { return acceleration; }
float reglageSuivi(size_t axe) { return axe < NB_AXES ? suivi[axe] : FLUX_GAIN_SUIVI; }

float reglageCorrection(size_t axe) { return axe < NB_AXES ? correction[axe] : FLUX_GAIN_CORRECTION; }
float reglageFiltre(size_t axe) { return axe < NB_AXES ? filtre[axe] : 0.0f; }
float reglageJeu(size_t axe) { return axe < NB_AXES ? jeu[axe] : 0.0f; }
bool reglageTable() { return table; }

// Vrai si les gains notes sont ceux du firmware (PID_CARTE de config.h).
static bool pidDefaut(size_t i) {
  for (int k = 0; k < 4; k++)
    if (pid[i][k] != PID_CARTE[i][k]) return false;
  return true;
}

// Vrai si les gains notes sont les defauts du manuel (rien a ecrire dans la carte).
static bool pidManuel(size_t i) {
  for (int k = 0; k < 4; k++)
    if (pid[i][k] != PID_DEFAUT[k]) return false;
  return true;
}

void pidNoter(size_t axe, const long gains[4]) {
  if (axe >= NB_AXES) return;
  for (int k = 0; k < 4; k++) pid[axe][k] = (uint16_t)gains[k];
  memoire.begin("bras6dof", false);
  if (pidDefaut(axe)) memoire.remove(clePid(axe).c_str());
  else memoire.putBytes(clePid(axe).c_str(), pid[axe], sizeof(pid[axe]));
  memoire.end();
}

bool pidGains(size_t axe, long gains[4]) {
  if (axe >= NB_AXES) return false;
  for (int k = 0; k < 4; k++) gains[k] = pid[axe][k];
  return !pidManuel(axe);
}

String pidTexte(size_t axe) {
  if (axe >= NB_AXES || pidManuel(axe)) return "defauts du manuel (220 100 270 320)";
  return "Kp " + String(pid[axe][0]) + " Ki " + String(pid[axe][1]) + " Kd " + String(pid[axe][2]) + " Kv " +
         String(pid[axe][3]) + (pidDefaut(axe) ? " (valeurs du firmware)" : "");
}

String reglagesModifies() {
  String s;
  auto ajouter = [&](const String &t) { s += (s.length() ? ", " : "") + t; };
  if (acceleration != FLUX_ACCELERATION) ajouter("acceleration " + String(acceleration));
  if (table != TABLE_ENCODEURS_DEFAUT) ajouter(String("table des encodeurs ") + (table ? "active" : "coupee"));
  for (size_t i = 0; i < NB_AXES; i++) {
    if (suivi[i] != FLUX_GAIN_SUIVI_AXE[i]) ajouter(String("suivi ") + AXES[i].nom + " " + String(suivi[i], 2));
    if (correction[i] != FLUX_GAIN_CORRECTION)
      ajouter(String("correction ") + AXES[i].nom + " " + String(correction[i], 2));
    if (filtre[i] != 0) ajouter(String("filtre ") + AXES[i].nom + " " + String(filtre[i], 2) + " Hz");
    if (jeu[i] != JEU_FLUX_DEG[i]) ajouter(String("jeu ") + AXES[i].nom + " " + String(jeu[i], 2) + " deg");
    if (!pidDefaut(i)) ajouter(String("pid ") + AXES[i].nom + " " + pidTexte(i) + " (pid " + AXES[i].nom + " defaut)");
  }
  return s;
}

static void afficher() {
  Serial.printf("REGLAGE;acceleration;%u;defaut %u\n", acceleration, FLUX_ACCELERATION);
  Serial.printf("REGLAGE;table des encodeurs;%s;defaut %s\n", table ? "active" : "coupee", TABLE_ENCODEURS_DEFAUT ? "active" : "coupee");
  for (size_t i = 0; i < NB_AXES; i++)
    Serial.printf("REGLAGE;%s;suivi %.2f (defaut %.2f);correction %.2f (defaut %.2f);filtre %.2f Hz (defaut 0 = coupe);jeu %.2f deg\n",
                  AXES[i].nom, suivi[i], FLUX_GAIN_SUIVI_AXE[i], correction[i], FLUX_GAIN_CORRECTION, filtre[i], jeu[i]);
  Serial.println("REGLAGE;fin");
}

static int axeNomme(const char *nom) {
  for (size_t i = 0; i < NB_AXES; i++)
    if (strcasecmp(nom, AXES[i].nom) == 0) return (int)i;
  return -1;
}

void reglageCommande(const String &ligne) {
  char quoi[16] = "", nom[8] = "";
  float v = 0;
  int n = sscanf(ligne.c_str(), "reglage %15s %7s %f", quoi, nom, &v);
  bool ok = true;
  String refus;
  if (n < 1) {
    // "reglage" seul : affichage
  } else if (strcmp(quoi, "defaut") == 0) {
    memoire.begin("bras6dof", false);
    memoire.remove("rAcc");
    memoire.remove("rTable");
    for (size_t i = 0; i < NB_AXES; i++) {
      memoire.remove(cleSuivi(i).c_str());
      memoire.remove(cleCorrection(i).c_str());
      memoire.remove(cleFiltre(i).c_str());
      memoire.remove(cleJeu(i).c_str());
    }
    memoire.end();
    reglagesCharger();
  } else if (strcmp(quoi, "acceleration") == 0 && n >= 2) {
    long a = strtol(nom, nullptr, 10);
    if (a < 0 || a > 255) refus = "acceleration : 0 a 255";
    else {
      memoire.begin("bras6dof", false);
      ok = memoire.putUChar("rAcc", (uint8_t)a) == 1;
      memoire.end();
      if (ok) acceleration = (uint8_t)a;
    }
  } else if ((strcmp(quoi, "suivi") == 0 || strcmp(quoi, "correction") == 0) && n == 3) {
    bool estSuivi = strcmp(quoi, "suivi") == 0;
    int i = axeNomme(nom);
    float maxi = estSuivi ? SUIVI_MAX : CORRECTION_MAX;
    if (i < 0) refus = "axe inconnu (J1, J2 ou J3)";
    else if (v < 0 || v > maxi) refus = String(quoi) + " : 0 a " + String(maxi, 0);
    else {
      String cle = estSuivi ? cleSuivi(i) : cleCorrection(i);
      memoire.begin("bras6dof", false);
      ok = memoire.putFloat(cle.c_str(), v) == sizeof(float);
      memoire.end();
      if (ok) (estSuivi ? suivi : correction)[i] = v;
    }
  } else if (strcmp(quoi, "table") == 0 && n >= 2) {
    long a = strtol(nom, nullptr, 10);
    if (a != 0 && a != 1) refus = "table : 0 (coupee) ou 1 (active)";
    else {
      memoire.begin("bras6dof", false);
      ok = memoire.putBool("rTable", a == 1) == 1;
      memoire.end();
      if (ok) table = a == 1;
    }
  } else if (strcmp(quoi, "jeu") == 0 && n == 3) {
    int i = axeNomme(nom);
    if (i < 0) refus = "axe inconnu (J1, J2 ou J3)";
    else if (v < 0 || v > 5) refus = "jeu : 0 a 5 deg";
    else {
      memoire.begin("bras6dof", false);
      ok = memoire.putFloat(cleJeu(i).c_str(), v) == sizeof(float);
      memoire.end();
      if (ok) jeu[i] = v;
    }
  } else if (strcmp(quoi, "filtre") == 0 && n == 3) {
    int i = axeNomme(nom);
    if (i < 0) refus = "axe inconnu (J1, J2 ou J3)";
    else if (v != 0 && (v < FILTRE_MIN_HZ || v > FILTRE_MAX_HZ))
      refus = "filtre : 0 (coupe) ou de " + String(FILTRE_MIN_HZ, 0) + " a " + String(FILTRE_MAX_HZ, 0) + " Hz";
    else {
      memoire.begin("bras6dof", false);
      ok = memoire.putFloat(cleFiltre(i).c_str(), v) == sizeof(float);
      memoire.end();
      if (ok) filtre[i] = v;
    }
  } else {
    refus = "usage : reglage | reglage acceleration <0-255> | reglage suivi <axe> <gain> | "
            "reglage correction <axe> <gain> | reglage filtre <axe> <Hz, 0 = coupe> | reglage defaut";
  }
  if (refus.length()) Serial.printf("REGLAGE;REFUS;%s\n", refus.c_str());
  else if (!ok) Serial.println("REGLAGE;ERREUR;ecriture en memoire refusee");
  afficher();
}

}  // namespace principal
