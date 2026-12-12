"""Essais de tools/port_bras.py sans materiel : un faux ESP32 derriere un
pseudo-terminal trie les lignes comme le firmware (firmware/src/canal.cpp).
Linux et macOS seulement, pyserial necessaire."""
import os
import threading
import time
import unittest

try:
    import pty
    import serial  # noqa: F401
    DISPONIBLE = True
except ImportError:
    DISPONIBLE = False

import port_bras


class FauxEsp32:
    """Repond a "qui" pour chaque programme et note tout ce qu'il recoit."""

    def __init__(self):
        self.maitre, esclave = pty.openpty()
        self.port = os.ttyname(esclave)
        self.recu = {"principal": [], "servos": []}
        self.marche = True
        threading.Thread(target=self._boucle, daemon=True).start()

    def _boucle(self):
        os.set_blocking(self.maitre, False)
        tampon = b""
        while self.marche:
            try:
                tampon += os.read(self.maitre, 4096)
            except (BlockingIOError, OSError):
                time.sleep(0.002)
                continue
            *lignes, tampon = tampon.split(b"\n")
            for l in lignes:
                l = l.decode()
                carte, l = ("servos", l[2:]) if l.startswith("s:") else ("principal", l)
                self.recu[carte].append(l)
                if l == "qui":
                    prefixe = "s:" if carte == "servos" else ""
                    os.write(self.maitre, f"{prefixe}QUI;bras6dof-{carte} 0.3\n".encode())
                    os.write(self.maitre, f"{prefixe}T;1;2;3;4;0;5\n".encode())


@unittest.skipUnless(DISPONIBLE, "pty ou pyserial absent")
class TestPortBras(unittest.TestCase):
    def setUp(self):
        self.esp = FauxEsp32()

    def tearDown(self):
        self.esp.marche = False

    def attendre_lignes(self, liaison, n, delai=3.0):
        lignes, debut = [], time.monotonic()
        while len(lignes) < n and time.monotonic() - debut < delai:
            lignes += liaison.lire()
            time.sleep(0.01)
        return lignes

    def test_deux_cartes_sur_un_port(self):
        principal = port_bras.Liaison("principal", self.esp.port)
        servos = port_bras.Liaison("servos", self.esp.port)
        try:
            self.assertIs(principal.partage, servos.partage, "le port doit etre ouvert une seule fois")
            servos.ecrire("qui")
            principal.ecrire("qui")
            self.assertEqual(self.attendre_lignes(servos, 2), ["QUI;bras6dof-servos 0.3", "T;1;2;3;4;0;5"])
            self.assertEqual(self.attendre_lignes(principal, 2), ["QUI;bras6dof-principal 0.3", "T;1;2;3;4;0;5"])
            # Les lignes T sont comptees par carte.
            self.assertEqual(len(servos.intervalles_T_ms()), 0)
            # Le signal d'arret : une ligne vide pour chacun, chez le bon programme.
            principal.arreter()
            servos.arreter()
            time.sleep(0.2)
            self.assertEqual(self.esp.recu["principal"], ["qui", ""])
            self.assertEqual(self.esp.recu["servos"], ["qui", ""])
        finally:
            principal.fermer()
            servos.fermer()
        self.assertFalse(principal.partage.ouvert, "le port se ferme avec sa derniere liaison")

    def test_fermer_une_liaison_garde_l_autre(self):
        principal = port_bras.Liaison("principal", self.esp.port)
        servos = port_bras.Liaison("servos", self.esp.port)
        principal.fermer()
        principal.fermer()  # deux fois : sans effet
        try:
            servos.ecrire("qui")
            self.assertEqual(self.attendre_lignes(servos, 1)[0], "QUI;bras6dof-servos 0.3")
        finally:
            servos.fermer()

    def test_carte_inconnue(self):
        with self.assertRaises(ValueError):
            port_bras.Liaison("moteurs", self.esp.port)


if __name__ == "__main__":
    unittest.main()
