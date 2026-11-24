"""Essais des fonctions de mesure de cadence (sans materiel).

    python3 -m unittest discover -s webapp/tests -t webapp
"""
import unittest

from serveur import cadence


class TestCentiles(unittest.TestCase):
    def test_vide(self):
        self.assertIsNone(cadence.centiles([])[0.5])

    def test_mediane_et_max(self):
        dts = [20.0] * 99 + [50.0]
        r = cadence.resumer(dts)
        self.assertEqual(r["n"], 100)
        self.assertAlmostEqual(r["p50"], 20.0)
        self.assertEqual(r["max"], 50.0)
        self.assertEqual(r["au_dessus_30"], 1)
        self.assertEqual(r["au_dessus_100"], 0)

    def test_au_dessus_de_100(self):
        r = cadence.resumer([20, 20, 150, 40])
        self.assertEqual(r["au_dessus_30"], 2)
        self.assertEqual(r["au_dessus_100"], 1)

    def test_formater_sans_donnees(self):
        self.assertIn("aucun cycle", cadence.formater("trajectoire", cadence.resumer([])))

    def test_quantiles_ms_vide_et_rempli(self):
        self.assertEqual(cadence.quantiles_ms([]), "")
        self.assertIn("2 intervalles", cadence.quantiles_ms([40.0, 41.0]))

    def test_formater_avec_donnees(self):
        texte = cadence.formater("jog", cadence.resumer([20.0, 21.0, 40.0]))
        self.assertIn("3 cycles", texte)
        self.assertIn(">30 ms : 1", texte)


if __name__ == "__main__":
    unittest.main()
