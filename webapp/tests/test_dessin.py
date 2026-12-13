"""Onglet Dessin, cote serveur : un dessin du navigateur (traits en pixels) devient
une sequence verifiee par le planificateur. Sans materiel."""
import math
import tempfile
import unittest
from pathlib import Path

from serveur import app, reglages
from serveur.pilote import Refus


def cercle(cx, cy, r, n=60):
    return [[cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)] for k in range(n + 1)]


TRAITS = [cercle(160, 160, 80), [[60, 280], [260, 280]]]


class TestDessin(unittest.TestCase):
    def test_apercu(self):
        r = app.traiter({"cmd": "dessin", "traits": TRAITS, "taille": 150, "apercu": True})
        self.assertGreater(r["duree"], 5)
        self.assertGreater(len(r["trace"]), 20)

    def test_plan_table(self):
        r = app.traiter({"cmd": "dessin", "traits": TRAITS, "plan": "table", "taille": 120, "apercu": True})
        self.assertGreater(r["duree"], 5)

    def test_enregistrer(self):
        ancien = reglages.DOSSIER_SEQUENCES
        with tempfile.TemporaryDirectory() as d:
            reglages.DOSSIER_SEQUENCES = Path(d)
            try:
                r = app.traiter({"cmd": "dessin", "traits": TRAITS, "enregistrer": "essai_dessin"})
                self.assertIn("essai_dessin", r["sequences"])
                self.assertIn("ligne", (Path(d) / "essai_dessin.seq").read_text())
                with self.assertRaises(Refus):
                    app.traiter({"cmd": "dessin", "traits": TRAITS, "enregistrer": "../hors"})
            finally:
                reglages.DOSSIER_SEQUENCES = ancien

    def test_refus(self):
        with self.assertRaises(Refus):
            app.traiter({"cmd": "dessin", "traits": [[[0, 0]]], "apercu": True})   # vide
        with self.assertRaises(Refus):
            app.traiter({"cmd": "dessin", "traits": TRAITS, "taille": 900, "apercu": True})


if __name__ == "__main__":
    unittest.main()
