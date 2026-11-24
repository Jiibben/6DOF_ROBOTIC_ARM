"""Tests sans materiel de tools/balayage_encodeurs.py.

    python3 -m unittest discover -s tools -p "test_*.py"

Ils verifient le plan (bornes, pas, ralentissement), la lecture des reponses
des cartes et l'analyse, sur un bras simule dont le jeu est connu. Ils ne
disent rien du vrai bras.
"""
import argparse
import unittest

import balayage_encodeurs as b
import cinematique


def reglages(**changes):
    base = dict(axes=["J1", "J2", "J3"], pas=5.0, pas_fin=2.0, zone=20.0, allure=1.5, allure_limite=5.0,
                retrait=0.5, pause=0.0, simulation=True, verifie=False, oui=True, zero_seul=False)
    base.update(changes)
    return argparse.Namespace(**base)


class Bornes(unittest.TestCase):
    def test_la_plus_serree_des_deux(self):
        # Limite apprise plus serree que le plafond du CAD : c'est elle qui compte.
        basse, haute, origine = b.bornes("J3", (-121.56, 117.87), 0.5)
        self.assertAlmostEqual(basse, -121.06)
        self.assertAlmostEqual(haute, 117.37)
        self.assertEqual(origine, ("limite apprise", "limite apprise"))
        # Limite apprise trop large : le plafond du CAD (contact moins 5 degres) borne.
        basse, haute, origine = b.bornes("J2", (-120.0, 99.0), 0.5)
        self.assertAlmostEqual(basse, cinematique.PLAFONDS_CAD[1][0] + 0.5)
        self.assertAlmostEqual(haute, cinematique.PLAFONDS_CAD[1][1] - 0.5)
        self.assertEqual(origine, ("plafond du CAD", "plafond du CAD"))

    def test_j1_n_a_pas_de_borne_dans_le_cad(self):
        self.assertEqual(b.bornes("J1", (-97.48, 106.09), 0.0)[:2], (-97.48, 106.09))

    def test_bornes_incoherentes(self):
        with self.assertRaises(b.Arret):
            b.bornes("J2", (-0.2, 50.0), 0.5)


class Plan(unittest.TestCase):
    def setUp(self):
        self.basse, self.haute = -94.0, 94.1
        self.etapes = b.plan(self.basse, self.haute, 5.0, 2.0, 20.0)

    def test_reste_dans_les_bornes_et_revient_a_zero(self):
        cibles = [c for c, _ in self.etapes]
        self.assertEqual(max(cibles), self.haute)
        self.assertEqual(min(cibles), self.basse)
        self.assertEqual(cibles[-1], 0.0)

    def test_pas_jamais_plus_grand_que_demande(self):
        depart = 0.0
        for cible, sens in self.etapes:
            pas = cible - depart
            self.assertLessEqual(abs(pas), 5.0 + 1e-6)
            self.assertEqual(sens, 1 if pas > 0 else -1)
            if min(self.haute - max(depart, cible), min(depart, cible) - self.basse) < 20.0 - 1e-6:
                self.assertLessEqual(abs(pas), 2.0 + 1e-6)   # pas fins pres des limites
            depart = cible

    def test_chaque_angle_est_vu_dans_les_deux_sens(self):
        vus = {}
        for cible, sens in self.etapes:
            vus.setdefault(cible, set()).add(sens)
        for cible, sens in vus.items():
            if cible not in (self.basse, self.haute):
                self.assertEqual(sens, {1, -1}, cible)

    def test_ralentit_en_approchant_des_limites(self):
        allures, depart = [], 0.0
        for cible, _ in self.etapes[:len(b.cibles_d_un_cote(self.haute, 5.0, 2.0, 20.0))]:
            allures.append(b.allure_du_pas(depart, cible, self.basse, self.haute, 20.0, 1.5, 5.0))
            depart = cible
        self.assertEqual(allures[0], 1.5)
        self.assertEqual(allures, sorted(allures))            # de plus en plus lent
        self.assertAlmostEqual(allures[-1], 5.0)              # le dernier pas touche la borne
        # Meme lenteur en repartant de la limite.
        self.assertAlmostEqual(b.allure_du_pas(self.haute, self.haute - 2, self.basse, self.haute, 20.0, 1.5, 5.0), 5.0)


class Lecture(unittest.TestCase):
    def test_etat(self):
        lignes = ["ETAT;J1;moteur -1234 points, TENU;encodeur 3557, aimant OK;articulation 0.03 deg",
                  "ETAT;J2;moteur 88 points, TENU;encodeur 54, aimant trop pres;articulation -12.50 deg",
                  "ETAT;fin;diag OK;lectures encodeur ratees 0 sur 10"]
        etat = b.lire_etat(lignes)
        self.assertEqual(etat["J1"][:3], (-1234, 3557, 0.03))
        self.assertEqual(etat["J2"][:3], (88, 54, -12.5))

    def test_etat_anormal(self):
        for ligne in ("ETAT;J1;carte muette;encodeur 3557, aimant OK;articulation 0.03 deg",
                      "ETAT;J1;moteur 5 points, LIBRE;encodeur 3557, aimant OK;articulation 0.03 deg",
                      "ETAT;J1;moteur 5 points, TENU; INCOHERENT (envoyer diag)encodeur 1, aimant OK;articulation 1 deg",
                      "ETAT;J1;moteur 5 points, TENU;encodeur 3557, aimant OK;articulation inconnue (aimant)"):
            with self.assertRaises(b.Arret):
                b.lire_etat([ligne])

    def test_limites(self):
        lignes = ["LIMITE;J1;basse -97.48;haute 106.09;plafond +/-180", "LIMITE;fin"]
        self.assertEqual(b.lire_limites(lignes), {"J1": (-97.48, 106.09)})
        with self.assertRaises(b.Arret):
            b.lire_limites(["LIMITE;J2;basse non definie;haute non definie;plafond +/-100"])

    def test_reductions_lues_dans_config_h(self):
        self.assertEqual(b.reductions_du_firmware(), {"J1": 36.25, "J2": 88.33, "J3": 36.0})


class BalayageSimule(unittest.TestCase):
    def test_balayage_complet(self):
        bras = b.BrasSimule()
        bal = b.Balayage(bras, reglages(), sortie=lambda *a: None)
        apprises = bal.preparer()
        bal.a_zero()
        self.assertEqual(bras.angles(), [0.0] * 6)
        for axe in b.AXES:
            bal.balayer(axe)
            r = b.analyser(bal.mesures[axe], bal.reductions[axe])
            # Le jeu et l'erreur de l'encodeur mis dans le bras simule sont retrouves.
            self.assertAlmostEqual(r["jeu_moyen"], bras.JEU[axe], delta=0.02)
            # (la droite retiree deplace un peu la courbe : d'ou la tolerance)
            self.assertLess(r["justesse_max"], 1.3 * bras.FAUX[axe])
            self.assertGreater(r["justesse_max"], 0.4 * bras.FAUX[axe])
        # Un seul axe a la fois apres la mise a zero, toujours dans les limites
        # apprises, et de plus en plus lentement vers les limites.
        for ordre, duree, allure in bras.ordres[1:]:
            donnes = [(i, a) for i, a in enumerate(ordre) if a is not None]
            self.assertEqual(len(donnes), 1)
            i, a = donnes[0]
            lo, hi = apprises[b.AXES[i]]
            self.assertTrue(lo < a < hi)
            self.assertTrue(1.5 <= allure <= 5.0)
        self.assertEqual(bras.angles()[:3], [0.0, 0.0, 0.0])

    def test_un_pas_refuse_arrete_tout(self):
        bras = b.BrasSimule()
        bras.LIMITES = dict(bras.LIMITES, J2=(-94.49, 94.58))
        bal = b.Balayage(bras, reglages(axes=["J2"]), sortie=lambda *a: None)
        bal.preparer()
        bal.a_zero()
        bras.LIMITES = dict(bras.LIMITES, J2=(-94.49, 30.0))     # la carte, elle, refuse au-dela de 30
        with self.assertRaises(b.outil_bras.Erreur):
            bal.balayer("J2")
        self.assertLessEqual(bras.angles()[1], 30.0)

    def test_axe_retombe_sur_sa_butee(self):
        """Bras trouve replie au-dela de la limite de J3 (coupure du 24 V) :
        "bouge" refuse de partir, le pas a pas le ramene d'abord dedans."""
        bras = b.BrasSimule(depart=(93.0, 53.0, -134.0, 9.0, 6.0, 3.0))
        with self.assertRaises(b.outil_bras.Erreur):
            bras.aller([0.0] * 6)
        bal = b.Balayage(bras, reglages(axes=["J3"]), sortie=lambda *a: None)
        bal.preparer()
        self.assertEqual(bal.a_rentrer, {"J3": -121.56 + b.RENTREE_DEDANS_DEG})
        bal.a_zero()
        self.assertEqual(bras.ordres[0][0], "va -118.56")
        self.assertEqual(bras.angles(), [0.0] * 6)

    def test_axe_trop_loin_de_ses_limites(self):
        bras = b.BrasSimule(depart=(0.0, 0.0, -150.0, 0.0, 0.0, 0.0))
        bal = b.Balayage(bras, reglages(axes=["J3"]), sortie=lambda *a: None)
        with self.assertRaises(b.Arret):
            bal.preparer()
        self.assertEqual(bras.ordres, [])

    def test_axe_qui_glisse_sous_la_charge(self):
        """L'articulation descend toute seule entre deux pas, moteur immobile."""
        bras = b.BrasSimule()
        bal = b.Balayage(bras, reglages(axes=["J2"]), sortie=lambda *a: None)
        bal.preparer()
        bal.a_zero()
        demander, lectures = bras.demander, []

        def demander_puis_glisser(commande, fin, delai=15.0):
            if commande == "etat" and bras.q[1] == 55.0:
                lectures.append(1)
                if len(lectures) == 3:        # apres les deux lectures de la mesure a 55 degres
                    bras.q[1] += 9.6
            return demander(commande, fin, delai)
        bras.demander = demander_puis_glisser
        with self.assertRaises(b.Arret) as arret:
            bal.balayer("J2")
        self.assertIn("a bouge tout seul de +9.6", str(arret.exception))
        self.assertEqual(bras.ordres[-1][0][1], 55.0)      # aucun ordre apres le glissement

    def test_collision_refusee_avant_de_bouger(self):
        bras = b.BrasSimule()
        bal = b.Balayage(bras, reglages(axes=["J3"]), sortie=lambda *a: None)
        bal.preparer()
        bal.a_zero()
        bal.collision = lambda pose: "le poignet toucherait la base" if pose[2] > 50 else None
        with self.assertRaises(b.Arret):
            bal.balayer("J3")
        self.assertLessEqual(bras.angles()[2], 50.0)


if __name__ == "__main__":
    unittest.main()
