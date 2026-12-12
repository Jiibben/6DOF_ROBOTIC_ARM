"""Essai de la liaison serie reelle, sans materiel : le faux bras est mis
derriere un pseudo-terminal qui imite l'ESP32 unique (les lignes des servos
prefixees "s:", firmware/include/canal.h), et le pilote s'y connecte en mode
"reel" comme au vrai bras (Linux et macOS seulement)."""
import os
import threading
import time
import unittest

import numpy as np

from serveur import faux_bras, reglages
from serveur.pilote import Pilote

try:
    import pty
    import serial  # noqa: F401
    DISPONIBLE = True
except ImportError:
    DISPONIBLE = False


def pont(maitre, principal, servos, marche):
    """Relie un pseudo-terminal aux deux cartes simulees, comme le routage de
    l'ESP32 : "s:" en tete de ligne pour les servos, dans les deux sens."""
    os.set_blocking(maitre, False)
    tampon = b""
    while marche[0]:
        try:
            tampon += os.read(maitre, 4096)
        except (BlockingIOError, OSError):
            pass
        *lignes, tampon = tampon.split(b"\n")
        for l in lignes:
            l = l.decode(errors="replace")
            if l.startswith("s:"):
                servos.ecrire(l[2:])
            else:
                principal.ecrire(l)
        for l in principal.lire():
            os.write(maitre, l.encode() + b"\n")
        for l in servos.lire():
            os.write(maitre, b"s:" + l.encode() + b"\n")
        time.sleep(0.002)


@unittest.skipUnless(DISPONIBLE, "pty ou pyserial absent")
class TestLiaisonSerie(unittest.TestCase):
    def test_flux_par_le_port_serie(self):
        marche = [True]
        principal, servos = faux_bras.bras_simule(angles=reglages.POSE_TRAVAIL, realiste=True)
        anciennes = reglages.CARTES
        maitre, esclave = pty.openpty()
        port = os.ttyname(esclave)
        threading.Thread(target=pont, args=(maitre, principal, servos, marche), daemon=True).start()
        reglages.CARTES = tuple((c[0], port, "QUI;" + c[0].join(["bras6dof-", ""]), c[3])
                                for c in anciennes)
        p = Pilote()
        try:
            p.start()
            p.connecter("reel")
            self.attendre(lambda: p.etat == "repos", 6)
            p.activer()
            self.attendre(lambda: p.etat == "actif", 6)
            p.regler_allure(1.0)
            p.executer([{"type": "J", "q": [10, None, None, 20, None, None]}])
            self.attendre(lambda: p.mouvement == "tenue", 20)
            time.sleep(1.0)
            self.assertEqual(p.etat, "actif", [m["texte"] for m in p.messages])
            np.testing.assert_allclose(p.q_mes[[0, 3]], [10, 20], atol=0.4)
            p.desactiver()
            self.assertEqual(p.etat, "repos")
        finally:
            p.en_marche = False
            marche[0] = False
            reglages.CARTES = anciennes

    def attendre(self, condition, delai):
        debut = time.monotonic()
        while time.monotonic() - debut < delai:
            if condition():
                return
            time.sleep(0.02)
        self.fail("delai depasse")


if __name__ == "__main__":
    unittest.main()
