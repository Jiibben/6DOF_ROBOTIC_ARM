// Mouvement coordonne des axes J1 a J3 vers des angles d'articulation,
// dans les limites apprises. Reponse finale : "REP;ok;..." ou "REP;refus;...".
#pragma once

#include <Arduino.h>
#include "config.h"

namespace principal {

// cible[i] en degres ; bouge[i] = false laisse l'axe ou il est.
// Refuse si l'autodiagnostic est en erreur, si un zero ou une limite
// manque, si une cible sort des limites ou si un moteur est libre.
//
// duree (secondes) : temps que doit prendre le trajet. 0 = le plus vite
// possible. Si la duree demandee est trop courte pour la vitesse maximale,
// le trajet prend sa duree minimale. Les vitesses de chaque axe sont
// calculees pour que tous arrivent ensemble.
//
// seulementVerifier : ne bouge pas ; fait toutes les verifications et
// repond "REP;ok;...;duree <s>" avec la duree minimale du trajet. Sert au
// programme PC pour accorder les deux cartes avant de lancer un mouvement.
//
// Pendant un mouvement, arret de tous les axes (qui restent tenus) sur :
// caractere recu, blocage, sortie des limites, encodeur ou carte muets.
void mouvementAller(const float cible[NB_AXES], const bool bouge[NB_AXES], bool diagOk,
                    float duree = 0, bool seulementVerifier = false);

}  // namespace principal
