// Reglages du mode flux modifiables sans reflasher (commande "reglage"),
// pour l'enquete sur l'oscillation de J1 (A_FAIRE.md, 2026-12-12).
//
// Ils sont gardes dans la memoire permanente de l'ESP32 : l'ouverture du port
// USB redemarre l'ESP32 sur le PC de Jibs, et la webapp l'ouvre en se
// connectant ; un reglage en memoire vive serait perdu avant l'essai.
// Valeurs par defaut : celles de config.h. "reglage defaut" les remet toutes.
// Tant qu'un reglage differe de sa valeur par defaut, l'autodiagnostic le
// signale par une ligne AVERT (elle ne bloque rien) : on ne l'oublie pas.
#pragma once

#include <Arduino.h>

namespace principal {

void reglagesCharger();

// Rampe de la carte pendant le flux (0 a 255, 0 = sans rampe).
uint8_t reglageAcceleration();
// Gain de suivi (1/s) et gain du rattrapage par l'encodeur (1/s), par axe.
float reglageSuivi(size_t axe);
float reglageCorrection(size_t axe);
// Frequence (Hz) de la resonance contre laquelle la consigne de l'axe est
// faconnee en mode flux ; 0 = pas de filtre (defaut).
float reglageFiltre(size_t axe);
// Jeu compense a chaque changement de sens en mode flux (degres) ; 0 = aucun.
float reglageJeu(size_t axe);
// Table de correction des encodeurs appliquee (include/table_encodeurs.h).
bool reglageTable();

// Gains internes (96H) ecrits dans la carte d'un axe par la commande "pid" :
// notes ici pour que diag les rappelle (la carte ne les relit pas forcement).
void pidNoter(size_t axe, const long gains[4]);
String pidTexte(size_t axe);   // "defauts du manuel" ou "Kp .. Ki .. Kd .. Kv .."
// Gains notes pour l'axe ; false s'ils valent les defauts du manuel.
bool pidGains(size_t axe, long gains[4]);

// Texte des reglages qui different de la valeur par defaut ("" si aucun).
String reglagesModifies();

// Commande "reglage ..." recue du PC (ligne entiere). Repond REGLAGE;...;fin.
void reglageCommande(const String &ligne);

}  // namespace principal
