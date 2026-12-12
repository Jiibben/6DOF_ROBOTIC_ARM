// Mode flux : le PC envoie des consignes d'angles en continu (application
// web, webapp/). Le bras suit sans s'arreter entre deux consignes.
//
// Protocole, une ligne par message :
//   PC -> carte   flux                 entree dans le mode
//   carte -> PC   REP;ok;J1 a, J2 b, J3 c;flux actif...   (ou REP;refus)
//   PC -> carte   c <t_ms> <j1> <j2> <j3>   consigne (degres) pour
//                                      l'instant t de l'horloge du PC ;
//                                      environ 50 par seconde, meme a l'arret
//   carte -> PC   T;<t_ms>;<j1>;<j2>;<j3>;<tampon_ms>;<cycle_ms>
//                                      angles mesures par les encodeurs,
//                                      25 par seconde
//   PC -> carte   stop                 sortie du mode ; toute autre ligne
//                                      que "c ..." arrete aussi
//   carte -> PC   REP;ok;...;flux termine   ou   REP;refus;...;ARRET : raison
//
// Regle de tenue : en sortie de flux, quelle qu'en soit la raison, les
// moteurs sont arretes et restent tenus. Rien n'est jamais libere.
#pragma once

#include <Arduino.h>

namespace principal {

// Bloque jusqu'a la sortie du mode flux.
void fluxExecuter(bool diagOk);

}  // namespace principal
