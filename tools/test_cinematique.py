"""Tests sans materiel de tools/cinematique.py.

    python3 -m unittest discover -s tools -p "test_*.py"

Ils verifient que le modele est coherent avec lui-meme (la cinematique
inverse retrouve bien les poses de la cinematique directe). Ils ne prouvent
pas que le modele correspond au vrai bras.
"""
import math
import random
import unittest

import cinematique as c


def ecart_orientation(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(3) for j in range(3))


class Directe(unittest.TestCase):
    def test_pose_zero_bras_vertical(self):
        position, orientation = c.directe([0] * 6)
        # Le modele 3D place la bride a 779,9 mm (FIRMWARE_PLAN.md, section 12).
        self.assertAlmostEqual(position[0], 0, places=6)
        self.assertAlmostEqual(position[1], 0, places=6)
        self.assertAlmostEqual(position[2], 242.68 + 200.0 + 236.5 + 100.7, places=6)
        self.assertAlmostEqual(position[2], 779.9, delta=0.05)
        self.assertAlmostEqual(c.colonne(orientation, 2)[2], 1, places=9)

    def test_epaule_a_90_degres_bras_a_l_horizontale_vers_l_avant(self):
        position, orientation = c.directe([0, 90, 0, 0, 0, 0])
        self.assertAlmostEqual(position[0], 200.0 + 236.5 + 100.7, places=6)
        self.assertAlmostEqual(position[1], 0, places=6)
        self.assertAlmostEqual(position[2], 242.68, places=6)

    def test_j1_tourne_en_sens_antihoraire_vu_de_dessus(self):
        position, _ = c.directe([90, 90, 0, 0, 0, 0])
        self.assertAlmostEqual(position[0], 0, places=6)
        self.assertAlmostEqual(position[1], 537.2, places=6)   # vers la gauche

    def test_coude_et_poignet(self):
        position, _ = c.directe([0, 0, 90, 0, 0, 0])            # avant-bras a l'horizontale
        self.assertAlmostEqual(position[0], 236.5 + 100.7, places=6)
        self.assertAlmostEqual(position[2], 242.68 + 200.0, places=6)
        position, _ = c.directe([0, 0, 0, 0, 90, 0])            # seul l'outil est plie
        self.assertAlmostEqual(position[0], 100.7, places=6)
        self.assertAlmostEqual(position[2], 242.68 + 436.5, places=6)
        avec_j4, _ = c.directe([0, 0, 0, 90, 90, 0])            # J4 tourne le plan du poignet
        self.assertAlmostEqual(avec_j4[1], 100.7, places=6)

    def test_j6_ne_deplace_pas_la_bride(self):
        a, _ = c.directe([10, 20, 30, 40, 50, 0])
        b, _ = c.directe([10, 20, 30, 40, 50, 77])
        for i in range(3):
            self.assertAlmostEqual(a[i], b[i], places=9)


class Inverse(unittest.TestCase):
    def test_aller_retour_sur_des_poses_aleatoires(self):
        alea = random.Random(20261118)
        for _ in range(2000):
            q = [alea.uniform(lo, hi) for lo, hi in c.LIMITES]
            if abs(q[4]) < 1.0 or abs(q[2]) < 1.0:
                continue  # singularites, testees a part
            position, orientation = c.directe(q)
            solutions = c.inverse(position, orientation)
            self.assertTrue(solutions, q)
            # Chaque solution redonne la meme pose de l'outil...
            for s in solutions:
                p2, o2 = c.directe(s)
                self.assertLess(max(abs(a - b) for a, b in zip(position, p2)), 1e-6, (q, s))
                self.assertLess(ecart_orientation(orientation, o2), 1e-9, (q, s))
            # ... et l'une d'elles est la pose de depart.
            proche = c.plus_proche(solutions, q)
            self.assertLess(max(abs(a - b) for a, b in zip(proche, q)), 1e-6, q)

    def test_huit_solutions_loin_des_singularites(self):
        position, orientation = c.directe([20, 30, 40, 50, 60, 70])
        self.assertEqual(len(c.inverse(position, orientation)), 8)

    def test_poignet_aligne(self):
        q = [15, 25, -35, 0, 0, 40]
        position, orientation = c.directe(q)
        for s in c.inverse(position, orientation):
            p2, o2 = c.directe(s)
            self.assertLess(max(abs(a - b) for a, b in zip(position, p2)), 1e-6)
            self.assertLess(ecart_orientation(orientation, o2), 1e-9)

    def test_point_hors_d_atteinte(self):
        self.assertEqual(c.inverse([900, 0, 300], c.orientation_outil([1, 0, 0])), [])

    def test_outil_vers_le_bas(self):
        orientation = c.orientation_outil([0, 0, -1])
        solutions = [s for s in c.inverse([300, 0, 200], orientation) if c.dans_les_limites(s)]
        self.assertTrue(solutions)
        for s in solutions:
            position, o = c.directe(s)
            self.assertAlmostEqual(position[0], 300, places=6)
            self.assertAlmostEqual(position[2], 200, places=6)
            self.assertAlmostEqual(c.colonne(o, 2)[2], -1, places=9)

    def test_orientation_outil(self):
        for direction in ([1, 0, 0], [0, 0, 1], [0, 0, -1], [1, 2, -3]):
            n = math.sqrt(sum(d * d for d in direction))
            z = c.colonne(c.orientation_outil(direction), 2)
            for i in range(3):
                self.assertAlmostEqual(z[i], direction[i] / n, places=9)
        with self.assertRaises(ValueError):
            c.orientation_outil([0, 0, 0])


if __name__ == "__main__":
    unittest.main()
