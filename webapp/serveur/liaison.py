"""Liaison serie avec une carte. Meme interface que faux_bras.FauxBras :
ecrire(ligne), lire() -> lignes recues, fermer().

Depuis le regroupement (2026-12-12), les deux cartes logiques ("principal" et
"servos") sont sur le meme ESP32 et le meme port USB : les lignes des servos
sont precedees de "s:". Le tri est fait par tools/port_bras.py, qui ouvre le
port une seule fois pour les deux."""
import sys

from . import reglages

sys.path.insert(0, str(reglages.RACINE / "tools"))
import port_bras  # noqa: E402  (tools/port_bras.py)


class PortSerie(port_bras.Liaison):
    def __init__(self, port, debit, carte="principal"):
        super().__init__(carte, port, debit)
