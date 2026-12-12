"""Tests sans materiel de tools/bras.py.

    python3 -m unittest discover -s tools -p "test_*.py"
"""
import tempfile
import unittest
from pathlib import Path

import bras
from bras import Erreur

POSES = {"droit": [0, 0, 0, 0, 0, 0], "salut": [30, 20, -40, 0, 45, 0]}


class Sequence(unittest.TestCase):
    def test_instructions_de_base(self):
        etapes = bras.analyser_sequence("""
            # commentaire
            pose salut t=8
            angles 10 = = -20 0 0     # commentaire en fin de ligne
            attends 1.5
            allure 2
        """, POSES)
        self.assertEqual(etapes[0], ("aller", [30, 20, -40, 0, 45, 0], 8.0, 3))
        self.assertEqual(etapes[1], ("aller", [10.0, None, None, -20.0, 0.0, 0.0], None, 4))
        self.assertEqual(etapes[2], ("attends", 1.5, 5))
        self.assertEqual(etapes[3], ("allure", 2.0, 6))

    def test_repete_et_imbrication(self):
        etapes = bras.analyser_sequence("""
            repete 2
              pose droit
              repete 3
                attends 1
              fin
            fin
            pose salut
        """, POSES)
        self.assertEqual([e[0] for e in etapes], (["aller"] + ["attends"] * 3) * 2 + ["aller"])

    def test_une_pose_modifiee_ne_change_pas_les_autres_etapes(self):
        etapes = bras.analyser_sequence("repete 2\npose droit\nfin", POSES)
        etapes[0][1][0] = 99
        self.assertEqual(etapes[1][1][0], 0)

    def test_erreurs_avec_numero_de_ligne(self):
        cas = {
            "pose inconnue": "ligne 1",
            "angles 1 2 3": "ligne 1",
            "\nangles 1 2 3 4 5 x": "ligne 2",
            "repete 2\npose droit": "sans",
            "fin": "ligne 1",
            "danse": "ligne 1",
            "attends beaucoup": "ligne 1",
            "pose droit t=0": "ligne 1",
            "allure 0.5": "ligne 1",
            "repete 0\nfin": "ligne 1",
        }
        for texte, attendu in cas.items():
            with self.subTest(texte=texte):
                with self.assertRaises(Erreur) as ctx:
                    bras.analyser_sequence(texte, POSES)
                self.assertIn(attendu, str(ctx.exception))

    def test_sequence_vide(self):
        self.assertEqual(bras.analyser_sequence("# rien\n\n", POSES), [])


class Hauteur(unittest.TestCase):
    def test_bras_vertical(self):
        # le point le plus bas est le coude : hauteur de l'epaule + 200
        self.assertAlmostEqual(bras.hauteur_outil_mini([0] * 6), bras.HAUTEUR_EPAULE + 200.0, places=1)

    def test_le_pire_sens_de_j3_est_retenu(self):
        self.assertAlmostEqual(bras.hauteur_outil_mini([0, 40, 50, 0, 0, 0]),
                               bras.hauteur_outil_mini([0, 40, -50, 0, 0, 0]))
        self.assertAlmostEqual(bras.hauteur_outil_mini([0, 40, 50, 0, 0, 0]),
                               bras.hauteur_outil_mini([0, -40, 50, 0, 0, 0]))

    def test_j1_et_le_poignet_ne_comptent_pas(self):
        self.assertAlmostEqual(bras.hauteur_outil_mini([0, 30, 20, 0, 0, 0]),
                               bras.hauteur_outil_mini([90, 30, 20, 120, -80, 45]))

    def test_pose_trop_basse_refusee(self):
        with self.assertRaises(Erreur):
            bras.verifier_hauteur([0, 90, 90, 0, 0, 0])  # bras replie vers le bas
        bras.verifier_hauteur([0, 45, 45, 0, 0, 0])      # pose de la validation du 2026-11-18

    def test_sequence_suivie_etape_par_etape(self):
        etapes = [("aller", [None, 90, None, None, None, None], None, 1),
                  ("aller", [None, None, 90, None, None, None], None, 2)]
        with self.assertRaises(Erreur) as ctx:
            bras.verifier_sequence_hauteur(etapes, [0] * 6)
        self.assertIn("ligne 2", str(ctx.exception))
        fin = bras.verifier_sequence_hauteur(etapes[:1], [5, 0, 0, 1, 2, 3])
        self.assertEqual(fin, [5, 90, 0, 1, 2, 3])


class Divers(unittest.TestCase):
    def test_duree(self):
        self.assertEqual(bras.analyser_duree(["1", "t=4.5"]), (["1"], 4.5))
        self.assertEqual(bras.analyser_duree(["1", "2"]), (["1", "2"], None))
        for mauvais in ("t=x", "t=0", "t=-3", "t=1000"):
            with self.assertRaises(Erreur):
                bras.analyser_duree(["1", mauvais])

    def test_angles(self):
        self.assertIsNone(bras.analyser_angle("="))
        self.assertEqual(bras.analyser_angle("-12.5"), -12.5)
        with self.assertRaises(Erreur):
            bras.analyser_angle("douze")
        self.assertEqual(bras.formater_angles([1.0, None, -2.5, 0, 0, 0]), "1 = -2.5 0 0 0")
        self.assertEqual(bras.completer([None, 5, None], [1, 2, 3]), [1, 5, 3])

    def test_lecture_des_reponses_des_cartes(self):
        lignes = [
            "ETAT;J1;moteur -117969 points, TENU;encodeur 1166, aimant trop loin;articulation 0.00 deg",
            "ETAT;J2;carte muette;encodeur 1486, aimant trop loin;articulation -12.34 deg",
            "ETAT;J3;moteur 5 points, TENU;encodeur 1094, aimant OK;articulation inconnue (zero non defini)",
            "ETAT;J5;servo 1216, TENU;charge 0, 12.1 V, 34 C;articulation 4.83 deg",
            "ETAT;fin;diag OK",
        ]
        self.assertEqual(bras.angles_depuis_etat(lignes), {"J1": 0.0, "J2": -12.34, "J5": 4.83})
        self.assertEqual(bras.duree_depuis_reponse("REP;ok;J1 0.00, J2 0.00, J3 0.00;duree 5.32"), 5.32)
        self.assertIsNone(bras.duree_depuis_reponse("REP;refus;J1 0.00;J2 : cible 150.00 hors limites"))
        self.assertIsNone(bras.duree_depuis_reponse("REP;ok;J1 0.00;deja en place"))

    def test_fichier_de_poses(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "sous" / "poses.json"
            self.assertEqual(bras.lire_poses(f), {})
            bras.ecrire_poses({"b": [1, 2, 3, 4, 5, 6], "a": [0] * 6}, f)
            self.assertEqual(list(bras.lire_poses(f)), ["a", "b"])
            f.write_text('{"court": [1, 2]}')
            with self.assertRaises(Erreur):
                bras.lire_poses(f)

    def test_commandes_refusees_sans_ouvrir_les_ports(self):
        for args in ([], ["danse"], ["bouge", "1", "2"], ["bouge", "1", "2", "3", "4", "5", "x"],
                     ["pose", "va", "pose_qui_n_existe_pas"], ["joue", "/fichier/absent.seq"]):
            with self.subTest(args=args):
                with self.assertRaises(Erreur):
                    bras.main(args)


if __name__ == "__main__":
    unittest.main()
