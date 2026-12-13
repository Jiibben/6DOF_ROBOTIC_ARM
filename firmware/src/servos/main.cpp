// Programme des servos du bras 6DOF : axes J4 a J6 (ST3215), par l'adaptateur
// Waveshare "Bus Servo Adapter (A)". Il tourne dans sa propre tache sur l'ESP32
// principal, a cote du programme de J1 a J3 (src/demarrage.cpp). Ses lignes
// passent par le port USB commun, precedees de "s:" (include/canal.h) :
// "s:etat" pour lui demander son etat. Copie de firmware_servos/ (ancienne
// carte "Servo Driver with ESP32"), seuls changent les broches, le canal et
// le namespace.
//
// REGLE DE TENUE (FIRMWARE_PLAN.md, section 23) : ce firmware ne libere
// jamais un servo de lui-meme. Liberer demande l'ordre "libre <axe>".
// Rien ne bouge sans ordre.
//
// Mouvements possibles : le pas a pas d'un axe (seance "jog"), pour
// apprendre les limites, et le mouvement coordonne "bouge" dans les
// limites apprises. Memes commandes que le firmware principal (firmware/).
//
// Commandes (une par ligne) :
//   qui                   identite du firmware
//   diag                  autodiagnostic
//   etat                  une ligne par axe
//   tiens [axe]           verrouille un servo la ou il est, ou tous
//   libre <axe>           libere UN servo (l'axe peut tomber)
//   zeros                 affiche les zeros enregistres
//   zero [axe [valeur]]   la position actuelle devient le zero (tous les
//                         axes, un axe, ou une valeur notee)
//   centre <axe>          recentre le servo : sa position actuelle devient
//                         le milieu de sa plage (ecrit dans le servo) ; le
//                         zero de l'axe est a refaire ensuite
//   limites               affiche les limites apprises
//   limites <axe> <min> <max>   remet des limites notees
//   jog <axe> / pas <deg> / va <deg> / limite min|max / fin
//   bouge <j4> <j5> <j6>  va a ces angles ; "=" laisse un axe en place ;
//                         option "t=<secondes>" en dernier : duree du trajet
//   duree <j4> <j5> <j6>  ne bouge pas : verifie l'ordre et donne la duree
//                         minimale du trajet
//   flux                  mode flux : consignes continues du PC (application
//                         web, webapp/) ; protocole dans include/flux.h.
//                         "stop" en sort. Les servos restent tenus.
// Pendant un mouvement "bouge" ou un pas, tout caractere recu arrete les servos.

#include <Arduino.h>
#include "config.h"
#include "flux.h"
#include "memoire.h"
#include "mouvement.h"
#include "sts.h"

namespace servos {

static const char *IDENTITE = "bras6dof-servos 0.6 (ST3215 J4-J6 a 700 pas/s, avance 130 ms, adaptateur Waveshare, ESP32 unique, prefixe s:)";
static bool diagOk = false;

static int axeNomme(const String &nom) {
  for (size_t i = 0; i < NB_AXES; i++)
    if (nom.equalsIgnoreCase(AXES[i].nom)) return i;
  return -1;
}

static void autodiagnostic() {
  int erreurs = 0, avertissements = 0;
  Serial.println("DIAG;debut");
  for (size_t i = 0; i < NB_AXES; i++) {
    const Axe &a = AXES[i];
    String nom = String(a.nom) + " servo ID " + String(a.id);
    EtatServo e;
    if (!stsLireEtat(a.id, e)) {
      Serial.printf("DIAG;%s;ERREUR;pas de reponse (12 V, cable du bus, ID)\n", nom.c_str());
      erreurs++;
      continue;
    }
    float deg;
    bool zero = angleAxe(i, e.position, deg);
    String detail = (zero ? "axe " + String(deg, 2) + " deg" : String("ZERO NON DEFINI")) + ", brut " +
                    String(e.position) + ", " + String(e.tension, 1) + " V, " + String(e.temperature) +
                    " C, " + (e.couple ? "tenu" : "LIBRE (non tenu)");
    bool erreur = false, avert = !e.couple || !zero;
    if (e.mode != 0) {
      detail += ", MODE " + String(e.mode) + " au lieu de 0 (position)";
      erreur = true;
    }
    if (e.erreur) {
      detail += ", octet d'erreur 0x" + String(e.erreur, HEX);
      erreur = true;
    }
    if (e.tension < TENSION_MIN_V || e.tension > TENSION_MAX_V) {
      detail += ", TENSION HORS PLAGE";
      erreur = true;
    }
    if (e.temperature >= TEMPERATURE_MAX_C) {
      detail += ", TROP CHAUD";
      erreur = true;
    } else if (e.temperature >= TEMPERATURE_AVERT_C) {
      detail += ", chaud";
      avert = true;
    }
    Serial.printf("DIAG;%s;%s;%s\n", nom.c_str(), erreur ? "ERREUR" : avert ? "AVERT" : "OK",
                  detail.c_str());
    erreurs += erreur;
    avertissements += (!erreur && avert);
  }
  diagOk = erreurs == 0;
  Serial.printf("DIAG;fin;%s;%d erreur(s), %d avertissement(s)\n",
                erreurs ? "ERREUR" : avertissements ? "AVERT" : "OK", erreurs, avertissements);
}

static void afficherEtat() {
  for (size_t i = 0; i < NB_AXES; i++) {
    const Axe &a = AXES[i];
    EtatServo e;
    if (!stsLireEtat(a.id, e)) {
      Serial.printf("ETAT;%s;servo muet\n", a.nom);
      continue;
    }
    float deg;
    String ang = angleAxe(i, e.position, deg) ? String(deg, 2) + " deg" : String("inconnue (zero non defini)");
    Serial.printf("ETAT;%s;servo %d, %s;charge %d, %.1f V, %d C%s;articulation %s\n", a.nom, e.position,
                  e.couple ? "TENU" : "LIBRE", e.charge, e.tension, e.temperature,
                  e.enMouvement ? ", en mouvement" : "", ang.c_str());
  }
  Serial.printf("ETAT;fin;diag %s\n", diagOk ? "OK" : "PAS OK");
}

static void traiter(String ligne) {
  ligne.trim();
  if (ligne == "qui") {
    Serial.printf("QUI;%s\n", IDENTITE);
  } else if (ligne == "diag") {
    autodiagnostic();
  } else if (ligne == "etat") {
    afficherEtat();
  } else if (ligne.startsWith("tiens")) {
    String nom = ligne.substring(5);
    nom.trim();
    for (size_t i = 0; i < NB_AXES; i++) {
      if (nom.length() > 0 && !nom.equalsIgnoreCase(AXES[i].nom)) continue;
      String detail;
      bool ok = tenir(i, detail);
      Serial.printf("TIENS;%s;%s;%s\n", AXES[i].nom, ok ? "tenu" : "ECHEC", detail.c_str());
    }
    Serial.println("TIENS;fin");
  } else if (ligne == "kp" || ligne.startsWith("kp ")) {
    // "kp" : lit le Kp de J4 a J6. "kp J5 40" : ecrit 40 (0 a 254) et relit.
    char nom[8] = "";
    int v = -1;
    int n = sscanf(ligne.c_str(), "kp %7s %d", nom, &v);
    if (n < 1) {
      for (size_t i = 0; i < NB_AXES; i++) {
        uint8_t kp = 0;
        bool ok = stsLireKp(AXES[i].id, kp);
        Serial.printf("KP;%s;%s\n", AXES[i].nom, ok ? String(kp).c_str() : "muet");
      }
    } else if (n == 2 && v >= 0 && v <= 254) {
      int i = axeNomme(String(nom));
      if (i < 0) {
        Serial.println("KP;REFUS : axe inconnu (J4, J5 ou J6)");
      } else if (jogAxe() >= 0) {
        Serial.println("KP;REFUS : seance pas a pas en cours, envoyer fin");
      } else {
        uint8_t avant = 0, apres = 0;
        bool lu0 = stsLireKp(AXES[i].id, avant);
        bool ecrit = stsEcrireKp(AXES[i].id, (uint8_t)v);
        delay(200);
        bool lu1 = stsLireKp(AXES[i].id, apres);
        Serial.printf("KP;%s;avant %s;ecrit %d;%s;relu %s\n", AXES[i].nom,
                      lu0 ? String(avant).c_str() : "?", v, ecrit ? "accepte" : "sans accuse",
                      lu1 ? String(apres).c_str() : "?");
      }
    } else {
      Serial.println("KP;REFUS : syntaxe : kp   ou   kp J5 40 (0 a 254)");
    }
  } else if (ligne.startsWith("centre ")) {
    int i = axeNomme(ligne.substring(7));
    EtatServo avant, apres;
    int16_t decAvant = 0, decApres = 0;
    if (i < 0) {
      Serial.println("CENTRE;REFUS : nommer l'axe, ex. centre J4");
    } else if (jogAxe() >= 0) {
      Serial.println("CENTRE;REFUS : seance pas a pas en cours, envoyer fin");
    } else if (!stsLireEtat(AXES[i].id, avant) || !stsLireDecalage(AXES[i].id, decAvant)) {
      Serial.printf("CENTRE;%s;REFUS : servo muet\n", AXES[i].nom);
    } else {
      bool envoye = stsRecentrer(AXES[i].id);
      delay(500);
      bool relu = stsLireEtat(AXES[i].id, apres) && stsLireDecalage(AXES[i].id, decApres);
      Serial.printf("CENTRE;%s;ordre %s;position %d -> %s;decalage %d -> %s\n", AXES[i].nom,
                    envoye ? "accepte" : "sans accuse", avant.position,
                    relu ? String(apres.position).c_str() : "?", decAvant,
                    relu ? String(decApres).c_str() : "?");
      bool centre = relu && abs((int)apres.position - 2048) <= 20;
      // Reverrouiller sur place, et poser un zero provisoire : l'ancien ne
      // vaut plus rien puisque toutes les positions ont glisse.
      String detail;
      bool tenu = tenir(i, detail);
      if (centre) zeroEnregistrer(i, apres.position);
      Serial.printf("CENTRE;%s;%s;servo %s;%s\n", AXES[i].nom,
                    centre ? "RECENTRE, zero provisoire pose ici, limites a refaire"
                           : "ECHEC : la position n'est pas revenue vers 2048",
                    tenu ? "tenu" : "NON TENU", detail.c_str());
    }
    Serial.println("CENTRE;fin");
  } else if (ligne == "zeros") {
    for (size_t i = 0; i < NB_AXES; i++) {
      if (zeroDefini(i)) Serial.printf("ZERO;%s;%d\n", AXES[i].nom, zeroValeur(i));
      else Serial.printf("ZERO;%s;non defini\n", AXES[i].nom);
    }
    Serial.println("ZERO;fin");
  } else if (ligne == "zero" || ligne.startsWith("zero ")) {
    char nom[8] = "";
    long v = -1;
    int n = sscanf(ligne.c_str(), "zero %7s %ld", nom, &v);
    for (size_t i = 0; i < NB_AXES; i++) {
      if (n >= 1 && strcasecmp(nom, AXES[i].nom) != 0) continue;
      EtatServo e;
      long brut = v;
      if (n < 2) brut = stsLireEtat(AXES[i].id, e) ? (long)e.position : -1;
      if (brut < SERVO_BRUT_MIN || brut > SERVO_BRUT_MAX)
        Serial.printf("ZERO;%s;REFUS : servo muet ou position trop pres du bord de sa plage\n", AXES[i].nom);
      else if (zeroEnregistrer(i, (uint16_t)brut))
        Serial.printf("ZERO;%s;%ld\n", AXES[i].nom, brut);
      else
        Serial.printf("ZERO;%s;ERREUR : ecriture en memoire refusee\n", AXES[i].nom);
    }
    Serial.println("ZERO;fin");
  } else if (ligne == "limites") {
    limitesAfficher();
  } else if (ligne.startsWith("limites ")) {
    char nom[8] = "";
    float mini = 0, maxi = 0;
    if (sscanf(ligne.c_str(), "limites %7s %f %f", nom, &mini, &maxi) == 3) {
      for (size_t i = 0; i < NB_AXES; i++) {
        if (strcasecmp(nom, AXES[i].nom) != 0) continue;
        if (mini >= 0 || maxi <= 0 || mini < -AXES[i].plafondDeg || maxi > AXES[i].plafondDeg)
          Serial.printf("LIMITE;%s;REFUS : il faut min < 0 < max, dans le plafond de +/-%.0f\n", AXES[i].nom,
                        AXES[i].plafondDeg);
        else if (!limiteEnregistrer(i, 0, mini) || !limiteEnregistrer(i, 1, maxi))
          Serial.printf("LIMITE;%s;ERREUR : ecriture en memoire refusee\n", AXES[i].nom);
      }
    }
    limitesAfficher();
  } else if (ligne.startsWith("jog ")) {
    jogDebut(ligne.substring(4), diagOk);
  } else if (ligne.startsWith("pas ")) {
    jogPas(ligne.substring(4).toFloat());
  } else if (ligne.startsWith("va ")) {
    jogAller(ligne.substring(3).toFloat());
  } else if (ligne == "limite min") {
    jogLimite(0);
  } else if (ligne == "limite max") {
    jogLimite(1);
  } else if (ligne == "fin") {
    jogFin();
  } else if (ligne.startsWith("bouge ") || ligne.startsWith("duree ")) {
    bool verifier = ligne.startsWith("duree ");
    if (!verifier && jogAxe() >= 0) {
      Serial.println("REP;refus;;seance pas a pas en cours : envoyer fin");
      return;
    }
    float cible[NB_AXES] = {};
    bool bouge[NB_AXES] = {};
    char mots[NB_AXES][12] = {};
    char option[16] = "";
    float duree = 0;
    int n = sscanf(ligne.c_str() + 6, "%11s %11s %11s %15s", mots[0], mots[1], mots[2], option);
    if (n < (int)NB_AXES || (n == 4 && sscanf(option, "t=%f", &duree) != 1)) {
      Serial.println("REP;refus;;usage : bouge <j4> <j5> <j6> [t=<secondes>], = pour ne pas bouger un axe");
      return;
    }
    for (size_t i = 0; i < NB_AXES; i++) {
      if (strcmp(mots[i], "=") == 0) continue;
      char *finMot;
      cible[i] = strtof(mots[i], &finMot);
      if (*finMot != 0) {
        Serial.println("REP;refus;;angle illisible");
        return;
      }
      bouge[i] = true;
    }
    mouvementAller(cible, bouge, diagOk, duree, verifier);
  } else if (ligne == "flux") {
    fluxExecuter(diagOk);
  } else if (ligne == "stop") {
    Serial.println("REP;ok;;pas de flux en cours");
  } else if (ligne.startsWith("c ")) {
    // Consigne arrivee apres la sortie du flux : ignoree.
  } else if (ligne.startsWith("libre ")) {
    int i = axeNomme(ligne.substring(6));
    if (i < 0) Serial.println("LIBRE;REFUS : nommer l'axe, ex. libre J6");
    else Serial.printf("LIBRE;%s;%s\n", AXES[i].nom, stsCouple(AXES[i].id, false) ? "libere" : "pas de reponse");
    Serial.println("LIBRE;fin");
  } else if (ligne.length() > 0) {
    Serial.println("commandes : qui | diag | etat | tiens [axe] | libre <axe> | centre <axe> | zeros | zero [axe [valeur]] | limites [axe min max] | jog <axe> | pas <deg> | va <deg> | limite min|max | fin | bouge <j4> <j5> <j6> [t=s] | duree <j4> <j5> <j6> | flux");
  }
}

void setup() {
  // Le port USB est ouvert par canauxDemarrer() (src/demarrage.cpp).
  delay(500);
  Serial.println();
  Serial.printf("QUI;%s\n", IDENTITE);
  stsDemarrer();
  memoireCharger();
  delay(100);
  if (TENIR_AU_DEMARRAGE) {
    for (size_t i = 0; i < NB_AXES; i++) {
      String detail;
      bool ok = tenir(i, detail);
      Serial.printf("EVT;%s;verrouillage au demarrage : %s;%s\n", AXES[i].nom, ok ? "tenu" : "ECHEC",
                    detail.c_str());
    }
  }
  autodiagnostic();
  Serial.println("commandes : qui | diag | etat | tiens [axe] | libre <axe> | centre <axe> | zeros | zero [axe [valeur]] | limites [axe min max] | jog <axe> | pas <deg> | va <deg> | limite min|max | fin | bouge <j4> <j5> <j6> [t=s] | duree <j4> <j5> <j6> | flux");
}

void loop() {
  static String ligne;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      traiter(ligne);
      ligne = "";
    } else if (ligne.length() < 80) {
      ligne += c;
    }
  }
  delay(5);
}

}  // namespace servos
