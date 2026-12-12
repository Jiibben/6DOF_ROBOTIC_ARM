#include "canal.h"

CanalSerie canalPrincipal("");
CanalSerie canalServos(PREFIXE_SERVOS);

// Un seul ecrivain a la fois sur le vrai port : une ligne part entiere.
static SemaphoreHandle_t verrouSortie = nullptr;

int CanalSerie::available() {
  portENTER_CRITICAL(&verrou_);
  int n = (int)nombre_;
  portEXIT_CRITICAL(&verrou_);
  return n;
}

int CanalSerie::read() {
  int c = -1;
  portENTER_CRITICAL(&verrou_);
  if (nombre_ > 0) {
    c = (uint8_t)entree_[debut_];
    debut_ = (debut_ + 1) % TAILLE_ENTREE;
    nombre_--;
  }
  portEXIT_CRITICAL(&verrou_);
  return c;
}

int CanalSerie::peek() {
  int c = -1;
  portENTER_CRITICAL(&verrou_);
  if (nombre_ > 0) c = (uint8_t)entree_[debut_];
  portEXIT_CRITICAL(&verrou_);
  return c;
}

void CanalSerie::recevoirLigne(const char *ligne, size_t n) {
  portENTER_CRITICAL(&verrou_);
  // Une ligne entiere ou rien : jamais la moitie d'une commande.
  if (nombre_ + n + 1 <= TAILLE_ENTREE) {
    for (size_t i = 0; i < n; i++) entree_[(debut_ + nombre_++) % TAILLE_ENTREE] = ligne[i];
    entree_[(debut_ + nombre_++) % TAILLE_ENTREE] = '\n';
  }
  portEXIT_CRITICAL(&verrou_);
}

size_t CanalSerie::write(uint8_t c) {
  // Chaque canal n'est ecrit que par la tache de son programme : la ligne en
  // cours n'a pas besoin de verrou.
  ligne_[longueur_++] = (char)c;
  if (c == '\n' || longueur_ == TAILLE_LIGNE) emettre();
  return 1;
}

size_t CanalSerie::write(const uint8_t *buffer, size_t size) {
  for (size_t i = 0; i < size; i++) write(buffer[i]);
  return size;
}

void CanalSerie::emettre() {
  if (longueur_ == 0) return;
  if (verrouSortie) xSemaphoreTake(verrouSortie, portMAX_DELAY);
  if (prefixe_[0]) Serial.write((const uint8_t *)prefixe_, strlen(prefixe_));
  Serial.write((const uint8_t *)ligne_, longueur_);
  if (verrouSortie) xSemaphoreGive(verrouSortie);
  longueur_ = 0;
}

// Lit le port USB et range chaque ligne dans le canal de son programme.
static void tacheRoutage(void *) {
  const size_t lonPrefixe = strlen(PREFIXE_SERVOS);
  char ligne[160];
  size_t n = 0;
  bool tropLongue = false;
  int precedent = 0;
  for (;;) {
    int c = Serial.read();
    if (c < 0) {
      vTaskDelay(1);
      continue;
    }
    bool apresCr = c == '\n' && precedent == '\r';
    precedent = c;
    if (apresCr) continue;  // "\r\n" : une seule fin de ligne
    if (c == '\n' || c == '\r') {
      // Une ligne vide passe aussi : les outils PC envoient "\n" (ou "s:\n")
      // pour arreter un mouvement en cours, tout caractere recu l'arrete.
      if (!tropLongue) {
        if (n >= lonPrefixe && memcmp(ligne, PREFIXE_SERVOS, lonPrefixe) == 0)
          canalServos.recevoirLigne(ligne + lonPrefixe, n - lonPrefixe);
        else
          canalPrincipal.recevoirLigne(ligne, n);
      }
      n = 0;
      tropLongue = false;
    } else if (n < sizeof(ligne)) {
      ligne[n++] = (char)c;
    } else {
      tropLongue = true;  // ligne illisible : jetee entiere
    }
  }
}

void canauxDemarrer() {
  verrouSortie = xSemaphoreCreateMutex();
  // Tampons avant begin() : l'ecriture d'une ligne ne bloque plus le programme
  // le temps de l'envoi.
  Serial.setRxBufferSize(1024);
  Serial.setTxBufferSize(4096);
  Serial.begin(DEBIT_LIAISON_PC);
  xTaskCreatePinnedToCore(tacheRoutage, "routage", 4096, nullptr, 3, nullptr, 0);
}
