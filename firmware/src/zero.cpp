#include "zero.h"
#include <Preferences.h>
#include "config.h"
#include "reglages.h"
#include "table_encodeurs.h"

namespace principal {

static Preferences memoire;
static bool defini[NB_AXES];
static uint16_t valeur[NB_AXES];

static bool limDefinie[NB_AXES][2];
static float limValeur[NB_AXES][2];

static String cle(size_t axe) { return String("zero") + AXES[axe].nom; }
static String cleLimite(size_t axe, int cote) {
  return String(cote ? "max" : "min") + AXES[axe].nom;
}

void zerosCharger() {
  memoire.begin("bras6dof", true);
  for (size_t i = 0; i < NB_AXES; i++) {
    defini[i] = memoire.isKey(cle(i).c_str());
    valeur[i] = defini[i] ? memoire.getUShort(cle(i).c_str(), 0) : 0;
    for (int c = 0; c < 2; c++) {
      limDefinie[i][c] = memoire.isKey(cleLimite(i, c).c_str());
      limValeur[i][c] = limDefinie[i][c] ? memoire.getFloat(cleLimite(i, c).c_str(), 0) : 0;
    }
  }
  memoire.end();
}

bool zeroDefini(size_t axe) { return axe < NB_AXES && defini[axe]; }
uint16_t zeroValeur(size_t axe) { return axe < NB_AXES ? valeur[axe] : 0; }

bool zeroEnregistrer(size_t axe, uint16_t brut) {
  if (axe >= NB_AXES || brut > 4095) return false;
  memoire.begin("bras6dof", false);
  bool ok = memoire.putUShort(cle(axe).c_str(), brut) == sizeof(uint16_t);
  memoire.end();
  if (ok) {
    defini[axe] = true;
    valeur[axe] = brut;
  }
  return ok;
}

bool angleArticulation(size_t axe, uint16_t brut, float &degres) {
  if (!zeroDefini(axe)) return false;
  int32_t d = (int32_t)brut - (int32_t)valeur[axe];
  if (d > 2048) d -= 4096;
  if (d < -2048) d += 4096;
  degres = AXES[axe].signeEncodeur * d * 360.0f / 4096.0f;
  // Table de correction de l'encodeur (tools/table_encodeurs.py), si activee
  // ("reglage table 1") : interpolation lineaire, bornee aux extremites.
  if (reglageTable() && axe < 3 && TAILLE_TABLE[axe] > 1) {
    float x = (degres - DEBUT_TABLE_DEG[axe]) / PAS_TABLE_DEG;
    size_t n = TAILLE_TABLE[axe];
    float c;
    if (x <= 0) c = TABLES[axe][0];
    else if (x >= n - 1) c = TABLES[axe][n - 1];
    else {
      size_t k = (size_t)x;
      float f = x - k;
      c = TABLES[axe][k] + f * (TABLES[axe][k + 1] - TABLES[axe][k]);
    }
    degres -= c / 1000.0f;
  }
  return true;
}

bool limiteDefinie(size_t axe, int cote) { return axe < NB_AXES && limDefinie[axe][cote ? 1 : 0]; }
float limiteValeur(size_t axe, int cote) { return axe < NB_AXES ? limValeur[axe][cote ? 1 : 0] : 0; }

bool limiteEnregistrer(size_t axe, int cote, float degres) {
  if (axe >= NB_AXES) return false;
  cote = cote ? 1 : 0;
  memoire.begin("bras6dof", false);
  bool ok = memoire.putFloat(cleLimite(axe, cote).c_str(), degres) == sizeof(float);
  memoire.end();
  if (ok) {
    limDefinie[axe][cote] = true;
    limValeur[axe][cote] = degres;
  }
  return ok;
}

}  // namespace principal
