// Cartes Makerbase MKS SERVO42D / 57D sur le bus CAN.
// Protocole : software/research/mks_can.md, corrige par les essais
// (FIRMWARE_PLAN.md, section 16).
#pragma once

#include <Arduino.h>
#include "driver/twai.h"

namespace principal {

struct EtatBusCan {
  bool actif;
  uint32_t erreursEmission;
  uint32_t erreursReception;
  uint32_t erreursBus;
};

struct InfosCarte {
  bool calibree;
  uint8_t type;         // 2 = 42D, 4 = 57D
  uint8_t version[3];   // micrologiciel, ex. 1.0.9
};

bool canDemarrer();
EtatBusCan canEtat();
// Relance le bus s'il s'est coupe (cartes hors tension, arret d'urgence).
void canEntretenir();

bool mksLireInfos(uint8_t id, InfosCarte &infos);
bool mksLirePosition(uint8_t id, int64_t &points);   // 16384 par tour moteur
bool mksLireActive(uint8_t id, bool &active);
bool mksLireBlocage(uint8_t id, bool &bloque);
bool mksLireMode(uint8_t id, uint8_t &mode);         // 5 = SR_vFOC
bool mksLireCourant(uint8_t id, uint16_t &mA);       // plafond regle (Ma)
// Change le plafond de courant sans le sauvegarder (revient a la valeur enregistree a la coupure).
bool mksReglerCourant(uint8_t id, uint16_t mA);
// Active (arbre verrouille) ou libere le moteur. true si la carte confirme.
bool mksActiver(uint8_t id, bool actif);
// Subdivision (microsteps par pas, commande 84H) : 1, 2, 4, ... 128.
// true si la carte accepte. Le reglage change l'echelle du moteur : ne pas
// l'utiliser sans verifier diag et un petit deplacement.
bool mksSubdivision(uint8_t id, uint8_t n);

// Reglage interne de la boucle vFOC de la carte (commande 96H, manuel p.46-47) :
// Kp, Ki, Kd, Kv, chacun de 0 a 1024. Defauts du manuel : Kp 220 (0xDC),
// Ki 100 (0x64), Kd 270 (0x10E), Kv 320 (0x140). Le manuel deconseille d'y
// toucher et ne dit pas si la carte les garde a la coupure. Deux trames :
// quoi = 0 pour (Kp, Ki), 1 pour (Kd, Kv). true si la carte repond 1.
bool mksEcrirePid(uint8_t id, uint8_t quoi, uint16_t a, uint16_t b);
// Relecture par 00H avec l'octet de choix (00 : Kp, Ki ; 01 : Kd, Kv), format
// trouve dans l'issue #41 du depot Makerbase (2026-12-13) : reponse
// 96 aHi aLo bHi bLo CRC. false sans reponse valide.
bool mksRelirePid(uint8_t id, uint8_t quoi, uint16_t &a, uint16_t &b);
// Defauts du manuel, dans l'ordre Kp, Ki, Kd, Kv.
static const uint16_t PID_DEFAUT[4] = {220, 100, 270, 320};

// --- Ordres de mouvement ---
// Deplacement relatif en points du capteur de la carte (16384 par tour
// moteur, signe = sens). true si la carte a accepte l'ordre.
bool mksDeplacerRelatif(uint8_t id, int32_t points, uint16_t trMin, uint8_t acc);
// Attend que la carte signale la fin du deplacement relatif en cours.
// code : 2 = termine, 3 = arrete par une fin de course, 0 = echec.
// Renvoie false si le delai expire ou si un caractere arrive sur le port
// serie (demande d'arret) ; interrompu dit lequel des deux.
bool mksAttendreFin(uint8_t id, uint32_t delaiMs, uint8_t &code, bool &interrompu);
// Arret immediat ; le moteur reste active et tient sa position.
bool mksArreter(uint8_t id);

// Deplacement vers une position absolue, dans l'echelle des ORDRES
// (= signeLecture x lecture 31H, essais du 2026-11-17, FIRMWARE_PLAN.md
// section 19). La carte accepte un nouvel ordre pendant le mouvement : la
// cible et la vitesse changent a la volee (manuel, F5H).
// Renvoie 1 = accepte, 0 = refuse par la carte, -1 = pas d'accuse dans le
// delai (attenteMs).
int mksAllerAbsolu(uint8_t id, int32_t points, uint16_t trMin, uint8_t acc, uint32_t attenteMs);

}  // namespace principal
