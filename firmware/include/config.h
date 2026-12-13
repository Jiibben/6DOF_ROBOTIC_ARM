// Configuration unique du firmware. Toute valeur reglable est ici.
// Origine des valeurs : essais du 2026-11-17, FIRMWARE_PLAN.md sections
// 16 a 19. "A AFFINER" = mesure, mais avec une precision limitee.
#pragma once

#include <Arduino.h>
#include "driver/twai.h"
#include "canal.h"

namespace principal {

// Dans ce programme, "Serial" est son canal sur le port USB partage avec les
// servos (include/canal.h) : lignes sans prefixe.
static CanalSerie &Serial __attribute__((unused)) = canalPrincipal;

// --- Broches de l'ESP32 (cablage reel, valide) ---
static const gpio_num_t PIN_CAN_TX = GPIO_NUM_4;  // D4 vers TX du SN65HVD230
static const gpio_num_t PIN_CAN_RX = GPIO_NUM_5;  // D5 vers RX du SN65HVD230
static const int PIN_SDA = 21;                    // D21 vers SDA du TCA9548A
static const int PIN_SCL = 22;                    // D22 vers SCL du TCA9548A

// --- Bus ---
#define CAN_TIMING TWAI_TIMING_CONFIG_500KBITS()  // = CanRate des cartes
static const uint32_t CAN_ATTENTE_MS = 30;        // delai d'une reponse
static const uint32_t I2C_HZ = 400000;          // 100 kHz jusqu'au 2026-12-13 ; 400 = maximum du TCA9548A
static const uint16_t I2C_DELAI_MS = 50;
static const uint8_t ADR_MUX = 0x70;              // TCA9548A, A0 A1 A2 a GND
static const uint8_t ADR_AS5600 = 0x36;

// --- Axes commandes par cet ESP32 ---
struct Axe {
  const char *nom;
  uint8_t idCan;           // CanID regle au menu de la carte Makerbase
  uint8_t typeCarte;       // 2 = MKS SERVO42D, 4 = MKS SERVO57D
  uint8_t canalEncodeur;   // canal du TCA9548A
  float reduction;         // tours moteur pour 1 tour d'articulation
  int8_t signeLecture;     // +1 ou -1 : lecture 31H par rapport aux ordres
  int8_t signeEncodeur;    // +1 ou -1 : AS5600 par rapport a un ordre positif
  float plafondDeg;        // course maximale absolue, de part et d'autre du zero
  uint16_t vMaxTrMin;      // vitesse maximale de l'arbre moteur (bouge et flux), tr/min
};

static const Axe AXES[] = {
    // nom  id  type canal reduction lecture encodeur plafond
    // Plafonds : J1 decide par Jibs (2026-11-18). J2 et J3 = premier contact
    // entre deux pieces dans le CAD moins 5 degres (J2 : 100,5 -> 95 ; J3 :
    // 135 -> 130 ; webapp/modele/geometrie_cad.json, 2026-11-24). J2 valait
    // 100 jusqu'au 2026-11-24.
    // Reductions : valeurs de CONCEPTION (reducteur x poulies), exactes par
    // construction, retenues le 2026-11-18 a la place des valeurs mesurees a
    // l'encodeur (37,2 / 87,2 / 37,8), dont l'ecart vient surtout de la
    // justesse des AS5600 (aimants trop loin).
    //   J1 : 10 x 145 / 40 = 36,25  (mechanics/ASSEMBLY_GUIDE.md)
    //   J2 : 50 x 53 / 30  = 88,33  (FIRMWARE_PLAN.md section 12). Verifie le
    //        2026-12-13 : a +/-45 deg le niveau du telephone confirme l'encodeur,
    //        et l'ecart encodeur - moteur le long des balayages est un palier
    //        (+/-1,8 deg des 30 deg) et non une pente : c'est le jeu de J2
    //        (environ 3,5 deg au total), que la pesanteur tient d'un cote et
    //        qui change de cote au passage de la verticale, pas une reduction
    //        fausse (85,06 a ete envisage puis ecarte).
    //   J3 : 10 x 72 / 20  = 36     (mechanics/ASSEMBLY_GUIDE.md, confirme par Jibs)
    {"J1", 1, 2, 5, 36.25f, +1, -1, 180.0f, 120},
    {"J2", 2, 4, 6, 88.33f, +1, +1, 95.0f, 75},
    {"J3", 3, 4, 7, 36.0f, -1, -1, 130.0f, 150},
};
static const size_t NB_AXES = sizeof(AXES) / sizeof(AXES[0]);

// Mode attendu sur les cartes : 5 = SR_vFOC (bus CAN, boucle fermee).
static const uint8_t MODE_ATTENDU = 5;

// --- Autodiagnostic ---
// Stabilite d'un encodeur au repos : ecart maximal tolere sur une serie de
// lectures, en points (4096 par tour d'articulation).
static const uint8_t DIAG_NB_LECTURES = 20;
static const uint16_t DIAG_ECART_MAX = 6;         // environ 0,5 degre
// Compteurs d'erreurs du bus CAN au-dela desquels on avertit.
static const uint32_t DIAG_ERREURS_CAN_MAX = 95;

// --- Surveillance ---
// Verification periodique de la presence des cartes. Elle ne libere jamais
// un moteur (regle de tenue).
static const uint32_t SURVEILLANCE_MS = 500;
// Coherence moteur / encodeur au repos. Apres chaque commande, le firmware
// note la position du moteur et l'angle de l'articulation de chaque axe.
// Ensuite, tant qu'aucune commande n'arrive, les deux doivent evoluer
// ensemble : si l'articulation s'ecarte de ce que le moteur a fait de plus
// que ce seuil, l'axe est declare incoherent et les mouvements sont
// bloques jusqu'au prochain "diag". Le seuil depasse le jeu de J2 (2 deg).
static const float COHERENCE_ECART_MAX_DEG = 3.5f;

// --- Mouvement pas a pas (reglage des limites aux fleches) ---
// Un seul axe a la fois, par petits deplacements qui se terminent seuls.
static const float PAS_MAX_DEG = 45.0f;           // plus grand pas accepte (demande de Jibs)
// Vitesse de l'arbre moteur. Une vitesse plus haute pour les pas de plus
// de PAS_LENT_MAX_DEG a ete essayee a 150 tr/min le 2026-11-18 : dans les
// positions ou le bras est tres charge, J2 ne tenait plus pendant un pas
// de 45 deg et le bras tombait (constate par Jibs, cause non etablie),
// alors que les petits pas a 60 tr/min passaient. Les deux vitesses sont
// donc egales pour l'instant : 60 tr/min = environ 10 deg/s sur J1 et J3,
// 4 deg/s sur J2. Ne remonter la seconde qu'apres un essai, bras peu charge.
static const float PAS_LENT_MAX_DEG = 5.0f;
static const uint16_t JOG_VITESSE_TR_MIN = 60;
static const uint16_t JOG_VITESSE_RAPIDE_TR_MIN = 60;
static const uint8_t JOG_ACCELERATION = 2;        // rampe la plus douce
// L'encodeur ne distingue pas +180 de -180 deg : aucun mouvement au-dela.
static const float ZONE_MORTE_DEG = 178.0f;
// Une limite apprise est enregistree en retrait de la position montree.
static const float MARGE_LIMITE_DEG = 5.0f;
// Detection de butee, apres chaque pas. Deux controles :
// 1. cote moteur (insensible au jeu mecanique) : le moteur cesse d'avancer
//    avant d'atteindre sa cible, ou a parcouru moins que BUTEE_FRACTION
//    de ce qui etait demande ;
// 2. cote articulation : l'encodeur a mesure moins que BUTEE_FRACTION du
//    pas, une fois retire le jeu mecanique. JEU_MAX_DEG est le jeu maximal
//    tolere a une inversion de sens (A MESURER par axe ; J1 : environ 0,2).
//    Ce controle ne s'applique donc qu'aux pas nettement plus grands que
//    le jeu.
static const float BUTEE_FRACTION = 0.5f;
static const float JEU_MAX_DEG = 2.5f;  // J2 : environ 2 deg constates
// Suivi d'un pas par la position du moteur (points, 16384 par tour moteur).
// On ne compte pas sur le message de fin de la carte : celle de J2 ne
// l'envoie plus (constate le 2026-11-18, cause non trouvee).
static const int32_t ARRIVEE_TOLERANCE = 200;     // ecart a la cible accepte
static const int32_t ARRET_TOLERANCE = 20;        // variation = moteur a l'arret
static const uint32_t BLOCAGE_MS = 1500;          // sans avancer -> butee
static const uint32_t SUIVI_PERIODE_MS = 50;

// --- Mouvement coordonne (commande "bouge") ---
// Vitesse maximale de l'arbre moteur : par axe, champ vMaxTrMin de AXES.
// Jusqu'au 2026-12-12, 60 tr/min pour les trois axes : la vitesse a laquelle
// J2 tient dans toutes les positions essayees (150 ne tenait pas, le
// 2026-11-18). Depuis, a la demande de Jibs : J1 et J3 a 120 (2 fois plus vite,
// environ 20 deg/s ; ils n'avaient jamais pose de probleme), J2 a 75 (5 deg/s,
// JAMAIS ESSAYE sous charge : premier essai bras soutenu). Essayes le meme soir :
// J1, J2 et J3 passent (erreur de suivi max 1,0 / 0,14 / 0,35 deg). J3 passe
// ensuite a 150 (25 deg/s, demande de Jibs, pas encore essaye). Le pas a pas (jog)
// reste a 60. Changer aussi VITESSE_MAX dans webapp/serveur/reglages.py et la
// vitesse des axes de webapp/serveur/faux_bras.py.
static const uint8_t MVT_ACCELERATION = 2;
// Rampe correspondant a MVT_ACCELERATION, en tr/min par seconde. Manuel
// Makerbase : la vitesse change de 1 tr/min toutes les (256 - acc) x 50 us,
// soit 20000 / (256 - acc). Sert a calculer la duree d'un trajet.
static const float MVT_RAMPE_TR_MIN_PAR_S = 20000.0f / (256 - MVT_ACCELERATION);
// Pendant un mouvement, arret si une articulation depasse une limite
// apprise de plus de cette tolerance.
static const float LIMITE_TOLERANCE_DEG = 2.0f;
// Rattrapage du jeu : apres le mouvement, l'angle mesure par l'encodeur de
// l'articulation est compare a la cible ; au-dela du seuil, un petit
// deplacement de correction est fait, au plus MVT_CORRECTION_PASSES fois.
// Ecart maximal corrige : MVT_CORRECTION_MAX_DEG, plus MVT_CORRECTION_PART du
// trajet parcouru. Au-dela, l'erreur est signalee et non corrigee.
// La part proportionnelle a ete ajoutee le 2026-11-18 : sur un trajet de
// 95 deg de J3, l'encodeur de l'articulation et le moteur divergeaient de
// 7 deg (6 a 8 % du trajet, dans les deux sens). Cause : justesse de
// l'AS5600 degradee par l'aimant trop loin. La reduction de J3 est hors de
// cause : le balayage complet du 2026-11-24 donne 36,06 pour 36 calcule
// d'apres le CAD (J1 : 36,22 pour 36,25), voir README.md.
static const float MVT_CORRECTION_SEUIL_DEG = 0.2f;
static const float MVT_CORRECTION_MAX_DEG = 5.0f;
static const float MVT_CORRECTION_PART = 0.10f;
static const uint8_t MVT_CORRECTION_PASSES = 2;
static const uint16_t MVT_VITESSE_CORRECTION_TR_MIN = 20;

// --- Mode flux (commande "flux") : consignes continues du PC ---
// Utilise par l'application web (webapp/). Le PC envoie une consigne
// d'angles horodatee toutes les 20 ms ; le firmware les joue avec un petit
// retard, en interpolant, et corrige en continu d'apres les encodeurs.
// Meme loi et memes noms que dans webapp/serveur/faux_bras.py, ou elle a
// ete essayee en simulation. JAMAIS ESSAYE SUR LE BRAS au 2026-11-21 :
// toutes ces valeurs sont des valeurs de depart, A CONFIRMER.
static const uint32_t FLUX_PERIODE_MS = 20;       // un cycle de suivi
static const uint32_t FLUX_RETARD_MS = 100;       // retard de lecture des consignes (120 a l'origine ; 80 essaye le 2026-11-24 : quelques consignes en retard)
static const uint32_t FLUX_AVANCE_MS = 60;        // cible du moteur : la consigne dans 60 ms
static const uint32_t FLUX_SILENCE_MS = 400;      // sans consigne du PC : arret et tenue
static const size_t FLUX_TAMPON = 24;             // consignes gardees en memoire
// Vitesse envoyee a la carte = vitesse de la consigne + FLUX_GAIN_SUIVI x
// ecart de position du moteur (1/s). Le moteur ne rattrape donc jamais sa
// cible en cours de route : pas d'a-coups.
static const float FLUX_GAIN_SUIVI = 6.0f;
// Gain de suivi par axe (J1, J2, J3). J1 a 3 depuis le 2026-12-13 : la
// vibration de J1 bras tendu (7 Hz) passe par ce gain ; essais par la webapp,
// J1 +/-25 deg bras tendu a 5,5 et 11 deg/s, avec Kd 750 dans la carte :
// suivi 3 -> 0,020 / 0,025 deg, suivi 6 -> 0,018 / 0,038, suivi 1 (Kd 270)
// pire. Modifiable a chaud par "reglage suivi <axe> <gain>".
static const float FLUX_GAIN_SUIVI_AXE[3] = {3.0f, FLUX_GAIN_SUIVI, FLUX_GAIN_SUIVI};

// Gains internes de la boucle vFOC de chaque carte MKS (commande 96H : Kp, Ki,
// Kd, Kv, 0 a 1024), remis dans la carte a chaque demarrage de l'ESP32 et a
// chaque retour du 24 V quand ils different des defauts du manuel (220 100
// 270 320). J1 : Kd 750 depuis le 2026-12-13. C'est le reglage qui a vaincu la
// vibration a 7 Hz de J1 bras tendu : ondulation a l'articulation 0,072 deg
// (Kd 270) -> 0,038 (400) -> 0,026 (550) -> 0,020 (750) -> 0,016 (1000) a
// 5,5 deg/s, et 0,072 -> 0,025 a 11 deg/s ; plateau au-dela de 750, et le
// moteur tremble moins au repos (0,6 au lieu de 1,3 millidegre). Le manuel
// deconseille de toucher a ces gains : n'en changer qu'un a la fois, avec
// le meme essai (A_FAIRE.md). J2 et J3 : defauts du manuel, jamais ecrits.
// Compensation du jeu en mode flux (2026-12-13), en degres d'articulation : a
// chaque changement de sens de la consigne, la cible du moteur est decalee du
// jeu, etale sur FLUX_JEU_DUREE_S, au lieu d'attendre le rattrapage lent par
// l'encodeur. 0 = sans compensation. Pas pour J2 et J3 : la pesanteur tient
// deja leur jeu d'un cote (0,14 et 0,1 deg aux inversions). Modifiable a chaud
// par "reglage jeu <axe> <deg>".
// J1 : 1,0 deg (essais du 2026-12-13, J1 +/-25 deg bras tendu : pic d'erreur aux
// inversions 0,83 -> 0,29 deg ; 1,4 ne fait pas mieux).
static const float JEU_FLUX_DEG[3] = {1.0f, 0.0f, 0.0f};
static const float FLUX_JEU_DUREE_S = 0.2f;
// Table de correction des encodeurs (include/table_encodeurs.h) : appliquee
// par defaut ? Modifiable a chaud par "reglage table 0|1".
static const bool TABLE_ENCODEURS_DEFAUT = false;
static const float FLUX_JEU_SEUIL_DEG_S = 0.3f;   // vitesse de consigne qui fixe le sens (hysteresis)

static const uint16_t PID_CARTE[3][4] = {{220, 100, 750, 320}, {220, 100, 270, 320}, {220, 100, 270, 320}};
// Plafond de la vitesse envoyee : vMaxTrMin de chaque axe (AXES).
// Variation maximale de la vitesse envoyee d'un cycle au suivant.
static const float FLUX_PAS_VITESSE_TR_MIN = 3.0f;
// Rampe de la carte pendant le flux : 236 = 1000 tr/min/s. La douceur vient
// des consignes du PC, pas de la carte ; une rampe lente (2) ferait freiner
// le moteur avant chaque cible intermediaire. Si le mouvement est hache,
// essayer 0 (pas de rampe).
static const uint8_t FLUX_ACCELERATION = 236;
// Rattrapage continu : l'ecart entre la consigne et l'encodeur de
// l'articulation decale peu a peu la cible du moteur (1/s). 0 = suivre le
// moteur seul, sans se recaler sur l'encodeur.
static const float FLUX_GAIN_CORRECTION = 2.0f;
static const float FLUX_BANDE_CORRECTION_DEG = 0.10f;  // ecart ignore
// Decalage maximal accumule : au-dela, moteur et encodeur divergent.
static const float FLUX_CORRECTION_MAX_DEG = 12.0f;
static const float FLUX_ECART_DEPART_DEG = 2.0f;   // premiere consigne : pres de la position
static const float FLUX_ERREUR_MAX_DEG = 5.0f;     // ecart consigne / encodeur = arret
static const float FLUX_SURVITESSE = 1.25f;        // consigne refusee au-dela de vmax x 1,25
static const float FLUX_SAUT_ENCODEUR_DEG = 3.0f;  // saut entre deux lectures = lecture rejetee
static const int32_t FLUX_BANDE_POINTS = 20;       // a l'arret : pas d'ordre en dessous
static const uint32_t FLUX_ATTENTE_CAN_MS = 6;     // accuse d'un ordre F5
static const uint8_t FLUX_ECHECS_MAX = 5;          // lectures ratees de suite = arret
static const uint8_t FLUX_TELEMETRIE_TOUS_LES = 2; // une ligne "T;" tous les 2 cycles
// Diagnostic du flux : une ligne "D;" par cycle (flux.cpp), lue par la webapp et rangee dans
// logs/diag_principal_*.csv. false = aucune ligne en plus.
static const bool FLUX_DIAGNOSTIC = true;

}  // namespace principal
