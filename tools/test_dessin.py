"""Tests sans materiel de tools/dessin.py (sans fichier SVG ni DXF)."""
import math
import types
import unittest

import dessin as D


def cercle(cx, cy, r, n=72):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]


class TestDessin(unittest.TestCase):
    def test_echelle_et_centre(self):
        t = D.mettre_a_l_echelle([[(10, 10), (30, 10), (30, 20)]], 200)
        (x0, y0), (x1, y1) = D.boite(t)
        self.assertAlmostEqual(x1 - x0, 200)
        self.assertAlmostEqual(y1 - y0, 100)
        self.assertAlmostEqual((x0 + x1) / 2, 0)
        self.assertAlmostEqual((y0 + y1) / 2, 0)

    def test_simplifier(self):
        droite = [(x, 0.0) for x in range(11)]
        self.assertEqual(D.simplifier(droite, 0.1), [(0, 0.0), (10, 0.0)])
        c = cercle(0, 0, 50)
        s = D.simplifier(c, 0.3)
        self.assertLess(len(s), len(c))
        # chaque point retire reste a moins de la tolerance du polygone simplifie
        for p in c:
            d = min(abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / math.dist(a, b)
                    for a, b in zip(s, s[1:]) if math.dist(a, b) > 0)
            self.assertLess(d, 0.31)

    def test_ordonner_raccourcit_et_retourne(self):
        a = [(0, 100), (10, 100)]
        b = [(50, 100), (12, 100)]      # a parcourir a l'envers
        c = [(60, 0), (70, 0)]
        o = D.ordonner([c, b, a])
        self.assertEqual(o[0], a)
        self.assertEqual(o[1], b[::-1])
        self.assertEqual(o[2], c)

    def test_plan(self):
        args = types.SimpleNamespace(plan="vertical", x=360.0, z=225.0)
        f, d = D.plan(args)
        self.assertEqual(f(10, 20), (360.0, 10, 245.0))
        self.assertEqual(d, (1.0, 0.0, 0.0))
        args = types.SimpleNamespace(plan="table", x=330.0, z=150.0)
        f, d = D.plan(args)
        self.assertEqual(f(10, 20), (350.0, -10, 150.0))
        self.assertEqual(d, (0.0, 0.0, -1.0))

    def test_sequence_verifiee(self):
        args = types.SimpleNamespace(plan="vertical", x=360.0, z=225.0, v=40.0, recul=20.0)
        traits = D.ordonner(D.mettre_a_l_echelle([cercle(0, 0, 1), [(2, -1), (3, 1)]], 150))
        texte, q = D.sequence(traits, args, "essai")
        self.assertIn("# approche", texte)
        self.assertIn("# trait suivant", texte)
        self.assertGreater(D.verifier(texte, q), 5)

    def test_hors_d_atteinte(self):
        args = types.SimpleNamespace(plan="vertical", x=900.0, z=225.0, v=40.0, recul=0.0)
        with self.assertRaises(D.Erreur):
            D.sequence([[(0, 0), (10, 0)]], args, "essai")


if __name__ == "__main__":
    unittest.main()
