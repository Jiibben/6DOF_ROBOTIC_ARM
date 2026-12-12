#include "jog.h"
#include "config.h"
#include "encodeurs.h"
#include "mks_can.h"
#include "zero.h"

namespace principal {

static int axe = -1;
// Sens dans lequel l'articulation a force : +1, -1, ou 0 si aucun. Les pas
// dans ce sens sont refuses jusqu'a un pas reussi dans l'autre sens.
static int sensBloque = 0;

int jogAxe() { return axe; }

void jogAbandonner() {
  axe = -1;
  sensBloque = 0;
}

// Angle de l'articulation lu sur l'encodeur. false si illisible.
static bool angle(size_t i, float &deg) {
  LectureEncodeur l;
  for (int essai = 0; essai < 3; essai++)
    if (encodeurLire(AXES[i].canalEncodeur, l) && l.aimant != Aimant::NonDetecte)
      return angleArticulation(i, l.brut, deg);
  return false;
}

static void rep(bool ok, const String &detail) {
  float deg;
  String a = (axe >= 0 && angle(axe, deg)) ? String(deg, 2) : String("?");
  Serial.printf("REP;%s;angle %s;%s\n", ok ? "ok" : "refus", a.c_str(), detail.c_str());
}

void jogDebut(const String &nomAxe, bool diagOk) {
  if (axe >= 0) return rep(false, String("seance deja en cours sur ") + AXES[axe].nom);
  int i = -1;
  for (size_t k = 0; k < NB_AXES; k++)
    if (nomAxe.equalsIgnoreCase(AXES[k].nom)) i = k;
  if (i < 0) return rep(false, "axe inconnu (J1, J2 ou J3)");
  if (!diagOk) return rep(false, "autodiagnostic en erreur : envoyer diag");
  float deg;
  if (!zeroDefini(i) || !angle(i, deg)) return rep(false, "zero non defini ou encodeur illisible");
  if (!mksActiver(AXES[i].idCan, true)) return rep(false, "la carte refuse l'activation");
  axe = i;
  sensBloque = 0;
  rep(true, String("seance sur ") + AXES[i].nom + ", moteur tenu, plafond +/-" +
                String(AXES[i].plafondDeg, 0) + " deg");
}

// Deplace l'axe de la seance de "delta" degres d'articulation et attend la
// fin. Renvoie le deplacement mesure par l'encodeur dans "mesure", et la
// part du trajet demande que le moteur a reellement parcourue dans
// "partMoteur" (1 = tout, 0 = rien ; -1 si illisible).
// resultat : 0 = termine, 1 = interrompu, 2 = pas de fin (force ?), 3 = erreur.
static int deplacer(float delta, float &mesure, float &partMoteur) {
  const Axe &a = AXES[axe];
  float avant, apres;
  int64_t moteurAvant = 0, moteurApres = 0;
  mesure = 0;
  partMoteur = -1;
  if (!angle(axe, avant)) return 3;
  if (!mksLirePosition(a.idCan, moteurAvant)) return 3;
  int32_t points = (int32_t)lroundf(delta / 360.0f * a.reduction * 16384.0f);
  if (points == 0) return 0;
  // Cible dans l'echelle de la lecture de la carte.
  int64_t cible = moteurAvant + (int64_t)points * a.signeLecture;
  while (Serial.available()) Serial.read();
  uint16_t vitesse = fabsf(delta) > PAS_LENT_MAX_DEG ? JOG_VITESSE_RAPIDE_TR_MIN : JOG_VITESSE_TR_MIN;
  if (!mksDeplacerRelatif(a.idCan, points, vitesse, JOG_ACCELERATION)) return 3;

  // Suivi par la position du moteur. Fin : arrive a la cible et a l'arret.
  // Butee : n'avance plus alors qu'il n'est pas arrive.
  float tours = fabsf(delta) / 360.0f * a.reduction;
  uint32_t delai = 5000 + (uint32_t)(2.0f * tours * 60000.0f / vitesse);
  uint32_t debut = millis(), dernierProgres = millis();
  int64_t pos = moteurAvant, posProgres = moteurAvant, posPrecedente = moteurAvant;
  int resultat = 2;  // delai depasse ou blocage, sauf preuve du contraire
  int echecs = 0;
  while (millis() - debut < delai) {
    if (Serial.available()) {
      resultat = 1;
      break;
    }
    delay(SUIVI_PERIODE_MS);
    if (!mksLirePosition(a.idCan, pos)) {
      if (++echecs >= 5) {
        resultat = 3;
        break;
      }
      continue;
    }
    echecs = 0;
    bool arrive = llabs(pos - cible) <= ARRIVEE_TOLERANCE;
    bool immobile = llabs(pos - posPrecedente) <= ARRET_TOLERANCE;
    posPrecedente = pos;
    if (arrive && immobile) {
      resultat = 0;
      break;
    }
    if (llabs(pos - posProgres) > ARRET_TOLERANCE) {
      posProgres = pos;
      dernierProgres = millis();
    } else if (millis() - dernierProgres > BLOCAGE_MS) {
      break;  // n'avance plus : butee ou blocage
    }
  }
  if (resultat != 0) mksArreter(a.idCan);
  delay(150);
  if (mksLirePosition(a.idCan, moteurApres))
    partMoteur = (float)((moteurApres - moteurAvant) * a.signeLecture) / (float)points;
  if (!angle(axe, apres)) return 3;
  mesure = apres - avant;
  if (mesure > 180) mesure -= 360;
  if (mesure < -180) mesure += 360;
  return resultat;
}

// Verifie qu'une cible est permise pour l'axe de la seance.
static bool ciblePermise(float cible, String &raison) {
  const Axe &a = AXES[axe];
  if (fabsf(cible) > a.plafondDeg) {
    raison = "au-dela du plafond de +/-" + String(a.plafondDeg, 0) + " deg";
    return false;
  }
  if (fabsf(cible) > ZONE_MORTE_DEG) {
    raison = "au-dela de +/-" + String(ZONE_MORTE_DEG, 0) + " deg, l'encodeur ne sait plus de quel cote il est";
    return false;
  }
  return true;
}

static void executer(float delta, const char *quoi) {
  float actuel;
  if (!angle(axe, actuel)) return rep(false, "encodeur illisible");
  String raison;
  if (!ciblePermise(actuel + delta, raison)) return rep(false, raison);
  int sens = delta > 0 ? 1 : -1;
  if (sens == sensBloque) return rep(false, "l'axe a force dans ce sens : repartir dans l'autre");

  float mesure, partMoteur;
  int r = deplacer(delta, mesure, partMoteur);
  String detail = String(quoi) + " demande " + String(delta, 2) + ", mesure " + String(mesure, 2) +
                  ", moteur " + (partMoteur < 0 ? String("?") : String(partMoteur * 100, 0)) + " %";
  if (r == 1) return rep(false, detail + " : ARRETE a la demande");
  if (r == 3) return rep(false, detail + " : ERREUR de la carte ou de l'encodeur");
  // Cote moteur : insensible au jeu.
  const char *cause = nullptr;
  if (r == 2) cause = "le moteur n'avance plus avant sa cible";
  else if (partMoteur >= 0 && partMoteur < BUTEE_FRACTION) cause = "le moteur n'a pas fait son trajet";
  // Cote articulation : seulement au-dela du jeu mecanique tolere.
  else if (fabsf(delta) > 2 * JEU_MAX_DEG &&
           fabsf(mesure) < BUTEE_FRACTION * (fabsf(delta) - JEU_MAX_DEG))
    cause = "l'articulation n'a pas suivi le moteur";
  if (cause) {
    sensBloque = sens;
    return rep(false, detail + " : BUTEE ou blocage (" + cause + "), sens interdit");
  }
  sensBloque = 0;
  rep(true, detail);
}

void jogPas(float degres) {
  if (axe < 0) return rep(false, "pas de seance : envoyer jog <axe>");
  if (degres == 0 || fabsf(degres) > PAS_MAX_DEG)
    return rep(false, "pas hors limites (maximum " + String(PAS_MAX_DEG, 1) + " deg)");
  executer(degres, "pas");
}

void jogAller(float degres) {
  if (axe < 0) return rep(false, "pas de seance : envoyer jog <axe>");
  float actuel;
  if (!angle(axe, actuel)) return rep(false, "encodeur illisible");
  if (fabsf(degres - actuel) < 0.1f) return rep(true, "deja a cet angle");
  executer(degres - actuel, "trajet");
}

void jogLimite(int cote) {
  if (axe < 0) return rep(false, "pas de seance : envoyer jog <axe>");
  float actuel;
  if (!angle(axe, actuel)) return rep(false, "encodeur illisible");
  // En retrait de la position montree, vers le zero.
  float valeur = cote ? actuel - MARGE_LIMITE_DEG : actuel + MARGE_LIMITE_DEG;
  if ((cote && valeur < 0) || (!cote && valeur > 0))
    return rep(false, "trop pres du zero : une limite " + String(cote ? "haute" : "basse") +
                          " doit etre a plus de " + String(MARGE_LIMITE_DEG, 0) + " deg du zero, du bon cote");
  if (!limiteEnregistrer(axe, cote, valeur)) return rep(false, "ecriture en memoire refusee");
  rep(true, String("limite ") + (cote ? "haute" : "basse") + " de " + AXES[axe].nom + " = " +
                String(valeur, 2) + " deg (position montree " + String(actuel, 2) + ", marge " +
                String(MARGE_LIMITE_DEG, 0) + ")");
}

// Fin de seance : l'axe reste tenu la ou il est (regle de tenue).
void jogFin() {
  if (axe < 0) return rep(false, "pas de seance en cours");
  String nom = AXES[axe].nom;
  rep(true, "fin de seance sur " + nom + ", moteur tenu sur place");
  jogAbandonner();
}

void limitesAfficher() {
  for (size_t i = 0; i < NB_AXES; i++) {
    String bas = limiteDefinie(i, 0) ? String(limiteValeur(i, 0), 2) : String("non definie");
    String haut = limiteDefinie(i, 1) ? String(limiteValeur(i, 1), 2) : String("non definie");
    Serial.printf("LIMITE;%s;basse %s;haute %s;plafond +/-%.0f\n", AXES[i].nom, bas.c_str(),
                  haut.c_str(), AXES[i].plafondDeg);
  }
  Serial.println("LIMITE;fin");
}

}  // namespace principal
