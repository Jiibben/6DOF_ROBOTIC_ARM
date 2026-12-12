// Autodiagnostic (FIRMWARE_PLAN.md, section 8). Ne fait rien bouger.
#pragma once

namespace principal {

struct BilanDiag {
  int avertissements;
  int erreurs;
};

// Affiche une ligne par element : DIAG;element;OK|AVERT|ERREUR;detail
// Le bras ne doit pas bouger tant que erreurs != 0.
BilanDiag autodiagnostic();

}  // namespace principal
