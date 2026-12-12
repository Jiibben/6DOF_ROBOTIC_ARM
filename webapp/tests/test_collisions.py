"""Essais de la detection de collision (webapp/serveur/collisions.py).

    python3 -m unittest discover -s webapp/tests -t webapp

Ils demandent les maillages du bras (webapp/modele/maillages/) ; sans eux
ils sont sautes. Ils disent que la detection est fidele aux maillages, pas
que les maillages sont fideles au vrai bras.
"""
import json
import time
import unittest

import numpy as np

from serveur import collisions, modele, planif, reglages
from serveur.modele import cinematique
from serveur.pilote import Pilote, Refus

# Pose a 10 degres d'un contact de l'avant-bras avec la base, en montant J3,
# alors que coude, poignet et bride sont au-dessus de la hauteur minimale.
# A J3_CONTACT l'avant-bras est a 10,07 mm de la base : juste hors de la marge.
# Valeur calee sur HAUTEUR_EPAULE = 246,68 (71,0 quand elle valait 242,68) : a
# recalculer avec collisions.degagement(q, marge=14) si la geometrie change.
PRES_DE_LA_BASE = (64.0, 74.0, 62.0, 147.0, -67.0, -166.0)
J3_CONTACT = 72.45


def attendre(condition, delai, quoi):
    debut = time.monotonic()
    while time.monotonic() - debut < delai:
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError("delai depasse : " + quoi)


def setUpModule():
    if not collisions.active() or collisions.charger() != "active":
        raise unittest.SkipTest("maillages absents : " + collisions.charger())


class TestDetection(unittest.TestCase):
    def test_poses_libres(self):
        for q in ([0.0] * 6, reglages.POSE_TRAVAIL, PRES_DE_LA_BASE):
            self.assertIsNone(collisions.collision(q), q)
            self.assertEqual(collisions.degagement(q), (reglages.COLLISION_MARGE_MM, None))

    def test_contact_avec_la_base(self):
        q = list(PRES_DE_LA_BASE)
        q[2] = J3_CONTACT + 3
        self.assertIn("l'avant-bras (cote poignet) toucherait la base", collisions.collision(q))
        # Le garde-fou de hauteur, lui, ne voit rien ici.
        planif.verifier_hauteur(q)
        with self.assertRaises(planif.ErreurTrajet):
            planif.verifier_espace(q)

    def test_table(self):
        q = [0.0, 90.0, 80.0, 0.0, 0.0, 0.0]      # bras couche vers l'avant, outil sous la table
        self.assertLess(modele.directe(q)[0][2], reglages.Z_TABLE_MM)
        d, quoi = collisions.degagement(q)
        self.assertIn("la table", quoi)
        self.assertLess(d, 0)

    def test_le_bras_peut_toujours_s_eloigner(self):
        marge = reglages.COLLISION_MARGE_MM
        # Dans la marge (a 8 mm), puis sous la moitie de la marge (a 4 mm).
        for j3 in (J3_CONTACT + 0.75, J3_CONTACT + 2.5):
            pres = list(PRES_DE_LA_BASE)
            pres[2] = j3
            self.assertLess(collisions.degagement(pres)[0], marge - 1)
            self.assertGreater(collisions.degagement(pres)[0], 0)
            plus_pres, plus_loin = list(pres), list(pres)
            plus_pres[2] += 0.2                     # un cycle a pleine vitesse
            plus_loin[2] -= 0.2
            self.assertLess(collisions.degagement(plus_loin)[0], marge)   # encore dans la marge
            self.assertIsNotNone(collisions.collision(plus_loin))          # refusee comme cible
            self.assertIsNone(collisions.collision(plus_loin, depuis=pres))
            self.assertIsNotNone(collisions.collision(plus_pres, depuis=pres))
            self.assertIsNone(collisions.collision(pres, depuis=pres))     # immobile

    def test_repere_de_la_bride_ecarte(self):
        """Le maillage du porte-outil contient le repere XYZ du CAD (fleches
        de 60 mm) : la detection ne garde que la bride."""
        self.assertLess(collisions._nuages[6].maxi[2], 55.5)
        self.assertLess(np.hypot(*collisions._nuages[6].points[:, :2].T).max(), 28.5)
        self.assertGreater(collisions._construire(filtrer=False)[0][6].maxi[2], 110)

    def test_meme_resultat_que_la_carte_du_cad(self):
        """carte_j2_j3 de geometrie_cad.json (faite par Cowork avec python-fcl,
        maillages entiers, epaule a 246,68 mm et table a -84 mm). Les bords de
        la carte sont des contacts entre segments voisins, que les plafonds
        des axes couvrent."""
        carte = json.loads((reglages.DOSSIER_WEBAPP / "modele" / "geometrie_cad.json").read_text())["carte_j2_j3"]
        hauteur, table, nuages = cinematique.HAUTEUR_EPAULE, reglages.Z_TABLE_MM, collisions._nuages
        cinematique.HAUTEUR_EPAULE, reglages.Z_TABLE_MM = 246.68, -84.0
        collisions._nuages = collisions._construire(filtrer=False)[0]
        try:
            ecarts = []
            for i, j2 in enumerate(carte["j2"]):
                for k, j3 in enumerate(carte["j3"]):
                    if abs(j2) > 100 or abs(j3) > 135:
                        continue
                    touche = collisions.degagement([0, j2, j3, 0, 0, 0], 2.0)[1] is not None
                    if touche != bool(carte["etat"][i][k]):
                        ecarts.append((j2, j3))
            self.assertEqual(ecarts, [])
        finally:
            cinematique.HAUTEUR_EPAULE, reglages.Z_TABLE_MM, collisions._nuages = hauteur, table, nuages

    def test_assez_rapide_pour_le_cycle_de_20_ms(self):
        alea = np.random.default_rng(20261124)
        poses = [[alea.uniform(lo, hi) for lo, hi in cinematique.LIMITES] for _ in range(200)]
        durees = []
        for q in poses:
            debut = time.perf_counter()
            collisions.degagement(q)
            durees.append(time.perf_counter() - debut)
        self.assertLess(np.median(durees), 0.006)


class TestPlafonds(unittest.TestCase):
    def test_limite_de_la_carte_ramenee_au_plafond(self):
        p = Pilote()
        carte = {"nom": "principal", "axes": (0, 1, 2), "identite": "", "vue": True, "limites": 0}
        p._traiter(carte, "LIMITE;J2;basse -120.00;haute 120.00;plafond +/-100")
        self.assertEqual(p.limites[1], (-94.49, 94.58))
        self.assertTrue(any("plafond du CAD" in m["texte"] for m in p.messages))
        p._traiter(carte, "LIMITE;J2;basse -50.00;haute 60.00;plafond +/-100")
        self.assertEqual(p.limites[1], (-50.0, 60.0))


class TestPiloteCollision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        travail = reglages.POSE_TRAVAIL
        reglages.POSE_TRAVAIL = PRES_DE_LA_BASE     # le bras simule demarre la
        try:
            cls.p = Pilote()
            cls.p.start()
            cls.p.connecter("simulation")
        finally:
            reglages.POSE_TRAVAIL = travail
        attendre(lambda: cls.p.etat == "repos", 5, "connexion")
        cls.p.activer()
        attendre(lambda: cls.p.etat == "actif", 5, "activation")
        cls.p.regler_allure(1.0)

    @classmethod
    def tearDownClass(cls):
        cls.p.en_marche = False

    def repos(self, delai=20):
        attendre(lambda: self.p.mouvement == "tenue", delai, "fin du mouvement")
        time.sleep(0.4)

    def test_1_annonce(self):
        self.assertTrue(any("Detection de collision active" in m["texte"] for m in self.p.messages))

    def test_2_cible_et_trajet_refuses(self):
        with self.assertRaises(Refus) as refus:
            self.p.cible_articulaire([None, None, J3_CONTACT + 3, None, None, None])
        self.assertIn("toucherait la base", str(refus.exception))
        with self.assertRaises((Refus, planif.ErreurTrajet)):
            self.p.planifier([{"type": "J", "q": [None, None, J3_CONTACT + 3, None, None, None]}])
        self.assertEqual(self.p.mouvement, "tenue")

    def test_3_le_jog_s_arrete_avant_l_obstacle(self):
        """A pleine vitesse, J3 a besoin de 4,7 degres pour s'arreter : il
        doit freiner avant la marge, pas une fois dedans."""
        for _ in range(50):                           # bouton tenu 2,5 s, bien apres l'arret
            self.p.jog_articulaire(2, +1)
            time.sleep(0.05)
        self.p.jog_articulaire(2, 0)
        self.repos()
        avertissements = [m for m in self.p.messages if "toucherait la base" in m["texte"]]
        self.assertEqual(len(avertissements), 1)      # dit une fois, pas a chaque rappel du bouton
        self.assertGreater(self.p.q_ref[2], J3_CONTACT - 1.0)
        self.assertLess(self.p.q_ref[2], J3_CONTACT + 0.05)
        self.assertIsNone(collisions.collision(self.p.q_ref))

    def test_4_et_repart_dans_l_autre_sens(self):
        depart = self.p.q_ref[2]
        for _ in range(8):
            self.p.jog_articulaire(2, -1)
            time.sleep(0.1)
        self.p.jog_articulaire(2, 0)
        self.repos()
        self.assertLess(self.p.q_ref[2], depart - 2)


if __name__ == "__main__":
    unittest.main()
