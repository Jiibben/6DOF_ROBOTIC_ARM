// Point d'entree de l'ESP32 unique du bras (regroupement du 2026-12-12).
//
// Deux programmes tournent cote a cote, chacun avec sa boucle, comme quand ils
// etaient sur deux cartes :
//   - principal (J1 a J3, CAN et encodeurs) : tache Arduino habituelle, coeur 1 ;
//   - servos (J4 a J6, ST3215) : sa propre tache, coeur 0.
// Ils ne partagent que le port USB (include/canal.h) : bus CAN, I2C et liaison
// des servos (UART2) sont separes, et leurs memoires permanentes ont chacune
// leur espace ("bras6dof" et "servos6dof").
#include <Arduino.h>
#include "canal.h"

namespace principal {
void setup();
void loop();
}
namespace servos {
void setup();
void loop();
}

static void tacheServos(void *) {
  servos::setup();
  for (;;) servos::loop();
}

void setup() {
  canauxDemarrer();
  delay(500);
  // Pile large : le programme des servos fabrique ses reponses avec des String.
  xTaskCreatePinnedToCore(tacheServos, "servos", 16384, nullptr, 1, nullptr, 0);
  principal::setup();
}

void loop() { principal::loop(); }
