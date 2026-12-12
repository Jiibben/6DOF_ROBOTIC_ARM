// Deux cartes logiques sur un seul port USB.
//
// Depuis le regroupement (2026-12-12), un seul ESP32 fait tourner les deux
// programmes du bras, chacun dans sa tache :
//   - "principal" (src/*.cpp, namespace principal) : J1 a J3 en CAN et encodeurs ;
//   - "servos"    (src/servos/*.cpp, namespace servos) : J4 a J6, ST3215, par
//     l'adaptateur Waveshare sur GPIO 17 (TX) et 16 (RX).
// Ils partagent le port USB. Pour que le PC continue de voir deux cartes,
// chaque programme ecrit et lit par son canal :
//   PC -> ESP32 : une ligne qui commence par "s:" va aux servos (sans le
//                 prefixe), toute autre ligne va au principal ;
//   ESP32 -> PC : les lignes des servos sortent precedees de "s:", celles du
//                 principal sans prefixe.
// Une ligne vide va au principal, "s:" seul aux servos : c'est le signal
// d'arret d'un mouvement en cours (tout caractere recu l'arrete).
// Une ligne part toujours entiere : celles des deux programmes ne se melangent
// jamais. Dans chaque namespace, le nom "Serial" designe le canal du programme
// (voir les deux config.h) : le code des deux firmwares est reste le meme.
#pragma once

#include <Arduino.h>

// Debit du port USB. 115200 ne suffisait plus pour les deux programmes en mode
// flux (lignes "T;" et "D;" des deux : environ 10 ko/s pour 11,5 possibles).
static const uint32_t DEBIT_LIAISON_PC = 460800;
static const char PREFIXE_SERVOS[] = "s:";

class CanalSerie : public Stream {
 public:
  explicit CanalSerie(const char *prefixe) : prefixe_(prefixe) {}

  // Le vrai port est ouvert par canauxDemarrer() : ici, rien a faire.
  void begin(uint32_t) {}

  int available() override;
  int read() override;
  int peek() override;
  size_t write(uint8_t c) override;
  size_t write(const uint8_t *buffer, size_t size) override;
  void flush() override {}
  using Print::write;

  // Appele par la tache de routage : une ligne recue du PC, sans fin de ligne.
  void recevoirLigne(const char *ligne, size_t n);

 private:
  void emettre();

  const char *prefixe_;
  // Entree : anneau rempli par la tache de routage, vide par le programme.
  static const size_t TAILLE_ENTREE = 1024;
  char entree_[TAILLE_ENTREE];
  size_t debut_ = 0, nombre_ = 0;
  portMUX_TYPE verrou_ = portMUX_INITIALIZER_UNLOCKED;
  // Sortie : la ligne en cours, envoyee entiere a la fin de ligne.
  static const size_t TAILLE_LIGNE = 320;
  char ligne_[TAILLE_LIGNE];
  size_t longueur_ = 0;
};

extern CanalSerie canalPrincipal;
extern CanalSerie canalServos;

// Ouvre le port USB et lance la tache qui range les lignes du PC dans le
// canal de chaque programme. A appeler en premier dans setup().
void canauxDemarrer();
