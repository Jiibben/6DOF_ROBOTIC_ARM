"""Tests sans materiel de tools/table_encodeurs.py, sur des balayages synthetiques."""
import math
import unittest

import table_encodeurs as T


def balayage(defaut, jeu, pesanteur=False, bruit=0.0):
    """{axe: {cible: {sens: [ecart]}}} : ecart = defaut(angle) + jeu du bon cote + constante."""
    res = {"J1": {}, "J2": {}, "J3": {}}
    for axe in res:
        for k in range(-18, 19):
            c = 5.0 * k
            for sens in (1, -1):
                cote = (1 if c > 2.5 else -1) if pesanteur and axe == "J2" else sens
                e = defaut(c) + cote * jeu / 2 + 0.7 + bruit * math.sin(7 * c + sens)
                res[axe].setdefault(c, {})[sens] = [e]
    return res


class TestTable(unittest.TestCase):
    def test_moyenne_des_sens_annule_le_jeu(self):
        d = lambda a: 0.8 * math.sin(math.radians(a))
        tables = T.table([balayage(d, jeu=1.7)])
        debut, valeurs = tables["J1"]
        for k, v in enumerate(valeurs):
            angle = debut + T.PAS_TABLE * k
            self.assertAlmostEqual(v, d(angle) - d(0.0), places=6)

    def test_zero_inchange(self):
        tables = T.table([balayage(lambda a: 0.01 * a + 0.3, jeu=0.5)])
        for debut, valeurs in tables.values():
            self.assertAlmostEqual(valeurs[int(round(-debut / T.PAS_TABLE))], 0.0, places=6)

    def test_j2_marche_de_pesanteur_retiree(self):
        d = lambda a: 0.5 * math.sin(math.radians(2 * a))
        tables = T.table([balayage(d, jeu=2.0, pesanteur=True)])
        debut, valeurs = tables["J2"]
        pire = max(abs(v - (d(debut + T.PAS_TABLE * k) - d(0.0))) for k, v in enumerate(valeurs))
        self.assertLess(pire, 0.25)   # la marche de 2 deg ne passe pas dans la table

    def test_repetabilite(self):
        d = lambda a: 0.3 * math.cos(math.radians(a))
        xs, ys, disp = T.courbe([balayage(d, 1.0), balayage(d, 1.0, bruit=0.1)], "J1")
        self.assertGreater(disp, 0.0)
        self.assertLess(disp, 0.25)


if __name__ == "__main__":
    unittest.main()
