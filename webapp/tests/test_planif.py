"""Essais sans materiel du modele, du planificateur et des sequences.

    python3 -m unittest discover -s webapp/tests -t webapp
"""
import random
import unittest

import numpy as np

from serveur import modele, planif, reglages, sequences
from serveur.modele import cinematique
from serveur.planif import ErreurTrajet

LIMITES = cinematique.LIMITES
TRAVAIL = list(reglages.POSE_TRAVAIL)


def derivees(trajet):
    v = np.abs(np.diff(trajet.q, axis=0)) / trajet.dt
    a = np.abs(np.diff(trajet.q, 2, axis=0)) / trajet.dt ** 2
    return (v / np.array(reglages.VITESSE_MAX)).max(), (a / np.array(reglages.ACCEL_MAX)).max()


class TestModele(unittest.TestCase):
    def test_meme_cinematique_que_tools(self):
        random.seed(1)
        for _ in range(100):
            q = [random.uniform(lo, hi) for lo, hi in LIMITES]
            p, R = modele.directe(q)
            p2, R2 = cinematique.directe(q)
            np.testing.assert_allclose(p, p2, atol=1e-9)
            np.testing.assert_allclose(R, np.array(R2), atol=1e-9)

    def test_jacobienne(self):
        q = [10, 30, 60, 20, 50, -30]
        J = modele.jacobienne(q)
        for i in range(6):
            d = np.zeros(6)
            d[i] = 1e-4
            pa, Ra = modele.directe(q + d)
            pb, Rb = modele.directe(q - d)
            np.testing.assert_allclose((pa - pb) / 2e-4, J[:3, i], atol=1e-5)
            np.testing.assert_allclose(modele.vecteur_rotation(Ra @ Rb.T) / 2e-4, J[3:, i], atol=1e-5)

    def test_angles_outil_aller_retour(self):
        for angles in ([30, 120, -40], [0, 180, 0], [-70, 60, 10]):
            R = modele.orientation_depuis_angles(*angles)
            np.testing.assert_allclose(modele.orientation_depuis_angles(*modele.angles_outil(R)), R, atol=1e-9)

    def test_description(self):
        d = modele.description(LIMITES, reglages.VITESSE_MAX)
        self.assertEqual(len(d["articulations"]), 7)
        self.assertEqual(len(d["segments"]), 7)


class TestPlanif(unittest.TestCase):
    def test_articulaire_part_et_arrive_exactement(self):
        t = planif.planifier([0] * 6, [{"type": "J", "q": TRAVAIL}], LIMITES)
        np.testing.assert_allclose(t.q[0], [0] * 6, atol=1e-9)
        np.testing.assert_allclose(t.q[-1], TRAVAIL, atol=1e-9)
        np.testing.assert_allclose(t.q[1], t.q[0], atol=1e-3)     # depart a vitesse nulle
        np.testing.assert_allclose(t.q[-2], t.q[-1], atol=1e-3)   # arrivee a vitesse nulle
        v, a = derivees(t)
        self.assertLessEqual(v, 1.02)
        self.assertLessEqual(a, 1.0)

    def test_ligne_droite_est_droite(self):
        p, R = modele.directe(TRAVAIL)
        t = planif.planifier(TRAVAIL, [{"type": "L", "pos": [p[0], p[1] + 120, p[2]]}], LIMITES)
        for q in t.q[::5]:
            pos, Rq = modele.directe(q)
            self.assertLess(abs(pos[0] - p[0]) + abs(pos[2] - p[2]), 0.2)
            np.testing.assert_allclose(Rq, R, atol=2e-3)
        np.testing.assert_allclose(modele.directe(t.q[-1])[0], [p[0], p[1] + 120, p[2]], atol=1e-6)
        v, a = derivees(t)
        self.assertLessEqual(v, 1.02)
        self.assertLessEqual(a, 1.0)

    def test_enchainement_sans_arret(self):
        p, _ = modele.directe(TRAVAIL)
        coins = [[p[0] - 60, 120, p[2]], [p[0] + 20, 120, p[2]], [p[0] + 20, -120, p[2]]]
        t = planif.planifier(TRAVAIL, [{"type": "L", "pos": c} for c in coins], LIMITES)
        points = np.array([modele.directe(q)[0] for q in t.q])
        vitesse = np.linalg.norm(np.diff(points, axis=0), axis=1) / t.dt
        milieu = vitesse[100:-100]
        self.assertGreater(milieu.min(), 2.0)        # l'outil ne s'arrete pas aux coins
        self.assertLess(vitesse.max(), reglages.VITESSE_OUTIL_MM_S * 1.02)
        for c in coins[:-1]:                         # coins arrondis, mais de peu
            self.assertLess(np.linalg.norm(points - np.array(c), axis=1).min(), 5.0)
        _, a = derivees(t)
        self.assertLessEqual(a, 1.0)

    def test_demi_tour_ralenti_localement(self):
        etapes = [{"type": "J", "q": [45, None, None, 60, None, None]},
                  {"type": "J", "q": [-45, None, None, -60, None, None]}]
        t = planif.planifier([0] * 6, etapes, LIMITES)
        v, a = derivees(t)
        self.assertLessEqual(a, 1.0)
        # Pas ralenti partout : J1 parcourt 135 deg ; temps au palier plus deux rampes.
        v1, a1 = reglages.VITESSE_MAX[0], reglages.ACCEL_MAX[0]
        self.assertLess(t.duree, 1.35 * (135 / v1 + 2 * v1 / a1))

    def test_pause_immobilise(self):
        t = planif.planifier([0] * 6, [{"type": "J", "q": [20, 0, 0, 0, 0, 0]}, {"type": "pause", "duree": 1.0},
                                       {"type": "J", "q": [0] * 6}], LIMITES)
        immobiles = np.where(np.abs(t.q[:, 0] - 20) < 1e-6)[0]
        self.assertGreaterEqual(len(immobiles) * t.dt, 1.0)

    def test_refus(self):
        cas = [[{"type": "L", "pos": [900, 0, 300]}],            # hors d'atteinte
               [{"type": "J", "q": [0, 90, 90, 0, 0, 0]}],       # trop bas
               [{"type": "J", "q": [150, 0, 0, 0, 0, 0]}]]       # hors limites
        for etapes in cas:
            with self.assertRaises(ErreurTrajet):
                planif.planifier(TRAVAIL, etapes, LIMITES)

    def test_deja_en_place(self):
        self.assertEqual(planif.planifier(TRAVAIL, [{"type": "J", "q": TRAVAIL}], LIMITES).duree, 0)


class TestSequences(unittest.TestCase):
    POSES = {"droit": [0, 0, 0, 0, 0, 0], "salut": [30, 25, -50, 0, 0, 0]}

    def test_instructions(self):
        e = sequences.analyser("""
            allure 2
            pose salut t=8        # commentaire
            angles = = = 10 = -10
            ligne 300 50 250 v=30
            attends 1.5
            repete 2
              pose droit
              pose salut
            fin
        """, self.POSES)
        self.assertEqual([x["type"] for x in e], ["J", "J", "L", "pause", "J", "J", "J", "J"])
        self.assertEqual(e[0]["duree"], 8)
        self.assertEqual(e[0]["allure"], 2)
        self.assertEqual(e[1]["q"], [None, None, None, 10, None, -10])
        self.assertEqual((e[2]["pos"], e[2]["vitesse"]), ([300, 50, 250], 30))

    def test_erreurs_avec_numero_de_ligne(self):
        for texte in ("pose inconnue", "angles 1 2 3", "repete 2\npose droit", "fin", "saute 3", "ligne 1 2"):
            with self.assertRaises(ErreurTrajet) as c:
                sequences.analyser(texte, self.POSES)
            self.assertIn("ligne", str(c.exception))

    def test_sequences_du_depot_planifiables(self):
        import bras  # tools/bras.py
        poses = bras.lire_poses(reglages.FICHIER_POSES)
        for f in sorted(reglages.DOSSIER_SEQUENCES.glob("*.seq")):
            etapes = sequences.analyser(f.read_text(), poses)
            t = planif.planifier([0] * 6, etapes, LIMITES)
            v, a = derivees(t)
            self.assertLessEqual(a, 1.0, f.name)
            self.assertLessEqual(v, 1.02, f.name)


if __name__ == "__main__":
    unittest.main()
