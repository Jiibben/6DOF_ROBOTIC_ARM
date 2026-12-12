#include "memoire.h"
#include <Preferences.h>
#include "config.h"

namespace servos {

static Preferences memoire;
static bool zDefini[NB_AXES];
static uint16_t zValeur[NB_AXES];
static bool lDefinie[NB_AXES][2];
static float lValeur[NB_AXES][2];

static String cleZero(size_t axe) { return String("zero") + AXES[axe].nom; }
static String cleLimite(size_t axe, int cote) { return String(cote ? "max" : "min") + AXES[axe].nom; }

void memoireCharger() {
  memoire.begin("servos6dof", true);
  for (size_t i = 0; i < NB_AXES; i++) {
    zDefini[i] = memoire.isKey(cleZero(i).c_str());
    zValeur[i] = zDefini[i] ? memoire.getUShort(cleZero(i).c_str(), 0) : 0;
    for (int c = 0; c < 2; c++) {
      lDefinie[i][c] = memoire.isKey(cleLimite(i, c).c_str());
      lValeur[i][c] = lDefinie[i][c] ? memoire.getFloat(cleLimite(i, c).c_str(), 0) : 0;
    }
  }
  memoire.end();
}

bool zeroDefini(size_t axe) { return axe < NB_AXES && zDefini[axe]; }
uint16_t zeroValeur(size_t axe) { return axe < NB_AXES ? zValeur[axe] : 0; }

bool zeroEnregistrer(size_t axe, uint16_t brut) {
  if (axe >= NB_AXES || brut > 4095) return false;
  memoire.begin("servos6dof", false);
  bool ok = memoire.putUShort(cleZero(axe).c_str(), brut) == sizeof(uint16_t);
  memoire.end();
  if (ok) {
    zDefini[axe] = true;
    zValeur[axe] = brut;
  }
  return ok;
}

// Le servo ne franchit pas le passage 4095 -> 0 en mode position : pas de
// repliement ici, l'angle suit la position brute sur toute la plage.
bool angleAxe(size_t axe, uint16_t brut, float &degres) {
  if (!zeroDefini(axe)) return false;
  degres = AXES[axe].signe * ((int32_t)brut - (int32_t)zValeur[axe]) * 360.0f / 4096.0f;
  return true;
}

bool brutPourAngle(size_t axe, float degres, uint16_t &brut) {
  if (!zeroDefini(axe)) return false;
  long v = (long)zValeur[axe] + lroundf(AXES[axe].signe * degres * 4096.0f / 360.0f);
  if (v < SERVO_BRUT_MIN || v > SERVO_BRUT_MAX) return false;
  brut = (uint16_t)v;
  return true;
}

bool limiteDefinie(size_t axe, int cote) { return axe < NB_AXES && lDefinie[axe][cote ? 1 : 0]; }
float limiteValeur(size_t axe, int cote) { return axe < NB_AXES ? lValeur[axe][cote ? 1 : 0] : 0; }

bool limiteEnregistrer(size_t axe, int cote, float degres) {
  if (axe >= NB_AXES) return false;
  cote = cote ? 1 : 0;
  memoire.begin("servos6dof", false);
  bool ok = memoire.putFloat(cleLimite(axe, cote).c_str(), degres) == sizeof(float);
  memoire.end();
  if (ok) {
    lDefinie[axe][cote] = true;
    lValeur[axe][cote] = degres;
  }
  return ok;
}

}  // namespace servos
