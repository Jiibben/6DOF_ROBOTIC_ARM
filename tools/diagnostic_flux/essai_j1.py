"""J1 seul, a deux vitesses, dans deux poses (bras vertical, puis pose de la demo).
Passe par la webapp. S'arrete au premier message d'erreur (arret immediat)."""
import sys, time
from pilote_essai import Arret, Client

POSE_DEMO = [0.0, 35.0, 75.0, 0.0, -70.0, 0.0]
AMPLITUDE = 25.0
ALLURES = (0.33, 0.66)          # J1 : environ 3,1 et 6,2 deg/s


def aller(c, q, nom, delai=120):
    c.ordre("aller", type="J", q=q, nom=nom)
    c.attendre(lambda: c.etat.get("mouvement") == "trajectoire", 10, nom)
    debut = time.strftime("%H:%M:%S")
    c.attendre(lambda: c.etat.get("mouvement") == "tenue", delai, nom)
    c._ecrit(f"SEGMENT;{nom};{debut};{time.strftime('%H:%M:%S')}")
    c.rester(1)


def balayage(c, base, etiquette):
    for allure in ALLURES:
        c.ordre("allure", valeur=allure)
        for cible, sens in ((AMPLITUDE, "plus"), (-AMPLITUDE, "moins"), (0.0, "retour")):
            q = list(base); q[0] = cible
            aller(c, q, f"{etiquette} allure {allure} J1 {sens}")


def main():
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
        depart = list(c.etat["q"])
        balayage(c, [0.0] + depart[1:], "vertical")
        c.ordre("allure", valeur=0.5)
        aller(c, POSE_DEMO, "vers la pose de la demo")
        balayage(c, POSE_DEMO, "tendu")
        c.ordre("allure", valeur=0.5)
        aller(c, [0.0] * 6, "retour vertical")
        c.rester(12)                      # laisse le fichier de telemetrie se vider sur le disque
        c.ordre("desactiver")
        c.attendre(lambda: c.etat.get("etat") == "repos", 15, "desactivation")
        c._ecrit("termine : bras vertical, tenu en repos")
    except Arret as e:
        c._ecrit(f"ARRET DE L'ESSAI : {e}")
        try:
            c.ordre("arret_immediat"); c.ordre("desactiver")
        except Arret as e2:
            c._ecrit(f"arret incomplet : {e2}")
        sys.exit(1)


if __name__ == "__main__":
    main()
