#include "flux.h"
#include "config.h"
#include "memoire.h"
#include "mouvement.h"
#include "sts.h"

namespace servos {

// Loi de suivi : la meme que firmware/src/flux.cpp et que
// webapp/serveur/faux_bras.py (classe Suivi). Si on change l'une, changer
// les autres. Ici le capteur est celui du servo : le rattrapage continu ne
// sert qu'a vaincre les frottements a l'arret.

struct Consigne {
  uint32_t t;            // instant de l'horloge du PC, ms
  float a[NB_AXES];      // angles des axes, degres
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

// Consigne interpolee a l'instant t (ms, horloge du PC).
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

static const float PAS_PAR_DEGRE = 4096.0f / 360.0f;

static void rep(bool ok, const float angles[NB_AXES], const String &detail) {
  String s;
  for (size_t i = 0; i < NB_AXES; i++)
    s += String(AXES[i].nom) + " " + String(angles[i], 2) + (i + 1 < NB_AXES ? ", " : "");
  Serial.printf("REP;%s;%s;%s\n", ok ? "ok" : "refus", s.c_str(), detail.c_str());
}

void fluxExecuter(bool diagOk) {
  float mesure[NB_AXES] = {};
  // --- Verifications d'entree : les memes que pour "bouge" ---
  String refus;
  if (!diagOk) refus = "autodiagnostic en erreur : envoyer diag";
  else if (jogAxe() >= 0) refus = "seance pas a pas en cours : envoyer fin";
  for (size_t i = 0; i < NB_AXES && !refus.length(); i++) {
    const Axe &a = AXES[i];
    EtatServo e;
    if (!zeroDefini(i) || !stsLireEtat(a.id, e)) refus = String(a.nom) + " : zero non defini ou servo muet";
    else if (!limiteDefinie(i, 0) || !limiteDefinie(i, 1)) refus = String(a.nom) + " : limites non apprises";
    else if (!e.couple) refus = String(a.nom) + " : servo libre (envoyer tiens " + a.nom + ")";
    else {
      angleAxe(i, e.position, mesure[i]);
      if (mesure[i] < limiteValeur(i, 0) - LIMITE_TOLERANCE_DEG || mesure[i] > limiteValeur(i, 1) + LIMITE_TOLERANCE_DEG)
        refus = String(a.nom) + " : hors limites a " + String(mesure[i], 2) + " deg (ramener l'axe avec jog)";
    }
  }
  if (refus.length()) return rep(false, mesure, refus);

  premier = nombre = 0;
  float depart[NB_AXES];
  for (size_t i = 0; i < NB_AXES; i++) depart[i] = mesure[i];
  float correction[NB_AXES] = {};    // rattrapage accumule, degres
  float vitesse[NB_AXES] = {};       // derniere vitesse envoyee, pas/s
  bool enRoute[NB_AXES] = {};
  bool calee = false;
  double decalage = 0;               // horloge locale - horloge du PC, ms
  uint32_t dernierRecu = millis();
  uint32_t cycles = 0, retards = 0, cycleMax = 0;
  int echecs = 0;
  String raison;
  bool demandeArret = false;
  char ligne[96];
  size_t longueur = 0;
  const float vMaxDeg = MVT_VITESSE / PAS_PAR_DEGRE;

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
        uint16_t brut;
        if (c.a[i] < limiteValeur(i, 0) || c.a[i] > limiteValeur(i, 1))
          raison = String(AXES[i].nom) + " : consigne " + String(c.a[i], 2) + " hors limites";
        else if (!brutPourAngle(i, c.a[i], brut))
          raison = String(AXES[i].nom) + " : consigne " + String(c.a[i], 2) +
                   " hors de la plage du servo (il ne franchit pas son passage par zero)";
        else if (nombre == 0 && fabsf(c.a[i] - depart[i]) > FLUX_ECART_DEPART_DEG)
          raison = String(AXES[i].nom) + " : premiere consigne a " + String(c.a[i] - depart[i], 2) +
                   " deg de la position";
        else if (nombre > 0) {
          const Consigne &d = consigne(nombre - 1);
          float v = fabsf(c.a[i] - d.a[i]) * 1000.0f / (float)(c.t - d.t);
          if (v > vMaxDeg * FLUX_SURVITESSE + 0.5f)
            raison = String(AXES[i].nom) + " : consigne trop rapide (" + String(v, 1) + " deg/s)";
        }
      }
      if (raison.length()) break;
      ranger(c);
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
    reference(t, ref);
    reference(t + FLUX_PERIODE_MS, suite);
    reference(t + FLUX_AVANCE_MS, avance);
    const float dt = FLUX_PERIODE_MS / 1000.0f;
    bool cycleComplet = true;
    // Diagnostic (ligne "D;") : par axe, ce qui a ete lu et envoye pendant ce cycle.
    long dPos[NB_AXES] = {}, dBut[NB_AXES] = {}, dVit[NB_AXES] = {}, dVs[NB_AXES] = {}, dCh[NB_AXES] = {};
    int dEch[NB_AXES] = {};
    for (size_t i = 0; i < NB_AXES && !raison.length(); i++) {
      const Axe &a = AXES[i];
      uint16_t pos;
      int16_t vServo = 0, charge = 0;
      bool luOk = stsLireMouvement(a.id, pos, vServo, charge);
      if (luOk) { dPos[i] = pos; dVs[i] = vServo; dCh[i] = charge; }
      if (!luOk || !angleAxe(i, pos, mesure[i])) {
        dEch[i] = 1;
        cycleComplet = false;
        if (++echecs >= FLUX_ECHECS_MAX) raison = String(a.nom) + " : servo muet";
        continue;  // le servo poursuit vers sa derniere cible, toute proche
      }
      float deg = mesure[i];
      if (deg < limiteValeur(i, 0) - LIMITE_TOLERANCE_DEG || deg > limiteValeur(i, 1) + LIMITE_TOLERANCE_DEG) {
        raison = String(a.nom) + " : hors limites a " + String(deg, 2) + " deg";
        break;
      }
      float ecart = ref[i] - deg;
      if (fabsf(ecart) > FLUX_ERREUR_MAX_DEG) {
        raison = String(a.nom) + " : ecart de " + String(ecart, 2) + " deg entre la consigne et la position";
        break;
      }
      bool immobile = suite[i] == ref[i] && avance[i] == ref[i];
      // Rattrapage continu, a l'arret seulement : frottements.
      if (immobile && fabsf(ecart) > FLUX_BANDE_CORRECTION_DEG)
        correction[i] = constrain(correction[i] + FLUX_GAIN_CORRECTION * ecart * dt, -FLUX_CORRECTION_MAX_DEG,
                                  FLUX_CORRECTION_MAX_DEG);
      float v = (suite[i] - ref[i]) / dt + FLUX_GAIN_SUIVI * (ref[i] + correction[i] - deg);  // deg/s
      float cible = avance[i] + correction[i];
      if ((cible - deg) * v <= 0) v = 0;   // cible de l'autre cote : vitesse minimale
      // Anti stick-slip : en mouvement, la cible est poussee devant, dans le sens de v.
      if (!immobile && fabsf(v) > 1.0f) cible += copysignf(FLUX_FROTTEMENT_DEG, v);
      float pasParS = fabsf(v) * PAS_PAR_DEGRE;
      pasParS = constrain(pasParS, vitesse[i] - FLUX_PAS_VITESSE, vitesse[i] + FLUX_PAS_VITESSE);
      pasParS = constrain(pasParS, 0.0f, (float)MVT_VITESSE);
      vitesse[i] = pasParS;
      // Cible en position brute du servo, bornee a sa plage.
      long brut = (long)zeroValeur(i) + lroundf(a.signe * cible * PAS_PAR_DEGRE);
      brut = constrain(brut, SERVO_BRUT_MIN, SERVO_BRUT_MAX);
      if (immobile && labs(brut - (long)pos) <= FLUX_BANDE_PAS) {
        enRoute[i] = false;
        vitesse[i] = 0;
        continue;  // en place : rien a envoyer
      }
      // En mouvement, un petit recul demande devient un maintien (pas de va-et-vient).
      const long ecartPas = brut - (long)pos;
      if (!immobile && ecartPas != 0 && labs(ecartPas) <= FLUX_RECUL_TOLERE_PAS && (ecartPas > 0) != (v > 0))
        brut = (long)pos;
      uint16_t ordre = (uint16_t)max((long)FLUX_VITESSE_MIN, lroundf(pasParS));
      dBut[i] = brut;
      dVit[i] = ordre;                                       // 0 = aucun ordre envoye ce cycle
      enRoute[i] = true;
      if (!stsAllerA(a.id, (uint16_t)brut, ordre, FLUX_ACCELERATION)) {
        dEch[i] = 4;
        cycleComplet = false;
        if (++echecs >= FLUX_ECHECS_MAX) raison = String(a.nom) + " : ordre sans accuse du servo";
      }
    }
    if (raison.length()) break;
    if (cycleComplet) echecs = 0;
    cycles++;
    uint32_t dureeCycle = millis() - debutCycle;
    if (dureeCycle > cycleMax) cycleMax = dureeCycle;
    if (FLUX_DIAGNOSTIC) {
      // D;t;us; puis par axe : position (pas), but envoye (pas), vitesse envoyee (pas/s, 0 = pas d'ordre),
      // vitesse lue sur le servo (pas/s), charge (0,1 %), echec (0 aucun, 1 lecture, 4 ordre sans accuse)
      char d[160];
      int n = snprintf(d, sizeof(d), "D;%ld;%lu", (long)t, (unsigned long)(debutUs % 1000000UL));
      for (size_t i = 0; i < NB_AXES && n < (int)sizeof(d) - 40; i++)
        n += snprintf(d + n, sizeof(d) - n, ";%ld;%ld;%ld;%ld;%ld;%d", dPos[i], dBut[i], dVit[i], dVs[i], dCh[i], dEch[i]);
      Serial.println(d);
    }
    if (cycles % FLUX_TELEMETRIE_TOUS_LES == 0) {
      long avanceTampon = (long)((double)consigne(nombre - 1).t - t);
      Serial.printf("T;%ld;%.2f;%.2f;%.2f;%ld;%lu\n", (long)t, mesure[0], mesure[1], mesure[2],
                    avanceTampon, (unsigned long)cycleMax);
      cycleMax = 0;
    }
  }

  // --- Sortie : figer ce qui bouge sur place, tout reste tenu ---
  for (size_t i = 0; i < NB_AXES; i++) {
    uint16_t pos;
    if ((enRoute[i] || raison.length()) && stsLirePosition(AXES[i].id, pos))
      stsAllerA(AXES[i].id, pos, TENUE_VITESSE, TENUE_ACCELERATION);
  }
  delay(150);
  for (size_t i = 0; i < NB_AXES; i++) {
    uint16_t pos;
    if (stsLirePosition(AXES[i].id, pos)) angleAxe(i, pos, mesure[i]);
  }
  String bilan = String(cycles) + " cycles, " + String(retards) + " en retard";
  if (raison.length()) rep(false, mesure, "ARRET : " + raison + " (" + bilan + ")");
  else rep(true, mesure, "flux termine (" + bilan + ")");
}

}  // namespace servos
