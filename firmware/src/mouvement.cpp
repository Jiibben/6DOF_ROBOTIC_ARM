#include "mouvement.h"
#include "encodeurs.h"
#include "mks_can.h"
#include "zero.h"

namespace principal {

// Angle de l'articulation lu sur l'encodeur. false si illisible.
static bool angle(size_t i, float &deg) {
  LectureEncodeur l;
  for (int essai = 0; essai < 3; essai++)
    if (encodeurLire(AXES[i].canalEncodeur, l) && l.aimant != Aimant::NonDetecte)
      return angleArticulation(i, l.brut, deg);
  return false;
}

struct Suivi {
  bool actif;
  int64_t cibleMoteur;  // echelle de la lecture de la carte
  int64_t posProgres;
  int64_t posPrecedente;
  uint32_t dernierProgres;
  bool arrive;
};

static void arreterTout(const Suivi s[NB_AXES]) {
  for (size_t i = 0; i < NB_AXES; i++)
    if (s[i].actif) mksArreter(AXES[i].idCan);
}

// --- Profil de vitesse des cartes : rampe, palier, rampe ---
// tours : trajet de l'arbre moteur ; v en tours/s ; a en tours/s2.

static float rampe() { return MVT_RAMPE_TR_MIN_PAR_S / 60.0f; }

// Duree d'un trajet a la vitesse de palier vMax (tr/min).
static float dureeTrajet(float tours, float vMaxTrMin) {
  float v = vMaxTrMin / 60.0f, a = rampe();
  if (tours <= 0) return 0;
  if (tours < v * v / a) return 2.0f * sqrtf(tours / a);  // n'atteint pas le palier
  return tours / v + v / a;
}

// Vitesse de palier (tr/min) pour qu'un trajet dure "duree" secondes.
static uint16_t vitessePourDuree(float tours, float duree, uint16_t vMaxTrMin) {
  float a = rampe();
  float disc = duree * duree - 4.0f * tours / a;
  float v = disc > 0 ? 0.5f * a * (duree - sqrtf(disc)) : sqrtf(tours * a);
  return (uint16_t)constrain(lroundf(ceilf(v * 60.0f)), 1L, (long)vMaxTrMin);
}

// Lance un deplacement relatif "delta" (degres) sur chaque axe actif, a
// des vitesses telles que tous durent le meme temps (au moins "duree"
// secondes, davantage si la vitesse maximale l'impose), puis suit jusqu'a
// l'arret. vitesseCommune : plafond en tr/min pour tous les axes (corrections),
// ou 0 pour le plafond propre a chaque axe (AXES[i].vMaxTrMin).
// Renvoie "" si tout est arrive, sinon la raison de l'arret (les moteurs
// sont alors arretes et tenus).
static String executer(const float delta[NB_AXES], const bool actif[NB_AXES], uint16_t vitesseCommune,
                       float duree = 0) {
  auto vitesseMax = [&](size_t i) { return vitesseCommune ? vitesseCommune : AXES[i].vMaxTrMin; };
  Suivi s[NB_AXES] = {};
  float tours[NB_AXES] = {};
  bool unAxe = false;
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!actif[i]) continue;
    tours[i] = fabsf(delta[i]) / 360.0f * AXES[i].reduction;
    duree = max(duree, dureeTrajet(tours[i], vitesseMax(i)));
    unAxe = unAxe || tours[i] > 0;
  }
  if (!unAxe) return "";

  while (Serial.available()) Serial.read();
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!actif[i]) continue;
    const Axe &a = AXES[i];
    int32_t points = (int32_t)lroundf(delta[i] / 360.0f * a.reduction * 16384.0f);
    if (points == 0) continue;
    int64_t depart;
    if (!mksLirePosition(a.idCan, depart)) {
      arreterTout(s);
      return String(a.nom) + " : carte muette au depart";
    }
    uint16_t vitesse = vitessePourDuree(tours[i], duree, vitesseMax(i));
    if (!mksDeplacerRelatif(a.idCan, points, vitesse, MVT_ACCELERATION)) {
      arreterTout(s);
      return String(a.nom) + " : ordre refuse par la carte";
    }
    s[i].actif = true;
    s[i].cibleMoteur = depart + (int64_t)points * a.signeLecture;
    s[i].posProgres = s[i].posPrecedente = depart;
    s[i].dernierProgres = millis();
  }

  uint32_t delai = 6000 + (uint32_t)(2000.0f * duree);
  uint32_t debut = millis();
  int echecs = 0;
  while (millis() - debut < delai) {
    if (Serial.available()) {
      arreterTout(s);
      return "arrete a la demande";
    }
    delay(SUIVI_PERIODE_MS);
    bool tousArrives = true;
    for (size_t i = 0; i < NB_AXES; i++) {
      if (!s[i].actif) continue;
      const Axe &a = AXES[i];
      int64_t pos;
      float deg;
      if (!mksLirePosition(a.idCan, pos) || !angle(i, deg)) {
        if (++echecs >= 5) {
          arreterTout(s);
          return String(a.nom) + " : carte ou encodeur muet pendant le mouvement";
        }
        tousArrives = false;
        continue;
      }
      echecs = 0;
      if (deg < limiteValeur(i, 0) - LIMITE_TOLERANCE_DEG ||
          deg > limiteValeur(i, 1) + LIMITE_TOLERANCE_DEG) {
        arreterTout(s);
        return String(a.nom) + " : hors limites a " + String(deg, 2) + " deg";
      }
      bool immobile = llabs(pos - s[i].posPrecedente) <= ARRET_TOLERANCE;
      s[i].posPrecedente = pos;
      s[i].arrive = llabs(pos - s[i].cibleMoteur) <= ARRIVEE_TOLERANCE && immobile;
      if (s[i].arrive) continue;
      tousArrives = false;
      if (llabs(pos - s[i].posProgres) > ARRET_TOLERANCE) {
        s[i].posProgres = pos;
        s[i].dernierProgres = millis();
      } else if (millis() - s[i].dernierProgres > BLOCAGE_MS) {
        arreterTout(s);
        return String(a.nom) + " : le moteur n'avance plus (butee ou blocage)";
      }
    }
    if (tousArrives) return "";
  }
  arreterTout(s);
  return "delai depasse";
}

static void rep(bool ok, const String &detail) {
  String angles;
  for (size_t i = 0; i < NB_AXES; i++) {
    float deg;
    angles += String(AXES[i].nom) + " " + (angle(i, deg) ? String(deg, 2) : String("?")) +
              (i + 1 < NB_AXES ? ", " : "");
  }
  Serial.printf("REP;%s;%s;%s\n", ok ? "ok" : "refus", angles.c_str(), detail.c_str());
}

void mouvementAller(const float cible[NB_AXES], const bool bouge[NB_AXES], bool diagOk, float duree,
                    bool seulementVerifier) {
  if (!diagOk) return rep(false, "autodiagnostic en erreur : envoyer diag");
  if (duree < 0 || duree > 600) return rep(false, "duree hors plage (0 a 600 s)");
  float delta[NB_AXES] = {};
  bool actif[NB_AXES] = {};
  float dureeMin = 0;
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!bouge[i]) continue;
    const Axe &a = AXES[i];
    float actuel;
    if (!zeroDefini(i) || !angle(i, actuel)) return rep(false, String(a.nom) + " : zero non defini ou encodeur illisible");
    if (!limiteDefinie(i, 0) || !limiteDefinie(i, 1)) return rep(false, String(a.nom) + " : limites non apprises");
    if (cible[i] < limiteValeur(i, 0) || cible[i] > limiteValeur(i, 1))
      return rep(false, String(a.nom) + " : cible " + String(cible[i], 2) + " hors limites (" +
                            String(limiteValeur(i, 0), 2) + " a " + String(limiteValeur(i, 1), 2) + ")");
    bool tenu;
    if (!mksLireActive(a.idCan, tenu) || !tenu) return rep(false, String(a.nom) + " : moteur libre ou carte muette (envoyer tiens)");
    delta[i] = cible[i] - actuel;
    actif[i] = fabsf(delta[i]) >= 0.05f;
    if (actif[i])
      dureeMin = max(dureeMin, dureeTrajet(fabsf(delta[i]) / 360.0f * a.reduction, a.vMaxTrMin));
  }
  if (seulementVerifier) return rep(true, "duree " + String(dureeMin, 2));
  if (dureeMin <= 0) return rep(true, "deja en place");

  String raison = executer(delta, actif, 0, duree);
  if (raison.length()) return rep(false, "ARRET : " + raison);

  // Rattrapage du jeu, d'apres l'encodeur de chaque articulation.
  int passes = 0;
  float plusGrande = 0;  // plus grande correction appliquee, pour le compte rendu
  for (; passes < MVT_CORRECTION_PASSES; passes++) {
    delay(200);
    float corr[NB_AXES] = {};
    bool aCorriger[NB_AXES] = {};
    bool besoin = false;
    for (size_t i = 0; i < NB_AXES; i++) {
      if (!bouge[i]) continue;
      float actuel;
      if (!angle(i, actuel)) return rep(false, String(AXES[i].nom) + " : encodeur illisible apres le mouvement");
      float erreur = cible[i] - actuel;
      float tolere = MVT_CORRECTION_MAX_DEG + MVT_CORRECTION_PART * fabsf(delta[i]);
      if (fabsf(erreur) > tolere)
        return rep(false, String(AXES[i].nom) + " : erreur de " + String(erreur, 2) +
                              " deg apres un trajet de " + String(delta[i], 1) + " deg (maximum corrige : " +
                              String(tolere, 1) + "). Moteur et encodeur ne sont pas d'accord.");
      if (fabsf(erreur) > MVT_CORRECTION_SEUIL_DEG) {
        plusGrande = max(plusGrande, fabsf(erreur));
        corr[i] = erreur;
        aCorriger[i] = besoin = true;
      }
    }
    if (!besoin) break;
    raison = executer(corr, aCorriger, MVT_VITESSE_CORRECTION_TR_MIN);
    if (raison.length()) return rep(false, "ARRET pendant la correction : " + raison);
  }

  delay(200);
  String detail = "erreurs finales :";
  for (size_t i = 0; i < NB_AXES; i++) {
    if (!bouge[i]) continue;
    float actuel;
    detail += String(" ") + AXES[i].nom + " " + (angle(i, actuel) ? String(cible[i] - actuel, 2) : String("?"));
  }
  rep(true, detail + " deg ; corrections : " + String(passes) + ", la plus grande " + String(plusGrande, 2) + " deg");
}

}  // namespace principal
