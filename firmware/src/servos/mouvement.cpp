#include "mouvement.h"
#include "memoire.h"
#include "sts.h"

namespace servos {

static int axeJog = -1;
static int sensBloque = 0;  // sens dans lequel l'axe a force : +1, -1 ou 0

int jogAxe() { return axeJog; }

bool tenir(size_t i, String &detail) {
  const Axe &a = AXES[i];
  EtatServo avant, apres;
  if (!stsLireEtat(a.id, avant)) {
    detail = "servo muet";
    return false;
  }
  // La consigne est la position actuelle, a vitesse reduite : meme si le
  // servo avait une ancienne consigne en memoire, il n'a nulle part ou aller.
  if (!stsAllerA(a.id, avant.position, TENUE_VITESSE, TENUE_ACCELERATION) || !stsCouple(a.id, true)) {
    detail = "ecriture refusee";
    return false;
  }
  delay(300);
  if (!stsLireEtat(a.id, apres)) {
    detail = "servo muet apres verrouillage";
    return false;
  }
  int ecart = (int)apres.position - (int)avant.position;
  detail = "position " + String(avant.position) + " -> " + String(apres.position) + ", couple " +
           (apres.couple ? "actif" : "INACTIF") + ", charge " + String(apres.charge);
  return apres.couple && abs(ecart) <= TENUE_ECART_MAX;
}

static bool angle(size_t i, float &deg) {
  EtatServo e;
  return stsLireEtat(AXES[i].id, e) && angleAxe(i, e.position, deg);
}

// Arret : la position du moment devient la consigne, le servo reste tenu.
static void figer(size_t i) {
  EtatServo e;
  if (stsLireEtat(AXES[i].id, e)) stsAllerA(AXES[i].id, e.position, TENUE_VITESSE, TENUE_ACCELERATION);
}

// Attend que tous les axes actifs soient a l'arret. Renvoie "" ou la raison
// d'un arret force (les servos sont alors figes).
static String attendreArret(const bool actif[NB_AXES], uint32_t delai, bool verifierLimites) {
  uint16_t ref[NB_AXES] = {};
  uint32_t stableDepuis[NB_AXES] = {};
  bool init[NB_AXES] = {};
  auto figerTout = [&]() {
    for (size_t k = 0; k < NB_AXES; k++)
      if (actif[k]) figer(k);
  };
  uint32_t debut = millis();
  int echecs = 0;
  while (millis() - debut < delai) {
    if (Serial.available()) {
      figerTout();
      return "arrete a la demande";
    }
    delay(SUIVI_PERIODE_MS);
    bool tousArretes = true;
    for (size_t i = 0; i < NB_AXES; i++) {
      if (!actif[i]) continue;
      EtatServo e;
      if (!stsLireEtat(AXES[i].id, e)) {
        if (++echecs >= 5) {
          figerTout();
          return String(AXES[i].nom) + " : servo muet pendant le mouvement";
        }
        tousArretes = false;
        continue;
      }
      echecs = 0;
      float deg;
      if (verifierLimites && angleAxe(i, e.position, deg) &&
          (deg < limiteValeur(i, 0) - LIMITE_TOLERANCE_DEG || deg > limiteValeur(i, 1) + LIMITE_TOLERANCE_DEG)) {
        figerTout();
        return String(AXES[i].nom) + " : hors limites a " + String(deg, 2) + " deg";
      }
      if (!init[i] || abs((int)e.position - (int)ref[i]) > ARRET_TOLERANCE) {
        init[i] = true;
        ref[i] = e.position;
        stableDepuis[i] = millis();
      }
      if (millis() - stableDepuis[i] < ARRET_MS) tousArretes = false;
    }
    if (tousArretes) return "";
  }
  figerTout();
  return "delai depasse";
}

// Envoie chaque axe actif vers cibleBrut[i] a vitesse[i] et attend l'arret,
// puis corrige l'arrivee (frottements). Renvoie "" si tout est arrive,
// sinon la raison de l'arret (les servos sont alors figes et tenus).
// verifierLimites : arret si un axe sort de ses limites apprises.
static String executer(const uint16_t cibleBrut[NB_AXES], const uint16_t vitesse[NB_AXES],
                       const bool actif[NB_AXES], bool verifierLimites) {
  uint32_t dureeMax = 0;
  while (Serial.available()) Serial.read();
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!actif[i]) continue;
    EtatServo e;
    if (!stsLireEtat(AXES[i].id, e) || !stsAllerA(AXES[i].id, cibleBrut[i], vitesse[i], MVT_ACCELERATION)) {
      for (size_t k = 0; k < i; k++)
        if (actif[k]) figer(k);
      return String(AXES[i].nom) + " : servo muet ou ordre refuse";
    }
    uint32_t duree = (uint32_t)(1000.0f * abs((int)cibleBrut[i] - (int)e.position) / vitesse[i]);
    if (duree > dureeMax) dureeMax = duree;
  }
  String raison = attendreArret(actif, 4000 + 2 * dureeMax, verifierLimites);
  if (raison.length()) return raison;

  for (uint8_t passe = 0; passe <= CORRECTION_PASSES; passe++) {
    bool aCorriger[NB_AXES] = {};
    bool besoin = false;
    for (size_t i = 0; i < NB_AXES; i++) {
      if (!actif[i]) continue;
      EtatServo e;
      if (!stsLireEtat(AXES[i].id, e)) return String(AXES[i].nom) + " : servo muet apres le mouvement";
      int ecart = (int)cibleBrut[i] - (int)e.position;
      if (abs(ecart) > BUTEE_ECART) {
        for (size_t k = 0; k < NB_AXES; k++)
          if (actif[k]) figer(k);
        return String(AXES[i].nom) + " : le servo n'avance plus, a " + String(ecart * 360.0 / 4096.0, 1) +
               " deg de sa cible (butee ou blocage), charge " + String(e.charge);
      }
      if (abs(ecart) <= CORRECTION_SEUIL || passe == CORRECTION_PASSES) continue;
      // Consigne decalee de l'ecart restant, pour vaincre les frottements.
      long consigne = constrain((long)e.position + 2L * ecart, SERVO_BRUT_MIN, SERVO_BRUT_MAX);
      if (!stsAllerA(AXES[i].id, (uint16_t)consigne, vitesse[i], MVT_ACCELERATION))
        return String(AXES[i].nom) + " : ordre de correction refuse";
      aCorriger[i] = besoin = true;
    }
    if (!besoin) break;
    raison = attendreArret(aCorriger, 2000, verifierLimites);
    if (raison.length()) return raison;
  }
  return "";
}

// ------------------------------------------------------------ pas a pas

static void repJog(bool ok, const String &detail) {
  float deg;
  String a = (axeJog >= 0 && angle(axeJog, deg)) ? String(deg, 2) : String("?");
  Serial.printf("REP;%s;angle %s;%s\n", ok ? "ok" : "refus", a.c_str(), detail.c_str());
}

void jogDebut(const String &nomAxe, bool diagOk) {
  if (axeJog >= 0) return repJog(false, String("seance deja en cours sur ") + AXES[axeJog].nom);
  int i = -1;
  for (size_t k = 0; k < NB_AXES; k++)
    if (nomAxe.equalsIgnoreCase(AXES[k].nom)) i = k;
  if (i < 0) return repJog(false, "axe inconnu (J4, J5 ou J6)");
  if (!diagOk) return repJog(false, "autodiagnostic en erreur : envoyer diag");
  if (!zeroDefini(i)) return repJog(false, "zero non defini : envoyer zero " + String(AXES[i].nom));
  String detail;
  if (!tenir(i, detail)) return repJog(false, "verrouillage impossible : " + detail);
  axeJog = i;
  sensBloque = 0;
  repJog(true, String("seance sur ") + AXES[i].nom + ", servo tenu, plafond +/-" + String(AXES[i].plafondDeg, 0) + " deg");
}

static void jogDeplacer(float cibleDeg, const char *quoi) {
  float actuel;
  if (!angle(axeJog, actuel)) return repJog(false, "servo muet");
  const Axe &a = AXES[axeJog];
  if (fabsf(cibleDeg) > a.plafondDeg)
    return repJog(false, "au-dela du plafond de +/-" + String(a.plafondDeg, 0) + " deg");
  uint16_t brut[NB_AXES] = {}, vitesse[NB_AXES] = {};
  bool actif[NB_AXES] = {};
  if (!brutPourAngle(axeJog, cibleDeg, brut[axeJog]))
    return repJog(false, "au-dela de la plage du servo (il ne franchit pas son passage par zero)");
  float delta = cibleDeg - actuel;
  int sens = delta > 0 ? 1 : -1;
  if (sens == sensBloque) return repJog(false, "l'axe a force dans ce sens : repartir dans l'autre");
  vitesse[axeJog] = JOG_VITESSE;
  actif[axeJog] = true;
  String raison = executer(brut, vitesse, actif, false);
  float apres = actuel;
  angle(axeJog, apres);
  String detail = String(quoi) + " demande " + String(delta, 2) + ", mesure " + String(apres - actuel, 2);
  if (raison.length()) {
    if (raison.indexOf("n'avance plus") >= 0) sensBloque = sens;
    return repJog(false, detail + " : " + raison);
  }
  sensBloque = 0;
  repJog(true, detail);
}

void jogPas(float degres) {
  if (axeJog < 0) return repJog(false, "pas de seance : envoyer jog <axe>");
  if (degres == 0 || fabsf(degres) > PAS_MAX_DEG)
    return repJog(false, "pas hors limites (maximum " + String(PAS_MAX_DEG, 0) + " deg)");
  float actuel;
  if (!angle(axeJog, actuel)) return repJog(false, "servo muet");
  jogDeplacer(actuel + degres, "pas");
}

void jogAller(float degres) {
  if (axeJog < 0) return repJog(false, "pas de seance : envoyer jog <axe>");
  jogDeplacer(degres, "trajet");
}

void jogLimite(int cote) {
  if (axeJog < 0) return repJog(false, "pas de seance : envoyer jog <axe>");
  float actuel;
  if (!angle(axeJog, actuel)) return repJog(false, "servo muet");
  float valeur = cote ? actuel - MARGE_LIMITE_DEG : actuel + MARGE_LIMITE_DEG;
  if ((cote && valeur < 0) || (!cote && valeur > 0))
    return repJog(false, "trop pres du zero : une limite " + String(cote ? "haute" : "basse") +
                             " doit etre a plus de " + String(MARGE_LIMITE_DEG, 0) + " deg du zero, du bon cote");
  if (!limiteEnregistrer(axeJog, cote, valeur)) return repJog(false, "ecriture en memoire refusee");
  repJog(true, String("limite ") + (cote ? "haute" : "basse") + " de " + AXES[axeJog].nom + " = " +
                   String(valeur, 2) + " deg (position montree " + String(actuel, 2) + ", marge " +
                   String(MARGE_LIMITE_DEG, 0) + ")");
}

void jogFin() {
  if (axeJog < 0) return repJog(false, "pas de seance en cours");
  String nom = AXES[axeJog].nom;
  repJog(true, "fin de seance sur " + nom + ", servo tenu sur place");
  axeJog = -1;
  sensBloque = 0;
}

void limitesAfficher() {
  for (size_t i = 0; i < NB_AXES; i++) {
    String bas = limiteDefinie(i, 0) ? String(limiteValeur(i, 0), 2) : String("non definie");
    String haut = limiteDefinie(i, 1) ? String(limiteValeur(i, 1), 2) : String("non definie");
    Serial.printf("LIMITE;%s;basse %s;haute %s;plafond +/-%.0f\n", AXES[i].nom, bas.c_str(), haut.c_str(),
                  AXES[i].plafondDeg);
  }
  Serial.println("LIMITE;fin");
}

// ------------------------------------------------------ mouvement coordonne

static void repMvt(bool ok, const String &detail) {
  String angles;
  for (size_t i = 0; i < NB_AXES; i++) {
    float deg;
    angles += String(AXES[i].nom) + " " + (angle(i, deg) ? String(deg, 2) : String("?")) +
              (i + 1 < NB_AXES ? ", " : "");
  }
  Serial.printf("REP;%s;%s;%s\n", ok ? "ok" : "refus", angles.c_str(), detail.c_str());
}

// Profil de vitesse du servo : rampe, palier, rampe. pas = trajet.
static float dureeTrajet(float pas, float vMax) {
  float a = MVT_RAMPE_PAS_S2;
  if (pas <= 0) return 0;
  if (pas < vMax * vMax / a) return 2.0f * sqrtf(pas / a);  // n'atteint pas le palier
  return pas / vMax + vMax / a;
}

// Vitesse de palier (pas/s) pour qu'un trajet dure "duree" secondes.
static uint16_t vitessePourDuree(float pas, float duree) {
  float a = MVT_RAMPE_PAS_S2;
  float disc = duree * duree - 4.0f * pas / a;
  float v = disc > 0 ? 0.5f * a * (duree - sqrtf(disc)) : sqrtf(pas * a);
  return (uint16_t)constrain(lroundf(ceilf(v)), (long)MVT_VITESSE_MIN, (long)MVT_VITESSE);
}

void mouvementAller(const float cible[NB_AXES], const bool bouge[NB_AXES], bool diagOk, float duree,
                    bool seulementVerifier) {
  if (!diagOk) return repMvt(false, "autodiagnostic en erreur : envoyer diag");
  if (duree < 0 || duree > 600) return repMvt(false, "duree hors plage (0 a 600 s)");
  uint16_t brut[NB_AXES] = {}, vitesse[NB_AXES] = {};
  bool actif[NB_AXES] = {};
  int ecart[NB_AXES] = {};
  float dureeMin = 0;
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!bouge[i]) continue;
    const Axe &a = AXES[i];
    EtatServo e;
    if (!zeroDefini(i) || !stsLireEtat(a.id, e)) return repMvt(false, String(a.nom) + " : zero non defini ou servo muet");
    if (!limiteDefinie(i, 0) || !limiteDefinie(i, 1)) return repMvt(false, String(a.nom) + " : limites non apprises");
    if (cible[i] < limiteValeur(i, 0) || cible[i] > limiteValeur(i, 1))
      return repMvt(false, String(a.nom) + " : cible " + String(cible[i], 2) + " hors limites (" +
                               String(limiteValeur(i, 0), 2) + " a " + String(limiteValeur(i, 1), 2) + ")");
    if (!e.couple) return repMvt(false, String(a.nom) + " : servo libre (envoyer tiens " + a.nom + ")");
    if (!brutPourAngle(i, cible[i], brut[i]))
      return repMvt(false, String(a.nom) + " : cible " + String(cible[i], 2) +
                               " hors de la plage du servo (il ne franchit pas son passage par zero)");
    ecart[i] = abs((int)brut[i] - (int)e.position);
    actif[i] = ecart[i] > CORRECTION_SEUIL;
    if (actif[i]) dureeMin = max(dureeMin, dureeTrajet(ecart[i], MVT_VITESSE));
  }
  if (seulementVerifier) return repMvt(true, "duree " + String(dureeMin, 2));
  if (dureeMin <= 0) return repMvt(true, "deja en place");
  // Meme duree pour tous les axes : ils arrivent ensemble.
  duree = max(duree, dureeMin);
  for (size_t i = 0; i < NB_AXES; i++)
    if (actif[i]) vitesse[i] = vitessePourDuree(ecart[i], duree);

  String raison = executer(brut, vitesse, actif, true);
  if (raison.length()) return repMvt(false, "ARRET : " + raison);
  String detail = "erreurs finales :";
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!bouge[i]) continue;
    float actuel;
    detail += String(" ") + AXES[i].nom + " " + (angle(i, actuel) ? String(cible[i] - actuel, 2) : String("?"));
  }
  repMvt(true, detail + " deg");
}

}  // namespace servos
