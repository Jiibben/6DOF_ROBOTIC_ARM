#include "autodiag.h"
#include <Arduino.h>
#include "config.h"
#include "encodeurs.h"
#include "mks_can.h"
#include "reglages.h"
#include "zero.h"

namespace principal {

static BilanDiag bilan;

static void ligne(const String &element, const char *niveau, const String &detail) {
  if (niveau[0] == 'A') bilan.avertissements++;
  if (niveau[0] == 'E') bilan.erreurs++;
  Serial.printf("DIAG;%s;%s;%s\n", element.c_str(), niveau, detail.c_str());
}

static void diagEncodeur(size_t axe) {
  const Axe &a = AXES[axe];
  String nom = String(a.nom) + " encodeur";
  LectureEncodeur l;
  if (!encodeurLire(a.canalEncodeur, l)) {
    ligne(nom, "ERREUR", "pas de reponse sur le canal " + String(a.canalEncodeur) +
                             " (cable, alimentation 3,3 V)");
    return;
  }
  if (l.aimant == Aimant::NonDetecte) {
    ligne(nom, "ERREUR", "aimant non detecte, angle inutilisable");
    return;
  }
  // Stabilite au repos : ecart entre la plus petite et la plus grande
  // lecture, en tenant compte du passage par zero.
  int16_t mini = 0, maxi = 0;
  uint8_t ratees = 0;
  for (uint8_t i = 0; i < DIAG_NB_LECTURES; i++) {
    LectureEncodeur m;
    if (!encodeurLire(a.canalEncodeur, m) || m.aimant == Aimant::NonDetecte) {
      ratees++;
      continue;
    }
    int16_t d = (int16_t)m.brut - (int16_t)l.brut;
    if (d > 2048) d -= 4096;
    if (d < -2048) d += 4096;
    if (d < mini) mini = d;
    if (d > maxi) maxi = d;
    delay(5);
  }
  float deg;
  bool zero = angleArticulation(axe, l.brut, deg);
  String detail = (zero ? "articulation " + String(deg, 2) + " deg" : String("ZERO NON DEFINI")) +
                  ", brut " + String(l.brut) + ", gain " + String(l.gain) +
                  ", ecart au repos " + String(maxi - mini) + " points";
  if (ratees > 0)
    ligne(nom, "ERREUR", detail + ", " + String(ratees) + " lectures ratees sur " +
                             String(DIAG_NB_LECTURES));
  else if (maxi - mini > DIAG_ECART_MAX)
    ligne(nom, "ERREUR", detail + " : instable (bruit, aimant, ou l'axe bouge)");
  else if (!zero)
    ligne(nom, "ERREUR", detail + " : mettre le bras tout droit puis envoyer \"zero\"");
  else if (l.aimant != Aimant::Ok)
    ligne(nom, "AVERT", detail + ", " + aimantTexte(l.aimant));
  else
    ligne(nom, "OK", detail);
}

static void diagCarte(const Axe &a) {
  String nom = String(a.nom) + " carte ID " + String(a.idCan);
  InfosCarte infos;
  if (!mksLireInfos(a.idCan, infos)) {
    ligne(nom, "ERREUR", "pas de reponse (24 V, cablage CAN, CanID, CanRate)");
    return;
  }
  String detail = String(infos.type == 2 ? "42D" : infos.type == 4 ? "57D" : "type inconnu") +
                  " V" + String(infos.version[0]) + "." + String(infos.version[1]) + "." +
                  String(infos.version[2]);
  bool erreur = false, avert = false;
  if (infos.type != a.typeCarte) {
    detail += ", TYPE INATTENDU (ID regle sur la mauvaise carte ?)";
    erreur = true;
  }
  if (!infos.calibree) {
    detail += ", NON CALIBREE (lancer Cal, moteur a vide)";
    erreur = true;
  }
  uint8_t mode;
  if (!mksLireMode(a.idCan, mode)) {
    detail += ", mode illisible";
    erreur = true;
  } else if (mode != MODE_ATTENDU) {
    detail += ", MODE " + String(mode) + " au lieu de " + String(MODE_ATTENDU) + " (SR_vFOC)";
    erreur = true;
  }
  bool bloque;
  if (!mksLireBlocage(a.idCan, bloque)) {
    detail += ", blocage illisible";
    erreur = true;
  } else if (bloque) {
    detail += ", PROTECTION DE BLOCAGE DECLENCHEE";
    erreur = true;
  }
  uint16_t mA;
  if (mksLireCourant(a.idCan, mA)) detail += ", plafond " + String(mA) + " mA";
  else {
    detail += ", courant illisible";
    avert = true;
  }
  int64_t pos;
  if (mksLirePosition(a.idCan, pos)) detail += ", position " + String((long)(pos * a.signeLecture));
  else {
    detail += ", position illisible";
    erreur = true;
  }
  bool active;
  if (mksLireActive(a.idCan, active)) {
    detail += active ? ", moteur tenu" : ", MOTEUR LIBRE (non tenu)";
    if (!active) avert = true;
  } else {
    detail += ", activation illisible";
    erreur = true;
  }
  ligne(nom, erreur ? "ERREUR" : avert ? "AVERT" : "OK", detail);
}

BilanDiag autodiagnostic() {
  bilan = {0, 0};
  Serial.println("DIAG;debut");

  if (multiplexeurPresent()) ligne("multiplexeur", "OK", "repond a 0x70");
  else ligne("multiplexeur", "ERREUR", "absent a 0x70 (3,3 V, SDA D21, SCL D22, A0 A1 A2 a GND)");
  for (size_t i = 0; i < NB_AXES; i++) diagEncodeur(i);

  for (size_t i = 0; i < NB_AXES; i++) diagCarte(AXES[i]);

  // Apres les echanges : si les cartes repondent, les compteurs sont bas.
  EtatBusCan e = canEtat();
  String detail = "err emission " + String(e.erreursEmission) + ", err reception " +
                  String(e.erreursReception);
  if (!e.actif) ligne("bus CAN", "ERREUR", detail + ", bus inactif");
  else if (e.erreursEmission > DIAG_ERREURS_CAN_MAX || e.erreursReception > DIAG_ERREURS_CAN_MAX)
    ligne("bus CAN", "AVERT", detail + " (eleve : cartes hors tension recemment, ou cablage)");
  else ligne("bus CAN", "OK", detail);

  // La coherence encodeur / moteur est surveillee au repos par main.cpp.
  // Non fait : coherence absolue (elle demande des reductions et des
  // encodeurs justes sur toute la course, voir FIRMWARE_PLAN.md section 32).
  // Reglages du flux changes par la commande "reglage" : rappel a chaque diagnostic.
  String modifies = reglagesModifies();
  if (modifies.length()) ligne("reglages du flux", "AVERT", "differents du defaut : " + modifies + " (reglage defaut pour revenir)");

  ligne("coherence encodeur-moteur", "OK",
        "surveillee au repos, seuil " + String(COHERENCE_ECART_MAX_DEG, 1) + " deg");

  Serial.printf("DIAG;fin;%s;%d erreur(s), %d avertissement(s)\n",
                bilan.erreurs ? "ERREUR" : bilan.avertissements ? "AVERT" : "OK", bilan.erreurs,
                bilan.avertissements);
  return bilan;
}

}  // namespace principal
