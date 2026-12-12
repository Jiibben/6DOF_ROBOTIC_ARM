"""J1 seul, bras tendu (pose de la demo), +/-25 deg a environ 3 puis 6 deg/s, puis retour vertical.
Version courte de tools/diagnostic_flux/essai_j1.py (seulement la partie ou J1 resonne), pour comparer
des reglages de la carte de J1. Passe par la webapp ; s'arrete au premier message d'erreur."""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from pilote_essai import Arret, Client
from essai_j1 import POSE_DEMO, ALLURES, AMPLITUDE, aller

def main(etiquette):
    c = Client()
    try:
        c.attendre(lambda: "etat" in c.etat, 10, "etat")
        if c.etat.get("etat") == "deconnecte":
            c.ordre("connecter", mode="reel")
            c.attendre(lambda: c.etat.get("etat") == "repos", 40, "connexion")
        if c.etat.get("etat") != "actif":
            c.ordre("activer")
            c.attendre(lambda: c.etat.get("etat") == "actif", 15, "activation")
        c.rester(2)
        c.ordre("allure", valeur=0.5)
        aller(c, POSE_DEMO, f"{etiquette} vers la pose de la demo")
        for allure in ALLURES:
            c.ordre("allure", valeur=allure)
            for cible, sens in ((AMPLITUDE, "plus"), (-AMPLITUDE, "moins"), (0.0, "retour")):
                q = list(POSE_DEMO); q[0] = cible
                aller(c, q, f"{etiquette} tendu allure {allure} J1 {sens}")
        c.ordre("allure", valeur=0.5)
        aller(c, [0.0] * 6, f"{etiquette} retour vertical")
        c.rester(3)
        c.ordre("desactiver")
        c.attendre(lambda: c.etat.get("etat") == "repos", 15, "desactivation")
        c.ordre("deconnecter")
        c.attendre(lambda: c.etat.get("etat") == "deconnecte", 15, "deconnexion")
        c._ecrit("termine : bras vertical, webapp deconnectee")
    except Arret as e:
        c._ecrit(f"ARRET DE L'ESSAI : {e}")
        try:
            c.ordre("arret_immediat"); c.ordre("desactiver")
        except Arret:
            pass
        sys.exit(1)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "essai")
