"""J3 seul, aller-retour 55 <-> 100 deg a pleine allure (pose de travail), 3 fois, puis vertical."""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from pilote_essai import Arret, Client
from essai_j1 import aller
BASE = [0.0, 35.0, 75.0, 0.0, -70.0, 0.0]
def main(etiquette):
    c = Client()
    try:
        c.attendre(lambda: "etat" in c.etat, 10, "etat")
        if c.etat.get("etat") == "deconnecte":
            c.ordre("connecter", mode="reel"); c.attendre(lambda: c.etat.get("etat") == "repos", 40, "connexion")
        if c.etat.get("etat") != "actif":
            c.ordre("activer"); c.attendre(lambda: c.etat.get("etat") == "actif", 15, "activation")
        c.rester(2)
        c.ordre("allure", valeur=0.5); aller(c, BASE, f"{etiquette} vers la pose de travail")
        c.ordre("allure", valeur=1.0)
        for k in range(3):
            for v in (100.0, 55.0):
                q = list(BASE); q[2] = v; aller(c, q, f"{etiquette} J3 vers {v:g} ({k + 1})")
        q = list(BASE); aller(c, q, f"{etiquette} J3 retour")
        c.ordre("allure", valeur=0.5); aller(c, [0.0] * 6, f"{etiquette} retour vertical")
        c.rester(3); c.ordre("desactiver"); c.attendre(lambda: c.etat.get("etat") == "repos", 15, "desactivation")
        c.ordre("deconnecter"); c.attendre(lambda: c.etat.get("etat") == "deconnecte", 15, "deconnexion")
        c._ecrit("termine : bras vertical, webapp deconnectee")
    except Arret as e:
        c._ecrit(f"ARRET DE L'ESSAI : {e}")
        try: c.ordre("arret_immediat"); c.ordre("desactiver")
        except Arret: pass
        sys.exit(1)
if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "essai")
