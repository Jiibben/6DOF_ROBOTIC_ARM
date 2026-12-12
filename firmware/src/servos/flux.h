// Mode flux : le PC envoie des consignes d'angles en continu (application
// web, webapp/). Les servos suivent sans s'arreter entre deux consignes.
// Meme protocole que le firmware principal (firmware/include/flux.h) :
//   PC -> carte   flux
//   carte -> PC   REP;ok;J4 a, J5 b, J6 c;flux actif...   (ou REP;refus)
//   PC -> carte   c <t_ms> <j4> <j5> <j6>    environ 50 par seconde
//   carte -> PC   T;<t_ms>;<j4>;<j5>;<j6>;<tampon_ms>;<cycle_ms>
//   PC -> carte   stop
//   carte -> PC   REP;ok;...;flux termine   ou   REP;refus;...;ARRET : raison
// En sortie de flux, les servos sont figes sur place et restent tenus.
#pragma once

#include <Arduino.h>

namespace servos {

// Bloque jusqu'a la sortie du mode flux.
void fluxExecuter(bool diagOk);

}  // namespace servos
