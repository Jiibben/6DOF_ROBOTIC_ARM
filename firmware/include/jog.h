// Mouvement pas a pas d'un seul axe, pour apprendre les limites d'angle
// avec les fleches du clavier (outil PC : tools/jog.py).
// Chaque commande se termine par une ligne "REP;ok;..." ou "REP;refus;...".
#pragma once

#include <Arduino.h>

namespace principal {

// Axe de la seance en cours, ou -1.
int jogAxe();
// La carte de l'axe ne repond plus (arret d'urgence) : fin de seance.
void jogAbandonner();

void jogDebut(const String &nomAxe, bool diagOk);  // "jog J2"
void jogPas(float degres);                         // "pas 1.0"
void jogAller(float degres);                       // "va 0"
void jogLimite(int cote);                          // "limite min" / "limite max"
void jogFin();                                     // "fin" : l'axe reste tenu sur place
void limitesAfficher();                            // "limites"

}  // namespace principal
