#include "flux.h"
#include "config.h"
#include "encodeurs.h"
#include "jog.h"
#include "mks_can.h"
#include "reglages.h"
#include "zero.h"

namespace principal {

// Loi de suivi : la meme que webapp/serveur/faux_bras.py (classe Suivi), ou
// elle a ete essayee en simulation. Si on change l'une, changer l'autre.

struct Consigne {
  uint32_t t;            // instant de l'horloge du PC, ms
  float a[NB_AXES];      // angles d'articulation, degres
};

static Consigne tampon[FLUX_TAMPON];
static size_t premier = 0, nombre = 0;

static const Consigne &consigne(size_t k) { return tampon[(premier + k) % FLUX_TAMPON]; }

static void ranger(const Consigne &c) {
  if (nombre == FLUX_TAMPON) {
    premier = (premier + 1) % FLUX_TAMPON;
    nombre--;
  }
  tampon[(premier + nombre) % FLUX_TAMPON] = c;
  nombre++;
}

// Consigne interpolee a l'instant t (ms, horloge du PC). Avant la premiere
// ou apres la derniere consigne : la consigne la plus proche.
static void reference(double t, float sortie[NB_AXES]) {
  const Consigne *avant = &consigne(0);
  for (size_t k = 1; k < nombre && t > avant->t; k++) {
    const Consigne &apres = consigne(k);
    if (t <= apres.t) {
      float f = (float)((t - avant->t) / (double)(apres.t - avant->t));
      for (size_t i = 0; i < NB_AXES; i++) sortie[i] = avant->a[i] + f * (apres.a[i] - avant->a[i]);
      return;
    }
    avant = &apres;
  }
  for (size_t i = 0; i < NB_AXES; i++) sortie[i] = avant->a[i];
}

// Consigne faconnee contre une resonance (commande "reglage filtre <axe> <Hz>",
// 2026-12-12) : pour un axe dont le filtre est regle a f Hz, la consigne est
// la moyenne de la consigne a t et de celle a t - 1/(2f) (faconneur "ZV" a deux
// impulsions egales). La vibration lancee par la premiere moitie du mouvement
// est annulee par la seconde, une demi-periode plus tard. Prix : un retard
// de 1/(4f) en moyenne (36 ms a 7 Hz). Le tampon des consignes (24 x 20 ms)
// couvre largement ce retard. Filtre a 0 : consigne inchangee.
static void referenceFaconnee(double t, float sortie[NB_AXES]) {
  reference(t, sortie);
  for (size_t i = 0; i < NB_AXES; i++) {
    float f = reglageFiltre(i);
    if (f <= 0) continue;
    float avant[NB_AXES];
    reference(t - 500.0 / f, avant);
    sortie[i] = 0.5f * (sortie[i] + avant[i]);
  }
}

// Angle de l'articulation lu sur l'encodeur. false si illisible.
static bool angle(size_t i, float &deg) {
  LectureEncodeur l;
  return encodeurLireRapide(AXES[i].canalEncodeur, l) && l.aimant != Aimant::NonDetecte &&
         angleArticulation(i, l.brut, deg);
}

// Points du moteur par degre d'articulation.
static double pointsParDegre(size_t i) { return AXES[i].reduction * 16384.0 / 360.0; }

// Vitesse d'articulation maximale, en deg/s, a la vitesse moteur maximale de l'axe.
static float vitesseMaxDeg(size_t i) { return AXES[i].vMaxTrMin * 6.0f / AXES[i].reduction; }

static void rep(bool ok, const float angles[NB_AXES], const String &detail) {
  String s;
  for (size_t i = 0; i < NB_AXES; i++)
    s += String(AXES[i].nom) + " " + String(angles[i], 2) + (i + 1 < NB_AXES ? ", " : "");
  Serial.printf("REP;%s;%s;%s\n", ok ? "ok" : "refus", s.c_str(), detail.c_str());
}

void fluxExecuter(bool diagOk) {
  float mesure[NB_AXES] = {};        // dernier angle lu sur chaque encodeur
  // --- Verifications d'entree : les memes que pour "bouge" ---
  String refus;
  if (!diagOk) refus = "autodiagnostic en erreur : envoyer diag";
  else if (jogAxe() >= 0) refus = "seance pas a pas en cours : envoyer fin";
  double baseMoteur[NB_AXES] = {};   // position du moteur a l'entree, en degres d'articulation
  float baseMesure[NB_AXES] = {};    // angle de l'encodeur a l'entree
  for (size_t i = 0; i < NB_AXES && !refus.length(); i++) {
    const Axe &a = AXES[i];
    bool tenu;
    int64_t pos;
    if (!zeroDefini(i)) refus = String(a.nom) + " : zero non defini";
    else if (!limiteDefinie(i, 0) || !limiteDefinie(i, 1)) refus = String(a.nom) + " : limites non apprises";
    else if (!mksLireActive(a.idCan, tenu) || !tenu) refus = String(a.nom) + " : moteur libre ou carte muette (envoyer tiens)";
    else if (!mksLirePosition(a.idCan, pos)) refus = String(a.nom) + " : carte muette";
    else {
      // Moyenne de quelques lectures de l'encodeur, bras immobile.
      float somme = 0, premiere = 0;
      for (int n = 0; n < 5 && !refus.length(); n++) {
        float deg;
        if (!angle(i, deg)) refus = String(a.nom) + " : encodeur illisible";
        else if (n == 0) premiere = deg;
        else if (fabsf(deg - premiere) > 1.0f) refus = String(a.nom) + " : l'articulation bouge";
        somme += deg;
        delay(4);
      }
      baseMesure[i] = mesure[i] = somme / 5.0f;
      baseMoteur[i] = (double)(pos * a.signeLecture) / pointsParDegre(i);
      if (!refus.length() && (baseMesure[i] < limiteValeur(i, 0) - LIMITE_TOLERANCE_DEG ||
                              baseMesure[i] > limiteValeur(i, 1) + LIMITE_TOLERANCE_DEG))
        refus = String(a.nom) + " : hors limites a " + String(baseMesure[i], 2) + " deg (ramener l'axe avec jog)";
    }
  }
  if (refus.length()) return rep(false, mesure, refus);

  premier = nombre = 0;
  float correction[NB_AXES] = {};    // rattrapage accumule, degres
  int sensConsigne[NB_AXES] = {};    // sens de la consigne : +1, -1, 0 = pas encore connu
  float decalageJeu[NB_AXES] = {};   // compensation du jeu en cours, degres (vers sens x jeu / 2)
  float vitesse[NB_AXES] = {};       // derniere vitesse envoyee, tr/min
  bool enRoute[NB_AXES] = {};        // un ordre a ete envoye et la cible n'est pas atteinte
  bool calee = false;                // horloge du PC connue
  double decalage = 0;               // horloge locale - horloge du PC, ms
  uint32_t dernierRecu = millis();
  uint32_t cycles = 0, retards = 0, sansAccuse = 0, cycleMax = 0;
  int echecs = 0, refusCarte = 0;
  String raison;                     // raison de la sortie ; "" tant que le flux dure
  bool demandeArret = false;
  char ligne[96];
  size_t longueur = 0;

  rep(true, mesure, "flux actif, retard " + String(FLUX_RETARD_MS) + " ms");
  uint32_t prochain = millis();

  while (!raison.length() && !demandeArret) {
    // --- Lignes du PC ---
    while (Serial.available() && !raison.length() && !demandeArret) {
      char ch = Serial.read();
      if (ch != '\n' && ch != '\r') {
        if (longueur < sizeof(ligne) - 1) ligne[longueur++] = ch;
        continue;
      }
      ligne[longueur] = 0;
      size_t n = longueur;
      longueur = 0;
      if (n == 0) continue;
      Consigne c;
      unsigned long t;
      if (sscanf(ligne, "c %lu %f %f %f", &t, &c.a[0], &c.a[1], &c.a[2]) != 4) {
        if (strcmp(ligne, "stop") == 0) demandeArret = true;
        else raison = "commande recue pendant le flux";
        break;
      }
      c.t = t;
      uint32_t maintenant = millis();
      if (nombre > 0 && c.t <= consigne(nombre - 1).t) continue;  // doublon : ignore
      for (size_t i = 0; i < NB_AXES && !raison.length(); i++) {
        if (c.a[i] < limiteValeur(i, 0) || c.a[i] > limiteValeur(i, 1))
          raison = String(AXES[i].nom) + " : consigne " + String(c.a[i], 2) + " hors limites";
        else if (nombre == 0 && fabsf(c.a[i] - baseMesure[i]) > FLUX_ECART_DEPART_DEG)
          raison = String(AXES[i].nom) + " : premiere consigne a " + String(c.a[i] - baseMesure[i], 2) +
                   " deg de la position";
        else if (nombre > 0) {
          const Consigne &d = consigne(nombre - 1);
          float v = fabsf(c.a[i] - d.a[i]) * 1000.0f / (float)(c.t - d.t);
          if (v > vitesseMaxDeg(i) * FLUX_SURVITESSE + 0.5f)
            raison = String(AXES[i].nom) + " : consigne trop rapide (" + String(v, 1) + " deg/s)";
        }
      }
      if (raison.length()) break;
      ranger(c);
      // Le plus petit ecart vu entre les deux horloges = le trajet le plus
      // court sur la liaison. La petite derive suit l'ecart des quartz.
      double ecart = (double)maintenant - (double)c.t;
      decalage = calee ? min(decalage + 0.002, ecart) : ecart;
      calee = true;
      dernierRecu = maintenant;
    }
    if (raison.length() || demandeArret) break;

    if ((int32_t)(millis() - prochain) < 0) {
      delay(1);
      continue;
    }
    uint32_t debutCycle = millis();
    uint32_t debutUs = micros();
    prochain += FLUX_PERIODE_MS;
    if ((int32_t)(debutCycle - prochain) > (int32_t)(4 * FLUX_PERIODE_MS)) prochain = debutCycle;
    if (debutCycle - dernierRecu > FLUX_SILENCE_MS) {
      raison = nombre ? "silence du PC" : "aucune consigne recue";
      break;
    }
    if (nombre == 0) continue;

    // --- Un cycle de suivi ---
    double t = (double)debutCycle - decalage - (double)FLUX_RETARD_MS;
    if (t > (double)consigne(nombre - 1).t) retards++;
    float ref[NB_AXES], suite[NB_AXES], avance[NB_AXES];
    referenceFaconnee(t, ref);
    referenceFaconnee(t + FLUX_PERIODE_MS, suite);
    referenceFaconnee(t + FLUX_AVANCE_MS, avance);
    const float dt = FLUX_PERIODE_MS / 1000.0f;
    bool cycleComplet = true;
    // Diagnostic (ligne "D;") : par axe, ce qui a ete lu et envoye pendant ce cycle.
    long dMot[NB_AXES] = {}, dEnc[NB_AXES] = {}, dRes[NB_AXES] = {}, dVit[NB_AXES] = {}, dCor[NB_AXES] = {},
         dLu[NB_AXES] = {};
    int dEch[NB_AXES] = {};
    for (size_t i = 0; i < NB_AXES && !raison.length(); i++) {
      const Axe &a = AXES[i];
      int64_t lu;
      float deg;
      bool luOk = mksLirePosition(a.idCan, lu);
      uint32_t usLu = micros() - debutUs;
      dLu[i] = (long)(usLu / 100);                          // instant de la lecture, en 0,1 ms depuis le debut du cycle
      // Consigne a l'instant ou cet axe a ete lu, et non au debut du cycle : J3
      // est lu environ 7 ms apres J1, soit 0,17 deg de retard a pleine vitesse
      // (2026-12-13).
      {
        float r[NB_AXES], s[NB_AXES], av[NB_AXES];
        double tLu = t + usLu / 1000.0;
        referenceFaconnee(tLu, r);
        referenceFaconnee(tLu + FLUX_PERIODE_MS, s);
        referenceFaconnee(tLu + FLUX_AVANCE_MS, av);
        ref[i] = r[i];
        suite[i] = s[i];
        avance[i] = av[i];
      }
      if (luOk) dMot[i] = (long)(lu * a.signeLecture);
      bool encOk = luOk && angle(i, deg);
      if (!luOk || !encOk || fabsf(deg - mesure[i]) > FLUX_SAUT_ENCODEUR_DEG) {
        dEch[i] = !luOk ? 1 : !encOk ? 2 : 3;               // 1 carte muette, 2 encodeur illisible, 3 saut rejete
        cycleComplet = false;
        if (++echecs >= FLUX_ECHECS_MAX) raison = String(a.nom) + " : carte ou encodeur muet, ou lecture incoherente";
        continue;  // le moteur poursuit vers sa derniere cible, toute proche
      }
      mesure[i] = deg;
      dEnc[i] = lroundf(deg * 100.0f);
      double moteur = (double)(lu * a.signeLecture) / pointsParDegre(i);
      if (deg < limiteValeur(i, 0) - LIMITE_TOLERANCE_DEG || deg > limiteValeur(i, 1) + LIMITE_TOLERANCE_DEG) {
        raison = String(a.nom) + " : hors limites a " + String(deg, 2) + " deg";
        break;
      }
      float ecart = ref[i] - deg;
      if (fabsf(ecart) > FLUX_ERREUR_MAX_DEG) {
        raison = String(a.nom) + " : ecart de " + String(ecart, 2) + " deg entre la consigne et l'encodeur";
        break;
      }
      // Rattrapage continu d'apres l'encodeur de l'articulation.
      if (fabsf(ecart) > FLUX_BANDE_CORRECTION_DEG) correction[i] += reglageCorrection(i) * ecart * dt;
      if (fabsf(correction[i]) > FLUX_CORRECTION_MAX_DEG) {
        raison = String(a.nom) + " : moteur et encodeur divergent de " + String(correction[i], 1) + " deg";
        break;
      }
      // Position voulue du moteur, en degres d'articulation cote moteur.
      // Compensation du jeu : le sens de la consigne fixe de quel cote du jeu le
      // moteur doit se trouver ; le decalage y va en FLUX_JEU_DUREE_S.
      float jeuI = reglageJeu(i);
      if (jeuI > 0) {
        float vRef = (suite[i] - ref[i]) / dt;
        if (vRef > FLUX_JEU_SEUIL_DEG_S) sensConsigne[i] = 1;
        else if (vRef < -FLUX_JEU_SEUIL_DEG_S) sensConsigne[i] = -1;
        float but = sensConsigne[i] * jeuI / 2;
        float pas = jeuI / FLUX_JEU_DUREE_S * dt;
        decalageJeu[i] += constrain(but - decalageJeu[i], -pas, pas);
      } else {
        decalageJeu[i] = 0;
      }
      double decale = baseMoteur[i] - baseMesure[i] + correction[i] + decalageJeu[i];
      float ecartMoteur = (float)(ref[i] + decale - moteur);
      float v = (suite[i] - ref[i]) / dt + reglageSuivi(i) * ecartMoteur;   // deg/s
      double cible = avance[i] + decale;
      if ((cible - moteur) * v <= 0) v = 0;   // cible de l'autre cote : vitesse minimale
      float trMin = fabsf(v) * a.reduction / 6.0f;
      trMin = constrain(trMin, vitesse[i] - FLUX_PAS_VITESSE_TR_MIN, vitesse[i] + FLUX_PAS_VITESSE_TR_MIN);
      trMin = constrain(trMin, 0.0f, (float)a.vMaxTrMin);
      vitesse[i] = trMin;
      double ciblePoints = cible * pointsParDegre(i);
      if (fabs(ciblePoints) > 8000000.0) {
        raison = String(a.nom) + " : compteur du moteur hors plage (couper et remettre le 24 V)";
        break;
      }
      int32_t points = (int32_t)lround(ciblePoints);
      bool immobile = suite[i] == ref[i] && avance[i] == ref[i];
      int64_t reste = (int64_t)points - lu * a.signeLecture;
      dRes[i] = (long)reste;
      dCor[i] = lroundf(correction[i] * 1000.0f);
      if (immobile && llabs(reste) <= FLUX_BANDE_POINTS) {
        enRoute[i] = false;
        vitesse[i] = 0;
        continue;  // en place : la carte tient seule, rien a envoyer
      }
      uint16_t ordre = (uint16_t)max(1L, lroundf(trMin));
      int accuse = mksAllerAbsolu(a.idCan, points, ordre, reglageAcceleration(), FLUX_ATTENTE_CAN_MS);
      dVit[i] = ordre;
      if (accuse <= 0) dEch[i] = accuse < 0 ? 4 : 5;        // 4 sans accuse, 5 refuse par la carte
      enRoute[i] = true;
      if (accuse < 0) sansAccuse++;
      if (accuse == 0) {
        if (++refusCarte >= FLUX_ECHECS_MAX) raison = String(a.nom) + " : ordre refuse par la carte";
      } else {
        refusCarte = 0;
      }
    }
    if (raison.length()) break;
    if (cycleComplet) echecs = 0;
    cycles++;
    uint32_t dureeCycle = millis() - debutCycle;
    if (dureeCycle > cycleMax) cycleMax = dureeCycle;
    if (FLUX_DIAGNOSTIC) {
      // D;t;us; puis par axe : moteur (points), encodeur (0,01 deg), reste a la cible (points),
      // vitesse envoyee (tr/min, 0 = pas d'ordre), correction (0,001 deg), echec (0 = aucun), lecture (0,1 ms)
      char d[176];
      int n = snprintf(d, sizeof(d), "D;%ld;%lu", (long)t, (unsigned long)(debutUs % 1000000UL));
      for (size_t i = 0; i < NB_AXES && n < (int)sizeof(d) - 50; i++)
        n += snprintf(d + n, sizeof(d) - n, ";%ld;%ld;%ld;%ld;%ld;%d;%ld", dMot[i], dEnc[i], dRes[i], dVit[i],
                      dCor[i], dEch[i], dLu[i]);
      Serial.println(d);
    }
    if (cycles % FLUX_TELEMETRIE_TOUS_LES == 0) {
      long avanceTampon = (long)((double)consigne(nombre - 1).t - t);
      Serial.printf("T;%ld;%.2f;%.2f;%.2f;%ld;%lu\n", (long)t, mesure[0], mesure[1], mesure[2],
                    avanceTampon, (unsigned long)cycleMax);
      cycleMax = 0;
    }
  }

  // --- Sortie : arreter ce qui bouge, tout reste tenu ---
  for (size_t i = 0; i < NB_AXES; i++)
    if (enRoute[i] || raison.length()) mksArreter(AXES[i].idCan);
  delay(150);
  for (size_t i = 0; i < NB_AXES; i++) angle(i, mesure[i]);
  String bilan = String(cycles) + " cycles, " + String(retards) + " en retard, " + String(sansAccuse) +
                 " ordres sans accuse";
  if (raison.length()) rep(false, mesure, "ARRET : " + raison + " (" + bilan + ")");
  else rep(true, mesure, "flux termine (" + bilan + ")");
}

}  // namespace principal
