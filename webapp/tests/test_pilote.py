"""Essai du pilote sur le bras simule (temps reel, environ 20 s).

    python3 -m unittest discover -s webapp/tests -t webapp
"""
import os
import tempfile
import time
import unittest

# Les journaux et la telemetrie du test ne vont pas dans le vrai logs/ (qui
# sert aux donnees du bras). Doit etre fixe avant l'import de serveur.reglages.
os.environ.setdefault("BRAS_JOURNAUX", tempfile.mkdtemp(prefix="bras_test_"))

import numpy as np

from serveur import modele, reglages
from serveur.pilote import Pilote, Refus


def attendre(condition, delai, quoi):
    debut = time.monotonic()
    while time.monotonic() - debut < delai:
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError("delai depasse : " + quoi)


class TestPilote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Pilote()
        cls.p.start()
        cls.p.connecter("simulation")
        attendre(lambda: cls.p.etat == "repos", 5, "connexion")
        cls.p.activer()
        attendre(lambda: cls.p.etat == "actif", 5, "activation")
        cls.p.regler_allure(1.0)

    @classmethod
    def tearDownClass(cls):
        cls.p.en_marche = False

    def repos(self, delai=30):
        attendre(lambda: self.p.mouvement == "tenue", delai, "fin du mouvement")
        time.sleep(0.4)  # le temps que la mesure rejoigne la consigne
        # Depuis les vitesses du 2026-12-12, un axe peut finir l'arret avec quelques dixiemes de degre de
        # retard, rattrapes en moins d'une seconde par la correction (constante de temps 0,5 s).
        fin = time.monotonic() + 2.5
        while np.abs(self.p.ecart).max() >= 0.1 and time.monotonic() < fin:
            time.sleep(0.05)

    def erreurs(self):
        return [m["texte"] for m in self.p.messages if m["niveau"] == "erreur"]

    def test_1_depart(self):
        np.testing.assert_allclose(self.p.q_mes, reglages.POSE_TRAVAIL, atol=0.05)
        self.assertEqual(self.erreurs(), [])

    def test_2_curseur(self):
        self.p.cible_articulaire([None, None, None, 20.0, None, -15.0])
        self.repos()
        self.assertAlmostEqual(self.p.q_mes[3], 20.0, delta=0.1)
        self.assertAlmostEqual(self.p.q_mes[5], -15.0, delta=0.1)
        self.p.cible_articulaire([None, None, None, 0.0, None, 0.0])
        self.repos()

    def test_3_jog_articulaire(self):
        depart = self.p.q_ref[0]
        for _ in range(10):
            self.p.jog_articulaire(0, +1)
            time.sleep(0.1)
        self.p.jog_articulaire(0, 0)
        self.repos()
        self.assertGreater(self.p.q_ref[0], depart + 3)
        # 1 s de jog a la vitesse maximale de J1, plus le freinage (15 deg quand elle valait 9,4 deg/s).
        self.assertLess(self.p.q_ref[0], depart + 1.6 * reglages.VITESSE_MAX[0])

    def test_4_jog_cartesien_reste_sur_la_droite(self):
        pos0, R0 = modele.directe(self.p.q_ref)
        traces = []
        for _ in range(15):
            self.p.jog_cartesien([0, 0, 1, 0, 0, 0], "monde")
            time.sleep(0.1)
            traces.append(modele.directe(self.p.q_ref))
        self.p.jog_cartesien([0] * 6, "monde")
        self.repos()
        pos1, R1 = modele.directe(self.p.q_ref)
        self.assertGreater(pos1[2] - pos0[2], 20)
        for pos, R in traces + [(pos1, R1)]:
            self.assertLess(abs(pos[0] - pos0[0]) + abs(pos[1] - pos0[1]), 0.5)
            np.testing.assert_allclose(R, R0, atol=5e-3)

    def test_5_ligne_droite(self):
        self.p.executer([{"type": "J", "q": list(reglages.POSE_TRAVAIL)}], "retour")
        self.repos()
        pos0 = modele.directe(self.p.q_ref)[0]
        cible = [pos0[0], pos0[1] + 60, pos0[2]]
        trajet = self.p.executer([{"type": "L", "pos": cible}], "ligne")
        with self.assertRaises(Refus):
            self.p.executer([{"type": "L", "pos": list(pos0)}])  # deja en mouvement
        time.sleep(1.0)
        self.p.pause(True)
        time.sleep(1.5)
        fige = self.p.q_ref.copy()
        time.sleep(0.3)
        np.testing.assert_allclose(self.p.q_ref, fige, atol=1e-6)
        self.p.pause(False)
        self.repos()
        np.testing.assert_allclose(modele.directe(self.p.q_mes)[0], cible, atol=0.5)
        points = np.array([modele.directe(q)[0] for q in trajet.q])
        self.assertLess(np.abs(points[:, 0] - pos0[0]).max(), 0.2)
        self.assertLess(np.abs(points[:, 2] - pos0[2]).max(), 0.2)
        self.assertLess(np.abs(self.p.ecart).max(), 0.3)
        self.assertEqual(self.erreurs(), [])

    def test_5b_viser_outil(self):
        """Outil deplace a la souris : il suit un point qui bouge, garde son
        orientation, et finit sur le dernier point donne."""
        pos0, R0 = modele.directe(self.p.q_ref)
        for k in range(1, 31):   # le point vise s'eloigne en 1,5 s
            self.p.viser_outil(pos0 + np.array([0.0, -40.0, 30.0]) * k / 30)
            time.sleep(0.05)
            np.testing.assert_allclose(modele.directe(self.p.q_ref)[1], R0, atol=5e-3)
        self.assertEqual(self.p.mouvement, "jog")
        self.repos()
        self.assertIsNone(self.p.jog_but)
        pos1, R1 = modele.directe(self.p.q_mes)
        np.testing.assert_allclose(pos1, pos0 + [0, -40, 30], atol=0.5)
        np.testing.assert_allclose(R1, R0, atol=5e-3)
        # Point trop bas : l'outil descend vers lui et s'arrete a la hauteur minimale.
        self.assertIn("sous le minimum", self.p.viser_outil([pos1[0], pos1[1], 10]))
        self.repos()
        pos2, R2 = modele.directe(self.p.q_mes)
        np.testing.assert_allclose(pos2[:2], pos1[:2], atol=0.5)
        self.assertGreaterEqual(pos2[2], reglages.HAUTEUR_MINI_MM - 0.1)
        self.assertLess(pos2[2], reglages.HAUTEUR_MINI_MM + 3)
        np.testing.assert_allclose(R2, R0, atol=5e-3)
        # Une fois au minimum, plus rien a gagner vers le bas : refus, rien ne bouge.
        for _ in range(4):
            try:
                self.p.viser_outil([pos1[0], pos1[1], 10])
            except Refus:
                break
            self.repos()
        else:
            self.fail("pas de refus a la hauteur minimale")
        self.assertEqual(self.p.mouvement, "tenue")
        self.assertGreaterEqual(modele.directe(self.p.q_ref)[0][2], reglages.HAUTEUR_MINI_MM - 0.1)
        # Arret doux en route : le point vise est oublie.
        self.p.viser_outil(pos0)
        time.sleep(0.6)
        self.p.arreter()
        self.repos()
        self.assertIsNone(self.p.jog_but)
        self.assertGreater(np.linalg.norm(modele.directe(self.p.q_ref)[0] - pos0), 5)
        self.assertLess(np.abs(self.p.ecart).max(), 0.3)
        self.assertEqual(self.erreurs(), [])

    def test_5c_boucle(self):
        from serveur import sequences
        aller_retour = sequences.analyser("angles = = = 15 = =\nangles = = = 0 = =", {})
        self.p.executer(aller_retour, "boucle", boucle=True)
        attendre(lambda: self.p.tours >= 2, 30, "deuxieme tour")
        self.assertEqual(self.p.mouvement, "trajectoire")
        self.p.finir_boucle()
        self.repos()
        self.assertTrue(any("tour 2" in m["texte"] for m in self.p.messages))
        self.assertAlmostEqual(self.p.q_mes[3], 0.0, delta=0.1)
        # Une sequence qui ne revient pas a son depart ne se boucle pas.
        with self.assertRaises(Refus):
            self.p.executer(sequences.analyser("angles = = = 10 = =", {}), "aller", boucle=True)
        self.assertEqual(self.p.mouvement, "tenue")

    def test_6_refus(self):
        with self.assertRaises(Refus):
            self.p.executer([{"type": "L", "pos": [900, 0, 300]}])
        with self.assertRaises(Refus):
            self.p.executer([{"type": "J", "q": [0, 90, 90, 0, 0, 0]}])
        self.assertEqual(self.p.mouvement, "tenue")

    def test_7_arret_immediat(self):
        self.p.executer([{"type": "J", "q": [20, None, None, None, None, None]}])
        time.sleep(1.5)
        self.p.arret_immediat()
        self.assertEqual(self.p.etat, "repos")
        time.sleep(0.6)
        a = self.p.q_mes.copy()
        time.sleep(0.6)
        np.testing.assert_allclose(self.p.q_mes, a, atol=0.02)


if __name__ == "__main__":
    unittest.main()
