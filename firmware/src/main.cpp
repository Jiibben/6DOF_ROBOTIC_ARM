// Firmware du bras 6DOF, ESP32 principal : moteurs J1 a J3 (CAN) et
// encodeurs d'articulation (I2C). Les servos J4 a J6 tournent sur le meme
// ESP32, dans une autre tache (src/servos/, lignes prefixees "s:" sur le port
// USB, include/canal.h).
//
// REGLE DE TENUE (decidee avec Jibs le 2026-11-18, FIRMWARE_PLAN.md
// section 23) : un moteur alimente est toujours tenu. Les cartes
// verrouillent les moteurs a la mise sous 24 V ; ce firmware ne les libere
// JAMAIS de lui-meme, ni au demarrage, ni en cas d'erreur. En cas de
// probleme la reaction est "arreter et tenir". Liberer un axe demande
// l'ordre explicite "libre <axe>". Rien ne bouge sans ordre.
//
// Mouvements possibles : le pas a pas d'un axe (seance "jog"), pour
// apprendre les limites, et le mouvement coordonne "bouge", dans les
// limites apprises, avec rattrapage du jeu d'apres les encodeurs.
//
// Commandes (une par ligne) :
//   qui                   identite du firmware
//   diag                  relance l'autodiagnostic
//   etat                  une ligne par axe : moteur, encodeur, angle
//   libre <axe>           libere UN moteur (l'axe peut tomber)
//   tiens [axe]           verrouille un moteur, ou tous
//   zeros                 affiche le zero enregistre de chaque articulation
//   zero                  la pose actuelle devient le zero de TOUS les axes
//   zero <axe>            idem pour un seul axe, ex. "zero J2"
//   zero <axe> <valeur>   remet un zero note auparavant, ex. "zero J2 1511"
//   limites               affiche les limites d'angle apprises
//   limites <axe> <min> <max>   remet des limites notees, ex. "limites J1 -97.5 106.1"
//   bouge <j1> <j2> <j3>  va a ces angles (degres), les axes arrivent
//                         ensemble ; "=" laisse un axe en place,
//                         ex. "bouge 30 = -45". Option "t=<secondes>"
//                         en dernier : duree du trajet, ex. "bouge 30 0 0 t=8"
//   duree <j1> <j2> <j3>  ne bouge pas : verifie l'ordre et donne la duree
//                         minimale du trajet
//   jog <axe>             debut de seance pas a pas sur cet axe
//   pas <degres>          un pas de l'articulation
//   va <degres>           va a cet angle d'articulation
//   limite min|max        la position actuelle devient la limite
//   fin                   fin de seance ; l'axe reste tenu sur place
//   reglage               reglages du flux gardes en memoire (include/reglages.h) :
//                         reglage acceleration <0-255>, reglage suivi <axe> <gain>,
//                         reglage correction <axe> <gain>, reglage filtre <axe> <Hz>,
//                         reglage defaut
//   flux                  mode flux : consignes continues du PC (application
//                         web, webapp/) ; protocole dans include/flux.h.
//                         "stop" en sort. Les moteurs restent tenus.
// Pendant un mouvement "bouge" ou un pas, tout caractere recu arrete le moteur.
// Outil PC pour piloter aux fleches : tools/jog.py.
// Remise a zero : amener le bras tout droit aux fleches (moteurs tenus),
// attendre qu'il soit immobile, puis envoyer "zero".

#include <Arduino.h>
#include "autodiag.h"
#include "config.h"
#include "encodeurs.h"
#include "flux.h"
#include "jog.h"
#include "mks_can.h"
#include "mouvement.h"
#include "reglages.h"
#include "zero.h"

namespace principal {

static const char *IDENTITE = "bras6dof-principal 1.3 (CAN J1-J3, encodeurs I2C 400 kHz + table J1 J3, flux, vitesses 120/75/150, J1 Kd 750 suivi 3 jeu 1.0 ; ESP32 unique)";

// Vrai si le dernier autodiagnostic n'a trouve aucune erreur. Servira a
// refuser les mouvements quand ils existeront.
static bool diagOk = false;
// Carte vue au dernier passage de la surveillance.
static bool presente[NB_AXES];

// --- Coherence moteur / encodeur au repos ---
// Reference prise apres chaque commande : position du moteur (en degres
// d'articulation) et angle lu par l'encodeur.
static bool refValide[NB_AXES];
static float refMoteurDeg[NB_AXES], refAngleDeg[NB_AXES];
static bool incoherent[NB_AXES];

static bool lireCoherence(size_t i, float &moteurDeg, float &angleDeg) {
  const Axe &a = AXES[i];
  int64_t pos;
  LectureEncodeur l;
  if (!mksLirePosition(a.idCan, pos)) return false;
  if (!encodeurLire(a.canalEncodeur, l) || l.aimant == Aimant::NonDetecte) return false;
  if (!angleArticulation(i, l.brut, angleDeg)) return false;
  moteurDeg = (float)(pos * a.signeLecture) / 16384.0f / a.reduction * 360.0f;
  return true;
}

static void coherenceReference() {
  for (size_t i = 0; i < NB_AXES; i++)
    refValide[i] = lireCoherence(i, refMoteurDeg[i], refAngleDeg[i]);
}

// Au repos, l'articulation doit suivre son moteur. Sinon : transmission qui
// glisse, carte qui a perdu son compteur, ou encodeur defaillant.
static void coherenceVerifier() {
  for (size_t i = 0; i < NB_AXES; i++) {
    float moteur, angle;
    if (!refValide[i] || incoherent[i] || !lireCoherence(i, moteur, angle)) continue;
    float dMoteur = moteur - refMoteurDeg[i];
    float dAngle = angle - refAngleDeg[i];
    if (dAngle > 180) dAngle -= 360;
    if (dAngle < -180) dAngle += 360;
    if (fabsf(dAngle - dMoteur) <= COHERENCE_ECART_MAX_DEG) continue;
    incoherent[i] = true;
    diagOk = false;
    Serial.printf("EVT;%s;INCOHERENCE : l'articulation a bouge de %.2f deg, le moteur de %.2f deg."
                  " Mouvements bloques jusqu'a \"diag\".\n",
                  AXES[i].nom, dAngle, dMoteur);
  }
}

// Remet dans les cartes les gains internes notes par la commande "pid" (la
// carte les garde-t-elle a la coupure du 24 V ? le manuel ne le dit pas).
// Appelee au demarrage et quand les cartes reapparaissent.
static void reappliquerPid() {
  for (size_t i = 0; i < NB_AXES; i++) {
    long g[4];
    if (!pidGains(i, g)) continue;  // defauts du manuel : rien a ecrire
    bool ok = mksEcrirePid(AXES[i].idCan, 0, (uint16_t)g[0], (uint16_t)g[1]) &&
              mksEcrirePid(AXES[i].idCan, 1, (uint16_t)g[2], (uint16_t)g[3]);
    Serial.printf("EVT;%s;gains internes remis dans la carte (%s) : %s\n", AXES[i].nom, pidTexte(i).c_str(),
                  ok ? "acceptes" : "REFUSES ou sans reponse");
  }
}

static void lancerDiag() {
  BilanDiag b = autodiagnostic();
  diagOk = b.erreurs == 0;
  for (size_t i = 0; i < NB_AXES; i++) incoherent[i] = false;
  coherenceReference();
}

// Surveille la presence des cartes. Ne libere jamais un moteur.
static void surveiller() {
  bool retour = false;
  for (size_t i = 0; i < NB_AXES; i++) {
    bool active;
    bool vue = mksLireActive(AXES[i].idCan, active);
    if (vue && !presente[i]) {
      Serial.printf("EVT;%s;carte ID %d presente, moteur %s\n", AXES[i].nom, AXES[i].idCan,
                    active ? "tenu" : "LIBRE");
      retour = true;
      refValide[i] = false;  // le compteur de la carte repart de zero
    }
    if (!vue && presente[i]) {
      Serial.printf("EVT;%s;carte ID %d ne repond plus\n", AXES[i].nom, AXES[i].idCan);
      diagOk = false;
      if (jogAxe() == (int)i) jogAbandonner();
    }
    presente[i] = vue;
  }
  coherenceVerifier();
  canEntretenir();
  // Des cartes viennent d'apparaitre (mise sous 24 V) : refaire le point
  // une fois qu'elles sont toutes la.
  if (retour) {
    bool toutes = true;
    for (size_t i = 0; i < NB_AXES; i++) toutes = toutes && presente[i];
    if (toutes) {
      reappliquerPid();
      lancerDiag();
    }
  }
}

static void afficherEtat() {
  for (size_t i = 0; i < NB_AXES; i++) {
    const Axe &a = AXES[i];
    int64_t pos;
    bool active;
    LectureEncodeur l;
    String s = String("ETAT;") + a.nom + ";";
    if (mksLirePosition(a.idCan, pos) && mksLireActive(a.idCan, active))
      s += "moteur " + String((long)(pos * a.signeLecture)) + " points, " +
           (active ? "TENU" : "LIBRE");
    else
      s += "carte muette";
    s += ";";
    if (incoherent[i]) s += " INCOHERENT (envoyer diag)";
    if (encodeurLire(a.canalEncodeur, l))
    {
      float deg;
      s += "encodeur " + String(l.brut) + ", " + aimantTexte(l.aimant) + ";articulation ";
      if (l.aimant == Aimant::NonDetecte) s += "inconnue (aimant)";
      else if (angleArticulation(i, l.brut, deg)) s += String(deg, 2) + " deg";
      else s += "inconnue (zero non defini)";
    }
    else
      s += "encodeur muet";
    Serial.println(s);
  }
  Serial.printf("ETAT;fin;diag %s;lectures encodeur ratees %lu sur %lu\n", diagOk ? "OK" : "PAS OK",
                (unsigned long)encodeursNbEchecs(), (unsigned long)encodeursNbLectures());
}

static void afficherZeros() {
  for (size_t i = 0; i < NB_AXES; i++) {
    if (zeroDefini(i)) Serial.printf("ZERO;%s;%d\n", AXES[i].nom, zeroValeur(i));
    else Serial.printf("ZERO;%s;non defini\n", AXES[i].nom);
  }
  Serial.println("ZERO;fin");
}

// Prend la pose actuelle comme zero d'un axe. Refuse si l'encodeur n'est
// pas fiable ou si l'articulation bouge pendant la mesure.
static void prendreZero(size_t i) {
  const Axe &a = AXES[i];
  LectureEncodeur l;
  if (!encodeurLire(a.canalEncodeur, l) || l.aimant == Aimant::NonDetecte) {
    Serial.printf("ZERO;%s;REFUS : encodeur illisible ou aimant non detecte\n", a.nom);
    return;
  }
  // Moyenne sur une serie de lectures, autour de la premiere.
  int32_t somme = 0;
  int16_t mini = 0, maxi = 0;
  for (uint8_t n = 0; n < DIAG_NB_LECTURES; n++) {
    LectureEncodeur m;
    if (!encodeurLire(a.canalEncodeur, m) || m.aimant == Aimant::NonDetecte) {
      Serial.printf("ZERO;%s;REFUS : lecture ratee pendant la mesure\n", a.nom);
      return;
    }
    int16_t d = (int16_t)m.brut - (int16_t)l.brut;
    if (d > 2048) d -= 4096;
    if (d < -2048) d += 4096;
    if (d < mini) mini = d;
    if (d > maxi) maxi = d;
    somme += d;
    delay(5);
  }
  if (maxi - mini > DIAG_ECART_MAX) {
    Serial.printf("ZERO;%s;REFUS : l'articulation bouge (ecart %d points)\n", a.nom, maxi - mini);
    return;
  }
  int32_t moyenne = (int32_t)l.brut + (int32_t)lroundf((float)somme / DIAG_NB_LECTURES);
  uint16_t brut = (uint16_t)((moyenne + 4096) % 4096);
  bool avait = zeroDefini(i);
  uint16_t ancien = zeroValeur(i);
  if (!zeroEnregistrer(i, brut)) {
    Serial.printf("ZERO;%s;ERREUR : ecriture en memoire refusee\n", a.nom);
    return;
  }
  if (avait) Serial.printf("ZERO;%s;%d (ancien : %d)\n", a.nom, brut, ancien);
  else Serial.printf("ZERO;%s;%d (premier enregistrement)\n", a.nom, brut);
}

static void commandeZero(const String &ligne) {
  char nom[8] = "";
  long v = -1;
  int n = sscanf(ligne.c_str(), "zero %7s %ld", nom, &v);
  if (n < 1) {  // "zero" seul : tous les axes
    for (size_t i = 0; i < NB_AXES; i++) prendreZero(i);
    Serial.println("ZERO;fin");
    return;
  }
  for (size_t i = 0; i < NB_AXES; i++) {
    if (strcasecmp(nom, AXES[i].nom) != 0) continue;
    if (n == 1) prendreZero(i);
    else if (v < 0 || v > 4095) Serial.printf("ZERO;%s;REFUS : valeur hors 0..4095\n", AXES[i].nom);
    else if (zeroEnregistrer(i, (uint16_t)v)) Serial.printf("ZERO;%s;%ld (remis a la main)\n", AXES[i].nom, v);
    else Serial.printf("ZERO;%s;ERREUR : ecriture en memoire refusee\n", AXES[i].nom);
    Serial.println("ZERO;fin");
    return;
  }
  Serial.println("ZERO;REFUS : axe inconnu (J1, J2 ou J3)");
}

// microstep J2 64 : regle la subdivision (84H) de la carte MKS de l'axe.
// Seulement 1, 2, 4, ... 128. A verifier ensuite par diag et un petit deplacement.
static void commandeMicrostep(const String &ligne) {
  char nom[8] = "";
  int n = 0;
  if (sscanf(ligne.c_str(), "microstep %7s %d", nom, &n) != 2) {
    Serial.println("MICROSTEP;REFUS;syntaxe : microstep J2 64");
    return;
  }
  if (n < 1 || n > 128 || (n & (n - 1)) != 0) {
    Serial.println("MICROSTEP;REFUS;valeur : 1, 2, 4, ... 128");
    return;
  }
  for (size_t i = 0; i < NB_AXES; i++) {
    if (strcasecmp(nom, AXES[i].nom) != 0) continue;
    bool ok = mksSubdivision(AXES[i].idCan, (uint8_t)n);
    Serial.printf("MICROSTEP;%s;%d;%s\n", AXES[i].nom, n, ok ? "OK" : "REFUS ou pas de reponse");
    return;
  }
  Serial.println("MICROSTEP;REFUS;axe inconnu (J1, J2 ou J3)");
}

// pid J1                     relit (essai par 00H) le reglage interne de la carte de J1
// pid J1 <kp> <ki> <kd> <kv>  ecrit ces quatre gains (0 a 1024) dans la carte (96H)
// pid J1 defaut              remet les valeurs du firmware (PID_CARTE, config.h)
// Les valeurs ecrites sont notees dans la memoire de l'ESP32 : diag les rappelle
// tant qu'elles different des defauts (la carte ne dit pas toujours ce qu'elle a).
static void commandePid(const String &ligne) {
  char nom[8] = "", mot[12] = "";
  long g[4] = {-1, -1, -1, -1};
  int n = sscanf(ligne.c_str(), "pid %7s %11s %ld %ld %ld", nom, mot, &g[1], &g[2], &g[3]);
  int i = -1;
  for (size_t k = 0; k < NB_AXES; k++)
    if (n >= 1 && strcasecmp(nom, AXES[k].nom) == 0) i = (int)k;
  if (i < 0) {
    Serial.println("PID;REFUS;syntaxe : pid J1 | pid J1 <kp> <ki> <kd> <kv> | pid J1 defaut");
    Serial.println("PID;fin");
    return;
  }
  const Axe &a = AXES[i];
  if (n >= 2) {
    bool defaut = strcmp(mot, "defaut") == 0;
    if (defaut) for (int k = 0; k < 4; k++) g[k] = PID_CARTE[i][k];
    else g[0] = strtol(mot, nullptr, 10);
    bool valides = defaut || n == 5;
    for (int k = 0; k < 4; k++) valides = valides && g[k] >= 0 && g[k] <= 1024;
    if (!valides) {
      Serial.println("PID;REFUS;quatre gains de 0 a 1024 : pid J1 <kp> <ki> <kd> <kv>, ou pid J1 defaut");
    } else if (jogAxe() >= 0) {
      Serial.println("PID;REFUS;seance pas a pas en cours : envoyer fin");
    } else {
      bool ok1 = mksEcrirePid(a.idCan, 0, (uint16_t)g[0], (uint16_t)g[1]);
      bool ok2 = mksEcrirePid(a.idCan, 1, (uint16_t)g[2], (uint16_t)g[3]);
      Serial.printf("PID;%s;ecrit Kp %ld Ki %ld Kd %ld Kv %ld;Kp/Ki %s;Kd/Kv %s\n", a.nom, g[0], g[1], g[2], g[3],
                    ok1 ? "accepte" : "REFUSE ou sans reponse", ok2 ? "accepte" : "REFUSE ou sans reponse");
      if (ok1 && ok2) pidNoter(i, g);
    }
  }
  uint16_t kp = 0, ki = 0, kd = 0, kv = 0;
  bool lu1 = mksRelirePid(a.idCan, 0, kp, ki), lu2 = mksRelirePid(a.idCan, 1, kd, kv);
  Serial.printf("PID;%s;relu dans la carte : Kp %s Ki %s Kd %s Kv %s\n", a.nom, lu1 ? String(kp).c_str() : "?",
                lu1 ? String(ki).c_str() : "?", lu2 ? String(kd).c_str() : "?", lu2 ? String(kv).c_str() : "?");
  Serial.printf("PID;%s;dernier ecrit d'apres l'ESP32 : %s\n", a.nom, pidTexte(i).c_str());
  Serial.println("PID;fin");
}

static void traiter(String ligne) {
  ligne.trim();
  if (ligne == "qui") {
    Serial.printf("QUI;%s\n", IDENTITE);
  } else if (ligne == "diag") {
    lancerDiag();
  } else if (ligne == "etat") {
    afficherEtat();
  } else if (ligne == "limites") {
    limitesAfficher();
  } else if (ligne.startsWith("limites ")) {
    char nom[8] = "";
    float mini = 0, maxi = 0;
    bool fait = false;
    if (sscanf(ligne.c_str(), "limites %7s %f %f", nom, &mini, &maxi) == 3) {
      for (size_t i = 0; i < NB_AXES; i++) {
        if (strcasecmp(nom, AXES[i].nom) != 0) continue;
        fait = true;
        if (mini >= 0 || maxi <= 0 || mini < -AXES[i].plafondDeg || maxi > AXES[i].plafondDeg)
          Serial.printf("LIMITE;%s;REFUS : il faut min < 0 < max, dans le plafond de +/-%.0f\n",
                        AXES[i].nom, AXES[i].plafondDeg);
        else if (!limiteEnregistrer(i, 0, mini) || !limiteEnregistrer(i, 1, maxi))
          Serial.printf("LIMITE;%s;ERREUR : ecriture en memoire refusee\n", AXES[i].nom);
      }
    }
    if (!fait) Serial.println("LIMITE;REFUS : usage limites <axe> <min> <max>");
    limitesAfficher();
  } else if (ligne.startsWith("courant ")) {
    // "courant J1 2000" : plafond de courant de la carte 42D de J1, en mA, non sauvegarde.
    // J1 seulement (800 a 3000 mA, maximum de la carte) : le courant nominal du moteur
    // n'est pas connu, monter par paliers et surveiller sa temperature.
    char nom[8] = "";
    int mA = 0;
    if (sscanf(ligne.c_str(), "courant %7s %d", nom, &mA) != 2 || strcasecmp(nom, AXES[0].nom) != 0 ||
        mA < 800 || mA > 3000) {
      Serial.println("COURANT;REFUS;syntaxe : courant J1 <800..3000 mA>");
    } else {
      uint16_t avant = 0, apres = 0;
      bool lu0 = mksLireCourant(AXES[0].idCan, avant);
      bool ok = mksReglerCourant(AXES[0].idCan, (uint16_t)mA);
      delay(100);
      bool lu1 = mksLireCourant(AXES[0].idCan, apres);
      Serial.printf("COURANT;%s;avant %s mA;demande %d;%s;relu %s mA\n", AXES[0].nom,
                    lu0 ? String(avant).c_str() : "?", mA, ok ? "accepte" : "REFUS ou pas de reponse",
                    lu1 ? String(apres).c_str() : "?");
    }
  } else if (ligne.startsWith("pid ")) {
    commandePid(ligne);
  } else if (ligne == "reglage" || ligne.startsWith("reglage ")) {
    reglageCommande(ligne);
  } else if (ligne.startsWith("microstep ")) {
    commandeMicrostep(ligne);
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
      Serial.println("REP;refus;;usage : bouge <j1> <j2> <j3> [t=<secondes>], = pour ne pas bouger un axe");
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
  } else if (ligne == "flux") {
    fluxExecuter(diagOk);
  } else if (ligne == "stop") {
    Serial.println("REP;ok;;pas de flux en cours");
  } else if (ligne.startsWith("c ")) {
    // Consigne arrivee apres la sortie du flux : ignoree.
  } else if (ligne.startsWith("libre ") || ligne == "libre") {
    // Un seul axe a la fois, nomme explicitement.
    String nom = ligne.substring(5);
    nom.trim();
    bool trouve = false;
    for (size_t i = 0; i < NB_AXES; i++) {
      if (!nom.equalsIgnoreCase(AXES[i].nom)) continue;
      trouve = true;
      if (jogAxe() == (int)i) jogAbandonner();
      Serial.printf("LIBRE;%s;%s\n", AXES[i].nom,
                    mksActiver(AXES[i].idCan, false) ? "libere" : "pas de reponse");
    }
    if (!trouve) Serial.println("LIBRE;REFUS : nommer l'axe, ex. libre J1");
    Serial.println("LIBRE;fin");
  } else if (ligne.startsWith("tiens")) {
    String nom = ligne.substring(5);
    nom.trim();
    for (size_t i = 0; i < NB_AXES; i++) {
      if (nom.length() > 0 && !nom.equalsIgnoreCase(AXES[i].nom)) continue;
      Serial.printf("TIENS;%s;%s\n", AXES[i].nom,
                    mksActiver(AXES[i].idCan, true) ? "tenu" : "pas de reponse");
    }
    Serial.println("TIENS;fin");
  } else if (ligne == "zeros") {
    afficherZeros();
  } else if (ligne == "zero" || ligne.startsWith("zero ")) {
    commandeZero(ligne);
  } else if (ligne.length() > 0) {
    Serial.println("commandes : qui | diag | etat | libre <axe> | tiens [axe] | zeros | zero [axe [valeur]] | limites [axe min max] | bouge <j1> <j2> <j3> [t=s] | duree <j1> <j2> <j3> | jog <axe> | pas <deg> | va <deg> | limite min|max | fin | flux | reglage [acceleration <0-255> | suivi|correction <axe> <gain> | filtre <axe> <Hz> | jeu <axe> <deg> | table 0|1 | defaut] | pid <axe> [kp ki kd kv | defaut]");
  }
}

void setup() {
  // Le port USB est ouvert par canauxDemarrer() (src/demarrage.cpp).
  delay(500);
  Serial.println();
  Serial.printf("QUI;%s\n", IDENTITE);
  encodeursDemarrer();
  zerosCharger();
  reglagesCharger();
  if (!canDemarrer()) Serial.println("EVT;bus CAN;le controleur CAN de l'ESP32 n'a pas demarre");

  // Aucun ordre aux moteurs ici : ils restent dans l'etat ou les cartes
  // les tiennent (regle de tenue).
  for (size_t i = 0; i < NB_AXES; i++) {
    bool active;
    presente[i] = mksLireActive(AXES[i].idCan, active);
  }
  reappliquerPid();
  lancerDiag();
  Serial.println("commandes : qui | diag | etat | libre <axe> | tiens [axe] | zeros | zero [axe [valeur]] | limites [axe min max] | bouge <j1> <j2> <j3> [t=s] | duree <j1> <j2> <j3> | jog <axe> | pas <deg> | va <deg> | limite min|max | fin | flux | reglage [acceleration <0-255> | suivi|correction <axe> <gain> | filtre <axe> <Hz> | jeu <axe> <deg> | table 0|1 | defaut] | pid <axe> [kp ki kd kv | defaut]");
}

void loop() {
  static String ligne;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (ligne.length() > 0) {
        traiter(ligne);
        coherenceReference();  // la commande a pu faire bouger un axe
      }
      ligne = "";
    } else if (ligne.length() < 80) {
      ligne += c;
    }
  }
  static uint32_t prochain = 0;
  if ((int32_t)(millis() - prochain) >= 0) {
    prochain = millis() + SURVEILLANCE_MS;
    surveiller();
  }
  delay(5);
}

}  // namespace principal
