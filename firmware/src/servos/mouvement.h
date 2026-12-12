// Mouvements des servos : pas a pas d'un axe (seance "jog", pour apprendre
// les limites) et mouvement coordonne "bouge" dans les limites apprises.
// Chaque commande se termine par "REP;ok;..." ou "REP;refus;...".
#pragma once

#include <Arduino.h>
#include "config.h"

namespace servos {

// Verrouille un servo sur sa position du moment.
bool tenir(size_t axe, String &detail);

int jogAxe();
void jogDebut(const String &nomAxe, bool diagOk);
void jogPas(float degres);
void jogAller(float degres);
void jogLimite(int cote);
void jogFin();
void limitesAfficher();

// duree (secondes) : temps que doit prendre le trajet, 0 = le plus vite
// possible ; les axes arrivent ensemble. seulementVerifier : ne bouge pas,
// fait les verifications et repond "REP;ok;...;duree <s>" (duree minimale).
void mouvementAller(const float cible[NB_AXES], const bool bouge[NB_AXES], bool diagOk,
                    float duree = 0, bool seulementVerifier = false);

}  // namespace servos
